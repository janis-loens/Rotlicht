"""Access to the color ramps of the displays.

X11 sessions use the XRandR extension. Wayland sessions have no such access. There, the window
managers of GNOME (Mutter) and Cinnamon (Muffin) set the ramps over D-Bus. Other compositors
offer the protocol in wayland.py. All classes have the same methods: displays, read and write.
"""

import ctypes
import ctypes.util
import os

from gi.repository import Gio, GLib

from .curve import ramp
from .drm import ramp_size
from .language import tr
from .wayland import WaylandError, WlrGamma


class RampError(Exception):
    pass


class _ScreenResources(ctypes.Structure):
    _fields_ = [
        ("timestamp", ctypes.c_ulong),
        ("config_timestamp", ctypes.c_ulong),
        ("ncrtc", ctypes.c_int),
        ("crtcs", ctypes.POINTER(ctypes.c_ulong)),
        ("noutput", ctypes.c_int),
        ("outputs", ctypes.POINTER(ctypes.c_ulong)),
        ("nmode", ctypes.c_int),
        ("modes", ctypes.c_void_p),
    ]


class _CrtcInfo(ctypes.Structure):
    _fields_ = [
        ("timestamp", ctypes.c_ulong),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("width", ctypes.c_uint),
        ("height", ctypes.c_uint),
        ("mode", ctypes.c_ulong),
        ("rotation", ctypes.c_ushort),
        ("noutput", ctypes.c_int),
        ("outputs", ctypes.POINTER(ctypes.c_ulong)),
        ("rotations", ctypes.c_ushort),
        ("npossible", ctypes.c_int),
        ("possible", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _CrtcGamma(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_int),
        ("red", ctypes.POINTER(ctypes.c_ushort)),
        ("green", ctypes.POINTER(ctypes.c_ushort)),
        ("blue", ctypes.POINTER(ctypes.c_ushort)),
    ]


_ErrorHandler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


@_ErrorHandler
def _ignore_error(_display, _event):
    """A display can vanish between two calls. The default handler would end the app."""
    return 0


class XRandR:
    def __init__(self):
        try:
            self._x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
            self._xrandr = ctypes.CDLL(ctypes.util.find_library("Xrandr") or "libXrandr.so.2")
        except OSError as error:
            raise RampError(str(error)) from error
        self._declare()
        # A connection of its own, so that these calls never mix with those of GTK.
        self._display = self._x11.XOpenDisplay(None)
        if not self._display:
            raise RampError(tr("No X11 display found", "Kein X11-Bildschirm gefunden"))
        self._root = self._x11.XDefaultRootWindow(self._display)

    def _declare(self):
        display, xid = ctypes.c_void_p, ctypes.c_ulong
        resources, info = ctypes.POINTER(_ScreenResources), ctypes.POINTER(_CrtcInfo)
        gamma = ctypes.POINTER(_CrtcGamma)
        for library, name, result, arguments in [
            (self._x11, "XOpenDisplay", display, [ctypes.c_char_p]),
            (self._x11, "XDefaultRootWindow", xid, [display]),
            (self._x11, "XSync", ctypes.c_int, [display, ctypes.c_int]),
            (self._x11, "XSetErrorHandler", ctypes.c_void_p, [ctypes.c_void_p]),
            (self._xrandr, "XRRGetScreenResourcesCurrent", resources, [display, xid]),
            (self._xrandr, "XRRFreeScreenResources", None, [resources]),
            (self._xrandr, "XRRGetCrtcInfo", info, [display, resources, xid]),
            (self._xrandr, "XRRFreeCrtcInfo", None, [info]),
            (self._xrandr, "XRRGetCrtcGamma", gamma, [display, xid]),
            (self._xrandr, "XRRSetCrtcGamma", None, [display, xid, gamma]),
            (self._xrandr, "XRRAllocGamma", gamma, [ctypes.c_int]),
            (self._xrandr, "XRRFreeGamma", None, [gamma]),
        ]:
            function = getattr(library, name)
            function.restype = result
            function.argtypes = arguments

    def _guarded(self, action):
        """Runs `action` while X errors are ignored."""
        handler = ctypes.cast(_ignore_error, ctypes.c_void_p)
        previous = self._x11.XSetErrorHandler(handler)
        try:
            return action()
        finally:
            self._x11.XSync(self._display, 0)
            self._x11.XSetErrorHandler(previous)

    def displays(self):
        """Ids of the display controllers that show a picture."""
        return self._guarded(self._displays)

    def _displays(self):
        resources = self._xrandr.XRRGetScreenResourcesCurrent(self._display, self._root)
        if not resources:
            return []
        active = []
        for index in range(resources.contents.ncrtc):
            crtc = resources.contents.crtcs[index]
            info = self._xrandr.XRRGetCrtcInfo(self._display, resources, crtc)
            if not info:
                continue
            if info.contents.mode and info.contents.noutput:
                active.append(crtc)
            self._xrandr.XRRFreeCrtcInfo(info)
        self._xrandr.XRRFreeScreenResources(resources)
        return active

    def read(self, crtc):
        """Red, green and blue ramp, or None if the display has none."""
        return self._guarded(lambda: self._read(crtc))

    def _read(self, crtc):
        gamma = self._xrandr.XRRGetCrtcGamma(self._display, crtc)
        if not gamma:
            return None
        size = gamma.contents.size
        ramps = tuple(channel[:size] for channel in (gamma.contents.red, gamma.contents.green, gamma.contents.blue))
        self._xrandr.XRRFreeGamma(gamma)
        return ramps if size > 1 else None

    def write(self, crtc, ramps):
        self._guarded(lambda: self._write(crtc, ramps))

    def _write(self, crtc, ramps):
        size = len(ramps[0])
        gamma = self._xrandr.XRRAllocGamma(size)
        if not gamma:
            return
        for channel, values in zip((gamma.contents.red, gamma.contents.green, gamma.contents.blue), ramps):
            ctypes.memmove(channel, (ctypes.c_ushort * size)(*values), size * 2)
        self._xrandr.XRRSetCrtcGamma(self._display, crtc, gamma)
        self._xrandr.XRRFreeGamma(gamma)


class WindowManager:
    """Mutter and Muffin, which is based on Mutter, have the same interface under different names."""

    NAMES = ("org.gnome.Mutter.DisplayConfig", "org.cinnamon.Muffin.DisplayConfig")

    def __init__(self, name):
        self._name = name
        self._path = "/" + name.replace(".", "/")
        try:
            self._bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        except GLib.Error as error:
            raise RampError(error.message) from error
        self._serial = 0
        self._kernel_ids = {}
        if self._resources() is None:
            raise RampError(f"{name} does not answer")

    def _call(self, method, arguments=None):
        try:
            return self._bus.call_sync(
                self._name, self._path, self._name, method, arguments, None,
                Gio.DBusCallFlags.NO_AUTO_START, 2000, None,
            ).unpack()
        except GLib.Error:
            # For example a display was connected since the last `displays`. The next check retries.
            return None

    def _resources(self):
        resources = self._call("GetResources")
        if resources is not None:
            self._serial = resources[0]
            self._kernel_ids = {crtc[0]: crtc[1] for crtc in resources[1]}
        return resources

    def displays(self):
        resources = self._resources()
        # Entry 6 is the current mode, -1 if the controller is off.
        return [crtc[0] for crtc in resources[1] if crtc[6] >= 0] if resources else []

    def read(self, crtc):
        ramps = self._call("GetCrtcGamma", GLib.Variant("(uu)", (self._serial, crtc)))
        if ramps and len(ramps[0]) > 1:
            return ramps
        # Mutter returns empty ramps if nothing has changed the normal colors yet.
        size = ramp_size(self._kernel_ids.get(crtc)) if ramps else None
        return tuple(ramp(size, 1.0) for _ in range(3)) if size else None

    def write(self, crtc, ramps):
        self._call("SetCrtcGamma", GLib.Variant("(uuaqaqaq)", (self._serial, crtc, *ramps)))


def open_ramps():
    """The access that fits the running session. Raises RampError if there is none."""
    is_wayland = os.environ.get("XDG_SESSION_TYPE") == "wayland" or "WAYLAND_DISPLAY" in os.environ
    if not is_wayland:
        return XRandR()
    for open_access in [*(lambda name=name: WindowManager(name) for name in WindowManager.NAMES), WlrGamma]:
        try:
            return open_access()
        except (RampError, WaylandError):
            pass
    raise RampError(tr(
        "This Wayland session does not allow color filters. Log out and choose an X11 session "
        "on the login screen, if there is one.",
        "Diese Wayland-Sitzung erlaubt keine Farbfilter. Melde dich ab und wähle auf dem Anmeldebildschirm "
        "eine X11-Sitzung, falls es eine gibt.",
    ))
