"""Backlight of the built-in display.

The level is read from sysfs. It is set through systemd-logind, which allows this
for the user who is logged in at the screen. So the app never needs root.
"""

from pathlib import Path

from gi.repository import Gio, GLib

SYSFS = Path("/sys/class/backlight")
# The kernel often offers the same backlight twice. This is the order the kernel docs recommend.
TYPES = ["firmware", "platform", "raw"]


def _number(path):
    try:
        return int(path.read_text())
    except (OSError, ValueError):
        return None


def _type_rank(device):
    try:
        return TYPES.index((device / "type").read_text().strip())
    except (OSError, ValueError):
        return len(TYPES)


class Backlight:
    def __init__(self, sysfs=SYSFS):
        devices = [d for d in sorted(sysfs.glob("*")) if _number(d / "max_brightness")]
        self._device = min(devices, key=_type_rank, default=None)

    def level(self):
        """Share of the full light output, 0 to 1. None if there is no backlight."""
        if self._device is None:
            return None
        value = _number(self._device / "brightness")
        maximum = _number(self._device / "max_brightness")
        return value / maximum if value is not None and maximum else None

    def set(self, level):
        """Returns whether the system accepted the level."""
        if self._device is None:
            return False
        maximum = _number(self._device / "max_brightness")
        if not maximum:
            return False
        value = round(min(max(level, 0), 1) * maximum)
        try:
            Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
                "org.freedesktop.login1", "/org/freedesktop/login1/session/auto",
                "org.freedesktop.login1.Session", "SetBrightness",
                GLib.Variant("(ssu)", ("backlight", self._device.name, value)),
                None, Gio.DBusCallFlags.NONE, 2000, None,
            )
        except GLib.Error:
            return False
        return True
