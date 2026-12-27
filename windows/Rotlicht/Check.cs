using System;
using System.Runtime.InteropServices;
using System.Threading;

namespace Rotlicht;

/// <summary>
/// Sets a few filters, reads them back and restores the normal picture.
/// This only proves that Windows stored the values. Whether the picture changes has to be seen.
/// </summary>
internal static class Check
{
    private const int ParentProcess = -1;

    public static int Run()
    {
        // A windowed app has no console of its own.
        AttachConsole(ParentProcess);
        var passed = true;
        void Report(bool isOk, string text)
        {
            passed &= isOk;
            Console.WriteLine($"{(isOk ? "ok  " : "FAIL")} {text}");
        }

        using (var screen = new MagnifierScreen())
        {
            foreach (var (kelvin, brightness) in new[] { (2700, 1.0), (500, 1.0), (500, 0.1), (6500, 0.1) })
            {
                var gains = FilterCurve.Gains(kelvin, brightness);
                var isAccepted = screen.Apply(gains);
                Thread.Sleep(1000);
                Report(isAccepted && screen.Shows(gains), $"{kelvin} K, {brightness * 100:0} %");
            }
            Report(screen.Apply(ChannelGains.None) && screen.Shows(ChannelGains.None), "restore");
        }

        var backlight = new WmiBacklight();
        if (backlight.Level is not { } level)
        {
            Console.WriteLine("no backlight, Flicker-Free is not available");
        }
        else
        {
            var isRaised = backlight.Set(1);
            Thread.Sleep(1000);
            isRaised &= backlight.Level > 0.98;
            Report(backlight.Set(level) && isRaised, $"backlight, was {level * 100:0} %");
        }
        return passed ? 0 : 1;
    }

    [DllImport("kernel32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool AttachConsole(int process);
}
