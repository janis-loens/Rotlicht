#!/bin/sh
# Builds build/rotlicht.deb. Needs only dpkg-deb, which every Linux Mint has.
set -eu
cd "$(dirname "$0")"

version="1.2"
root="../build/deb"
rm -rf "$root"
icons="$root/usr/share/icons/hicolor"

install -d -m 755 "$root/DEBIAN" "$root/usr/share/doc/rotlicht"
install -D -m 755 data/rotlicht "$root/usr/bin/rotlicht"
install -d -m 755 "$root/usr/share/rotlicht/rotlicht"
install -m 644 rotlicht/*.py "$root/usr/share/rotlicht/rotlicht/"
install -d -m 755 "$root/usr/share/rotlicht/places"
install -m 644 ../places/*.txt "$root/usr/share/rotlicht/places/"
install -D -m 644 data/rotlicht.desktop "$root/usr/share/applications/rotlicht.desktop"
install -D -m 644 data/rotlicht.png "$icons/256x256/apps/rotlicht.png"
for state in on off; do
    install -D -m 644 "data/rotlicht-$state-symbolic.svg" "$icons/scalable/apps/rotlicht-$state-symbolic.svg"
done
install -m 644 INSTALL.txt ANLEITUNG.txt "$root/usr/share/doc/rotlicht/"

cat > "$root/DEBIAN/control" <<CONTROL
Package: rotlicht
Version: $version
Architecture: all
Maintainer: Rotlicht <rotlicht@localhost>
Section: utils
Priority: optional
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, gir1.2-xapp-1.0, libx11-6, libxrandr2
Recommends: gir1.2-keybinder-3.0
Description: Blue light filter for the panel of Linux Mint
 Makes the screen warmer, from 6500 K down to pure red at 500 K,
 and dims it on request without changing the backlight.
 .
 Blaulichtfilter für die Leiste von Linux Mint.
 Macht den Bildschirm stufenlos wärmer, von 6500 K bis zu reinem Rot bei 500 K,
 und dimmt auf Wunsch, ohne die Hintergrundbeleuchtung zu verändern.
CONTROL

dpkg-deb --root-owner-group --build "$root" ../build/rotlicht.deb
