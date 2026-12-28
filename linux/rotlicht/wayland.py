"""Color ramps for Wayland compositors such as Sway, Hyprland, Wayfire, river, niri and labwc.

They offer the protocol wlr-gamma-control-unstable-v1. It has no ready-made access for Python,
so this file speaks the few messages it needs itself, over the socket of the compositor.
A ramp stays in effect as long as the connection is open.
"""

import os
import select
import socket
import struct
import time
from array import array

from .curve import ramp

_DISPLAY = 1
_REGISTRY = 2
_MANAGER = "zwlr_gamma_control_manager_v1"


class WaylandError(Exception):
    pass


def _text(value):
    data = value.encode() + b"\0"
    return struct.pack("=I", len(data)) + data + b"\0" * (-len(data) % 4)


def _read_text(data, offset):
    length = struct.unpack_from("=I", data, offset)[0]
    start = offset + 4
    return data[start:start + length - 1].decode(), start + length + -length % 4


class _Output:
    """One display. `ramps` is what was written last, because the protocol cannot read ramps back."""

    def __init__(self, id_):
        self.id = id_
        self.control = None
        self.ramps = None


class WlrGamma:
    def __init__(self):
        path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), os.environ.get("WAYLAND_DISPLAY") or "wayland-0")
        self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._buffer = b""
        self._last_id = _REGISTRY
        self._manager = None
        self._outputs = {}  # By the name in the registry.
        self._callback = None
        try:
            self._socket.connect(path)
            self._send(_DISPLAY, 1, struct.pack("=I", _REGISTRY))
            self._wait()
        except OSError as error:
            self.close()
            raise WaylandError(str(error)) from error
        if self._manager is None:
            self.close()
            raise WaylandError(f"{_MANAGER} is missing")

    def close(self):
        """The normal colors come back with this."""
        self._socket.close()

    def displays(self):
        try:
            for output in self._outputs.values():
                # Another program can take a display over. Then the compositor has withdrawn it.
                if output.control is None:
                    self._request_control(output)
            self._wait()
        except OSError:
            # The session ends.
            return []
        return [name for name, output in self._outputs.items() if output.ramps]

    def read(self, name):
        output = self._outputs.get(name)
        return output.ramps if output else None

    def write(self, name, ramps):
        output = self._outputs.get(name)
        if output is None or output.control is None:
            return
        file = os.memfd_create("rotlicht", os.MFD_CLOEXEC)
        try:
            os.pwrite(file, b"".join(array("H", channel).tobytes() for channel in ramps), 0)
            self._send(output.control, 0, file=file)
            output.ramps = ramps
            self._wait()
        except OSError:
            pass
        finally:
            os.close(file)

    # Messages

    def _new_id(self):
        self._last_id += 1
        return self._last_id

    def _send(self, target, opcode, arguments=b"", file=None):
        message = struct.pack("=II", target, (8 + len(arguments)) << 16 | opcode) + arguments
        if file is None:
            self._socket.sendall(message)
        else:
            socket.send_fds(self._socket, [message], [file])

    def _request_control(self, output):
        output.control = self._new_id()
        output.ramps = None
        self._send(self._manager, 0, struct.pack("=II", output.control, output.id))

    def _wait(self):
        """Handles all messages until the compositor has answered everything that was sent before."""
        self._callback = self._new_id()
        self._send(_DISPLAY, 0, struct.pack("=I", self._callback))
        deadline = time.monotonic() + 2
        while self._callback is not None:
            if not select.select([self._socket], [], [], max(0, deadline - time.monotonic()))[0]:
                raise TimeoutError("The compositor does not answer")
            data = self._socket.recv(65536)
            if not data:
                raise ConnectionError("The compositor closed the connection")
            self._buffer += data
            while len(self._buffer) >= 8:
                target, header = struct.unpack_from("=II", self._buffer)
                size = header >> 16
                if len(self._buffer) < size:
                    break
                body, self._buffer = self._buffer[8:size], self._buffer[size:]
                self._handle(target, header & 0xFFFF, body)

    def _handle(self, target, opcode, body):
        if target == _DISPLAY and opcode == 0:
            raise ConnectionError(_read_text(body, 8)[0])
        if target == self._callback:
            self._callback = None
        elif target == _REGISTRY:
            self._handle_global(opcode, body)
        for output in self._outputs.values():
            if target != output.control:
                continue
            if opcode == 0:
                size = struct.unpack("=I", body)[0]
                # A new control starts with the normal colors.
                output.ramps = tuple(ramp(size, 1.0) for _ in range(3)) if size > 1 else None
            else:
                self._send(output.control, 1)
                output.control = output.ramps = None

    def _handle_global(self, opcode, body):
        name = struct.unpack_from("=I", body)[0]
        if opcode == 1:
            self._outputs.pop(name, None)
            return
        interface, _ = _read_text(body, 4)
        if interface in ("wl_output", _MANAGER):
            id_ = self._new_id()
            self._send(_REGISTRY, 0, struct.pack("=I", name) + _text(interface) + struct.pack("=II", 1, id_))
            if interface == _MANAGER:
                self._manager = id_
            else:
                self._outputs[name] = _Output(id_)
