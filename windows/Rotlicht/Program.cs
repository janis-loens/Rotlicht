using System;
using System.Drawing;
using System.Reflection;
using System.Threading;
using System.Windows;
using System.Windows.Threading;
using Forms = System.Windows.Forms;

namespace Rotlicht;

internal static class Program
{
    [STAThread]
    private static int Main(string[] arguments)
    {
        if (Array.IndexOf(arguments, "--check") >= 0)
        {
            return Check.Run();
        }

        using var showRequest = new EventWaitHandle(false, EventResetMode.AutoReset, @"Local\Rotlicht.Show", out var isFirst);
        if (!isFirst)
        {
            // The app already runs, so let that one open its panel.
            showRequest.Set();
            return 0;
        }
        return Run(showRequest, startsHidden: Array.IndexOf(arguments, "--hidden") >= 0);
    }

    private static int Run(EventWaitHandle showRequest, bool startsHidden)
    {
        var app = new Application { ShutdownMode = ShutdownMode.OnExplicitShutdown };
        using var screen = new MagnifierScreen();
        var filter = new DisplayFilter(screen, new WmiBacklight(), new SettingsFile(SettingsFile.DefaultPath));
        using var hotKey = new PanicHotKey(() => filter.SetEnabled(false));
        Autostart.UpdatePath();

        Panel? panel = null;
        void Quit()
        {
            panel!.IsQuitting = true;
            app.Shutdown();
        }
        panel = new Panel(filter, hotKey.IsRegistered, Quit);
        using var tray = new Tray(filter, panel, Quit);

        var timer = new DispatcherTimer(TimeSpan.FromSeconds(2), DispatcherPriority.Background, (_, _) => filter.Check(), app.Dispatcher);
        var wait = ThreadPool.RegisterWaitForSingleObject(
            showRequest, (_, _) => app.Dispatcher.BeginInvoke(panel.ShowPanel), null, Timeout.Infinite, executeOnlyOnce: false);

        app.Startup += (_, _) =>
        {
            filter.Start();
            if (!startsHidden)
            {
                panel.ShowPanel();
            }
        };
        // Also runs at sign-out and shutdown.
        app.Exit += (_, _) =>
        {
            timer.Stop();
            filter.Stop();
        };
        app.SessionEnding += (_, _) => panel.IsQuitting = true;

        var result = app.Run();
        wait.Unregister(null);
        return result;
    }
}

/// <summary>Icon in the notification area.</summary>
internal sealed class Tray : IDisposable
{
    private readonly DisplayFilter filter;
    private readonly Icon on = LoadIcon("on.ico");
    private readonly Icon off = LoadIcon("off.ico");
    private readonly Forms.NotifyIcon icon;
    private readonly Forms.ToolStripItem settings, toggle, exit;

    public Tray(DisplayFilter filter, Panel panel, Action quit)
    {
        this.filter = filter;
        var menu = new Forms.ContextMenuStrip();
        settings = menu.Items.Add("", null, (_, _) => panel.ShowPanel());
        toggle = menu.Items.Add("", null, (_, _) => filter.SetEnabled(!filter.IsEnabled));
        exit = menu.Items.Add("", null, (_, _) => quit());

        icon = new Forms.NotifyIcon { ContextMenuStrip = menu };
        icon.MouseClick += (_, e) =>
        {
            if (e.Button == Forms.MouseButtons.Left)
            {
                panel.Toggle();
            }
        };
        filter.Changed += Refresh;
        filter.LanguageChanged += ShowTexts;
        ShowTexts();
        icon.Visible = true;
    }

    public void Dispose()
    {
        icon.Visible = false;
        icon.Dispose();
        on.Dispose();
        off.Dispose();
    }

    private void ShowTexts()
    {
        settings.Text = Texts.Get("Settings");
        toggle.Text = Texts.Get("Toggle");
        exit.Text = Texts.Get("Quit");
        Refresh();
    }

    private void Refresh()
    {
        icon.Icon = filter.IsEnabled ? on : off;
        icon.Text = filter.IsEnabled ? $"Rotlicht: {filter.Kelvin:0} K" : $"Rotlicht: {Texts.Get("Off")}";
    }

    private static Icon LoadIcon(string name)
    {
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
        return new Icon(stream!, Forms.SystemInformation.SmallIconSize);
    }
}
