"""Daily warmth schedule. Times are minutes after midnight, in local time."""

import re
from dataclasses import dataclass
from datetime import timedelta

DAY_KELVIN = 6500.0
TRANSITIONS = [0, 15, 30, 60, 90, 120]


@dataclass(frozen=True)
class Schedule:
    is_on: bool = False
    evening_minute: int = 20 * 60
    morning_minute: int = 7 * 60
    # Length of the change after each of the two times.
    transition_minutes: int = 60
    night_kelvin: float = 2700.0

    def kelvin_at(self, now):
        return self.kelvin_at_minute(now.hour * 60 + now.minute + now.second / 60)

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
        return DAY_KELVIN + (self.night_kelvin - DAY_KELVIN) * night_share

    def next_change(self, now):
        """Start of the next evening or morning change."""
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        candidates = []
        for minute in (self.evening_minute, self.morning_minute):
            for day in (0, 1):
                date = midnight + timedelta(days=day)
                candidates.append(date.replace(hour=minute // 60, minute=minute % 60))
        return min(c for c in candidates if c > now)


def format_time(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def parse_time(text):
    """Accepts "20:30", "20.30", "2030", "20 Uhr" and "20". Returns minutes or None."""
    match = re.fullmatch(r"(\d{1,2})(?:[:.]?(\d{2}))?(?:Uhr)?", re.sub(r"\s", "", text), re.IGNORECASE)
    if not match:
        return None
    hour, minute = int(match[1]), int(match[2] or 0)
    return hour * 60 + minute if hour < 24 and minute < 60 else None


def parse_number(text):
    """Accepts "5000", "5000K", "5.000 K" and "42,5 %". Returns a number or None."""
    number = re.sub(r"\s", "", text)
    number = re.sub(r"[kK%]$", "", number)
    number = re.sub(r"[.,](?=\d{3}$)", "", number)
    number = number.replace(",", ".")
    return float(number) if re.fullmatch(r"\d+(\.\d*)?|\.\d+", number) else None
