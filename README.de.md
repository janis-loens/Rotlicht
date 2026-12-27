<p align="center">
  <img src="docs/icon.png" width="128" alt="App-Symbol von Rotlicht">
</p>

# Rotlicht

[English](README.md) · **Deutsch**

Rotlicht ist ein Blaulichtfilter für macOS, Linux und Windows. Die App macht das Bild stufenlos wärmer, von 6500 K bis zu reinem Rot bei 500 K, und dimmt auf Wunsch, ohne die Hintergrundbeleuchtung zu verändern.

Die App baut keine Netzwerkverbindungen auf und speichert ihre Einstellungen nur lokal.

<p align="center">
  <img src="docs/panel-de.png" width="300" align="top" alt="Panel von Rotlicht mit Reglern und Presets">
  &nbsp;
  <img src="docs/settings-de.png" width="300" align="top" alt="Dasselbe Panel mit geöffneten Einstellungen: Flicker-Free, Zeitplan, Sprache und Uhrzeitformat">
</p>

## Funktionen

- **Wärme:** 500 bis 6500 K, per Regler, als Zahl oder über fünf Presets
- **Helligkeit:** 10 bis 100 %, per Regler oder als Zahl
- **Flicker-Free:** hält die Hintergrundbeleuchtung auf 100 % und dimmt nur über die Farben
- **Zeitplan:** wechselt allmählich zwischen normaler und warmer Farbe, zu festen Zeiten oder bei Sonnenuntergang und Sonnenaufgang
- **Autostart:** startet die App auf Wunsch beim Anmelden
- **Notfall-Taste:** schaltet den Filter in jeder App sofort aus
- **Sprachen:** Deutsch und Englisch. Die App folgt der Systemsprache, oder du wählst die Sprache in der App.
- **Uhrzeitformat:** 24 Stunden oder am/pm, unabhängig von der Sprache

| | macOS | Linux | Windows |
| --- | --- | --- | --- |
| Voraussetzung | macOS 13 oder neuer, Apple-Chip oder Intel | Linux Mint, Ubuntu, Debian und andere, siehe [Linux-Distributionen](#linux-distributionen) | Windows 10 oder 11 |
| Notfall-Taste | `Ctrl + Option + Cmd + 0` | `Strg + Alt + Super + 0` | `Strg + Alt + Win + 0` |
| Geschrieben in | Swift, SwiftUI | Python, GTK 3 | C#, .NET Framework 4.8 |

## Stand

Die Mac-Version ist auf einem MacBook Air M2 mit macOS 27.3.1 im Einsatz. Intel-Macs und externe Monitore sind noch nicht getestet.

Die Linux- und die Windows-Version sind bisher nur auf Testsystemen mit virtuellem Bildschirm getestet. Offen sind dort Flicker-Free mit echter Hintergrundbeleuchtung, der Start nach einem Neustart und unter Linux Wayland-Sitzungen auf echter Hardware.

## Installation

| System | Download | Anleitung |
| --- | --- | --- |
| macOS 13 oder neuer | [Rotlicht-macOS.zip](https://github.com/janis-loens/Rotlicht/releases/latest/download/Rotlicht-macOS.zip) | [ANLEITUNG.txt](Resources/ANLEITUNG.txt) |
| Linux mit .deb-Paketen | [Rotlicht-Linux.deb](https://github.com/janis-loens/Rotlicht/releases/latest/download/Rotlicht-Linux.deb) | [ANLEITUNG.txt](linux/ANLEITUNG.txt) |
| Windows 10 oder 11 | [Rotlicht-Windows.zip](https://github.com/janis-loens/Rotlicht/releases/latest/download/Rotlicht-Windows.zip) | [ANLEITUNG.txt](windows/ANLEITUNG.txt) |

Die App ist nicht von Apple oder Microsoft signiert, deshalb erscheint beim ersten Start eine Warnung:

- **macOS:** Die Meldung schließen und unter **Systemeinstellungen > Datenschutz & Sicherheit** bei Rotlicht auf **Dennoch öffnen** klicken.
- **Windows:** Auf **Weitere Informationen** und dann auf **Trotzdem ausführen** klicken.

### Linux-Distributionen

Das Paket lässt sich unter Linux Mint 21, Ubuntu 22.04, Debian 12 oder neuer und darauf aufbauenden Distributionen installieren. Für Fedora, Arch und andere gibt es noch kein Paket.

Ob der Filter funktioniert, hängt vom Desktop und von der Sitzung ab. Die Sitzung wählst du auf dem Anmeldebildschirm.

| Desktop | X11-Sitzung | Wayland-Sitzung |
| --- | --- | --- |
| Cinnamon | funktioniert | sollte funktionieren, ungetestet |
| GNOME, KDE Plasma, Xfce, MATE und andere | sollte funktionieren, ungetestet | funktioniert noch nicht |

Manche Desktops zeigen das Symbol nicht an. Dort öffnet sich die App, wenn man Rotlicht noch einmal über das Menü startet.

### Aus dem Quellcode bauen

```sh
git clone https://github.com/janis-loens/Rotlicht.git
cd Rotlicht
```

**macOS**, Voraussetzung ist Swift 5.9 oder neuer. Die Command Line Tools genügen (`xcode-select --install`). Das Skript erstellt zusätzlich `build/Rotlicht.zip` für andere Macs.

```sh
scripts/build-app.sh
ditto build/Rotlicht.app /Applications/Rotlicht.app
open /Applications/Rotlicht.app
```

**Linux**

```sh
linux/build-deb.sh
sudo apt install ./build/rotlicht.deb
```

**Windows**, Voraussetzung ist das [.NET SDK](https://dotnet.microsoft.com/download) 8 oder neuer. Die App liegt danach in `build/windows/Rotlicht.exe`.

```sh
dotnet build windows/Rotlicht -c Release -o build/windows
```

## Bedienung

Ein Klick auf das Symbol in der Menü- oder Taskleiste öffnet die App. Der Pfeil unten klappt alle weiteren Einstellungen aus.

| Preset | Farbtemperatur |
| --- | --- |
| Tag | 6500 K |
| Nachmittag | 4500 K |
| Abend | 2700 K |
| Kerze | 1500 K |
| Rotlicht | 500 K |

**Zahlen eingeben:** Auf den Wert neben dem Regler klicken, eine Zahl eintippen und mit Return bestätigen. Escape verwirft die Eingabe.

**Zeitplan:** Voreingestellt sind 20:00 und 7:00 Uhr, 60 Minuten Übergang und 2700 K für die Nacht. Der Zeitplan ändert nur die Wärme, nicht die Helligkeit. Eine Einstellung von Hand gilt bis zum nächsten Wechsel.

**Sonnenuntergang:** Die App berechnet die Zeiten für jeden Tag. Den Ort schätzt sie aus der Zeitzone. Für genauere Zeiten die nächste größere Stadt eintippen und aus den Vorschlägen wählen. Die Liste enthält weltweit Städte ab etwa 15.000 Einwohnern. An Tagen ohne Sonnenuntergang oder Sonnenaufgang, etwa im hohen Norden, gelten die festen Zeiten.

**Flicker-Free:** Dafür sollte die automatische Helligkeit des Systems ausgeschaltet sein. Der Modus braucht mehr Akku, weil die Hintergrundbeleuchtung dauerhaft auf 100 % läuft.

**Beenden:** Die normalen Farben und die vorherige Hintergrundbeleuchtung kommen zurück.

## Funktionsweise

- **Farbe und Helligkeit:** Rotlicht multipliziert Rot, Grün und Blau mit je einem Faktor. Bis hinunter zu 800 K folgen die Faktoren der Farbe eines Schwarzkörpers im Farbraum Display P3. Darunter läuft Grün linear auf null, damit der Regler bis 500 K wirksam bleibt.
- **macOS:** setzt die Farbkurve des Displays mit `CGSetDisplayTransferByTable`. Für die Hintergrundbeleuchtung gibt es keine öffentliche Schnittstelle, deshalb nutzt Flicker-Free das private Framework `DisplayServices`.
- **Linux:** setzt die Farbkurve unter X11 über XRandR und in Cinnamon unter Wayland über den Fenstermanager Muffin. Die Hintergrundbeleuchtung läuft über systemd-logind.
- **Windows:** nutzt die Magnification API, weil Windows starke Rot- und Dimmwerte über die klassische Gammakurve ablehnt. Die Hintergrundbeleuchtung läuft über WMI.
- **Sonnenuntergang:** wird aus Datum und Stadt berechnet, auf etwa zwei Minuten genau. Die Städteliste steckt in der App, deshalb sind weder Internet noch Ortungsdienste nötig.
- **Überwachung:** Alle zwei Sekunden prüft die App, ob etwas anderes den Filter ersetzt hat, und setzt ihn bei Bedarf neu.

## Bekannte Einschränkungen

- Auf Macs mit M5 Pro oder M5 Max und auf dem MacBook Neo kann der Filter wirkungslos bleiben. Dafür ist ein [macOS-Fehler](https://developer.apple.com/forums/thread/819331) gemeldet.
- Unter macOS kann Flicker-Free nach einem Update ausfallen, weil es ein privates Framework nutzt. Wärme und Helligkeit sind davon nicht betroffen.
- Flicker-Free verhindert das Dimmen über die Hintergrundbeleuchtung. Ob ein Display dadurch messbar flimmerfrei ist, wurde nicht gemessen.
- Flicker-Free steuert nur das eingebaute Display.
- Night Shift, True Tone, das Nachtlicht von Linux und der Nachtmodus von Windows verändern die Farben zusätzlich. Wer genaue Werte möchte, schaltet sie aus.
- Unter macOS zeigen Bildschirmfotos den Filter nicht, weil er erst bei der Ausgabe auf dem Display wirkt.

## Entwicklung

```sh
swift run Rotlicht --check-schedule            # macOS: Zeitplan prüfen, ohne den Bildschirm zu ändern
swift run Rotlicht --check                     # macOS: Farbkurve und Hintergrundbeleuchtung prüfen
python3 -m unittest discover -s linux/tests    # Linux: Tests ohne Bildschirm
dotnet test windows/Rotlicht.Tests             # Windows: Tests ohne Bildschirm
```

Vor `--check` sollte eine laufende Rotlicht-App beendet werden, sonst stören sich beide. Der Befehl verändert Farbe und Helligkeit für einige Sekunden und stellt sie danach wieder her. Die Prüfung zeigt, ob das System die Werte übernimmt, aber nicht, ob sich das Bild sichtbar ändert.

| Pfad | Inhalt |
| --- | --- |
| `Sources/Rotlicht/` | Mac-App |
| `scripts/build-app.sh` | baut die Mac-App und das Paket für andere Macs |
| `places/` | Städte, Länder und Zeitzonen für den Sonnenuntergang, mit [Quellen](places/SOURCES.md) |
| `linux/` | Linux-App, Tests und Paket-Skript |
| `windows/` | Windows-App und Tests |

Die Texte stehen in beiden Sprachen direkt an der Stelle im Code, die sie anzeigt, bei Windows in `Texts.cs`.

Der Mac-Code verzichtet auf das SwiftUI-Makro `@State`. Mit dem SDK von macOS 27 lässt es sich nur mit einer vollständigen Xcode-Installation kompilieren.

## Lizenz

[MIT](LICENSE). Die Listen in `places/` haben eigene [Quellen und Lizenzen](places/SOURCES.md): Städtedaten von [GeoNames](https://www.geonames.org), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
