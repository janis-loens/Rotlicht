using System;
using System.Linq;

namespace Rotlicht;

/// <summary>Daily warmth schedule. Times are minutes after midnight, in local time.</summary>
internal sealed record Schedule
{
    public static readonly int[] Transitions = [0, 15, 30, 60, 90, 120];

    public bool IsOn { get; init; }
    public int EveningMinute { get; init; } = 20 * 60;
    public int MorningMinute { get; init; } = 7 * 60;

    /// <summary>Length of the change after each of the two times.</summary>
    public int TransitionMinutes { get; init; } = 60;
    public double DayKelvin { get; init; } = 6500;
    public double NightKelvin { get; init; } = 2700;

    /// <summary>Uses sunset and sunrise instead of the two times.</summary>
    public bool FollowsSun { get; init; }

    /// <summary>Stored line of the city. Null takes the main city of the time zone.</summary>
    public string? Place { get; init; }

    public Place? UsedPlace => Rotlicht.Place.Parse(Place) ?? Places.OfTimeZone(TimeZoneInfo.Local.Id);

    /// <summary>Sunset and sunrise on this date, or null if there are none.</summary>
    public (int Evening, int Morning)? SunMinutes(DateTime day)
    {
        if (UsedPlace is not { } place || Sun.Times(day, place.Latitude, place.Longitude) is not { } times)
        {
            return null;
        }
        return ((int)times.Set.ToLocalTime().TimeOfDay.TotalMinutes, (int)times.Rise.ToLocalTime().TimeOfDay.TotalMinutes);
    }

    /// <summary>The schedule with the times of this date. Without sunset or sunrise, the fixed times apply.</summary>
    private Schedule OnDay(DateTime day) => FollowsSun && SunMinutes(day) is { } minutes
        ? this with { EveningMinute = minutes.Evening, MorningMinute = minutes.Morning }
        : this;

    public double KelvinAt(DateTime time) => OnDay(time.Date).KelvinAt(time.TimeOfDay.TotalMinutes);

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
        new[] { after.Date, after.Date.AddDays(1) }
            .SelectMany(day => new[] { day.AddMinutes(OnDay(day).EveningMinute), day.AddMinutes(OnDay(day).MorningMinute) })
            .Where(date => date > after)
            .Min();

    /// <summary>Minutes forward on the clock, 0 to 1440.</summary>
    private static double MinutesBetween(double start, double end) => ((end - start) % 1440 + 1440) % 1440;
}
