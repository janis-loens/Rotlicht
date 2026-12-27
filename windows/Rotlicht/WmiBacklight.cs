using System;
using System.Linq;
using System.Management;
using System.Runtime.InteropServices;

namespace Rotlicht;

/// <summary>Backlight of a laptop display, through WMI. Desktop monitors do not appear there.</summary>
internal sealed class WmiBacklight : IBacklight
{
    private const string Scope = @"root\wmi";

    public double? Level => Query("SELECT CurrentBrightness FROM WmiMonitorBrightness WHERE Active = TRUE",
        monitor => Convert.ToDouble(monitor["CurrentBrightness"]) / 100);

    public bool Set(double level)
    {
        var percent = (byte)Math.Round(Math.Min(Math.Max(level, 0), 1) * 100);
        return Query("SELECT * FROM WmiMonitorBrightnessMethods WHERE Active = TRUE", monitor =>
        {
            // The first argument is a timeout in seconds.
            monitor.InvokeMethod("WmiSetBrightness", [1u, percent]);
            return 1.0;
        }) != null;
    }

    /// <summary>Runs <paramref name="read"/> on the first match. Null without a match or after an error.</summary>
    private static double? Query(string query, Func<ManagementObject, double> read)
    {
        try
        {
            using var searcher = new ManagementObjectSearcher(Scope, query);
            using var results = searcher.Get();
            using var monitor = results.Cast<ManagementObject>().FirstOrDefault();
            return monitor == null ? null : read(monitor);
        }
        catch (Exception error) when (error is ManagementException or COMException or UnauthorizedAccessException)
        {
            // Windows reports "not supported" as an error on computers without a controllable display.
            return null;
        }
    }
}
