using System.Globalization;
using System.Text.RegularExpressions;

namespace Rotlicht;

/// <summary>Reads what the user types into the text fields.</summary>
internal static class Input
{
    /// <summary>Accepts "5000", "5000K", "5.000 K" and "42,5 %".</summary>
    public static double? ParseNumber(string text)
    {
        var number = Regex.Replace(text, @"\s", "");
        number = Regex.Replace(number, "[kK%]$", "");
        number = Regex.Replace(number, @"[.,](?=\d{3}$)", "");
        number = number.Replace(',', '.');
        return double.TryParse(number, NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var value)
            ? value
            : null;
    }

    /// <summary>Accepts "20:30", "20.30", "2030", "20 Uhr" and "20". Returns minutes after midnight.</summary>
    public static double? ParseTime(string text)
    {
        var compact = Regex.Replace(text, @"\s", "");
        var match = Regex.Match(compact, "^([0-9]{1,2})(?:[:.]?([0-9]{2}))?(?:Uhr)?$", RegexOptions.IgnoreCase);
        if (!match.Success)
        {
            return null;
        }
        var hour = int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture);
        var minute = match.Groups[2].Success ? int.Parse(match.Groups[2].Value, CultureInfo.InvariantCulture) : 0;
        return hour < 24 && minute < 60 ? hour * 60 + minute : null;
    }

    public static string FormatTime(double minute) => $"{(int)minute / 60:00}:{(int)minute % 60:00}";
}
