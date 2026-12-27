"""Autostart, the global shortcut and the night light of Cinnamon."""

import locale
import os
from pathlib import Path

from gi.repository import Gio, GLib

from .language import tr

COMMAND = "/usr/bin/rotlicht"

_AUTOSTART = f"""[Desktop Entry]
Type=Application
Name=Rotlicht
Comment=Blue light filter
Comment[de]=Blaulichtfilter
TryExec={COMMAND}
Exec={COMMAND} --hidden
Icon=rotlicht
X-GNOME-Autostart-enabled=true
"""


class Autostart:
    @property
    def _path(self):
        base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
        return Path(base) / "autostart" / "rotlicht.desktop"

    def is_on(self):
        try:
            # The startup settings of the desktop switch an entry off with this line.
            return "X-GNOME-Autostart-enabled=false" not in self._path.read_text()
        except OSError:
            return False

    def set(self, is_on):
        if is_on:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(_AUTOSTART)
        else:
            self._path.unlink(missing_ok=True)


def _settings_with_key(schema_id, key):
    """Settings object, or None. Gio ends the app if a schema or key is missing."""
    source = Gio.SettingsSchemaSource.get_default()
    schema = source.lookup(schema_id, True) if source else None
    return Gio.Settings.new(schema_id) if schema and schema.has_key(key) else None


class NightLight:
    """The built-in night light sets the same ramps, so the two work against each other."""

    def __init__(self):
        self._settings = _settings_with_key("org.cinnamon.settings-daemon.plugins.color", "night-light-enabled")

    def is_on(self):
        return self._settings is not None and self._settings.get_boolean("night-light-enabled")

    def turn_off(self):
        if self._settings is not None:
            self._settings.set_boolean("night-light-enabled", False)


def system_is_24h():
    """The setting of the Cinnamon clock, otherwise the format of the region."""
    if "cinnamon" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
        settings = _settings_with_key("org.cinnamon.desktop.interface", "clock-use-24h")
        if settings is not None:
            return settings.get_boolean("clock-use-24h")
    pattern = locale.nl_langinfo(locale.T_FMT)
    return not any(code in pattern for code in ("%r", "%I", "%l", "%p"))


class Shortcut:
    """Global shortcut Ctrl + Alt + Super + 0 that turns the filter off.

    In Cinnamon it is a custom shortcut in the keyboard settings. That works in X11 and
    Wayland sessions, and even if the app is stuck. Other desktops use Keybinder (X11 only).
    """

    KEYS = "<Primary><Alt><Super>0"
    COMMAND = f"{COMMAND} --off"
    LIST_SCHEMA = "org.cinnamon.desktop.keybindings"
    ITEM_SCHEMA = "org.cinnamon.desktop.keybindings.custom-keybinding"
    ITEM_PATH = "/org/cinnamon/desktop/keybindings/custom-keybindings/{}/"

    def register(self, action):
        if "cinnamon" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
            settings = _settings_with_key(self.LIST_SCHEMA, "custom-list")
            if settings is not None:
                self._register_in_cinnamon(settings)
                return True
        return self._register_with_keybinder(action)

    def _register_in_cinnamon(self, settings):
        names = settings.get_strv("custom-list")
        for name in names:
            item = Gio.Settings.new_with_path(self.ITEM_SCHEMA, self.ITEM_PATH.format(name))
            if item.get_string("command") == self.COMMAND:
                # Already there. The user may have changed the keys, so leave it alone.
                return
        number = 0
        while f"custom{number}" in names:
            number += 1
        name = f"custom{number}"
        item = Gio.Settings.new_with_path(self.ITEM_SCHEMA, self.ITEM_PATH.format(name))
        item.set_string("name", tr("Turn off Rotlicht", "Rotlicht ausschalten"))
        item.set_string("command", self.COMMAND)
        item.set_strv("binding", [self.KEYS])
        Gio.Settings.sync()
        # Cinnamon reads the item when the list changes, so the list comes last.
        settings.set_strv("custom-list", [*names, name])

    def _register_with_keybinder(self, action):
        try:
            import gi

            gi.require_version("Keybinder", "3.0")
            from gi.repository import Keybinder
        except (ImportError, ValueError):
            return False
        if not Keybinder.supported():
            return False
        Keybinder.init()
        return Keybinder.bind(self.KEYS, lambda *_: GLib.idle_add(lambda: action() and False))
