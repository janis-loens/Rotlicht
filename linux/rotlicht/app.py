"""Start, panel icon and command line of the app."""

import argparse
import signal
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("XApp", "1.0")
from gi.repository import Gio, GLib, Gtk, XApp  # noqa: E402

from .backlight import Backlight  # noqa: E402
from .clock import set_time_format  # noqa: E402
from .curve import gains, ramp  # noqa: E402
from .desktop import Autostart, NightLight, Shortcut, system_is_24h  # noqa: E402
from .filter import DisplayFilter  # noqa: E402
from .language import set_language, tr  # noqa: E402
from .ramps import RampError, open_ramps  # noqa: E402
from .settings import Settings  # noqa: E402
from .window import Window  # noqa: E402

APP_ID = "local.rotlicht"


class App(Gtk.Application):
    def __init__(self, is_hidden, settings):
        super().__init__(application_id=APP_ID)
        self._settings = settings
        self._starts_hidden = is_hidden
        self._filter = None
        self._window = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        try:
            ramps = open_ramps()
        except RampError as error:
            _show_error(str(error))
            self._starts_hidden = True
            self.quit()
            return
        self._filter = DisplayFilter(ramps, Backlight(), self._settings)

        turn_off = Gio.SimpleAction.new("off", None)
        turn_off.connect("activate", lambda *_: self._filter.set_enabled(False))
        self.add_action(turn_off)
        self._has_shortcut = Shortcut().register(lambda: self._filter.set_enabled(False))

        self._icon = XApp.StatusIcon.new_with_name("rotlicht")
        self._icon.connect("activate", lambda *_: self._toggle_window())
        self._build_texts()

        self._filter.on_change = self._refresh
        self._filter.start()
        self._refresh()

        GLib.timeout_add_seconds(2, self._check)
        # Logout and shutdown end the app with a signal. The normal colors come back then too.
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            GLib.unix_signal_add(GLib.PRIORITY_HIGH, number, self.quit)

    def _build_texts(self):
        """Builds everything that shows text, in the current language and time format."""
        self._icon.set_secondary_menu(self._build_menu())
        self._window = Window(
            self, self._filter, Autostart(), NightLight(), self._has_shortcut,
            {key: self._settings.text(key, None) for key in ("language", "timeFormat")}, self._set_preference,
        )

    def _set_preference(self, key, choice):
        """None follows the system."""
        self._settings.set(**{key: choice})
        _apply_preferences(self._settings)
        old = self._window
        position = old.get_position()
        self._build_texts()
        self._window.set_expanded(True)
        self._refresh()
        self._window.move(*position)
        self._show_window()
        old.destroy()

    def do_activate(self):
        # Runs at the start, and again when the app is opened while it already runs.
        if self._starts_hidden:
            self._starts_hidden = False
        else:
            self._show_window()

    def do_shutdown(self):
        if self._filter is not None:
            self._filter.stop()
        Gtk.Application.do_shutdown(self)

    def _check(self):
        self._filter.check()
        return True

    def _refresh(self):
        name = "rotlicht-on-symbolic" if self._filter.is_enabled else "rotlicht-off-symbolic"
        self._icon.set_icon_name(name)
        state = f"{self._filter.kelvin:.0f} K" if self._filter.is_enabled else tr("off", "aus")
        self._icon.set_tooltip_text(f"Rotlicht: {state}")
        self._window.refresh()

    def _build_menu(self):
        menu = Gtk.Menu()
        for text, action in [
            (tr("Settings", "Einstellungen"), self._show_window),
            (tr("Turn on or off", "Ein- oder ausschalten"), lambda: self._filter.set_enabled(not self._filter.is_enabled)),
            (tr("Quit", "Beenden"), self.quit),
        ]:
            item = Gtk.MenuItem(label=text)
            item.connect("activate", lambda _, run=action: run())
            menu.append(item)
        menu.show_all()
        return menu

    def _toggle_window(self):
        if self._window.is_active():
            self._window.hide()
        else:
            self._show_window()

    def _show_window(self):
        self._window.refresh()
        self._window.present_with_time(Gtk.get_current_event_time() or GLib.get_monotonic_time() // 1000)


def _apply_preferences(settings):
    set_language(settings.text("language", None))
    set_time_format(settings.text("timeFormat", None), system_is_24h())


def _show_error(text):
    print(f"Rotlicht: {text}", file=sys.stderr)
    dialog = Gtk.MessageDialog(
        message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
        text=tr("Rotlicht cannot start", "Rotlicht kann nicht starten"),
    )
    dialog.format_secondary_text(text)
    dialog.run()
    dialog.destroy()


def turn_off():
    """Turns the filter off, with or without a running app."""
    remote = Gio.Application(application_id=APP_ID)
    try:
        remote.register()
        if remote.get_is_remote():
            remote.activate_action("off")
            remote.get_dbus_connection().flush_sync()
            return 0
    except GLib.Error as error:
        print(error.message, file=sys.stderr)
    settings = Settings()
    settings.set(isEnabled=False)
    DisplayFilter(open_ramps(), Backlight(), settings).start()
    return 0


def check():
    """Sets a few ramps, reads them back and restores the originals.

    This only proves that the system stored the ramps. Whether the picture changes has to be seen.
    """
    ramps, passed = open_ramps(), True
    displays = ramps.displays()
    print(f"{type(ramps).__name__}, {len(displays)} display(s)")
    for display in displays:
        original = ramps.read(display)
        if original is None:
            print(f"FAIL display {display}: no ramp")
            passed = False
            continue
        for kelvin, brightness in [(2700, 1.0), (500, 1.0), (500, 0.1), (6500, 0.1)]:
            expected = tuple(ramp(len(original[0]), factor) for factor in gains(kelvin, brightness))
            ramps.write(display, expected)
            time.sleep(1)
            actual = ramps.read(display)
            difference = max(abs(a - b) for x, y in zip(actual, expected) for a, b in zip(x, y)) / 65535
            is_ok = difference < 0.01
            passed = passed and is_ok
            print(f"{'ok  ' if is_ok else 'FAIL'} display {display}, {kelvin} K, {brightness:.0%}: difference {difference:.4f}")
        ramps.write(display, original)

    backlight = Backlight()
    level = backlight.level()
    if level is None:
        print("no backlight, Flicker-Free is not available")
    else:
        is_ok = backlight.set(1)
        time.sleep(1)
        is_ok = is_ok and backlight.level() > 0.98
        is_ok = backlight.set(level) and is_ok
        passed = passed and is_ok
        print(f"{'ok  ' if is_ok else 'FAIL'} backlight, was {level:.0%}")
    return 0 if passed and displays else 1


def main():
    settings = Settings()
    _apply_preferences(settings)
    parser = argparse.ArgumentParser(prog="rotlicht", description=tr("Blue light filter", "Blaulichtfilter"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--hidden", action="store_true", help=tr("start without a window", "ohne Fenster starten"))
    group.add_argument("--off", action="store_true", help=tr(
        "turn the filter off, even if the app is not running", "Filter ausschalten, auch wenn die App nicht läuft"
    ))
    group.add_argument("--check", action="store_true", help=tr(
        "check the access to color ramps and backlight", "Zugriff auf Farbkurve und Hintergrundbeleuchtung prüfen"
    ))
    arguments = parser.parse_args()
    try:
        if arguments.off:
            return turn_off()
        if arguments.check:
            return check()
    except RampError as error:
        print(error, file=sys.stderr)
        return 1
    return App(arguments.hidden, settings).run()
