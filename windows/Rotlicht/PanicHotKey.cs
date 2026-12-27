using System;
using System.Runtime.InteropServices;
using System.Windows.Interop;

namespace Rotlicht;

/// <summary>Global shortcut Ctrl + Alt + Win + 0 that turns the filter off.</summary>
internal sealed class PanicHotKey : IDisposable
{
    private const int Id = 1;
    private const int HotKeyMessage = 0x0312;
    private const uint AltControlWinNoRepeat = 0x0001 | 0x0002 | 0x0008 | 0x4000;
    private const uint KeyZero = 0x30;
    private static readonly IntPtr MessageOnlyParent = new(-3);

    private readonly HwndSource window = new(new HwndSourceParameters("Rotlicht") { ParentWindow = MessageOnlyParent });

    public PanicHotKey(Action pressed)
    {
        window.AddHook((IntPtr _, int message, IntPtr id, IntPtr _, ref bool handled) =>
        {
            if (message == HotKeyMessage && id.ToInt32() == Id)
            {
                handled = true;
                pressed();
            }
            return IntPtr.Zero;
        });
        IsRegistered = RegisterHotKey(window.Handle, Id, AltControlWinNoRepeat, KeyZero);
    }

    /// <summary>False if another app already uses the shortcut.</summary>
    public bool IsRegistered { get; }

    public void Dispose()
    {
        UnregisterHotKey(window.Handle, Id);
        window.Dispose();
    }

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool RegisterHotKey(IntPtr window, int id, uint modifiers, uint key);

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool UnregisterHotKey(IntPtr window, int id);
}
