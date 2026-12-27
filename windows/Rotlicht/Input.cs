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
}
