"""State of the app. Applies warmth and brightness to all active displays."""

from dataclasses import asdict, fields, replace
from datetime import datetime

from .curve import BRIGHTNESS_RANGE, WARMTH_RANGE, clamp, gains, ramp
from .schedule import Schedule

# The backlight level is light output, the ramps are encoded with about gamma 2.2.
GAMMA = 2.2


class DisplayFilter:
    def __init__(self, ramps, backlight, settings, clock=datetime.now):
        self._ramps = ramps
        self._backlight = backlight
        self._settings = settings
        self._clock = clock
        self._last_check = clock()
        self.on_change = lambda: None
        # False if no display has color ramps, such as in many virtual machines.
        self.has_ramps = True

        self.is_enabled = settings.flag("isEnabled", True)
        self.kelvin = clamp(settings.number("kelvin", 2700.0), WARMTH_RANGE)
        self.brightness = clamp(settings.number("brightness", 1.0), BRIGHTNESS_RANGE)
        self.can_control_backlight = backlight.level() is not None
        self.is_flicker_free = settings.flag("isFlickerFree", False) and self.can_control_backlight
        self.schedule = self._load_schedule()
        until = settings.number("manualUntil", None)
        # End of a manual setting while the schedule is on. None if the schedule is in control.
        self.manual_until = datetime.fromtimestamp(until) if until is not None else None

    def _load_schedule(self):
        plan = Schedule()
        values = {}
        for field in fields(Schedule):
            default = getattr(plan, field.name)
            if field.name == "place":
                read = self._settings.text
            else:
                read = self._settings.flag if isinstance(default, bool) else self._settings.number
            values[field.name] = read(f"schedule.{field.name}", default)
        for key in ("evening_minute", "morning_minute"):
            values[key] = int(values[key]) % 1440
        for key in ("day_kelvin", "night_kelvin"):
            values[key] = clamp(values[key], WARMTH_RANGE)
        return Schedule(**values)

    # The app calls this once, and `check` every two seconds after that.
    def start(self):
        self._follow_schedule()
        self._apply_state()

    def stop(self):
        """Brings back the normal colors and the previous backlight."""
        self._release_backlight()
        self._write_ramps((1.0, 1.0, 1.0))
        self._settings.flush()

    def check(self):
        """Follows the clock and repairs ramps that something else replaced."""
        self._settings.flush()
        self._follow_schedule()
        now = self._clock()
        # A gap means that the computer was asleep. The hardware may have lost the ramps then.
        was_asleep = abs((now - self._last_check).total_seconds()) > 10
        self._last_check = now
        if not self.is_enabled:
            return
        if was_asleep:
            self._apply_state()
            return
        self._write_ramps(self._gains(), only_if_replaced=True)
        if self.is_flicker_free:
            self._hold_backlight()

    def set_enabled(self, is_on):
        if is_on == self.is_enabled:
            return
        self.is_enabled = is_on
        self._settings.set(isEnabled=is_on)
        self._apply_state()
        self.on_change()

    def set_kelvin(self, kelvin):
        """Sets the warmth by hand. With a schedule, it stays until the next evening or morning change."""
        self.kelvin = clamp(kelvin, WARMTH_RANGE)
        self._settings.set_later(kelvin=self.kelvin)
        if self.schedule.is_on:
            self._set_manual_until(self.schedule.next_change(self._clock()))
        self._update_ramps()
        self.on_change()

    def set_brightness(self, brightness):
        self.brightness = clamp(brightness, BRIGHTNESS_RANGE)
        self._settings.set_later(brightness=self.brightness)
        self._update_ramps()
        self.on_change()

    def set_schedule(self, **changes):
        schedule = replace(self.schedule, **changes)
        if schedule == self.schedule:
            return
        self.schedule = schedule
        self._settings.set(**{f"schedule.{key}": value for key, value in asdict(schedule).items()})
        # A changed plan takes effect at once.
        self.resume_schedule()
        # Without the schedule, the warmth it set last stays, also after a restart.
        self._settings.set(kelvin=self.kelvin)

    def resume_schedule(self):
        self._set_manual_until(None)
        self._follow_schedule()
        self.on_change()

    def set_flicker_free(self, is_on):
        """Switches between dimming with the backlight and dimming with the ramps only.

        The visible brightness stays about the same, because the slider takes over the backlight level.
        """
        if is_on == self.is_flicker_free or not self.is_enabled:
            return
        if is_on:
            level = self._backlight.level()
            if level is None:
                return
            self.is_flicker_free = True
            self.set_brightness(self.brightness * level ** (1 / GAMMA))
            self._hold_backlight()
        else:
            level = self._settings.number("originalBacklight", 1.0)
            self.is_flicker_free = False
            self._release_backlight()
            self.set_brightness(self.brightness / level ** (1 / GAMMA) if level > 0 else 1.0)
        self._settings.set(isFlickerFree=self.is_flicker_free)
        self.on_change()

    def _set_manual_until(self, date):
        self.manual_until = date
        self._settings.set_later(manualUntil=date.timestamp() if date else None)

    def _follow_schedule(self):
        if not self.schedule.is_on:
            return
        now = self._clock()
        if self.manual_until is not None:
            if now < self.manual_until:
                return
            self._set_manual_until(None)
            self.on_change()
        target = self.schedule.kelvin_at(now)
        if abs(target - self.kelvin) >= 0.5:
            self.kelvin = target
            self._update_ramps()
            self.on_change()

    def _apply_state(self):
        # The order matters: the backlight must never be at 100 % without the dimmed ramps.
        if self.is_enabled and self.is_flicker_free:
            self._update_ramps()
            self._hold_backlight()
        else:
            self._release_backlight()
            self._write_ramps(self._gains())

    def _hold_backlight(self):
        level = self._backlight.level()
        if level is None:
            return
        # Stored in the settings, so that the level survives a crash.
        if self._settings.number("originalBacklight", None) is None:
            self._settings.set(originalBacklight=level)
        if level < 0.99:
            self._backlight.set(1)

    def _release_backlight(self):
        level = self._settings.number("originalBacklight", None)
        # Keep the stored level if this fails.
        if level is not None and self._backlight.set(level):
            self._settings.set(originalBacklight=None)

    def _gains(self):
        return gains(self.kelvin, self.brightness) if self.is_enabled else (1.0, 1.0, 1.0)

    def _update_ramps(self):
        if self.is_enabled:
            self._write_ramps(self._gains())

    def _write_ramps(self, factors, only_if_replaced=False):
        has_ramps = False
        for display in self._ramps.displays():
            actual = self._ramps.read(display)
            if actual is None:
                continue
            has_ramps = True
            # Always starts from a straight ramp, never from one that is already filtered.
            expected = tuple(ramp(len(actual[0]), factor) for factor in factors)
            if only_if_replaced and _max_difference(actual, expected) <= 0.01:
                continue
            self._ramps.write(display, expected)
        if has_ramps != self.has_ramps:
            self.has_ramps = has_ramps
            self.on_change()


def _max_difference(first, second):
    return max(abs(a - b) for x, y in zip(first, second) for a, b in zip(x, y)) / 65535
