"""Icon in the panel of the desktop.

Cinnamon, MATE and Xfce use the icons of XApp. The other desktops, such as KDE Plasma or GNOME with
the extension AppIndicator, use app indicators. Those always open the menu, never the window directly.
"""

import gi

from gi.repository import Gtk

from .desktop import runs_on


def open_icon(on_click):
    if not runs_on("cinnamon", "mate", "xfce"):
        for name in ("AyatanaAppIndicator3", "AppIndicator3"):
            library = _load(name, "0.1")
            if library:
                return _Indicator(library)
    library = _load("XApp", "1.0")
    return _XAppIcon(library, on_click) if library else _GtkIcon(on_click)


def _load(name, version):
    try:
        gi.require_version(name, version)
        return getattr(__import__("gi.repository", fromlist=[name]), name)
    except (ImportError, ValueError, AttributeError):
        return None


class _XAppIcon:
    def __init__(self, library, on_click):
        self._icon = library.StatusIcon.new_with_name("rotlicht")
        self._icon.connect("activate", lambda *_: on_click())

    def set_menu(self, menu):
        self._icon.set_secondary_menu(menu)

    def show(self, name, text):
        self._icon.set_icon_name(name)
        self._icon.set_tooltip_text(text)


class _Indicator:
    def __init__(self, library):
        self._indicator = library.Indicator.new(
            "rotlicht", "rotlicht-on-symbolic", library.IndicatorCategory.APPLICATION_STATUS
        )
        self._indicator.set_status(library.IndicatorStatus.ACTIVE)

    def set_menu(self, menu):
        self._indicator.set_menu(menu)

    def show(self, name, text):
        self._indicator.set_icon_full(name, text)
        self._indicator.set_title(text)


class _GtkIcon:
    """The oldest kind of icon, for X11 desktops without XApp and app indicators."""

    def __init__(self, on_click):
        self._icon = Gtk.StatusIcon()
        self._menu = None
        self._icon.connect("activate", lambda *_: on_click())
        self._icon.connect("popup-menu", lambda _, button, time: self._menu.popup(None, None, None, None, button, time))

    def set_menu(self, menu):
        self._menu = menu

    def show(self, name, text):
        self._icon.set_from_icon_name(name)
        self._icon.set_tooltip_text(text)
