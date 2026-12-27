#!/bin/sh
# Builds build/Rotlicht.app and build/Rotlicht.zip for other Macs.
# The app is signed ad hoc, so other Macs ask for permission at the first start.
set -eu
cd "$(dirname "$0")/.."

app="build/Rotlicht.app"
package="build/Rotlicht"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"

swift build -c release --triple arm64-apple-macosx13.0 --scratch-path .build/arm64
arm="$(swift build -c release --triple arm64-apple-macosx13.0 --scratch-path .build/arm64 --show-bin-path)/Rotlicht"

# Newer SDKs may drop Intel. The app then runs on Apple chips only.
if swift build -c release --triple x86_64-apple-macosx13.0 --scratch-path .build/x86_64; then
    intel="$(swift build -c release --triple x86_64-apple-macosx13.0 --scratch-path .build/x86_64 --show-bin-path)/Rotlicht"
    lipo -create "$arm" "$intel" -output "$app/Contents/MacOS/Rotlicht"
else
    echo "warning: no Intel build, the app runs on Apple chips only" >&2
    cp "$arm" "$app/Contents/MacOS/Rotlicht"
fi

cp places/*.txt "$app/Contents/Resources/"
cp Resources/AppIcon.icns "$app/Contents/Resources/AppIcon.icns"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>en</string>
    <key>CFBundleExecutable</key><string>Rotlicht</string>
    <key>CFBundleIconFile</key><string>AppIcon</string>
    <key>CFBundleIdentifier</key><string>local.rotlicht</string>
    <key>CFBundleLocalizations</key><array><string>en</string><string>de</string></array>
    <key>CFBundleName</key><string>Rotlicht</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>1.2</string>
    <key>CFBundleVersion</key><string>7</string>
    <key>LSMinimumSystemVersion</key><string>13.0</string>
    <key>LSUIElement</key><true/>
</dict>
</plist>
PLIST
codesign --force --sign - "$app"

mkdir -p "$package"
ditto "$app" "$package/Rotlicht.app"
cp Resources/INSTALL.txt Resources/ANLEITUNG.txt "$package/"
ditto -c -k --keepParent "$package" build/Rotlicht.zip

lipo -archs "$app/Contents/MacOS/Rotlicht"
echo "$app"
echo "build/Rotlicht.zip"
