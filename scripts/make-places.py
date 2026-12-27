#!/usr/bin/env python3
"""Creates the lists in the folder places, which the apps use to calculate the sunset.

Needs "pip install geonamescache" and these files:
  scripts/make-places.py ne_10m_populated_places.geojson ne_10m_admin_0_countries.geojson \\
      windowsZones.xml zone.tab backward

The sources and their licenses are in places/SOURCES.md.
"""

import json
import re
import sys
import unicodedata
from collections import Counter
from math import cos, hypot, radians
from pathlib import Path
from xml.etree import ElementTree

import geonamescache

DATA = Path(__file__).resolve().parents[1] / "places"
# Overseas regions that Natural Earth counts as part of a country, and shorter names.
EXTRA_COUNTRIES = {
    "BQ": ("Caribbean Netherlands", "Karibische Niederlande"),
    "CC": ("Cocos Islands", "Kokosinseln"),
    "CD": ("DR Congo", "DR Kongo"),
    "CN": ("China", "China"),
    "CX": ("Christmas Island", "Weihnachtsinsel"),
    "CY": ("Cyprus", "Zypern"),
    "CZ": ("Czechia", "Tschechien"),
    "FR": ("France", "Frankreich"),
    "GF": ("French Guiana", "Französisch-Guayana"),
    "GP": ("Guadeloupe", "Guadeloupe"),
    "MD": ("Moldova", "Moldau"),
    "MQ": ("Martinique", "Martinique"),
    "RE": ("Réunion", "Réunion"),
    "SJ": ("Svalbard", "Spitzbergen"),
    "TW": ("Taiwan", "Taiwan"),
    "US": ("USA", "USA"),
    "YT": ("Mayotte", "Mayotte"),
}


def simple(name):
    text = unicodedata.normalize("NFD", name.lower().replace("ß", "ss"))
    return "".join(c for c in text if not unicodedata.combining(c))


def read_names(path):
    """Natural Earth places by degree, for a quick search nearby."""
    grid = {}
    for feature in json.loads(Path(path).read_text())["features"]:
        place = feature["properties"]
        cell = (round(place["LATITUDE"]), round(place["LONGITUDE"]))
        grid.setdefault(cell, []).append((place["NAME"], place["NAME_EN"] or "", place["NAME_DE"] or ""))
    return grid


def cities(names):
    found = []
    for city in geonamescache.GeonamesCache(min_city_population=15000).get_cities().values():
        country, population = city["countrycode"], city["population"]
        # Districts of Zurich.
        if "Kreis" in city["name"]:
            continue
        latitude, longitude = city["latitude"], city["longitude"]
        known = {simple(name) for name in [city["name"], *city["alternatenames"]]}
        english = german = city["name"]
        for step in range(9):
            cell = (round(latitude) + step // 3 - 1, round(longitude) + step % 3 - 1)
            match = next((entry for entry in names.get(cell, []) if simple(entry[0]) in known), None)
            if match:
                # Some translated names in the source belong to another place.
                english = match[1] if simple(match[1]) in known else match[0]
                german = match[2] if simple(match[2]) in known else english
                break
        if country == "DE" and city["name"] != english:
            # The full local name, such as Frankfurt am Main.
            german = city["name"]
        region = f"US ({city['admin1code']})" if country == "US" else country
        found.append((population, english, german, region, latitude, longitude))
    found.sort(key=lambda city: -city[0])
    return tell_apart([city[1:] for city in found], [city for city in found if city[0] >= 100000])


def tell_apart(places, large):
    """Adds the nearest large city to the country of places with the same name."""
    count = Counter((place[1], place[2]) for place in places)
    result = []
    for english, german, region, latitude, longitude in places:
        if count[german, region] > 1:
            nearby = min(
                (city for city in large if city[3][:2] == region[:2] and city[2] != german),
                key=lambda city: hypot(city[4] - latitude, (city[5] - longitude) * cos(radians(latitude))),
                default=None,
            )
            region = f"{region[:2]} ({nearby[2]})" if nearby else region
        result.append((english, german, region, latitude, longitude))
    return result


def countries(path, places):
    """Codes and names of the countries that have cities in the list."""
    names = {}
    for feature in json.loads(Path(path).read_text())["features"]:
        country = feature["properties"]
        names.setdefault(country["ISO_A2_EH"], (country["NAME_EN"], country["NAME_DE"]))
    # Shorter than "United States of America" and "People's Republic of China".
    names.update(EXTRA_COUNTRIES)
    return [(code, *names[code]) for code in sorted({place[2][:2] for place in places}) if code in names]


def zones(places, windows_path, table_path, links_path):
    result = {}
    for line in Path(table_path).read_text().splitlines():
        if line.startswith("#"):
            continue
        country, position, name = line.split("\t")[:3]
        latitude, longitude = (degrees(part) for part in re.findall(r"[+-]\d+", position))
        title = name.split("/")[-1].replace("_", " ")
        nearby = [
            place for place in places
            if abs(place[3] - latitude) < 0.5 and abs(place[4] - longitude) < 0.5 and simple(title) in map(simple, place[:2])
        ]
        english, german = nearby[0][:2] if nearby else (title, title)
        result[name] = (english, german, country, latitude, longitude)
    for line in Path(links_path).read_text().splitlines():
        if line.startswith("Link"):
            target, alias = line.split()[1:3]
            if target in result:
                result.setdefault(alias, result[target])
    for zone in ElementTree.parse(windows_path).iter("mapZone"):
        if zone.get("territory") == "001" and zone.get("type") in result:
            result[zone.get("other")] = result[zone.get("type")]
    return sorted((name, *place) for name, place in result.items())


def degrees(text):
    sign, digits = (-1 if text[0] == "-" else 1), text[1:]
    size = 2 if len(digits) in (4, 6) else 3
    parts = [int(digits[:size]), int(digits[size:size + 2]), int(digits[size + 2:] or 0)]
    return sign * (parts[0] + parts[1] / 60 + parts[2] / 3600)


def write(name, comment, rows):
    lines = ["\t".join(f"{value:.2f}" if isinstance(value, float) else value for value in row) for row in rows]
    (DATA / name).write_text("\n".join([f"# {comment}", *lines]) + "\n", encoding="utf-8")
    print(name, len(lines))


def main():
    names_path, countries_path, windows_path, table_path, links_path = sys.argv[1:]
    places = cities(read_names(names_path))
    write("cities.txt", "English, German, country, latitude, longitude. Largest first. Data: GeoNames (geonames.org), CC BY 4.0", places)
    write("countries.txt", "Country, English, German", countries(countries_path, places))
    write("timezones.txt", "Time zone, English, German, country, latitude, longitude", zones(places, windows_path, table_path, links_path))


main()
