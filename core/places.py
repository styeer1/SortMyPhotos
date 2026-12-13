"""Offline place names for GPS coordinates.

Uses assets/places.tsv.gz built from GeoNames (CC BY 4.0): towns and villages
with at least 1000 inhabitants worldwide (cities1000) and all villages and
hamlets in the Czech Republic and Slovakia (CZ, SK). No internet is used.
"""

import gzip
import math
from dataclasses import dataclass

from core.resource_path import resource_path

PLACES_FILE = "assets/places.tsv.gz"
SEARCH_RADIUS_KM = 25
# Bigger towns are preferred over a nearby village: every 10x population
# counts like 5 km of distance (Prague beats its districts and villages
# around it, but a small town you are standing in beats a city 12 km away).
POPULATION_WEIGHT_KM = 5.0

# Czech names of well-known places whose GeoNames name is English or local.
CZECH_EXONYMS = {
    ("Prague", "CZ"): "Praha",
    ("Vienna", "AT"): "Vídeň",
    ("Linz", "AT"): "Linec",
    ("Dresden", "DE"): "Drážďany",
    ("Munich", "DE"): "Mnichov",
    ("Berlin", "DE"): "Berlín",
    ("Nuremberg", "DE"): "Norimberk",
    ("Regensburg", "DE"): "Řezno",
    ("Passau", "DE"): "Pasov",
    ("Leipzig", "DE"): "Lipsko",
    ("Zittau", "DE"): "Žitava",
    ("Warsaw", "PL"): "Varšava",
    ("Kraków", "PL"): "Krakov",
    ("Wrocław", "PL"): "Vratislav",
    ("Budapest", "HU"): "Budapešť",
    ("Venice", "IT"): "Benátky",
    ("Rome", "IT"): "Řím",
    ("Milan", "IT"): "Milán",
    ("Florence", "IT"): "Florencie",
    ("Paris", "FR"): "Paříž",
    ("London", "GB"): "Londýn",
    ("Brussels", "BE"): "Brusel",
    ("Copenhagen", "DK"): "Kodaň",
    ("Athens", "GR"): "Atény",
    ("Lisbon", "PT"): "Lisabon",
    ("Split", "HR"): "Split",
}


@dataclass(frozen=True)
class Place:
    name: str
    latitude: float
    longitude: float
    country: str
    population: int


def distance_km(first, second):
    """Great-circle distance between two (latitude, longitude) points in km."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*first, *second))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 12742.0 * math.asin(min(1.0, math.sqrt(a)))


class PlaceIndex:
    """Places in a 1x1 degree grid for fast nearby search."""

    def __init__(self, places):
        self.grid = {}
        for place in places:
            key = (math.floor(place.latitude), math.floor(place.longitude))
            self.grid.setdefault(key, []).append(place)

    @classmethod
    def load(cls, path=None):
        path = path or resource_path(PLACES_FILE)
        places = []
        with gzip.open(path, "rt", encoding="utf-8") as file:
            for line in file:
                name, latitude, longitude, country, population = line.rstrip("\n").split("\t")
                places.append(
                    Place(name, float(latitude), float(longitude), country, int(population))
                )
        return cls(places)

    def candidates(self, position):
        lat, lon = math.floor(position[0]), math.floor(position[1])
        for dlat in (-1, 0, 1):
            for dlon in (-1, 0, 1):
                yield from self.grid.get((lat + dlat, lon + dlon), ())

    def nearest(self, position, country=None):
        """Return the best Place for a position (optionally only in one country)."""
        best, best_score = None, None

        for place in self.candidates(position):
            if country is not None and place.country != country:
                continue
            distance = distance_km(position, (place.latitude, place.longitude))
            if distance > SEARCH_RADIUS_KM:
                continue
            score = distance - POPULATION_WEIGHT_KM * math.log10(max(place.population, 1))
            if best_score is None or score < best_score:
                best, best_score = place, score

        return best


_index = None


def get_place_index():
    """Load the place index once (about 180 000 places, takes about a second)."""
    global _index
    if _index is None:
        _index = PlaceIndex.load()
    return _index


def display_name(place, czech=True):
    """Return the place name, with a Czech name for well-known places."""
    if czech:
        return CZECH_EXONYMS.get((place.name, place.country), place.name)
    return place.name
