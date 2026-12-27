using System;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;

namespace Rotlicht;

/// <summary>Settings panel that opens above the tray icon. The layout is in Panel.xaml.</summary>
internal sealed class Panel : Window
{
    private readonly DisplayFilter filter;
    private readonly FrameworkElement root;
    private readonly ValueField kelvinField, brightnessField, eveningField, morningField, nightField;

    /// <summary>True while Refresh sets the controls, so that they do not report back as user input.</summary>
    private bool isRefreshing;

    public Panel(DisplayFilter filter, bool hasHotKey, Action quit)
    {
        this.filter = filter;
        using (var layout = Assembly.GetExecutingAssembly().GetManifestResourceStream("Panel.xaml"))
        {
            root = (FrameworkElement)XamlReader.Load(layout);
        }

        Title = "Rotlicht";
        Content = root;
        SizeToContent = SizeToContent.WidthAndHeight;
        WindowStyle = WindowStyle.None;
        ResizeMode = ResizeMode.NoResize;
        AllowsTransparency = true;
        Background = Brushes.Transparent;
        ShowInTaskbar = false;
        Topmost = true;
        UseLayoutRounding = true;

        OnSwitch("FilterSwitch", filter.SetEnabled);
        OnSwitch("FlickerFreeSwitch", filter.SetFlickerFree);
        OnSwitch("ScheduleSwitch", isOn => filter.SetSchedule(filter.Schedule with { IsOn = isOn }));
        OnSwitch("AutostartSwitch", Autostart.Set);

        // Reversed, so that moving right makes the screen warmer.
        OnSlider("WarmthSlider", position =>
            filter.SetKelvin(FilterCurve.MaxKelvin - position * (FilterCurve.MaxKelvin - FilterCurve.MinKelvin)));
        OnSlider("BrightnessSlider", position =>
            filter.SetBrightness(FilterCurve.MinBrightness + position * (FilterCurve.MaxBrightness - FilterCurve.MinBrightness)));

        kelvinField = new(Find<TextBox>("KelvinBox"), Input.ParseNumber, Whole, filter.SetKelvin);
        brightnessField = new(Find<TextBox>("BrightnessBox"), Input.ParseNumber, Whole,
            percent => filter.SetBrightness(percent / 100));
        eveningField = new(Find<TextBox>("EveningBox"), Input.ParseTime, Input.FormatTime,
            minute => filter.SetSchedule(filter.Schedule with { EveningMinute = (int)minute }));
        morningField = new(Find<TextBox>("MorningBox"), Input.ParseTime, Input.FormatTime,
            minute => filter.SetSchedule(filter.Schedule with { MorningMinute = (int)minute }));
        nightField = new(Find<TextBox>("NightBox"), Input.ParseNumber, Whole,
            kelvin => filter.SetSchedule(filter.Schedule with { NightKelvin = FilterCurve.ClampKelvin(kelvin) }));

        foreach (var button in PresetButtons)
        {
            button.Click += (_, _) => filter.SetKelvin(KelvinOf(button));
        }

        var transitions = Find<ComboBox>("TransitionBox");
        transitions.SelectionChanged += (_, _) =>
        {
            if (!isRefreshing && transitions.SelectedIndex >= 0)
            {
                var minutes = Schedule.Transitions[transitions.SelectedIndex];
                filter.SetSchedule(filter.Schedule with { TransitionMinutes = minutes });
            }
        };

        Find<Button>("ResumeButton").Click += (_, _) => filter.ResumeSchedule();
        Find<Button>("QuitButton").Click += (_, _) => quit();
        Find<TextBlock>("HotKeyHint").Visibility = Shown(hasHotKey);

        var languages = Find<ComboBox>("LanguageBox");
        languages.ItemsSource = new[] { "System" }.Concat(Texts.Languages.Select(language => language.Name));
        languages.SelectedIndex = Array.FindIndex(Texts.Languages, language => language.Code == filter.Language) + 1;
        languages.SelectionChanged += (_, _) =>
            filter.SetLanguage(languages.SelectedIndex > 0 ? Texts.Languages[languages.SelectedIndex - 1].Code : null);

        filter.Changed += Refresh;
        filter.LanguageChanged += ShowTexts;
        Deactivated += (_, _) => HidePanel();
        PreviewKeyDown += (_, e) =>
        {
            // In a text field, Escape discards the input instead.
            if (e.Key == Key.Escape && e.OriginalSource is not TextBox)
            {
                HidePanel();
            }
        };
        // The schedule rows change the height, the lower edge stays above the taskbar.
        SizeChanged += (_, _) => MoveToCorner();
        // Alt + F4 only hides the panel, the filter keeps running.
        Closing += (_, e) =>
        {
            if (!Application.Current.Dispatcher.HasShutdownStarted && !IsQuitting)
            {
                e.Cancel = true;
                HidePanel();
            }
        };
        ShowTexts();
    }

    public bool IsQuitting { get; set; }

    private DateTime hiddenAt = DateTime.MinValue;

    private System.Collections.Generic.IEnumerable<Button> PresetButtons =>
        Find<System.Windows.Controls.Primitives.UniformGrid>("Presets").Children.Cast<Button>();

    public void Toggle()
    {
        // A click on the tray icon takes the focus first, which already hid the panel.
        if (IsVisible || DateTime.UtcNow - hiddenAt < TimeSpan.FromMilliseconds(300))
        {
            HidePanel();
        }
        else
        {
            ShowPanel();
        }
    }

    public void ShowPanel()
    {
        Refresh();
        Show();
        MoveToCorner();
        Activate();
    }

    private void HidePanel()
    {
        if (IsVisible)
        {
            // Applies a number that is still being typed.
            Keyboard.ClearFocus();
            hiddenAt = DateTime.UtcNow;
            Hide();
        }
    }

    private void MoveToCorner()
    {
        var area = SystemParameters.WorkArea;
        Left = area.Right - ActualWidth - 12;
        Top = Math.Max(area.Top, area.Bottom - ActualHeight - 12);
    }

    /// <summary>Shows all texts in the current language.</summary>
    private void ShowTexts()
    {
        isRefreshing = true;
        foreach (var name in Texts.All.Keys)
        {
            root.Resources[name] = Texts.Get(name);
        }
        foreach (var button in PresetButtons)
        {
            button.ToolTip = $"{AutomationProperties.GetName(button)}, {KelvinOf(button):0} K";
        }
        Find<ComboBox>("TransitionBox").ItemsSource = Schedule.Transitions
            .Select(minutes => minutes == 0 ? Texts.Get("Instant") : Texts.Get("Minutes", minutes)).ToArray();
        Find<TextBlock>("FlickerFreeHint").Text =
            Texts.Get(filter.CanControlBacklight ? "FlickerFreeHint" : "NoBacklightHint");
        Refresh();
    }

    /// <summary>Shows the current state in all controls.</summary>
    private void Refresh()
    {
        isRefreshing = true;
        try
        {
            Find<CheckBox>("FilterSwitch").IsChecked = filter.IsEnabled;
            Find<TextBlock>("ErrorText").Visibility = Shown(filter.IsEnabled && !filter.IsWorking);
            var controls = Find<StackPanel>("Controls");
            controls.IsEnabled = filter.IsEnabled;
            controls.Opacity = filter.IsEnabled ? 1 : 0.45;

            kelvinField.Show(filter.Kelvin);
            brightnessField.Show(filter.Brightness * 100);
            Find<Slider>("WarmthSlider").Value =
                (FilterCurve.MaxKelvin - filter.Kelvin) / (FilterCurve.MaxKelvin - FilterCurve.MinKelvin);
            Find<Slider>("BrightnessSlider").Value =
                (filter.Brightness - FilterCurve.MinBrightness) / (FilterCurve.MaxBrightness - FilterCurve.MinBrightness);
            foreach (var button in PresetButtons)
            {
                button.Tag = Math.Abs(filter.Kelvin - KelvinOf(button)) < 1 ? "selected" : null;
            }

            var flickerFree = Find<CheckBox>("FlickerFreeSwitch");
            flickerFree.IsChecked = filter.IsFlickerFree;
            flickerFree.IsEnabled = filter.IsEnabled && filter.CanControlBacklight;

            var schedule = filter.Schedule;
            Find<CheckBox>("ScheduleSwitch").IsChecked = schedule.IsOn;
            Find<StackPanel>("ScheduleRows").Visibility = Shown(schedule.IsOn);
            eveningField.Show(schedule.EveningMinute);
            morningField.Show(schedule.MorningMinute);
            nightField.Show(schedule.NightKelvin);
            Find<ComboBox>("TransitionBox").SelectedIndex = Array.IndexOf(Schedule.Transitions, schedule.TransitionMinutes);
            Find<Grid>("ManualRow").Visibility = Shown(filter.ManualUntil != null);
            Find<TextBlock>("ManualText").Text = Texts.Get("ManualUntil", filter.ManualUntil);

            Find<CheckBox>("AutostartSwitch").IsChecked = Autostart.IsOn;
        }
        finally
        {
            isRefreshing = false;
        }
    }

    private T Find<T>(string name) where T : class => (T)root.FindName(name);

    private void OnSwitch(string name, Action<bool> changed)
    {
        var control = Find<CheckBox>(name);
        control.Click += (_, _) =>
        {
            changed(control.IsChecked == true);
            Refresh();
        };
    }

    private void OnSlider(string name, Action<double> changed) =>
        Find<Slider>(name).ValueChanged += (_, e) =>
        {
            if (!isRefreshing)
            {
                changed(e.NewValue);
            }
        };

    private static double KelvinOf(Button preset) =>
        double.Parse((string)preset.CommandParameter, CultureInfo.InvariantCulture);

    private static Visibility Shown(bool isShown) => isShown ? Visibility.Visible : Visibility.Collapsed;

    private static string Whole(double value) => value.ToString("0", CultureInfo.InvariantCulture);
}

/// <summary>Text field for one value. Enter or leaving the field applies the input, Escape discards it.</summary>
internal sealed class ValueField
{
    private readonly TextBox box;
    private readonly Func<string, double?> parse;
    private readonly Func<double, string> format;
    private readonly Action<double> apply;
    private double shown = double.NaN;

    public ValueField(TextBox box, Func<string, double?> parse, Func<double, string> format, Action<double> apply)
    {
        (this.box, this.parse, this.format, this.apply) = (box, parse, format, apply);
        box.LostKeyboardFocus += (_, _) => Commit();
        box.GotKeyboardFocus += (_, _) => box.SelectAll();
        box.PreviewMouseLeftButtonDown += (_, e) =>
        {
            // The first click selects the whole number, so that typing replaces it. The next one sets the cursor.
            if (!box.IsKeyboardFocusWithin)
            {
                box.Focus();
                e.Handled = true;
            }
        };
        box.KeyDown += (_, e) =>
        {
            if (e.Key == Key.Enter)
            {
                Commit();
            }
            else if (e.Key == Key.Escape)
            {
                box.Text = format(shown);
            }
        };
    }

    public void Show(double value)
    {
        // Keeps the text while the user types, unless the value really changed.
        if (value != shown)
        {
            shown = value;
            box.Text = format(value);
        }
    }

    private void Commit()
    {
        // Unchanged text must not round the exact slider value.
        if (box.Text == format(shown))
        {
            return;
        }
        if (parse(box.Text) is { } value)
        {
            apply(value);
        }
        box.Text = format(shown);
    }
}
