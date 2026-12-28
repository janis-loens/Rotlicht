using System;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Xunit;

namespace Rotlicht.Tests;

public class CurveTests
{
    [Fact]
    public void Limits()
    {
        Assert.Equal(new ChannelGains(1, 0, 0), FilterCurve.Gains(500, 1));
        Assert.Equal(ChannelGains.None, FilterCurve.Gains(6500, 1));
        Assert.Equal(FilterCurve.Gains(500, 0.1), FilterCurve.Gains(100, 0));
        Assert.Equal(ChannelGains.None, FilterCurve.Gains(9000, 2));
        Assert.Equal(0.05275, FilterCurve.Gains(650, 0.5).Green, 6);
    }
}

/// <summary>The same cases as ScheduleCheck.swift.</summary>
public class ScheduleTests
{
    private static Schedule Plan(int evening, int morning, int transition) => new()
    {
        IsOn = true, EveningMinute = evening, MorningMinute = morning, TransitionMinutes = transition, NightKelvin = 2500,
    };

    [Theory]
    [InlineData(1200, 420, 60, 720, 6500)]
    [InlineData(1200, 420, 60, 1200, 6500)]
    [InlineData(1200, 420, 60, 1230, 4500)]
    [InlineData(1200, 420, 60, 1260, 2500)]
    [InlineData(1200, 420, 60, 1439.9, 2500)]
    [InlineData(1200, 420, 60, 0, 2500)]
    [InlineData(1200, 420, 60, 420, 2500)]
    [InlineData(1200, 420, 60, 450, 4500)]
    [InlineData(1200, 420, 60, 480, 6500)]
    [InlineData(1200, 420, 0, 1200, 2500)]
    [InlineData(1200, 420, 0, 420, 6500)]
    [InlineData(60, 90, 60, 75, 4500)]
    [InlineData(60, 90, 60, 90, 2500)]
    [InlineData(60, 60, 60, 60, 6500)]
    public void Warmth(int evening, int morning, int transition, double minute, double expected) =>
        Assert.Equal(expected, Plan(evening, morning, transition).KelvinAt(minute), 2);

    [Theory]
    [InlineData(720, 5000)]
    [InlineData(1230, 3750)]
    [InlineData(480, 5000)]
    public void OwnDayWarmth(double minute, double expected) =>
        Assert.Equal(expected, (Plan(1200, 420, 60) with { DayKelvin = 5000 }).KelvinAt(minute), 2);

    [Theory]
    [InlineData(27, 12, 27, 20)]
    [InlineData(27, 23, 28, 7)]
    [InlineData(27, 20, 28, 7)]
    public void NextChange(int day, int hour, int expectedDay, int expectedHour) =>
        Assert.Equal(new DateTime(2026, 12, expectedDay, expectedHour, 0, 0),
            new Schedule().NextChange(new DateTime(2026, 12, day, hour, 0, 0)));

    [Theory]
    [InlineData("20:30", 1230.0)]
    [InlineData("20.30", 1230.0)]
    [InlineData("2030", 1230.0)]
    [InlineData("7 Uhr", 420.0)]
    [InlineData("8:30 pm", 1230.0)]
    [InlineData("8PM", 1200.0)]
    [InlineData("12 am", 0.0)]
    [InlineData("12:15 p.m.", 735.0)]
    [InlineData("13 pm", null)]
    [InlineData("24:00", null)]
    [InlineData("12:60", null)]
    [InlineData("", null)]
    public void ParseTime(string text, double? expected) => Assert.Equal(expected, Clock.Parse(text));

    [Theory]
    [InlineData("5000", 5000.0)]
    [InlineData("5.000 K", 5000.0)]
    [InlineData("42,5 %", 42.5)]
    [InlineData("abc", null)]
    [InlineData("-5", null)]
    [InlineData("", null)]
    public void ParseNumber(string text, double? expected) => Assert.Equal(expected, Input.ParseNumber(text));
}

public class SunTests
{
    /// <summary>In UTC, calculated with the library astral. All platforms check the same cases.</summary>
    [Theory]
    [InlineData("2026-12-27", 52.52, 13.41, "2026-12-27 07:17", "2026-12-27 14:57")]
    [InlineData("2026-06-21", 52.52, 13.41, "2026-06-21 02:43", "2026-06-21 19:32")]
    [InlineData("2026-03-20", 50.78, 6.08, "2026-03-20 05:38", "2026-03-20 17:48")]
    [InlineData("2026-09-30", 40.71, -74.01, "2026-09-30 10:51", "2026-09-30 22:39")]
    [InlineData("2026-12-21", -33.87, 151.21, "2026-12-20 18:40", "2026-12-21 09:05")]
    [InlineData("2027-02-10", 64.15, -21.94, "2027-02-10 09:40", "2027-02-10 17:44")]
    [InlineData("2026-07-01", 1.35, 103.82, "2026-06-30 23:02", "2026-07-01 11:14")]
    public void KnownTimes(string day, double latitude, double longitude, string rise, string set)
    {
        var times = Sun.Times(DateTime.Parse(day), latitude, longitude)!.Value;
        Assert.Equal(DateTime.Parse(rise), times.Rise, TimeSpan.FromMinutes(3));
        Assert.Equal(DateTime.Parse(set), times.Set, TimeSpan.FromMinutes(3));
    }

    [Theory]
    [InlineData("2026-06-21")]
    [InlineData("2026-12-21")]
    public void PolarDayAndNight(string day) => Assert.Null(Sun.Times(DateTime.Parse(day), 69.65, 18.96));

    [Theory]
    [InlineData("koln", "Köln")]
    [InlineData("Cologne", "Köln")]
    [InlineData("münch", "München")]
    [InlineData("Aachen", "Aachen")]
    public void Search(string text, string expected) => Assert.Equal(expected, Places.Search(text)[0].German);

    [Fact]
    public void PlacesAreRead()
    {
        Assert.Empty(Places.Search(" "));
        Assert.Contains(Places.Search("Friedberg"), city => city.Label.EndsWith(" (Augsburg)"));
        Assert.Matches("^Hamburg, (Germany|Deutschland)$", Places.Search("Hamburg")[0].Label);
        Assert.Equal("Berlin", Places.OfTimeZone("W. Europe Standard Time")!.German);
        Assert.Null(Places.OfTimeZone("UTC"));
        var place = Places.Search("Köln")[0];
        Assert.Equal(place, Place.Parse(place.Line));
        Assert.Null(Place.Parse("Köln"));
        Assert.Null(Place.Parse(null));
    }

    [Fact]
    public void ScheduleFollowsTheSun()
    {
        var noon = new DateTime(2026, 12, 27, 12, 0, 0);
        var north = new Schedule { FollowsSun = true, Place = "Tromsø\tTromsø\tNO\t69.65\t18.96" };
        Assert.Equal(noon.Date.AddHours(20), north.NextChange(noon));
        // Independent of the time zone of the computer: the change is the calculated sunset, to the minute.
        var plan = north with { Place = Places.Search("Aachen")[0].Line };
        var sunset = Sun.Times(noon, 50.78, 6.08)!.Value.Set.ToLocalTime();
        var minutes = plan.SunMinutes(noon)!.Value;
        Assert.Equal((int)sunset.TimeOfDay.TotalMinutes, minutes.Evening);
        Assert.Contains(plan.NextChange(noon).TimeOfDay.TotalMinutes, new double[] { minutes.Evening, minutes.Morning });
    }
}

public class ClockTests
{
    [Theory]
    [InlineData("24", "00:00", "07:05", "12:00", "20:00")]
    [InlineData("12", "12:00 AM", "7:05 AM", "12:00 PM", "8:00 PM")]
    public void Formats(string choice, params string[] expected)
    {
        Clock.SetFormat(choice);
        var minutes = new double[] { 0, 425, 720, 1200 };
        Assert.Equal(expected, minutes.Select(Clock.Format));
        Assert.Equal(minutes, expected.Select(text => Clock.Parse(text)!.Value));
    }
}

public class TextTests
{
    [Fact]
    public void PanelUsesOnlyKnownTexts()
    {
        using var layout = new StreamReader(typeof(TextTests).Assembly.GetManifestResourceStream("Panel.xaml")!);
        var names = Regex.Matches(layout.ReadToEnd(), @"\{DynamicResource (\w+)\}").Select(match => match.Groups[1].Value).ToArray();
        Assert.NotEmpty(names);
        Assert.All(names, name => Assert.Contains(name, Texts.All.Keys));
    }
}

public sealed class FilterTests : IDisposable
{
    private sealed class FakeScreen : IScreen
    {
        public ChannelGains Gains = ChannelGains.None;
        public int Writes;

        public bool Apply(ChannelGains gains)
        {
            Gains = gains;
            Writes++;
            return true;
        }

        public bool Shows(ChannelGains gains) => gains == Gains;
    }

    private sealed class FakeBacklight : IBacklight
    {
        public double? Level { get; set; } = 0.5;

        public bool Set(double level)
        {
            Level = level;
            return true;
        }
    }

    private static readonly ChannelGains Evening = FilterCurve.Gains(2700, 1);
    private readonly string folder = Path.Combine(Path.GetTempPath(), Path.GetRandomFileName());
    private readonly FakeScreen screen = new();
    private readonly FakeBacklight backlight = new();
    private DateTime now = new(2026, 12, 27, 12, 0, 0);

    private string SettingsPath => Path.Combine(folder, "settings.json");

    public void Dispose()
    {
        if (Directory.Exists(folder))
        {
            Directory.Delete(folder, true);
        }
    }

    private DisplayFilter Start()
    {
        var filter = new DisplayFilter(screen, backlight, new SettingsFile(SettingsPath), () => now);
        filter.Start();
        return filter;
    }

    [Fact]
    public void WarmthBrightnessAndStop()
    {
        var filter = Start();
        Assert.Equal(Evening, screen.Gains);
        filter.SetKelvin(500);
        filter.SetBrightness(0.1);
        Assert.Equal(new ChannelGains(0.1, 0, 0), screen.Gains);
        filter.Stop();
        Assert.Equal(ChannelGains.None, screen.Gains);
        filter = Start();
        Assert.Equal((500, 0.1), (filter.Kelvin, filter.Brightness));
    }

    [Fact]
    public void LanguageIsStored()
    {
        Start().SetLanguage("de");
        Assert.Equal("Beenden", Texts.Get("Quit"));
        var filter = Start();
        Assert.Equal("de", filter.Language);
        filter.SetLanguage("en");
        Assert.Equal("Quit", Texts.Get("Quit"));
        filter.SetLanguage(null);
        filter.SetTimeFormat("12");
        filter = Start();
        Assert.Null(filter.Language);
        Assert.Equal("12", filter.TimeFormat);
    }

    [Fact]
    public void OffSwitch()
    {
        Start().SetEnabled(false);
        Assert.Equal(ChannelGains.None, screen.Gains);
        Assert.False(Start().IsEnabled);
        Assert.Equal(ChannelGains.None, screen.Gains);
    }

    [Fact]
    public void RepairsTheScreen()
    {
        var filter = Start();
        var writes = screen.Writes;
        filter.Check();
        Assert.Equal(writes, screen.Writes);
        screen.Gains = ChannelGains.None;
        filter.Check();
        Assert.Equal(Evening, screen.Gains);
        writes = screen.Writes;
        now = now.AddHours(1);
        filter.Check();
        Assert.True(screen.Writes > writes);
    }

    [Fact]
    public void FlickerFreeKeepsTheVisibleBrightness()
    {
        var filter = Start();
        filter.SetFlickerFree(true);
        Assert.Equal(1, backlight.Level);
        Assert.Equal(0.5, Math.Pow(filter.Brightness, 2.2), 6);
        backlight.Level = 0.3;
        filter.Check();
        Assert.Equal(1, backlight.Level);
        filter.SetFlickerFree(false);
        Assert.Equal(0.5, backlight.Level);
        Assert.Equal(1, filter.Brightness, 6);
    }

    [Fact]
    public void FlickerFreeSurvivesACrash()
    {
        Start().SetFlickerFree(true);
        // No stop. The next start finds the backlight at 100 %.
        var filter = Start();
        Assert.True(filter.IsFlickerFree);
        filter.Stop();
        Assert.Equal(0.5, backlight.Level);
    }

    [Fact]
    public void ScheduleAndManualSetting()
    {
        var filter = Start();
        filter.SetSchedule(filter.Schedule with { IsOn = true });
        Assert.Equal(filter.Schedule, Start().Schedule);
        Assert.Equal(6500, filter.Kelvin);
        now = now.AddHours(8.5);
        filter.Check();
        Assert.Equal(4600, filter.Kelvin, 6);
        filter.SetKelvin(1500);
        Assert.Equal(new DateTime(2026, 12, 28, 7, 0, 0), filter.ManualUntil);
        now = now.AddHours(1);
        filter.Check();
        Assert.Equal(1500, filter.Kelvin);
        // The manual setting is still there after a restart.
        filter = Start();
        Assert.Equal(1500, filter.Kelvin);
        now = now.AddHours(12);
        filter.Check();
        Assert.Equal(6500, filter.Kelvin);
        Assert.Null(filter.ManualUntil);
    }

    [Theory]
    [InlineData("")]
    [InlineData("[]")]
    [InlineData("{}")]
    [InlineData("{\"Brightness\": 99, \"EveningMinute\": -5000}")]
    [InlineData("{\"Kelvin\": \"x\"}")]
    public void BrokenSettings(string text)
    {
        Directory.CreateDirectory(folder);
        File.WriteAllText(SettingsPath, text);
        var filter = Start();
        Assert.Equal((2700, 1), (filter.Kelvin, filter.Brightness));
    }
}
