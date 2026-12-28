<p align="center">
  <img src="docs/icon.png" width="128" alt="App icon of Rotlicht">
</p>

# Rotlicht

**English** · [Deutsch](README.de.md)

Rotlicht (German for "red light") is a blue light filter for macOS, Linux and Windows. It makes the screen warmer, continuously from 6500 K down to pure red at 500 K, and dims it on request without changing the backlight.

The app opens no network connections and stores its settings only on your computer.

<p align="center">
  <img src="docs/panel-en.png" width="300" align="top" alt="Panel of Rotlicht with sliders and presets">
  &nbsp;
  <img src="docs/settings-en.png" width="300" align="top" alt="The same panel with opened settings: Flicker-Free, schedule, language and time format">
</p>

## Features

- **Warmth:** 500 to 6500 K, with a slider, as a number or with five presets
- **Brightness:** 10 to 100%, with a slider or as a number
- **Flicker-Free:** keeps the backlight at 100% and dims with the colors only
- **Schedule:** changes gradually between normal and warm colors, at fixed times or at sunset and sunrise
- **Autostart:** starts the app at login if you like
- **Emergency shortcut:** turns the filter off at once, in every app
- **Languages:** English and German. The app follows the system language, or you choose one in the app.
- **Time format:** 24 hours or am/pm, independent of the language

| | macOS | Linux | Windows |
| --- | --- | --- | --- |
| Requires | macOS 13 or later, Apple chip or Intel | Mint, Ubuntu, Fedora, Arch and others, see [Linux desktops](#linux-desktops) | Windows 10 or 11 |
| Emergency shortcut | `Ctrl + Option + Cmd + 0` | `Ctrl + Alt + Super + 0` | `Ctrl + Alt + Win + 0` |
| Written in | Swift, SwiftUI | Python, GTK 3 | C#, .NET Framework 4.8 |

## Status

The Mac version is in use on a MacBook Air M2 with macOS 27.3.1. Intel Macs and external monitors are not tested yet.

The Linux and Windows versions have only been tested on test systems. On Linux, the filter ran on GNOME 46 and 50, on Sway, and in X11 sessions of Ubuntu, Fedora, Arch and openSUSE. The other desktops in the [table](#linux-desktops) use the same access, but are untested. Still untested on both systems are Flicker-Free with a real backlight and the start after a reboot.

## Installation

| System | Download | Instructions |
| --- | --- | --- |
| macOS 13 or later | [Rotlicht-macOS.zip](https://github.com/janis-loens/Rotlicht/releases/latest/download/Rotlicht-macOS.zip) | [INSTALL.txt](Resources/INSTALL.txt) |
| Linux Mint, Ubuntu, Debian | [Rotlicht-Linux.deb](https://github.com/janis-loens/Rotlicht/releases/latest/download/Rotlicht-Linux.deb) | [INSTALL.txt](linux/INSTALL.txt) |
| Fedora, Arch, openSUSE and others | [Rotlicht-Linux.tar.gz](https://github.com/janis-loens/Rotlicht/releases/latest/download/Rotlicht-Linux.tar.gz) | [INSTALL.txt](linux/INSTALL.txt) |
| Windows 10 or 11 | [Rotlicht-Windows.zip](https://github.com/janis-loens/Rotlicht/releases/latest/download/Rotlicht-Windows.zip) | [INSTALL.txt](windows/INSTALL.txt) |

The app is not signed by Apple or Microsoft, so there is a warning at the first start:

- **macOS:** Close the message, then click **Open Anyway** next to Rotlicht under **System Settings > Privacy & Security**.
- **Windows:** Click **More info**, then **Run anyway**.

### Linux desktops

Requires Linux Mint 21, Ubuntu 22.04, Debian 12 or a similarly recent distribution with Python 3.10. Whether the filter works depends on the desktop and the session. You choose the session on the login screen.

| Desktop | X11 session | Wayland session |
| --- | --- | --- |
| Cinnamon | yes | yes |
| GNOME, also in Ubuntu and Fedora | yes | yes |
| KDE Plasma | yes | no |
| Xfce, MATE, LXQt | yes | no |
| Sway, Hyprland, Wayfire, river, niri, labwc | | yes |

**KDE Plasma on Wayland** gives other apps no access to the color curve, and its developers [do not plan to change that](https://bugs.kde.org/show_bug.cgi?id=479701).

**Icon:** GNOME shows it only with the extension [AppIndicator](https://extensions.gnome.org/extension/615/appindicator-support/), which Ubuntu includes. Without an icon, start Rotlicht again from the menu to open the app.

**Emergency key:** The app sets it up in Cinnamon, GNOME and in most X11 sessions. In Sway, Hyprland and similar, assign the command `rotlicht --off` to a key yourself.

### Building from source

```sh
git clone https://github.com/janis-loens/Rotlicht.git
cd Rotlicht
```

**macOS**, requires Swift 5.9 or later. The Command Line Tools are enough (`xcode-select --install`). The script also creates `build/Rotlicht.zip` for other Macs.

```sh
scripts/build-app.sh
ditto build/Rotlicht.app /Applications/Rotlicht.app
open /Applications/Rotlicht.app
```

**Linux**

```sh
linux/build.sh
sudo apt install ./build/rotlicht.deb
```

**Windows**, requires the [.NET SDK](https://dotnet.microsoft.com/download) 8 or later. The app is then in `build/windows/Rotlicht.exe`.

```sh
dotnet build windows/Rotlicht -c Release -o build/windows
```

## Usage

Click the icon in the menu bar, panel or taskbar. The arrow at the bottom opens all other settings.

| Preset | Color temperature |
| --- | --- |
| Day | 6500 K |
| Afternoon | 4500 K |
| Evening | 2700 K |
| Candle | 1500 K |
| Red light | 500 K |

**Entering numbers:** Click the value next to the slider, type a number and press Return. Escape discards the input.

**Schedule:** The defaults are 20:00 and 7:00, a transition of 60 minutes, 6500 K (no filter) for the day and 2700 K for the night. All of them can be changed, for example to 5000 K for the day. The schedule changes the warmth only, not the brightness. A setting made by hand stays until the next change.

**Sunset to sunrise:** The app calculates the times for every day. It estimates your location from the time zone. For more accurate times, type the nearest larger city and choose it from the suggestions. The list contains cities from about 15,000 inhabitants worldwide. On days without sunset or sunrise, as in the far north, the fixed times apply.

**Flicker-Free:** Turn off the automatic brightness of your system for this. The mode uses more battery, because the backlight stays at 100%.

**Quitting:** The normal colors and the previous backlight come back.

## How it works

- **Color and brightness:** Rotlicht multiplies red, green and blue by one factor each. Down to 800 K, the factors follow the color of a black body in the Display P3 color space. Below that, green falls linearly to zero, so that the slider has an effect down to 500 K.
- **macOS:** sets the color curve of the display with `CGSetDisplayTransferByTable`. There is no public interface for the backlight, so Flicker-Free uses the private framework `DisplayServices`.
- **Linux:** sets the color curve through XRandR on X11. On Wayland, it uses the window managers of GNOME (Mutter) and Cinnamon (Muffin), or the protocol `wlr-gamma-control`. The backlight is set through systemd-logind.
- **Windows:** uses the Magnification API, because Windows refuses strong red and dimming values for the classic gamma curve. The backlight is set through WMI.
- **Sunset:** calculated from date and city, accurate to about two minutes. The list of cities is part of the app, so it needs neither internet nor location services.
- **Monitoring:** Every two seconds, the app checks whether something else has replaced the filter, and sets it again if necessary.

## Known limitations

- On Macs with M5 Pro or M5 Max and on the MacBook Neo, the filter may have no effect. A [macOS bug](https://developer.apple.com/forums/thread/819331) has been reported for this.
- On macOS, Flicker-Free can stop working after an update, because it uses a private framework. Warmth and brightness are not affected.
- Flicker-Free prevents dimming with the backlight. Whether this makes a display measurably flicker-free has not been measured.
- Flicker-Free controls the built-in display only.
- Night Shift, True Tone and the night lights of Linux and Windows change the colors as well. Turn them off for exact values.
- On macOS, screenshots do not show the filter, because it only takes effect at the output to the display.

## Development

```sh
swift run Rotlicht --check-schedule            # macOS: check the schedule without changing the screen
swift run Rotlicht --check                     # macOS: check color curve and backlight
python3 -m unittest discover -s linux/tests    # Linux: tests without a screen
dotnet test windows/Rotlicht.Tests             # Windows: tests without a screen
```

Quit a running Rotlicht app before `--check`, otherwise the two interfere with each other. The command changes color and brightness for a few seconds and then restores them. It shows whether the system accepts the values, but not whether the picture changes visibly.

| Path | Content |
| --- | --- |
| `Sources/Rotlicht/` | Mac app |
| `scripts/build-app.sh` | builds the Mac app and the package for other Macs |
| `places/` | cities, countries and time zones for the sunset, with their [sources](places/SOURCES.md) |
| `linux/` | Linux app, tests and package script |
| `windows/` | Windows app and tests |

The texts are next to the code that shows them, in both languages, and for Windows in `Texts.cs`.

The Mac code avoids the SwiftUI macro `@State`. With the SDK of macOS 27, it only compiles with a full Xcode installation.

## License

[MIT](LICENSE). The lists in `places/` have their own [sources and licenses](places/SOURCES.md): city data from [GeoNames](https://www.geonames.org), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
