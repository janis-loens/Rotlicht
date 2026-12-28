"""Autostart, the global shortcut and the night light of the desktop."""

import locale
import os
import sys
from pathlib import Path

from gi.repository import Gio, GLib

from .language import tr

# The package installs to /usr/bin, the archive for other distributions to ~/.local/bin.
_program = Path(sys.argv[0])
COMMAND = str(_program.resolve()) if _program.name == "rotlicht" else "/usr/bin/rotlicht"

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


def runs_on(*desktops):
    """Whether one of the names is part of the running desktop, such as "gnome" in "ubuntu:GNOME"."""
    current = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    return any(name in current for name in desktops)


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
        vendor = "org.cinnamon" if runs_on("cinnamon") else "org.gnome" if runs_on("gnome") else None
        self._settings = vendor and _settings_with_key(
            f"{vendor}.settings-daemon.plugins.color", "night-light-enabled"
        )

    def is_on(self):
        return bool(self._settings) and self._settings.get_boolean("night-light-enabled")

    def turn_off(self):
        if self._settings:
            self._settings.set_boolean("night-light-enabled", False)


def system_is_24h():
    """The setting of the clock in Cinnamon and GNOME, otherwise the format of the region."""
    if runs_on("cinnamon"):
        settings = _settings_with_key("org.cinnamon.desktop.interface", "clock-use-24h")
        if settings is not None:
            return settings.get_boolean("clock-use-24h")
    if runs_on("gnome"):
        settings = _settings_with_key("org.gnome.desktop.interface", "clock-format")
        if settings is not None:
            return settings.get_string("clock-format") == "24h"
    pattern = locale.nl_langinfo(locale.T_FMT)
    return not any(code in pattern for code in ("%r", "%I", "%l", "%p"))


class Shortcut:
    """Global shortcut Ctrl + Alt + Super + 0 that turns the filter off.

    In Cinnamon and GNOME it is a custom shortcut in the keyboard settings. That works in X11 and
    Wayland sessions, and even if the app is stuck. Other desktops use Keybinder (X11 only).
    """

    KEYS = "<Primary><Alt><Super>0"
    COMMAND = f"{COMMAND} --off"

    def register(self, action):
        if runs_on("cinnamon"):
            base = "org.cinnamon.desktop.keybindings"
            settings = _settings_with_key(base, "custom-list")
            if settings is not None:
                self._add(
                    settings, "custom-list", f"{base}.custom-keybinding",
                    "/org/cinnamon/desktop/keybindings/custom-keybindings/{}/", "{}",
                    lambda item: item.set_strv("binding", [self.KEYS]),
                )
                return True
        elif runs_on("gnome"):
            base = "org.gnome.settings-daemon.plugins.media-keys"
            settings = _settings_with_key(base, "custom-keybindings")
            if settings is not None:
                path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/{}/"
                self._add(
                    settings, "custom-keybindings", f"{base}.custom-keybinding", path, path,
                    lambda item: item.set_string("binding", self.KEYS),
                )
                return True
        return self._register_with_keybinder(action)

    def _add(self, settings, list_key, item_schema, item_path, entry, set_keys):
        """Adds the shortcut to the list of the desktop. `entry` is how the list writes the name of an item."""
        entries = settings.get_strv(list_key)
        for existing in entries:
            name = existing.rstrip("/").rsplit("/", 1)[-1]
            item = Gio.Settings.new_with_path(item_schema, item_path.format(name))
            if item.get_string("command") == self.COMMAND:
                # Already there. The user may have changed the keys, so leave it alone.
                return
        number = 0
        while entry.format(f"custom{number}") in entries:
            number += 1
        name = f"custom{number}"
        item = Gio.Settings.new_with_path(item_schema, item_path.format(name))
        item.set_string("name", tr("Turn off Rotlicht", "Rotlicht ausschalten"))
        item.set_string("command", self.COMMAND)
        set_keys(item)
        Gio.Settings.sync()
        # The desktop reads the item when the list changes, so the list comes last.
        settings.set_strv(list_key, [*entries, entry.format(name)])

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
