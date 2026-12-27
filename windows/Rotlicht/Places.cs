using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;

namespace Rotlicht;

/// <summary>A city with its position. One line of the files in the folder places.</summary>
internal sealed record Place(string English, string German, string Region, double Latitude, double Longitude)
{
    public string Name => Texts.Pick(English, German);

    /// <summary>Name with country, such as "Friedberg, Germany (Augsburg)".</summary>
    public string Label => $"{Name}, {Places.CountryName(Region.Substring(0, 2))}{Region.Substring(2)}";

    /// <summary>The form in which the settings store a place.</summary>
    public string Line => string.Join("\t", English, German, Region, Number(Latitude), Number(Longitude));

    /// <summary>Returns null for everything that is not a place.</summary>
    public static Place? Parse(string? line)
    {
        var parts = (line ?? "").Split('\t');
        return parts.Length == 5
            && double.TryParse(parts[3], NumberStyles.Float, CultureInfo.InvariantCulture, out var latitude)
            && double.TryParse(parts[4], NumberStyles.Float, CultureInfo.InvariantCulture, out var longitude)
            && parts[2].Length >= 2 && Math.Abs(latitude) <= 90 && Math.Abs(longitude) <= 180
                ? new Place(parts[0], parts[1], parts[2], latitude, longitude)
                : null;
    }

    private static string Number(double value) => value.ToString("0.00", CultureInfo.InvariantCulture);
}

/// <summary>The cities that the app knows, and the main cities of the time zones.</summary>
internal static class Places
{
    private static readonly Lazy<(string English, string German, Place Place)[]> Cities = new(() =>
        Lines("cities.txt").Select(line => Place.Parse(line)!)
            .Select(place => (Simplify(place.English), Simplify(place.German), place)).ToArray());

    private static readonly Lazy<Dictionary<string, Place>> TimeZones = new(() =>
        Lines("timezones.txt").Select(line => line.Split(['\t'], 2))
            .ToDictionary(parts => parts[0], parts => Place.Parse(parts[1])!));

    private static readonly Lazy<Dictionary<string, string[]>> Countries = new(() =>
        Lines("countries.txt").Select(line => line.Split('\t')).ToDictionary(parts => parts[0]));

    public static string CountryName(string code) =>
        Countries.Value.TryGetValue(code, out var names) ? Texts.Pick(names[1], names[2]) : code;

    /// <summary>The main city of the time zone. Null if the zone has no place, such as UTC.</summary>
    public static Place? OfTimeZone(string id) => TimeZones.Value.TryGetValue(id, out var place) ? place : null;

    /// <summary>Cities that begin with the text, in English or German. Largest first.</summary>
    public static Place[] Search(string text, int limit = 5)
    {
        var start = Simplify(text);
        return start == ""
            ? []
            : Cities.Value
                .Where(city => city.English.StartsWith(start, StringComparison.Ordinal)
                    || city.German.StartsWith(start, StringComparison.Ordinal))
                // A complete name comes before a larger city with a longer name.
                .OrderBy(city => city.English != start && city.German != start)
                .Take(limit).Select(city => city.Place).ToArray();
    }

    /// <summary>Lower case without accents, so that "koln" finds Köln.</summary>
    private static string Simplify(string text) =>
        string.Concat(text.Trim().ToLowerInvariant().Replace("ß", "ss").Normalize(NormalizationForm.FormD)
            .Where(c => CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark));

    private static IEnumerable<string> Lines(string name)
    {
        using var reader = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream(name)!, Encoding.UTF8);
        // On Windows, git may have checked out the files with \r\n.
        return reader.ReadToEnd().Replace("\r", "").Split('\n').Where(line => line != "" && line[0] != '#').ToArray();
    }
}
