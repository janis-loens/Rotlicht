"""Cities and time zones with their position. A place is one line of the files in places/."""

import os
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from .language import tr

_HERE = Path(__file__).resolve()
# Next to the package when installed, in the main folder of the source code otherwise.
_DATA = next((path for path in (_HERE.parents[1] / "places", _HERE.parents[2] / "places") if path.is_dir()), None)


class Place(NamedTuple):
    english: str
    german: str
    region: str
    latitude: float
    longitude: float

    @property
    def name(self):
        return tr(self.english, self.german)

    @property
    def label(self):
        """Name with country, such as "Friedberg, Germany (Augsburg)"."""
        country = _countries().get(self.region[:2])
        return f"{self.name}, {tr(*country) if country else self.region[:2]}{self.region[2:]}"

    @property
    def line(self):
        """The form in which the settings store a place."""
        return "\t".join([self.english, self.german, self.region, f"{self.latitude:.2f}", f"{self.longitude:.2f}"])


def parse_place(line):
    """Returns None for everything that is not a place."""
    parts = (line or "").split("\t")
    try:
        place = Place(*parts[:3], *(float(part) for part in parts[3:]))
    except (TypeError, ValueError):
        return None
    return place if abs(place.latitude) <= 90 and abs(place.longitude) <= 180 else None


def _lines(name):
    if _DATA is None:
        return []
    return [line for line in (_DATA / name).read_text(encoding="utf-8").splitlines() if not line.startswith("#")]


@lru_cache(maxsize=None)
def _cities():
    places = [parse_place(line) for line in _lines("cities.txt")]
    return [(simplify(place.english), simplify(place.german), place) for place in places]


@lru_cache(maxsize=None)
def _countries():
    return {code: names for code, *names in (line.split("\t") for line in _lines("countries.txt"))}


@lru_cache(maxsize=None)
def _time_zones():
    return {name: parse_place(line) for name, line in (line.split("\t", 1) for line in _lines("timezones.txt"))}


def simplify(text):
    """Lower case without accents, so that "koln" finds Köln."""
    decomposed = unicodedata.normalize("NFD", text.strip().lower().replace("ß", "ss"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def search(text, limit=5):
    """Cities that begin with the text, in English or German. Largest first."""
    start = simplify(text)
    if not start:
        return []
    found = [place for english, german, place in _cities() if english.startswith(start) or german.startswith(start)]
    # A complete name comes before a larger city with a longer name.
    found.sort(key=lambda place: start not in (simplify(place.english), simplify(place.german)))
    return found[:limit]


def time_zone_place(name=None):
    """The main city of the time zone. None if the zone has no place, such as UTC."""
    return _time_zones().get(name or _time_zone_name())


def _time_zone_name():
    name = os.environ.get("TZ", "").lstrip(":")
    if name:
        return name
    _, _, name = os.path.realpath("/etc/localtime").partition("/zoneinfo/")
    if name:
        return name
    try:
        return Path("/etc/timezone").read_text().strip()
    except OSError:
        return ""
