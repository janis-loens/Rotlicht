"""Daily warmth schedule. Times are minutes after midnight, in local time."""

import re
from dataclasses import dataclass, replace
from datetime import timedelta

from .places import parse_place, time_zone_place
from .sun import sun_times

TRANSITIONS = [0, 15, 30, 60, 90, 120]


@dataclass(frozen=True)
class Schedule:
    is_on: bool = False
    evening_minute: int = 20 * 60
    morning_minute: int = 7 * 60
    # Length of the change after each of the two times.
    transition_minutes: int = 60
    day_kelvin: float = 6500.0
    night_kelvin: float = 2700.0
    # Uses sunset and sunrise instead of the two times.
    follows_sun: bool = False
    # Stored line of the city. None takes the main city of the time zone.
    place: str = None

    def used_place(self):
        return parse_place(self.place) or time_zone_place()

    def sun_minutes(self, day):
        """Sunset and sunrise on this date, or None if there are none."""
        place = self.used_place()
        times = sun_times(day, place.latitude, place.longitude) if place else None
        if times is None:
            return None
        sunrise, sunset = (time.astimezone() for time in times)
        return sunset.hour * 60 + sunset.minute, sunrise.hour * 60 + sunrise.minute

    def on_day(self, day):
        """The schedule with the times of this date. Without sunset or sunrise, the fixed times apply."""
        minutes = self.sun_minutes(day) if self.follows_sun else None
        return replace(self, evening_minute=minutes[0], morning_minute=minutes[1]) if minutes else self

    def kelvin_at(self, now):
        return self.on_day(now.date()).kelvin_at_minute(now.hour * 60 + now.minute + now.second / 60)

    def kelvin_at_minute(self, minute):
        night_length = (self.morning_minute - self.evening_minute) % 1440
        day_length = 1440 - night_length
        # Keeps each change complete before the next one starts.
        transition = min(self.transition_minutes, night_length, day_length)

        since_evening = (minute - self.evening_minute) % 1440
        is_night = since_evening < night_length
        elapsed = since_evening if is_night else since_evening - night_length
        progress = min(elapsed / transition, 1) if transition > 0 else 1
        night_share = progress if is_night else 1 - progress
        return self.day_kelvin + (self.night_kelvin - self.day_kelvin) * night_share

    def next_change(self, now):
        """Start of the next evening or morning change."""
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        candidates = []
        for offset in (0, 1):
            date = midnight + timedelta(days=offset)
            plan = self.on_day(date.date())
            for minute in (plan.evening_minute, plan.morning_minute):
                candidates.append(date.replace(hour=minute // 60, minute=minute % 60))
        return min(c for c in candidates if c > now)


def parse_number(text):
    """Accepts "5000", "5000K", "5.000 K" and "42,5 %". Returns a number or None."""
    number = re.sub(r"\s", "", text)
    number = re.sub(r"[kK%]$", "", number)
    number = re.sub(r"[.,](?=\d{3}$)", "", number)
    number = number.replace(",", ".")
    return float(number) if re.fullmatch(r"\d+(\.\d*)?|\.\d+", number) else None
