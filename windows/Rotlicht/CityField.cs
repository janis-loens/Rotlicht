using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

namespace Rotlicht;

/// <summary>Text field that finds a city while typing. An empty field takes the city of the time zone.</summary>
internal sealed class CityField
{
    private readonly TextBox box;
    private readonly TextBlock placeholder;
    private readonly StackPanel suggestions;
    private readonly Action<Place?> apply;
    private string shown = "";

    public CityField(TextBox box, TextBlock placeholder, StackPanel suggestions, Action<Place?> apply)
    {
        (this.box, this.placeholder, this.suggestions, this.apply) = (box, placeholder, suggestions, apply);
        box.TextChanged += (_, _) => Search();
        box.KeyDown += (_, e) =>
        {
            if (e.Key == Key.Enter)
            {
                Commit();
            }
            else if (e.Key == Key.Escape)
            {
                Reset();
            }
        };
    }

    /// <summary>The city of the time zone only appears as a hint in the empty field.</summary>
    public void Show(Place? place, bool isChosen)
    {
        placeholder.Text = place?.Name ?? Texts.Get("Search");
        var name = isChosen ? place?.Name ?? "" : "";
        // Keeps the text while the user types, unless the city really changed.
        if (name != shown)
        {
            shown = name;
            Reset();
        }
    }

    /// <summary>Discards what was typed.</summary>
    public void Reset()
    {
        box.Text = shown;
        Search();
    }

    private void Search()
    {
        placeholder.Visibility = box.Text == "" ? Visibility.Visible : Visibility.Collapsed;
        suggestions.Children.Clear();
        if (box.Text == shown)
        {
            return;
        }
        foreach (var place in Places.Search(box.Text))
        {
            var button = new Button
            {
                Content = place.Label,
                Style = (Style)suggestions.FindResource("Link"),
                Margin = new Thickness(0, 4, 6, 0),
            };
            button.Click += (_, _) => Choose(place);
            suggestions.Children.Add(button);
        }
    }

    private void Commit()
    {
        if (string.IsNullOrWhiteSpace(box.Text))
        {
            Choose(null);
        }
        else if (box.Text != shown && Places.Search(box.Text, 1).FirstOrDefault() is { } place)
        {
            Choose(place);
        }
    }

    private void Choose(Place? place)
    {
        shown = place?.Name ?? "";
        Reset();
        apply(place);
    }
}
