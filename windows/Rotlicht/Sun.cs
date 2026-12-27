using System;

namespace Rotlicht;

/// <summary>Sunrise and sunset, calculated from date and position. Accurate to about two minutes.</summary>
internal static class Sun
{
    private static readonly DateTime Start = new(2000, 1, 1, 12, 0, 0, DateTimeKind.Utc);

    /// <summary>Returns the times in UTC. Null if the sun does not rise or not set on that day.</summary>
    public static (DateTime Rise, DateTime Set)? Times(DateTime day, double latitude, double longitude)
    {
        var noon = (day.Date - Start.Date).TotalDays - longitude / 360;
        var anomaly = Radians((357.5291 + 0.98560028 * noon) % 360);
        var center = 1.9148 * Math.Sin(anomaly) + 0.02 * Math.Sin(2 * anomaly) + 0.0003 * Math.Sin(3 * anomaly);
        var ecliptic = anomaly + Radians(center + 180 + 102.9372);
        var transit = noon + 0.0053 * Math.Sin(anomaly) - 0.0069 * Math.Sin(2 * ecliptic);
        var declination = Math.Asin(Math.Sin(ecliptic) * Math.Sin(Radians(23.4397)));
        // The upper edge of the sun at the horizon, with the refraction of the air.
        var height = Math.Sin(Radians(-0.833));
        var position = Radians(latitude);
        var cosine = (height - Math.Sin(position) * Math.Sin(declination))
            / Math.Max(Math.Cos(position) * Math.Cos(declination), 1e-9);
        if (cosine is <= -1 or >= 1)
        {
            return null;
        }
        var halfDay = Math.Acos(cosine) / (2 * Math.PI);
        return (Start.AddDays(transit - halfDay), Start.AddDays(transit + halfDay));
    }

    private static double Radians(double degrees) => degrees * Math.PI / 180;
}
