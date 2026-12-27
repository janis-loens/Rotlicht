"""How the app shows and reads times. Times are minutes after midnight."""

import re

# Both names look the same in every language.
TIME_FORMATS = {"24": "24 h", "12": "am/pm"}

_is_24h = True


def set_time_format(choice, system_is_24h):
    """Takes "24" or "12". Everything else follows the system."""
    global _is_24h
    _is_24h = choice == "24" if choice in TIME_FORMATS else system_is_24h


def format_time(minute):
    hour, minute = divmod(minute, 60)
    if _is_24h:
        return f"{hour:02d}:{minute:02d}"
    return f"{(hour - 1) % 12 + 1}:{minute:02d} {'AM' if hour < 12 else 'PM'}"


def parse_time(text):
    """Accepts "20:30", "20.30", "2030", "20 Uhr", "20" and "8:30 pm", in both formats. Returns minutes or None."""
    compact = re.sub(r"\s", "", text).lower()
    match = re.fullmatch(r"(\d{1,2})(?:[:.]?(\d{2}))?(?:uhr|([ap])\.?(?:m\.?)?)?", compact)
    if not match:
        return None
    hour, minute, half = int(match[1]), int(match[2] or 0), match[3]
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "p" else 0)
    return hour * 60 + minute if hour < 24 and minute < 60 else None
