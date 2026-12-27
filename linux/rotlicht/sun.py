"""Sunrise and sunset, calculated from date and position. Accurate to about two minutes."""

from datetime import date, datetime, timedelta, timezone
from math import acos, asin, cos, degrees, radians, sin

_START = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)


def sun_times(day, latitude, longitude):
    """Returns sunrise and sunset in UTC. None if the sun does not rise or not set on that day."""
    noon = (day - date(2000, 1, 1)).days - longitude / 360
    anomaly = radians((357.5291 + 0.98560028 * noon) % 360)
    center = 1.9148 * sin(anomaly) + 0.02 * sin(2 * anomaly) + 0.0003 * sin(3 * anomaly)
    ecliptic = radians(degrees(anomaly) + center + 180 + 102.9372)
    transit = noon + 0.0053 * sin(anomaly) - 0.0069 * sin(2 * ecliptic)
    declination = asin(sin(ecliptic) * sin(radians(23.4397)))
    # The upper edge of the sun at the horizon, with the refraction of the air.
    height = sin(radians(-0.833))
    position = radians(latitude)
    cosine = (height - sin(position) * sin(declination)) / max(cos(position) * cos(declination), 1e-9)
    if not -1 < cosine < 1:
        return None
    half_day = degrees(acos(cosine)) / 360
    return tuple(_START + timedelta(days=transit + offset) for offset in (-half_day, half_day))
