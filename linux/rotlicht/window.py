"""Settings window that opens from the panel icon."""

from gi.repository import Gdk, GLib, Gtk

from .curve import BRIGHTNESS_RANGE, WARMTH_RANGE, clamp
from .language import LANGUAGES, tr
from .schedule import TRANSITIONS, format_time, parse_number, parse_time

# English name, German name, Kelvin, color
PRESETS = [
    ("Day", "Tag", 6500, "#c7dbf2"),
    ("Afternoon", "Nachmittag", 4500, "#f5d18c"),
    ("Evening", "Abend", 2700, "#f09e45"),
    ("Candle", "Kerze", 1500, "#d65c24"),
    ("Red light", "Rotlicht", 500, "#991a17"),
]

CSS = f"""
.rotlicht {{ background-image: linear-gradient(to bottom, #1c1c1c, #3a2016); color: #f0f0f0; }}
.rotlicht label {{ color: #f0f0f0; }}
.rotlicht .title {{ font-size: 125%; font-weight: bold; }}
.rotlicht label.dim {{ color: #b8b4b1; }}
.rotlicht label.small {{ font-size: 85%; }}
.rotlicht separator {{ background: rgba(255, 255, 255, 0.12); min-height: 1px; }}
.rotlicht switch {{ background: rgba(255, 255, 255, 0.18); border: none; }}
.rotlicht switch:checked {{ background: #f28c38; }}
.rotlicht entry {{
    background: rgba(255, 255, 255, 0.09); color: #f0f0f0; border: none; box-shadow: none;
    min-height: 0; padding: 3px 6px; border-radius: 5px;
}}
.rotlicht entry:focus {{ background: rgba(255, 255, 255, 0.18); }}
.rotlicht combobox button {{
    background: rgba(255, 255, 255, 0.09); color: #f0f0f0; border: none; box-shadow: none;
    min-height: 0; padding: 2px 8px;
}}
.rotlicht button.link {{
    background: none; border: none; box-shadow: none; text-shadow: none;
    min-height: 0; padding: 0; font-size: 85%;
}}
.rotlicht button.link label {{ color: #f28c38; }}
.rotlicht scale {{ padding: 8px 0; margin: 0; }}
.rotlicht scale trough {{ min-height: 6px; border: none; border-radius: 3px; }}
.rotlicht scale highlight {{ background: none; border: none; }}
.rotlicht scale slider {{
    background: #ffffff; border: none; border-radius: 9px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.5);
    min-width: 26px; min-height: 18px; margin: -6px 0;
}}
.rotlicht scale.warmth trough {{
    background-image: linear-gradient(to right, {", ".join(color for *_, color in PRESETS)});
}}
.rotlicht scale.brightness trough {{ background-image: linear-gradient(to right, #595551, #ffffff); }}
.rotlicht button.preset {{
    border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 8px; box-shadow: none; min-height: 32px; padding: 0;
}}
.rotlicht button.preset.selected {{ border: 2px solid rgba(255, 255, 255, 0.9); }}
""" + "".join(
    f".rotlicht button.preset-{kelvin} {{ background: {color}; }}\n" for *_, kelvin, color in PRESETS
)


def _label(text, *classes, wrap=False):
    label = Gtk.Label(label=text, xalign=0)
    for name in classes:
        label.get_style_context().add_class(name)
    if wrap:
        label.set_line_wrap(True)
        label.set_max_width_chars(38)
    return label


def _link(text, action):
    button = Gtk.Button(label=text, halign=Gtk.Align.START)
    button.get_style_context().add_class("link")
    button.connect("clicked", lambda _: action())
    return button


def _name(widget, name):
    """Name for screen readers."""
    widget.get_accessible().set_name(name)


class ValueEntry(Gtk.Entry):
    """Text field for one value. Return or leaving the field applies the input, Escape discards it."""

    def __init__(self, name, parse, show, apply):
        super().__init__(width_chars=5, max_width_chars=5, xalign=1)
        self._parse, self._show, self._apply = parse, show, apply
        self._value = None
        _name(self, name)
        self.set_tooltip_text(tr("Type a value and press Return", "Wert eingeben und mit Return bestätigen"))
        self.connect("activate", lambda _: self._commit())
        self.connect("focus-out-event", lambda *_: self._commit())
        self.connect("key-press-event", self._on_key)
        self.connect("button-press-event", self._on_click)

    def _on_click(self, *_):
        # The first click selects the whole number, so that typing replaces it. The next one sets the cursor.
        if self.has_focus():
            return False
        self.grab_focus()
        return True

    def set_value(self, value):
        if value != self._value:
            self._value = value
            self.set_text(self._show(value))

    def _on_key(self, _, event):
        if event.keyval != Gdk.KEY_Escape:
            return False
        self.set_text(self._show(self._value))
        return True

    def _commit(self):
        # Unchanged text must not round the exact slider value.
        if self.get_text() != self._show(self._value):
            value = self._parse(self.get_text())
            if value is not None:
                self._apply(value)
            self.set_text(self._show(self._value))
        return False


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, display_filter, autostart, night_light, has_shortcut, language, set_language):
        super().__init__(application=app, title="Rotlicht", resizable=False, icon_name="rotlicht")
        self._filter = display_filter
        self._autostart = autostart
        self._night_light = night_light
        # True while `refresh` sets the widgets, so that they do not report back as user input.
        self._is_refreshing = False

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.get_style_context().add_class("rotlicht")
        # Closing only hides the window, the filter keeps running.
        self.connect("delete-event", lambda *_: self.hide() or True)
        self.connect("focus-in-event", lambda *_: self.refresh())

        self._box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, border_width=18)
        self._box.set_size_request(300, -1)
        self.add(self._box)
        self._build_filter()
        self._box.add(Gtk.Separator())
        self._build_flicker_free()
        self._box.add(Gtk.Separator())
        self._build_schedule()
        self._box.add(Gtk.Separator())
        self._autostart_switch = self._switch_row(
            self._box, tr("Start at login", "Beim Anmelden starten"), self._set_autostart
        )
        self._build_language(language, set_language)
        self._build_footer(app, has_shortcut)

        self._box.show_all()
        self.refresh()

    # Building blocks

    def _row(self, parent, title, widget, *classes):
        row = Gtk.Box(spacing=8)
        row.pack_start(_label(title, *classes), True, True, 0)
        row.pack_end(widget, False, False, 0)
        parent.add(row)

    def _switch_row(self, parent, title, action, *classes):
        switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        _name(switch, title)
        switch.connect("notify::active", self._user_input(lambda: action(switch.get_active())))
        self._row(parent, title, switch, *classes)
        return switch

    def _user_input(self, action):
        def handler(*_):
            if not self._is_refreshing:
                action()
        return handler

    def _slider(self, parent, title, unit, style, limits, apply_position, show_value, apply_value):
        entry = ValueEntry(title, parse_number, show_value, apply_value)
        field = Gtk.Box(spacing=4)
        field.add(entry)
        field.add(_label(unit, "dim"))
        self._row(parent, title, field, "dim")

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 0.001)
        scale.set_draw_value(False)
        scale.set_increments(0.01, 0.05)
        scale.get_style_context().add_class(style)
        _name(scale, title)
        scale.connect("value-changed", self._user_input(
            lambda: apply_position(limits[0] + scale.get_value() * (limits[1] - limits[0]))
        ))
        parent.add(scale)
        return entry, scale

    # Sections

    def _build_filter(self):
        self._filter_switch = self._switch_row(self._box, "Rotlicht", self._filter.set_enabled, "title")
        self._controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._box.add(self._controls)

        # Reversed limits, so that moving right makes the screen warmer.
        self._kelvin_entry, self._kelvin_scale = self._slider(
            self._controls, tr("Warmth", "Wärme"), "K", "warmth", WARMTH_RANGE[::-1],
            self._filter.set_kelvin, lambda value: f"{value:.0f}", self._filter.set_kelvin,
        )
        self._brightness_entry, self._brightness_scale = self._slider(
            self._controls, tr("Brightness", "Helligkeit"), "%", "brightness", BRIGHTNESS_RANGE,
            self._filter.set_brightness, lambda value: f"{value * 100:.0f}",
            lambda percent: self._filter.set_brightness(percent / 100),
        )

        row = Gtk.Box(spacing=8, homogeneous=True, margin_top=6)
        self._presets = {}
        for english, german, kelvin, _ in PRESETS:
            name = tr(english, german)
            button = Gtk.Button(tooltip_text=f"{name}, {kelvin} K")
            _name(button, name)
            button.get_style_context().add_class("preset")
            button.get_style_context().add_class(f"preset-{kelvin}")
            button.connect("clicked", lambda _, value=kelvin: self._filter.set_kelvin(value))
            row.add(button)
            self._presets[kelvin] = button
        self._controls.add(row)

        self._night_light_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, no_show_all=True)
        for widget in (
            _label(tr(
                "The Night Light of Cinnamon is on and interferes with the filter.",
                "Das Nachtlicht von Cinnamon ist an und stört den Filter.",
            ), "dim", "small", wrap=True),
            _link(tr("Turn off Night Light", "Nachtlicht ausschalten"), self._turn_off_night_light),
        ):
            widget.show_all()
            self._night_light_box.add(widget)
        self._box.add(self._night_light_box)

    def _build_flicker_free(self):
        self._flicker_switch = self._switch_row(self._box, "Flicker-Free", self._filter.set_flicker_free)
        if self._filter.can_control_backlight:
            hint = tr(
                "Keeps the backlight at 100% and dims with the colors only. Uses more battery.",
                "Hält die Hintergrundbeleuchtung auf 100 % und dimmt nur über die Farben. Braucht mehr Akku.",
            )
        else:
            hint = tr(
                "The backlight cannot be controlled here. "
                "Set the monitor itself to 100% and dim with Rotlicht only.",
                "Die Hintergrundbeleuchtung lässt sich hier nicht steuern. "
                "Den Monitor selbst auf 100 % stellen und nur mit Rotlicht dimmen.",
            )
        self._box.add(_label(hint, "dim", "small", wrap=True))

    def _build_schedule(self):
        self._schedule_switch = self._switch_row(
            self._box, tr("Schedule", "Zeitplan"), lambda is_on: self._filter.set_schedule(is_on=is_on)
        )
        self._schedule_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, no_show_all=True)
        self._box.add(self._schedule_box)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._evening_entry = ValueEntry(
            tr("Warmer from", "Abends wärmer ab"), parse_time, format_time,
            lambda minute: self._filter.set_schedule(evening_minute=minute),
        )
        self._morning_entry = ValueEntry(
            tr("Normal from", "Morgens normal ab"), parse_time, format_time,
            lambda minute: self._filter.set_schedule(morning_minute=minute),
        )
        self._transition = Gtk.ComboBoxText()
        _name(self._transition, tr("Transition", "Übergang"))
        for minutes in TRANSITIONS:
            text = tr(f"{minutes} min", f"{minutes} Min.") if minutes else tr("Instant", "Sofort")
            self._transition.append(str(minutes), text)
        self._transition.connect("changed", self._user_input(
            lambda: self._filter.set_schedule(transition_minutes=int(self._transition.get_active_id()))
        ))
        self._night_entry = ValueEntry(
            tr("Warmth at night in Kelvin", "Wärme nachts in Kelvin"), parse_number, lambda value: f"{value:.0f}",
            lambda kelvin: self._filter.set_schedule(night_kelvin=clamp(kelvin, WARMTH_RANGE)),
        )
        self._row(rows, tr("Warmer from", "Abends wärmer ab"), self._evening_entry, "dim")
        self._row(rows, tr("Normal from", "Morgens normal ab"), self._morning_entry, "dim")
        self._row(rows, tr("Transition", "Übergang"), self._transition, "dim")
        self._row(rows, tr("Warmth at night (K)", "Wärme nachts (K)"), self._night_entry, "dim")
        rows.show_all()
        self._schedule_box.add(rows)

        self._manual_box = Gtk.Box(spacing=8)
        self._manual_label = _label("", "dim", "small")
        self._manual_label.show()
        link = _link(tr("Back to schedule", "Zurück zum Plan"), self._filter.resume_schedule)
        link.show_all()
        self._manual_box.pack_start(self._manual_label, True, True, 0)
        self._manual_box.pack_end(link, False, False, 0)
        self._schedule_box.add(self._manual_box)

    def _build_language(self, language, set_language):
        box = Gtk.ComboBoxText()
        _name(box, tr("Language", "Sprache"))
        for code, name in [("system", "System"), *LANGUAGES.items()]:
            box.append(code, name)
        box.set_active_id(language if language in LANGUAGES else "system")

        def choose(_):
            code = box.get_active_id()
            # Replaces this window, so the event has to end first.
            GLib.idle_add(set_language, code if code in LANGUAGES else None)

        box.connect("changed", choose)
        self._row(self._box, tr("Language", "Sprache"), box)

    def _build_footer(self, app, has_shortcut):
        row = Gtk.Box(spacing=8)
        text = tr("Turn off now: Ctrl + Alt + Super + 0", "Sofort aus: Strg + Alt + Super + 0") if has_shortcut else ""
        row.pack_start(_label(text, "dim", "small"), True, True, 0)
        row.pack_end(_link(tr("Quit", "Beenden"), app.quit), False, False, 0)
        self._box.add(row)

    # State

    def refresh(self):
        """Shows the current state in all widgets."""
        state, schedule = self._filter, self._filter.schedule
        self._is_refreshing = True
        try:
            self._filter_switch.set_active(state.is_enabled)
            self._controls.set_sensitive(state.is_enabled)
            self._controls.set_opacity(1 if state.is_enabled else 0.45)
            self._kelvin_entry.set_value(state.kelvin)
            self._kelvin_scale.set_value(_position(state.kelvin, WARMTH_RANGE[::-1]))
            self._brightness_entry.set_value(state.brightness)
            self._brightness_scale.set_value(_position(state.brightness, BRIGHTNESS_RANGE))
            for kelvin, button in self._presets.items():
                context = button.get_style_context()
                is_selected = abs(state.kelvin - kelvin) < 1
                (context.add_class if is_selected else context.remove_class)("selected")

            self._flicker_switch.set_active(state.is_flicker_free)
            self._flicker_switch.set_sensitive(state.is_enabled and state.can_control_backlight)

            self._schedule_switch.set_active(schedule.is_on)
            self._schedule_box.set_visible(schedule.is_on)
            self._evening_entry.set_value(schedule.evening_minute)
            self._morning_entry.set_value(schedule.morning_minute)
            self._transition.set_active_id(str(schedule.transition_minutes))
            self._night_entry.set_value(schedule.night_kelvin)
            self._manual_box.set_visible(state.manual_until is not None)
            if state.manual_until is not None:
                until = f"{state.manual_until:%H:%M}"
                self._manual_label.set_text(tr(f"Set by hand until {until}", f"Von Hand eingestellt bis {until}"))

            self._autostart_switch.set_active(self._autostart.is_on())
            self._night_light_box.set_visible(state.is_enabled and self._night_light.is_on())
        finally:
            self._is_refreshing = False

    def _set_autostart(self, is_on):
        self._autostart.set(is_on)
        self.refresh()

    def _turn_off_night_light(self):
        self._night_light.turn_off()
        self.refresh()


def _position(value, limits):
    return (value - limits[0]) / (limits[1] - limits[0])
