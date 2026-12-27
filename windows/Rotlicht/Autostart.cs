using System.Windows.Forms;
using Microsoft.Win32;

namespace Rotlicht;

/// <summary>Starts the app at sign-in, with an entry for the current user only.</summary>
internal static class Autostart
{
    private const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    private const string ApprovedKey = @"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run";
    private const string Name = "Rotlicht";

    private static string Command => $"\"{Application.ExecutablePath}\" --hidden";

    public static bool IsOn
    {
        get
        {
            using var run = Registry.CurrentUser.OpenSubKey(RunKey);
            using var approved = Registry.CurrentUser.OpenSubKey(ApprovedKey);
            // The Task Manager switches an entry off here. An odd first byte means "off".
            var isBlocked = approved?.GetValue(Name) is byte[] { Length: > 0 } state && (state[0] & 1) == 1;
            return run?.GetValue(Name) != null && !isBlocked;
        }
    }

    public static void Set(bool isOn)
    {
        using var run = Registry.CurrentUser.CreateSubKey(RunKey);
        using var approved = Registry.CurrentUser.OpenSubKey(ApprovedKey, writable: true);
        approved?.DeleteValue(Name, throwOnMissingValue: false);
        if (isOn)
        {
            run.SetValue(Name, Command);
        }
        else
        {
            run.DeleteValue(Name, throwOnMissingValue: false);
        }
    }

    /// <summary>Corrects the entry if the user moved the app to another folder.</summary>
    public static void UpdatePath()
    {
        using var run = Registry.CurrentUser.OpenSubKey(RunKey, writable: true);
        if (run?.GetValue(Name) is string command && command != Command)
        {
            run.SetValue(Name, Command);
        }
    }
}
