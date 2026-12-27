using System;
using System.Linq;

namespace Rotlicht;

/// <summary>Daily warmth schedule. Times are minutes after midnight, in local time.</summary>
internal sealed record Schedule
{
    public const double DayKelvin = 6500;
    public static readonly int[] Transitions = [0, 15, 30, 60, 90, 120];

    public bool IsOn { get; init; }
    public int EveningMinute { get; init; } = 20 * 60;
    public int MorningMinute { get; init; } = 7 * 60;

    /// <summary>Length of the change after each of the two times.</summary>
    public int TransitionMinutes { get; init; } = 60;
    public double NightKelvin { get; init; } = 2700;

    public double KelvinAt(DateTime time) => KelvinAt(time.TimeOfDay.TotalMinutes);

    public double KelvinAt(double minute)
    {
        var nightLength = MinutesBetween(EveningMinute, MorningMinute);
        var dayLength = 1440 - nightLength;
        // Keeps each change complete before the next one starts.
        var transition = Math.Min(TransitionMinutes, Math.Min(nightLength, dayLength));

        var sinceEvening = MinutesBetween(EveningMinute, minute);
        var isNight = sinceEvening < nightLength;
        var elapsed = isNight ? sinceEvening : sinceEvening - nightLength;
        var progress = transition > 0 ? Math.Min(elapsed / transition, 1) : 1;
        var nightShare = isNight ? progress : 1 - progress;
        return DayKelvin + (NightKelvin - DayKelvin) * nightShare;
    }

    /// <summary>Start of the next evening or morning change.</summary>
    public DateTime NextChange(DateTime after) =>
        new[] { EveningMinute, MorningMinute }
            .SelectMany(minute => new[] { after.Date.AddMinutes(minute), after.Date.AddDays(1).AddMinutes(minute) })
            .Where(date => date > after)
            .Min();

    /// <summary>Minutes forward on the clock, 0 to 1440.</summary>
    private static double MinutesBetween(double start, double end) => ((end - start) % 1440 + 1440) % 1440;
}
