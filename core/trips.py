"""Finding trips (holidays, outings) from GPS positions of photos.

How it works:
1. Home is the place where photos were taken on the most different days.
2. Photos taken further than min_distance_km from home, one after another,
   form a trip. A photo taken at home in between, or a pause longer than
   max_gap_hours, ends the trip. So "Prague in January" and "Prague in
   September" are two different trips.
3. Videos and camera photos without GPS taken during a trip (by time) are
   added to it. Screenshots and photos received in chat apps are not.
4. Trips with fewer than min_photos files are ignored.
5. Each trip is named after the place where most of its photos were taken.

Photos taken at home are not part of any trip and are not moved.
"""

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta

from core.i18n import LANGUAGE_CS, detect_language, get_language, tr
from core.places import display_name, distance_km, get_place_index
from core.source_detector import detect_source_prefix

DEFAULT_MIN_DISTANCE_KM = 30
DEFAULT_MIN_PHOTOS = 6
DEFAULT_MAX_GAP_HOURS = 36
# Files without GPS taken this long before/after the trip still belong to it.
ATTACH_MARGIN = timedelta(hours=1)
# A second place is added to the name when it has at least this share of photos.
SECOND_PLACE_SHARE = 0.25
# Photos closer than this part of min_distance_km are clearly at home and end
# a trip; photos between this and min_distance_km do not end a running trip
# (they were taken on the way). Prevents splitting a trip at the border line.
HOME_HYSTERESIS = 0.7
# Near a border the nearest town may be in the neighbouring country although
# the photos were not taken there. When less than this share of a trip's
# photos points to another country, those photos are named after the nearest
# place in the country where most photos were taken.
MINORITY_COUNTRY_SHARE = 0.4

# Sources whose files are not own camera photos (not added to trips by time).
_NOT_CAMERA_SOURCES = {"whatsapp", "signal", "messenger", "screenshot"}
_INVALID_FOLDER_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# A trip already sorted into a folder keeps it: at least this share of its
# photos are in one folder named "YYYY-MM ..." (or "YYYY-MM-DD ...") of the trip.
EXISTING_FOLDER_SHARE = 0.8
_TRIP_FOLDER_RE = re.compile(r"^(\d{4}-\d{2})(-\d{2})? \S")


@dataclass
class Trip:
    start: object
    end: object
    photos: list = field(default_factory=list)       # PhotoFile, GPS and attached
    gps_count: int = 0
    attached_count: int = 0
    place_name: str = ""
    max_distance_km: float = 0.0
    folder_name: str = ""


@dataclass
class TripAnalysis:
    home: object = None              # (latitude, longitude) or None
    home_name: str = ""
    trips: list = field(default_factory=list)
    gps_photos: int = 0
    home_photos: int = 0
    small_trips: int = 0             # away groups ignored because of min_photos


def find_home(photos):
    """Return the (latitude, longitude) of home, or None.

    Home is the place (about 10 km cell) where photos were taken on the most
    different days. Counting days, not photos, matters: a trip gives many
    photos on a few days, home gives photos spread over many days.
    """
    located = [photo for photo in photos if photo.gps]
    if not located:
        return None

    def cell(position):
        return (round(position[0], 1), round(position[1], 1))

    days = {}
    counts = Counter()
    for photo in located:
        days.setdefault(cell(photo.gps), set()).add(photo.date.date())
        counts[cell(photo.gps)] += 1

    home_cell = max(days, key=lambda key: (len(days[key]), counts[key]))
    positions = [photo.gps for photo in located]
    in_cell = [p for p in positions if cell(p) == home_cell]
    return (
        statistics.median(p[0] for p in in_cell),
        statistics.median(p[1] for p in in_cell),
    )


def _can_attach(photo):
    """Files without GPS that are added to a trip by time."""
    if photo.gps:
        return False
    if photo.media_type == "video":
        return True
    return bool(photo.camera_make) and detect_source_prefix(photo) not in _NOT_CAMERA_SOURCES


def _safe_folder_name(name):
    name = _INVALID_FOLDER_CHARS.sub(" ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name or tr("Trip")


def _name_trip(trip, index, czech):
    nearest = [(photo, index.nearest(photo.gps)) for photo in trip.photos if photo.gps]
    nearest = [(photo, place) for photo, place in nearest if place is not None]
    countries = Counter(place.country for _, place in nearest)
    main_country = countries.most_common(1)[0][0] if countries else None

    counts = Counter()
    for photo, place in nearest:
        if (
            place.country != main_country
            and countries[place.country] < MINORITY_COUNTRY_SHARE * len(nearest)
        ):
            place = index.nearest(photo.gps, country=main_country) or place
        counts[display_name(place, czech)] += 1

    if not counts:
        return tr("Trip")

    (first, first_count), *rest = counts.most_common(2)
    if rest and rest[0][1] >= SECOND_PLACE_SHARE * sum(counts.values()):
        return f"{first}, {rest[0][0]}"
    return first


def _assign_folder_names(trips):
    """Name folders "YYYY-MM Place"; use the full date when a name repeats."""
    names = Counter(f"{trip.start:%Y-%m} {trip.place_name}" for trip in trips)

    for trip in trips:
        short = f"{trip.start:%Y-%m} {trip.place_name}"
        if names[short] > 1:
            short = f"{trip.start:%Y-%m-%d} {trip.place_name}"
        trip.folder_name = _safe_folder_name(short)

    # Still the same (two trips on one day to one place): add a number.
    seen = Counter()
    for trip in trips:
        seen[trip.folder_name] += 1
        if seen[trip.folder_name] > 1:
            trip.folder_name = f"{trip.folder_name} ({seen[trip.folder_name]})"

    for trip in trips:
        existing = _existing_trip_folder(trip)
        if existing:
            trip.folder_name = existing


def _existing_trip_folder(trip):
    """Name of the folder the trip is already sorted into, or None.

    Running again (after a newer version found a better place name, or after
    the user renamed the folder, e.g. to "2024-08 Šumava") does not move
    the photos into a new folder.
    """
    folder, count = Counter(photo.path.parent for photo in trip.photos).most_common(1)[0]
    match = _TRIP_FOLDER_RE.match(folder.name)

    if count < EXISTING_FOLDER_SHARE * len(trip.photos) or not match:
        return None
    if match.group(1) not in {f"{trip.start:%Y-%m}", f"{trip.end:%Y-%m}"}:
        return None
    return folder.name


def find_trips(
    photos,
    min_distance_km=DEFAULT_MIN_DISTANCE_KM,
    min_photos=DEFAULT_MIN_PHOTOS,
    max_gap_hours=DEFAULT_MAX_GAP_HOURS,
    home=None,
    place_index=None,
):
    """Find trips among scanned PhotoFile objects. Files are only read."""
    analysis = TripAnalysis()
    located = sorted((p for p in photos if p.gps), key=lambda p: (p.date, str(p.path).lower()))
    analysis.gps_photos = len(located)
    analysis.home = home or find_home(located)

    if analysis.home is None:
        return analysis

    index = place_index or get_place_index()
    # Czech place names (Praha, Vídeň) in the Czech app or on Czech Windows (CLI).
    czech = LANGUAGE_CS in (get_language(), detect_language())
    home_place = index.nearest(analysis.home)
    analysis.home_name = display_name(home_place, czech) if home_place else ""
    max_gap = timedelta(hours=max_gap_hours)

    # 1) Consecutive photos away from home form a group.
    groups, current = [], []
    for photo in located:
        distance = distance_km(photo.gps, analysis.home)
        clearly_home = distance <= min_distance_km * HOME_HYSTERESIS
        on_the_way = not clearly_home and distance <= min_distance_km

        if clearly_home or (on_the_way and not current):
            analysis.home_photos += 1
            if current:
                groups.append(current)
                current = []
            continue

        if current and photo.date - current[-1][0].date > max_gap:
            groups.append(current)
            current = []
        current.append((photo, distance))

    if current:
        groups.append(current)

    trips = []
    for group in groups:
        # A group made only of photos "on the way" is not a trip.
        if all(distance <= min_distance_km for _, distance in group):
            analysis.home_photos += len(group)
            continue
        trips.append(
            Trip(
                start=group[0][0].date,
                end=group[-1][0].date,
                photos=[photo for photo, _ in group],
                gps_count=len(group),
                max_distance_km=max(distance for _, distance in group),
            )
        )

    # 2) Videos and camera photos without GPS, by time.
    for photo in photos:
        if not _can_attach(photo):
            continue
        for trip in trips:
            if trip.start - ATTACH_MARGIN <= photo.date <= trip.end + ATTACH_MARGIN:
                trip.photos.append(photo)
                trip.attached_count += 1
                break

    # 3) Ignore small groups, name the rest.
    kept = []
    for trip in trips:
        if len(trip.photos) < min_photos:
            analysis.small_trips += 1
            continue
        trip.photos.sort(key=lambda p: (p.date, p.filename.lower()))
        trip.place_name = _name_trip(trip, index, czech)
        kept.append(trip)

    _assign_folder_names(kept)
    analysis.trips = kept
    return analysis
