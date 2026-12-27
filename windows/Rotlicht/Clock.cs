using System.Globalization;
using System.Text.RegularExpressions;

namespace Rotlicht;

/// <summary>How the app shows and reads times. Times are minutes after midnight.</summary>
internal static class Clock
{
    /// <summary>Both names look the same in every language.</summary>
    public static readonly (string Code, string Name)[] Formats = [("24", "24 h"), ("12", "am/pm")];

    private static bool is24Hours = true;

    /// <summary>Takes "24" or "12". Everything else follows Windows.</summary>
    public static void SetFormat(string? choice) => is24Hours = choice switch
    {
        "24" => true,
        "12" => false,
        _ => CultureInfo.CurrentCulture.DateTimeFormat.ShortTimePattern.Contains("H"),
    };

    public static string Format(double time)
    {
        var (hour, minute) = ((int)time / 60, (int)time % 60);
        return is24Hours ? $"{hour:00}:{minute:00}" : $"{(hour + 11) % 12 + 1}:{minute:00} {(hour < 12 ? "AM" : "PM")}";
    }

    /// <summary>Accepts "20:30", "20.30", "2030", "20 Uhr", "20" and "8:30 pm", in both formats.</summary>
    public static double? Parse(string text)
    {
        var compact = Regex.Replace(text, @"\s", "").ToLowerInvariant();
        var match = Regex.Match(compact, @"^([0-9]{1,2})(?:[:.]?([0-9]{2}))?(?:uhr|([ap])\.?(?:m\.?)?)?$");
        if (!match.Success)
        {
            return null;
        }
        var hour = int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture);
        var minute = match.Groups[2].Success ? int.Parse(match.Groups[2].Value, CultureInfo.InvariantCulture) : 0;
        if (match.Groups[3].Success)
        {
            if (hour is < 1 or > 12)
            {
                return null;
            }
            hour = hour % 12 + (match.Groups[3].Value == "p" ? 12 : 0);
        }
        return hour < 24 && minute < 60 ? hour * 60 + minute : null;
    }
}
