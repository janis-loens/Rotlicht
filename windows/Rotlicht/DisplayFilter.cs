using System;

namespace Rotlicht;

/// <summary>Colors the picture of all displays.</summary>
internal interface IScreen
{
    /// <summary>Returns whether Windows accepted the factors.</summary>
    bool Apply(ChannelGains gains);

    /// <summary>Whether exactly these factors are in effect.</summary>
    bool Shows(ChannelGains gains);
}

/// <summary>Backlight of the built-in display.</summary>
internal interface IBacklight
{
    /// <summary>0 to 1. Null if there is no backlight that Windows can control.</summary>
    double? Level { get; }

    /// <summary>Returns whether Windows accepted the level.</summary>
    bool Set(double level);
}

/// <summary>State of the app. Applies warmth and brightness. Use on the main thread only.</summary>
internal sealed class DisplayFilter
{
    /// <summary>The backlight level is light output, the picture is encoded with about gamma 2.2.</summary>
    private const double Gamma = 2.2;

    private readonly IScreen screen;
    private readonly IBacklight backlight;
    private readonly SettingsFile file;
    private readonly Func<DateTime> clock;
    private readonly SettingsData data;
    private bool isDirty;
    private DateTime lastCheck;

    public DisplayFilter(IScreen screen, IBacklight backlight, SettingsFile file, Func<DateTime>? clock = null)
    {
        this.screen = screen;
        this.backlight = backlight;
        this.file = file;
        this.clock = clock ?? (() => DateTime.Now);
        lastCheck = this.clock();

        data = file.Load();
        data.Kelvin = FilterCurve.ClampKelvin(data.Kelvin);
        data.Brightness = FilterCurve.ClampBrightness(data.Brightness);
        CanControlBacklight = backlight.Level != null;
        IsFlickerFree = data.IsFlickerFree && CanControlBacklight;
        Kelvin = data.Kelvin;
        Schedule = data.Schedule;
        Texts.SetLanguage(data.Language);
        Clock.SetFormat(data.TimeFormat);
    }

    public event Action? Changed;

    /// <summary>The language or the time format changed.</summary>
    public event Action? TextsChanged;

    /// <summary>"de" or "en". Null follows Windows.</summary>
    public string? Language => data.Language;

    /// <summary>"24" or "12". Null follows Windows.</summary>
    public string? TimeFormat => data.TimeFormat;

    public bool IsEnabled => data.IsEnabled;

    /// <summary>Current warmth, set by hand or by the schedule.</summary>
    public double Kelvin { get; private set; }
    public double Brightness => data.Brightness;
    public bool IsFlickerFree { get; private set; }
    public bool CanControlBacklight { get; }
    public Schedule Schedule { get; private set; }

    /// <summary>End of a manual setting while the schedule is on. Null if the schedule is in control.</summary>
    public DateTime? ManualUntil => data.ManualUntil;

    /// <summary>False if Windows refused the last change.</summary>
    public bool IsWorking { get; private set; } = true;

    private ChannelGains Gains => IsEnabled ? FilterCurve.Gains(Kelvin, Brightness) : ChannelGains.None;

    public void Start()
    {
        FollowSchedule();
        ApplyState();
    }

    /// <summary>Brings back the normal colors and the previous backlight.</summary>
    public void Stop()
    {
        ReleaseBacklight();
        screen.Apply(ChannelGains.None);
        Flush();
    }

    /// <summary>Call every two seconds. Follows the clock and repairs what something else changed.</summary>
    public void Check()
    {
        Flush();
        FollowSchedule();
        var now = clock();
        // A gap means that the computer was asleep. The effect may be lost then.
        var wasAsleep = (now - lastCheck).Duration() > TimeSpan.FromSeconds(10);
        lastCheck = now;
        if (!IsEnabled)
        {
            return;
        }
        if (wasAsleep || !screen.Shows(Gains))
        {
            UpdateScreen();
        }
        if (IsFlickerFree)
        {
            HoldBacklight();
        }
    }

    public void SetLanguage(string? language)
    {
        data.Language = language;
        Save();
        Texts.SetLanguage(language);
        TextsChanged?.Invoke();
    }

    public void SetTimeFormat(string? format)
    {
        data.TimeFormat = format;
        Save();
        Clock.SetFormat(format);
        TextsChanged?.Invoke();
    }

    public void SetEnabled(bool isOn)
    {
        if (isOn == IsEnabled)
        {
            return;
        }
        data.IsEnabled = isOn;
        Save();
        ApplyState();
        Changed?.Invoke();
    }

    /// <summary>Sets the warmth by hand. With a schedule, it stays until the next evening or morning change.</summary>
    public void SetKelvin(double kelvin)
    {
        Kelvin = data.Kelvin = FilterCurve.ClampKelvin(kelvin);
        if (Schedule.IsOn)
        {
            data.ManualUntil = Schedule.NextChange(clock());
        }
        isDirty = true;
        UpdateScreen();
        Changed?.Invoke();
    }

    public void SetBrightness(double brightness)
    {
        data.Brightness = FilterCurve.ClampBrightness(brightness);
        isDirty = true;
        UpdateScreen();
        Changed?.Invoke();
    }

    public void SetSchedule(Schedule schedule)
    {
        if (schedule == Schedule)
        {
            return;
        }
        Schedule = data.Schedule = schedule;
        // A changed plan takes effect at once.
        ResumeSchedule();
        // Without the schedule, the warmth it set last stays, also after a restart.
        data.Kelvin = Kelvin;
        Save();
    }

    public void ResumeSchedule()
    {
        data.ManualUntil = null;
        isDirty = true;
        FollowSchedule();
        Changed?.Invoke();
    }

    /// <summary>
    /// Switches between dimming with the backlight and dimming with the picture only.
    /// The visible brightness stays about the same, because the slider takes over the backlight level.
    /// </summary>
    public void SetFlickerFree(bool isOn)
    {
        if (isOn == IsFlickerFree || !IsEnabled)
        {
            return;
        }
        if (isOn)
        {
            if (backlight.Level is not { } level)
            {
                return;
            }
            IsFlickerFree = true;
            SetBrightness(Brightness * Math.Pow(level, 1 / Gamma));
            HoldBacklight();
        }
        else
        {
            var level = data.OriginalBacklight ?? 1;
            IsFlickerFree = false;
            ReleaseBacklight();
            SetBrightness(level > 0 ? Brightness / Math.Pow(level, 1 / Gamma) : 1);
        }
        data.IsFlickerFree = IsFlickerFree;
        Save();
        Changed?.Invoke();
    }

    private void FollowSchedule()
    {
        if (!Schedule.IsOn)
        {
            return;
        }
        var now = clock();
        if (data.ManualUntil is { } end)
        {
            if (now < end)
            {
                return;
            }
            data.ManualUntil = null;
            isDirty = true;
            Changed?.Invoke();
        }
        var target = Schedule.KelvinAt(now);
        if (Math.Abs(target - Kelvin) >= 0.5)
        {
            Kelvin = target;
            UpdateScreen();
            Changed?.Invoke();
        }
    }

    /// <summary>The order matters: the backlight must never be at 100 % without the dimmed picture.</summary>
    private void ApplyState()
    {
        if (IsEnabled && IsFlickerFree)
        {
            UpdateScreen();
            HoldBacklight();
        }
        else
        {
            ReleaseBacklight();
            IsWorking = screen.Apply(Gains);
        }
    }

    private void HoldBacklight()
    {
        if (backlight.Level is not { } level)
        {
            return;
        }
        if (data.OriginalBacklight == null)
        {
            data.OriginalBacklight = level;
            Save();
        }
        if (level < 0.99)
        {
            backlight.Set(1);
        }
    }

    private void ReleaseBacklight()
    {
        // Keep the stored level if this fails, for example with the lid closed.
        if (data.OriginalBacklight is { } level && backlight.Set(level))
        {
            data.OriginalBacklight = null;
            Save();
        }
    }

    private void UpdateScreen()
    {
        if (IsEnabled)
        {
            IsWorking = screen.Apply(Gains);
        }
    }

    private void Flush()
    {
        // Sliders change the settings many times per second, so those changes are collected.
        if (isDirty)
        {
            Save();
        }
    }

    private void Save()
    {
        isDirty = false;
        file.Save(data);
    }
}
