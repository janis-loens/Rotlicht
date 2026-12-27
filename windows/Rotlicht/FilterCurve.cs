using System;

namespace Rotlicht;

/// <summary>Factors for the encoded red, green and blue values of the screen.</summary>
internal readonly record struct ChannelGains(double Red, double Green, double Blue)
{
    public static readonly ChannelGains None = new(1, 1, 1);
}

/// <summary>Turns warmth and brightness into factors. Same values as FilterCurve.swift.</summary>
internal static class FilterCurve
{
    public const double MinKelvin = 500;
    public const double MaxKelvin = 6500;

    /// <summary>Keeps the screen readable, so that the filter can always be turned back up.</summary>
    public const double MinBrightness = 0.10;
    public const double MaxBrightness = 1.0;

    /// <summary>Red is always 1.</summary>
    private static readonly (double Kelvin, double Green, double Blue)[] Anchors =
    [
        (500, 0.000, 0.000),
        (800, 0.211, 0.000),
        (900, 0.263, 0.000),
        (1000, 0.311, 0.000),
        (1200, 0.394, 0.034),
        (1500, 0.494, 0.122),
        (1700, 0.549, 0.175),
        (1900, 0.596, 0.228),
        (2300, 0.674, 0.329),
        (2700, 0.736, 0.424),
        (3600, 0.838, 0.609),
        (5000, 0.936, 0.830),
        (6500, 1.000, 1.000),
    ];

    public static double ClampKelvin(double kelvin) => Clamp(kelvin, MinKelvin, MaxKelvin);

    public static double ClampBrightness(double brightness) => Clamp(brightness, MinBrightness, MaxBrightness);

    public static ChannelGains Gains(double kelvin, double brightness)
    {
        var k = ClampKelvin(kelvin);
        var b = ClampBrightness(brightness);
        var upperIndex = Math.Max(1, Array.FindIndex(Anchors, anchor => anchor.Kelvin >= k));
        var lower = Anchors[upperIndex - 1];
        var upper = Anchors[upperIndex];
        var t = (k - lower.Kelvin) / (upper.Kelvin - lower.Kelvin);
        return new ChannelGains(
            b,
            b * (lower.Green + t * (upper.Green - lower.Green)),
            b * (lower.Blue + t * (upper.Blue - lower.Blue)));
    }

    private static double Clamp(double value, double min, double max) => Math.Min(Math.Max(value, min), max);
}
