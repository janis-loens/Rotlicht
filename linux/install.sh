#!/bin/sh
# Installs Rotlicht for the current user, without root. "./install.sh --remove" removes it again.
set -eu
cd "$(dirname "$0")"

bin="$HOME/.local/bin"
share="$HOME/.local/share"

case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in
    de*) german=1 ;;
    *) german= ;;
esac
say() { if [ -n "$german" ]; then echo "$2"; else echo "$1"; fi; }

if [ "$(id -u)" = 0 ]; then
    say "Please run this without sudo." "Bitte ohne sudo ausführen."
    exit 1
fi

if [ "${1:-}" = "--remove" ]; then
    rm -rf "$share/rotlicht"
    rm -f "$bin/rotlicht" "$share/applications/rotlicht.desktop" \
        "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/rotlicht.desktop" \
        "$share/icons/hicolor/256x256/apps/rotlicht.png" \
        "$share/icons/hicolor/scalable/apps/rotlicht-on-symbolic.svg" \
        "$share/icons/hicolor/scalable/apps/rotlicht-off-symbolic.svg"
    say "Rotlicht is removed." "Rotlicht ist entfernt."
    exit
fi

if ! /usr/bin/python3 - 2> /dev/null <<'PYTHON'
import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
sys.exit(sys.version_info < (3, 10))
PYTHON
then
    say "Rotlicht needs Python 3.10 or later with GTK 3. Install it with:" \
        "Rotlicht braucht Python 3.10 oder neuer mit GTK 3. So installierst du es:"
    if command -v dnf > /dev/null; then
        echo "  sudo dnf install python3-gobject gtk3 libayatana-appindicator-gtk3"
    elif command -v pacman > /dev/null; then
        echo "  sudo pacman -S python-gobject gtk3 libayatana-appindicator"
    elif command -v zypper > /dev/null; then
        echo "  sudo zypper install python3-gobject python3-gobject-Gdk typelib-1_0-Gtk-3_0 typelib-1_0-AyatanaAppIndicator3-0_1"
    else
        echo "  PyGObject, GTK 3, Ayatana AppIndicator"
    fi
    exit 1
fi

mkdir -p "$bin" "$share/applications" "$share/icons"
rm -rf "$share/rotlicht"
cp -R files/share/rotlicht "$share/"
cp -R files/share/icons/hicolor "$share/icons/"
install -m 755 files/bin/rotlicht "$bin/rotlicht"
# With the full path, because ~/.local/bin is not in the search path everywhere.
sed "s|^Exec=rotlicht|Exec=$bin/rotlicht|" files/share/applications/rotlicht.desktop > "$share/applications/rotlicht.desktop"

say "Rotlicht is installed. You find it in the start menu, or start it with:" \
    "Rotlicht ist installiert. Du findest es im Startmenü oder startest es mit:"
echo "  $bin/rotlicht"
