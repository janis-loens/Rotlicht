using System.Collections.Generic;
using System.Globalization;

namespace Rotlicht;

/// <summary>All texts of the app in English and German. Panel.xaml refers to them by name.</summary>
internal static class Texts
{
    /// <summary>Always in the language itself, so that it can be found in every language.</summary>
    public static readonly (string Code, string Name)[] Languages = [("de", "Deutsch"), ("en", "English")];

    public static readonly IReadOnlyDictionary<string, (string English, string German)> All =
        new Dictionary<string, (string, string)>
        {
            ["Warmth"] = ("Warmth", "Wärme"),
            ["WarmthInKelvin"] = ("Warmth in Kelvin", "Wärme in Kelvin"),
            ["Brightness"] = ("Brightness", "Helligkeit"),
            ["BrightnessInPercent"] = ("Brightness in percent", "Helligkeit in Prozent"),
            ["ValueHint"] = ("Type a value and press Enter", "Wert eingeben und mit Enter bestätigen"),
            ["Day"] = ("Day", "Tag"),
            ["Afternoon"] = ("Afternoon", "Nachmittag"),
            ["Evening"] = ("Evening", "Abend"),
            ["Candle"] = ("Candle", "Kerze"),
            ["RedLight"] = ("Red light", "Rotlicht"),
            ["Refused"] = (
                "Windows does not allow the filter right now. If the Windows Magnifier or another color filter is running, please close it.",
                "Windows lässt den Filter gerade nicht zu. Wenn die Windows-Bildschirmlupe oder ein anderer Farbfilter läuft, bitte beenden."),
            ["FlickerFreeHint"] = (
                "Keeps the backlight at 100% and dims with the colors only. Uses more battery.",
                "Hält die Hintergrundbeleuchtung auf 100 % und dimmt nur über die Farben. Braucht mehr Akku."),
            ["NoBacklightHint"] = (
                "The backlight cannot be controlled here. Set the monitor itself to 100% and dim with Rotlicht only.",
                "Die Hintergrundbeleuchtung lässt sich hier nicht steuern. Den Monitor selbst auf 100 % stellen und nur mit Rotlicht dimmen."),
            ["Schedule"] = ("Schedule", "Zeitplan"),
            ["WarmerFrom"] = ("Warmer from", "Wärmer ab"),
            ["NormalFrom"] = ("Normal from", "Normal ab"),
            ["Times"] = ("Times", "Zeiten"),
            ["TimesFixed"] = ("Fixed", "Fest"),
            ["TimesSun"] = ("Sunset to sunrise", "Sonnenuntergang"),
            ["City"] = ("City", "Stadt"),
            ["CityHint"] = ("Type a city and press Enter", "Stadt eintippen und mit Enter bestätigen"),
            ["CityInfo"] = (
                "Optional. With the nearest larger city, sunset and sunrise are more accurate. Without it, they are estimated from your time zone.",
                "Freiwillig. Mit der nächsten größeren Stadt sind Sonnenuntergang und Sonnenaufgang genauer. Ohne Angabe werden sie aus deiner Zeitzone geschätzt."),
            ["Search"] = ("Search", "Suchen"),
            ["SunToday"] = ("Today: sunset {0}, sunrise {1}.", "Heute: Untergang {0}, Aufgang {1}."),
            ["NoSunToday"] = (
                "No sunset known for today, so {0} and {1} apply.",
                "Für heute ist kein Sonnenuntergang bekannt, es gelten {0} und {1}."),
            ["Transition"] = ("Transition", "Übergang"),
            ["Instant"] = ("Instant", "Sofort"),
            ["Minutes"] = ("{0} min", "{0} Min."),
            ["DayWarmth"] = ("Warmth by day (K)", "Wärme tagsüber (K)"),
            ["DayWarmthInKelvin"] = ("Warmth by day in Kelvin", "Wärme tagsüber in Kelvin"),
            ["NightWarmth"] = ("Warmth at night (K)", "Wärme nachts (K)"),
            ["NightWarmthInKelvin"] = ("Warmth at night in Kelvin", "Wärme nachts in Kelvin"),
            ["ManualUntil"] = ("Set by hand until {0}", "Von Hand eingestellt bis {0}"),
            ["Resume"] = ("Back to schedule", "Zurück zum Plan"),
            ["StartAtLogin"] = ("Start at login", "Beim Anmelden starten"),
            ["Language"] = ("Language", "Sprache"),
            ["TimeFormat"] = ("Time format", "Uhrzeitformat"),
            ["ShowSettings"] = ("Show settings", "Einstellungen anzeigen"),
            ["HideSettings"] = ("Hide settings", "Einstellungen ausblenden"),
            ["HotKeyHint"] = ("Turn off now: Ctrl + Alt + Win + 0", "Sofort aus: Strg + Alt + Win + 0"),
            ["Quit"] = ("Quit", "Beenden"),
            ["Settings"] = ("Settings", "Einstellungen"),
            ["Toggle"] = ("Turn on or off", "Ein- oder ausschalten"),
            ["Off"] = ("off", "aus"),
        };

    private static bool isGerman;

    /// <summary>Takes "de" or "en". Everything else follows Windows.</summary>
    public static void SetLanguage(string? choice) =>
        isGerman = (choice is "de" or "en" ? choice : CultureInfo.CurrentUICulture.TwoLetterISOLanguageName) == "de";

    public static string Pick(string english, string german) => isGerman ? german : english;

    public static string Get(string name) => isGerman ? All[name].German : All[name].English;

    public static string Get(string name, params object[] values) => string.Format(CultureInfo.InvariantCulture, Get(name), values);
}
