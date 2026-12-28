"""Settings window that opens from the panel icon."""

from datetime import date

from gi.repository import Gdk, GLib, Gtk

from .clock import TIME_FORMATS, format_time, parse_time
from .curve import BRIGHTNESS_RANGE, WARMTH_RANGE, clamp
from .language import LANGUAGES, tr
from .places import search
from .schedule import TRANSITIONS, parse_number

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
.rotlicht label.info {{
    border: 1px solid #b8b4b1; border-radius: 9px; color: #b8b4b1; font-size: 75%; font-weight: bold;
    min-width: 14px; min-height: 14px;
}}
.rotlicht button.arrow {{
    background: none; border: none; box-shadow: none; min-height: 0; padding: 2px; margin-bottom: -6px;
    color: #b8b4b1;
}}
.rotlicht button.arrow:hover {{ color: #f0f0f0; }}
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

    def __init__(self, name, parse, show, apply, width=5):
        super().__init__(width_chars=width, max_width_chars=width, xalign=1)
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


class PlaceEntry(Gtk.Entry):
    """Text field that finds a city while typing. An empty field takes the city of the time zone."""

    def __init__(self, apply):
        super().__init__(width_chars=16, max_width_chars=16, xalign=1)
        self._apply = apply
        self._name = ""
        _name(self, tr("City", "Stadt"))
        self.set_tooltip_text(tr("Type a city and press Return", "Stadt eintippen und mit Return bestätigen"))
        self._found = Gtk.ListStore(str, str)
        completion = Gtk.EntryCompletion(model=self._found, popup_set_width=False)
        # Only this call also adds the visible text, the property does not.
        completion.set_text_column(0)
        # The list holds only what `search` found, so everything in it matches.
        completion.set_match_func(lambda *_: True)
        completion.connect("match-selected", self._on_selected)
        self.set_completion(completion)
        self.connect("changed", self._on_changed)
        self.connect("activate", self._on_activate)
        self.connect("key-press-event", self._on_key)

    def set_place(self, place, is_chosen):
        """The city of the time zone only appears as a hint in the empty field."""
        name = place.name if place and is_chosen else ""
        self.set_placeholder_text(place.name if place else tr("Search", "Suchen"))
        # Keeps the text while the user types, unless the city really changed.
        if name != self._name:
            self._name = name
            self.set_text(name)

    def reset(self):
        """Discards what was typed. The list of suggestions takes the focus, so losing it must not do this."""
        self.set_text(self._name)

    def _on_changed(self, _):
        self._found.clear()
        if self.get_text() != self._name:
            for place in search(self.get_text()):
                self._found.append([place.label, place.line])

    def _on_selected(self, _, model, row):
        self._choose(model[row][1])
        return True

    def _on_activate(self, _):
        if not self.get_text().strip():
            self._choose(None)
        elif len(self._found):
            self._choose(self._found[0][1])

    def _on_key(self, _, event):
        if event.keyval != Gdk.KEY_Escape:
            return False
        self.reset()
        return True

    def _choose(self, line):
        # Shows the name that `set_place` sets, even if it is the same as before.
        self._name = None
        self._apply(line)


def _sun_text(schedule):
    """Today's times."""
    minutes = schedule.sun_minutes(date.today())
    if minutes:
        evening, morning = (format_time(minute) for minute in minutes)
        text = tr(f"Today: sunset {evening}, sunrise {morning}.", f"Heute: Untergang {evening}, Aufgang {morning}.")
    else:
        evening, morning = format_time(schedule.evening_minute), format_time(schedule.morning_minute)
        text = tr(
            f"No sunset known for today, so {evening} and {morning} apply.",
            f"Für heute ist kein Sonnenuntergang bekannt, es gelten {evening} und {morning}.",
        )
    return text


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, display_filter, autostart, night_light, has_shortcut, preferences, set_preference):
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
        # Scrolls only if the screen is too low for all settings.
        self._scroller = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_width=True, propagate_natural_height=True,
        )
        self._scroller.add(self._box)
        self.add(self._scroller)
        self._build_filter()
        # Everything that is rarely changed. Hidden until the arrow is clicked.
        self._settings_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._box.add(self._settings_box)
        self._settings_box.add(Gtk.Separator())
        self._build_flicker_free()
        self._settings_box.add(Gtk.Separator())
        self._build_schedule()
        self._settings_box.add(Gtk.Separator())
        self._autostart_switch = self._switch_row(
            self._settings_box, tr("Start at login", "Beim Anmelden starten"), self._set_autostart
        )
        for key, title, options in [
            ("language", tr("Language", "Sprache"), LANGUAGES),
            ("timeFormat", tr("Time format", "Uhrzeitformat"), TIME_FORMATS),
        ]:
            self._build_choice(
                self._settings_box, title, options, preferences[key],
                lambda choice, key=key: set_preference(key, choice),
            )
        self._build_footer(app, has_shortcut)

        self._build_arrow()

        self._scroller.show_all()
        self._settings_box.set_no_show_all(True)
        self.set_expanded(False)
        # The window always opens small.
        self.connect("hide", self._on_hide)
        self.connect("size-allocate", lambda *_: self._keep_on_screen())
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
                "The Night Light of the system is on and interferes with the filter.",
                "Das Nachtlicht des Systems ist an und stört den Filter.",
            ), "dim", "small", wrap=True),
            _link(tr("Turn off Night Light", "Nachtlicht ausschalten"), self._turn_off_night_light),
        ):
            widget.show_all()
            self._night_light_box.add(widget)
        self._box.add(self._night_light_box)
        self._no_ramps_label = _label(tr(
            "This screen does not accept filters. This is common in virtual machines.",
            "Dieser Bildschirm nimmt keine Filter an. Das ist bei virtuellen Maschinen üblich.",
        ), "dim", "small", wrap=True)
        self._no_ramps_label.set_no_show_all(True)
        self._box.add(self._no_ramps_label)

    def _build_flicker_free(self):
        self._flicker_switch = self._switch_row(self._settings_box, "Flicker-Free", self._filter.set_flicker_free)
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
        self._settings_box.add(_label(hint, "dim", "small", wrap=True))

    def _build_schedule(self):
        self._schedule_switch = self._switch_row(
            self._settings_box, tr("Schedule", "Zeitplan"), lambda is_on: self._filter.set_schedule(is_on=is_on)
        )
        self._schedule_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, no_show_all=True)
        self._settings_box.add(self._schedule_box)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._times = Gtk.ComboBoxText()
        _name(self._times, tr("Times", "Zeiten"))
        self._times.append("fixed", tr("Fixed", "Fest"))
        self._times.append("sun", tr("Sunset to sunrise", "Sonnenuntergang"))
        self._times.connect("changed", self._user_input(
            lambda: self._filter.set_schedule(follows_sun=self._times.get_active_id() == "sun")
        ))
        self._row(rows, tr("Times", "Zeiten"), self._times, "dim")

        self._place_entry = PlaceEntry(lambda place: self._filter.set_schedule(place=place))
        self._sun_label = _label("", "dim", "small", wrap=True)
        self._sun_rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        # Drawn here, because the information icon of some themes is a light bulb.
        info = Gtk.Label(label="i", valign=Gtk.Align.CENTER)
        info.get_style_context().add_class("info")
        info.set_tooltip_text(tr(
            "Optional. With the nearest larger city, sunset and sunrise are more accurate. "
            "Without it, they are estimated from your time zone.",
            "Freiwillig. Mit der nächsten größeren Stadt sind Sonnenuntergang und Sonnenaufgang genauer. "
            "Ohne Angabe werden sie aus deiner Zeitzone geschätzt.",
        ))
        row = Gtk.Box(spacing=6)
        row.add(_label(tr("City", "Stadt"), "dim"))
        row.add(info)
        row.pack_end(self._place_entry, False, False, 0)
        self._sun_rows.add(row)
        self._sun_rows.add(self._sun_label)
        self._sun_rows.show_all()
        self._sun_rows.set_no_show_all(True)
        rows.add(self._sun_rows)

        self._evening_entry = ValueEntry(
            tr("Warmer from", "Wärmer ab"), parse_time, format_time,
            lambda minute: self._filter.set_schedule(evening_minute=minute), width=8,
        )
        self._morning_entry = ValueEntry(
            tr("Normal from", "Normal ab"), parse_time, format_time,
            lambda minute: self._filter.set_schedule(morning_minute=minute), width=8,
        )
        self._transition = Gtk.ComboBoxText()
        _name(self._transition, tr("Transition", "Übergang"))
        for minutes in TRANSITIONS:
            text = tr(f"{minutes} min", f"{minutes} Min.") if minutes else tr("Instant", "Sofort")
            self._transition.append(str(minutes), text)
        self._transition.connect("changed", self._user_input(
            lambda: self._filter.set_schedule(transition_minutes=int(self._transition.get_active_id()))
        ))
        self._day_entry = ValueEntry(
            tr("Warmth by day in Kelvin", "Wärme tagsüber in Kelvin"), parse_number, lambda value: f"{value:.0f}",
            lambda kelvin: self._filter.set_schedule(day_kelvin=clamp(kelvin, WARMTH_RANGE)),
        )
        self._night_entry = ValueEntry(
            tr("Warmth at night in Kelvin", "Wärme nachts in Kelvin"), parse_number, lambda value: f"{value:.0f}",
            lambda kelvin: self._filter.set_schedule(night_kelvin=clamp(kelvin, WARMTH_RANGE)),
        )
        self._fixed_rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._row(self._fixed_rows, tr("Warmer from", "Wärmer ab"), self._evening_entry, "dim")
        self._row(self._fixed_rows, tr("Normal from", "Normal ab"), self._morning_entry, "dim")
        self._fixed_rows.show_all()
        self._fixed_rows.set_no_show_all(True)
        rows.add(self._fixed_rows)
        self._row(rows, tr("Transition", "Übergang"), self._transition, "dim")
        self._row(rows, tr("Warmth by day (K)", "Wärme tagsüber (K)"), self._day_entry, "dim")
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

    def _build_choice(self, parent, title, options, current, apply):
        """Menu with all options and "System", which is stored as None."""
        box = Gtk.ComboBoxText()
        _name(box, title)
        for code, name in [("system", "System"), *options.items()]:
            box.append(code, name)
        box.set_active_id(current if current in options else "system")

        def choose(_):
            code = box.get_active_id()
            # Replaces this window, so the event has to end first.
            GLib.idle_add(apply, code if code in options else None)

        box.connect("changed", choose)
        self._row(parent, title, box)

    def _build_footer(self, app, has_shortcut):
        row = Gtk.Box(spacing=8)
        text = tr("Turn off now: Ctrl + Alt + Super + 0", "Sofort aus: Strg + Alt + Super + 0") if has_shortcut else ""
        row.pack_start(_label(text, "dim", "small"), True, True, 0)
        row.pack_end(_link(tr("Quit", "Beenden"), app.quit), False, False, 0)
        self._settings_box.add(row)

    def _build_arrow(self):
        self._arrow = Gtk.Image()
        self._arrow_button = Gtk.Button(image=self._arrow, always_show_image=True)
        self._arrow_button.get_style_context().add_class("arrow")
        self._arrow_button.connect("clicked", lambda _: self.set_expanded(not self.is_expanded))
        self._box.add(self._arrow_button)

    # State

    def _on_hide(self, _):
        self._place_entry.reset()
        self.set_expanded(False)

    def set_expanded(self, is_expanded):
        self.is_expanded = is_expanded
        surface = self.get_window()
        if surface is not None:
            area = self.get_display().get_monitor_at_window(surface).get_workarea()
            title_bar = surface.get_frame_extents().height - self.get_allocated_height()
            self._scroller.set_max_content_height(area.height - title_bar)
        self._settings_box.set_visible(is_expanded)
        self._arrow.set_from_icon_name("pan-up-symbolic" if is_expanded else "pan-down-symbolic", Gtk.IconSize.BUTTON)
        text = (
            tr("Hide settings", "Einstellungen ausblenden") if is_expanded
            else tr("Show settings", "Einstellungen anzeigen")
        )
        self._arrow_button.set_tooltip_text(text)
        _name(self._arrow_button, text)

    def _keep_on_screen(self):
        """Moves the window up if it grew over the lower edge. Wayland takes care of this on its own."""
        surface = self.get_window()
        if surface is None or not self.get_visible():
            return
        area = self.get_display().get_monitor_at_window(surface).get_workarea()
        frame = surface.get_frame_extents()
        x, y = self.get_position()
        overlap = frame.y + frame.height - (area.y + area.height)
        if overlap > 0 and frame.y > area.y:
            self.move(x, max(area.y, y - overlap))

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
            self._times.set_active_id("sun" if schedule.follows_sun else "fixed")
            self._fixed_rows.set_visible(not schedule.follows_sun)
            self._sun_rows.set_visible(schedule.follows_sun)
            if schedule.follows_sun:
                self._place_entry.set_place(schedule.used_place(), schedule.place is not None)
                self._sun_label.set_text(_sun_text(schedule))
            self._evening_entry.set_value(schedule.evening_minute)
            self._morning_entry.set_value(schedule.morning_minute)
            self._transition.set_active_id(str(schedule.transition_minutes))
            self._day_entry.set_value(schedule.day_kelvin)
            self._night_entry.set_value(schedule.night_kelvin)
            self._manual_box.set_visible(state.manual_until is not None)
            if state.manual_until is not None:
                until = format_time(state.manual_until.hour * 60 + state.manual_until.minute)
                self._manual_label.set_text(tr(f"Set by hand until {until}", f"Von Hand eingestellt bis {until}"))

            self._autostart_switch.set_active(self._autostart.is_on())
            self._night_light_box.set_visible(state.is_enabled and self._night_light.is_on())
            self._no_ramps_label.set_visible(state.is_enabled and not state.has_ramps)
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
