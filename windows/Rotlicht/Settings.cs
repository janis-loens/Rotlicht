using System;
using System.IO;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;

namespace Rotlicht;

/// <summary>Content of the settings file.</summary>
[DataContract]
internal sealed class SettingsData
{
    [DataMember] public bool IsEnabled { get; set; }
    [DataMember] public double Kelvin { get; set; }
    [DataMember] public double Brightness { get; set; }
    [DataMember] public bool IsFlickerFree { get; set; }

    [DataMember] public bool ScheduleIsOn { get; set; }
    [DataMember] public int EveningMinute { get; set; }
    [DataMember] public int MorningMinute { get; set; }
    [DataMember] public int TransitionMinutes { get; set; }
    [DataMember] public double DayKelvin { get; set; }
    [DataMember] public double NightKelvin { get; set; }
    [DataMember] public bool FollowsSun { get; set; }
    [DataMember(EmitDefaultValue = false)] public string? Place { get; set; }

    /// <summary>"de" or "en". Missing if the app follows Windows.</summary>
    [DataMember(EmitDefaultValue = false)] public string? Language { get; set; }

    /// <summary>"24" or "12". Missing if the app follows Windows.</summary>
    [DataMember(EmitDefaultValue = false)] public string? TimeFormat { get; set; }

    [DataMember(EmitDefaultValue = false)] public DateTime? ManualUntil { get; set; }

    /// <summary>Exists only while the app holds the backlight at 100 %. It survives a crash.</summary>
    [DataMember(EmitDefaultValue = false)] public double? OriginalBacklight { get; set; }

    public SettingsData() => SetDefaults(default);

    /// <summary>The serializer skips the constructor, so missing entries get their defaults here.</summary>
    [OnDeserializing]
    private void SetDefaults(StreamingContext context)
    {
        IsEnabled = true;
        Kelvin = 2700;
        Brightness = 1;
        Schedule = new Schedule();
    }

    public Schedule Schedule
    {
        get => new()
        {
            IsOn = ScheduleIsOn,
            EveningMinute = Math.Abs(EveningMinute % 1440),
            MorningMinute = Math.Abs(MorningMinute % 1440),
            TransitionMinutes = Math.Max(TransitionMinutes, 0),
            DayKelvin = FilterCurve.ClampKelvin(DayKelvin),
            NightKelvin = FilterCurve.ClampKelvin(NightKelvin),
            FollowsSun = FollowsSun,
            Place = Place,
        };
        set
        {
            ScheduleIsOn = value.IsOn;
            EveningMinute = value.EveningMinute;
            MorningMinute = value.MorningMinute;
            TransitionMinutes = value.TransitionMinutes;
            DayKelvin = value.DayKelvin;
            NightKelvin = value.NightKelvin;
            FollowsSun = value.FollowsSun;
            Place = value.Place;
        }
    }
}

/// <summary>Loads and saves the settings, a small JSON file in the user's AppData folder.</summary>
internal sealed class SettingsFile(string path)
{
    private static readonly DataContractJsonSerializer Serializer = new(typeof(SettingsData));

    public static string DefaultPath => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Rotlicht", "settings.json");

    public SettingsData Load()
    {
        try
        {
            using var file = File.OpenRead(path);
            return Serializer.ReadObject(file) as SettingsData ?? new SettingsData();
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or SerializationException)
        {
            return new SettingsData();
        }
    }

    public void Save(SettingsData data)
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            // Written to a second file first, so that a crash never leaves half a file.
            var temporary = path + ".tmp";
            using (var file = File.Create(temporary))
            {
                Serializer.WriteObject(file, data);
            }
            if (File.Exists(path))
            {
                File.Replace(temporary, path, null);
            }
            else
            {
                File.Move(temporary, path);
            }
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            // The filter keeps working, only the settings are lost at the next start.
        }
    }
}
