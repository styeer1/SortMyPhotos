"""Tests for sorting trips by location (GPS).

Run from the project folder:
    python -m unittest discover -s tests -v
"""

import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

if "SORTMYPHOTOS_DATA_DIR" not in os.environ:
    os.environ["SORTMYPHOTOS_DATA_DIR"] = tempfile.mkdtemp(prefix="sortmyphotos_test_data_")

from PIL import Image  # noqa: E402

from core.i18n import LANGUAGE_CS, LANGUAGE_EN, set_language  # noqa: E402
from core.metadata import get_exif_gps  # noqa: E402
from core.places import Place, PlaceIndex, display_name, get_place_index  # noqa: E402
from core.planner import build_trips_plan  # noqa: E402
from core.renamer import execute_operations, undo_operations  # noqa: E402
from core.scanner import scan_folder  # noqa: E402
from core.trips import find_home, find_trips  # noqa: E402

HOME = (49.80, 15.00)
SEA = (43.30, 17.02)          # "Makarska"
PRAGUE = (50.08, 14.42)

TEST_PLACES = PlaceIndex([
    Place("Homeville", 49.80, 15.00, "CZ", 5000),
    Place("Makarska", 43.30, 17.02, "HR", 13000),
    Place("Prague", 50.0880, 14.4208, "CZ", 1165581),
    Place("Small Village", 50.10, 14.50, "CZ", 1200),
])


def to_dms(value):
    value = abs(value)
    degrees = int(value)
    minutes = int((value - degrees) * 60)
    seconds = round(((value - degrees) * 60 - minutes) * 60, 2)
    return (degrees, minutes, seconds)


def save_photo(path, taken, gps=None, make="samsung"):
    path.parent.mkdir(parents=True, exist_ok=True)
    exif = Image.Exif()
    exif[0x010F] = make
    exif.get_ifd(0x8769)[0x9003] = taken.strftime("%Y:%m:%d %H:%M:%S")
    if gps:
        gps_ifd = exif.get_ifd(0x8825)
        gps_ifd[1] = "N" if gps[0] >= 0 else "S"
        gps_ifd[2] = to_dms(gps[0])
        gps_ifd[3] = "E" if gps[1] >= 0 else "W"
        gps_ifd[4] = to_dms(gps[1])
    Image.new("RGB", (32, 24), (90, 90, 200)).save(path, "JPEG", exif=exif)


def save_video(path, taken):
    """Fake video file; its date comes from the file modification time."""
    path.write_bytes(b"not a real video")
    stamp = taken.timestamp()
    os.utime(path, (stamp, stamp))


class TripTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="sortmyphotos_trips_"))
        self.folder = self.temp / "photos"
        self.folder.mkdir()
        set_language(LANGUAGE_CS)

    def tearDown(self):
        set_language(LANGUAGE_EN)
        shutil.rmtree(self.temp, ignore_errors=True)

    def make_library(self):
        n = 0

        def add(when, gps, count, step=timedelta(minutes=10), make="samsung"):
            nonlocal n
            for i in range(count):
                n += 1
                save_photo(self.folder / f"IMG_{n:04d}.jpg", when + i * step, gps, make)

        add(datetime(2024, 1, 5, 12), HOME, 20, timedelta(days=1))           # home, January
        add(datetime(2024, 1, 20, 10), PRAGUE, 8)                            # Prague trip 1
        add(datetime(2024, 6, 10, 9), SEA, 30, timedelta(hours=5))           # holiday, 6 days
        add(datetime(2024, 9, 14, 10), PRAGUE, 7)                            # Prague trip 2
        add(datetime(2024, 9, 20, 10), PRAGUE, 3)                            # too small
        add(datetime(2024, 10, 1, 10), HOME, 10, timedelta(days=1))          # home again
        # Holiday extras without GPS: a video and a camera photo, plus a screenshot.
        save_video(self.folder / "VID_holiday.mp4", datetime(2024, 6, 11, 12))
        save_photo(self.folder / "DSC_holiday.jpg", datetime(2024, 6, 12, 12), None, "Canon")
        save_photo(self.folder / "Screenshot_20240612-120000.jpg",
                   datetime(2024, 6, 12, 12, 30), None, "")
        # A video taken at home (outside every trip).
        save_video(self.folder / "VID_home.mp4", datetime(2024, 3, 3, 12))

    def test_gps_is_read_from_exif(self):
        save_photo(self.folder / "a.jpg", datetime(2024, 1, 1), (-33.8688, 151.2093))
        latitude, longitude = get_exif_gps(self.folder / "a.jpg")
        self.assertAlmostEqual(latitude, -33.8688, places=3)
        self.assertAlmostEqual(longitude, 151.2093, places=3)
        save_photo(self.folder / "b.jpg", datetime(2024, 1, 1))
        self.assertIsNone(get_exif_gps(self.folder / "b.jpg"))

    def test_find_home(self):
        self.make_library()
        photos, *_ = scan_folder(self.folder)
        home = find_home(photos)
        self.assertAlmostEqual(home[0], HOME[0], places=2)
        self.assertAlmostEqual(home[1], HOME[1], places=2)

    def test_home_is_found_by_days_not_by_photo_count(self):
        # 40 photos from one day in Prague, 10 photos from 10 days at home.
        for i in range(40):
            save_photo(self.folder / f"P_{i:02d}.jpg", datetime(2024, 4, 1, 9) + timedelta(minutes=i), PRAGUE)
        for i in range(10):
            save_photo(self.folder / f"H_{i:02d}.jpg", datetime(2024, 3, 1, 12) + timedelta(days=i), HOME)
        photos, *_ = scan_folder(self.folder)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        self.assertEqual(analysis.home_name, "Homeville")
        self.assertEqual([t.folder_name for t in analysis.trips], ["2024-04 Praha"])

    def test_trips_are_separate_and_named(self):
        self.make_library()
        photos, *_ = scan_folder(self.folder)
        analysis = find_trips(photos, place_index=TEST_PLACES)

        self.assertEqual(analysis.home_name, "Homeville")
        self.assertEqual(analysis.small_trips, 1)
        names = [trip.folder_name for trip in analysis.trips]
        # Prague in January and Prague in September are two different trips.
        self.assertEqual(names, ["2024-01 Praha", "2024-06 Makarska", "2024-09 Praha"])

        holiday = analysis.trips[1]
        files = {photo.filename for photo in holiday.photos}
        self.assertIn("VID_holiday.mp4", files)
        self.assertIn("DSC_holiday.jpg", files)
        self.assertNotIn("Screenshot_20240612-120000.jpg", files)
        self.assertEqual(len(holiday.photos), 32)

    def test_min_photos_and_distance(self):
        self.make_library()
        photos, *_ = scan_folder(self.folder)
        analysis = find_trips(photos, min_photos=10, place_index=TEST_PLACES)
        self.assertEqual([t.folder_name for t in analysis.trips], ["2024-06 Makarska"])
        # Prague is about 60 km from home: with 100 km only the sea is a trip.
        analysis = find_trips(photos, min_distance_km=100, place_index=TEST_PLACES)
        self.assertEqual([t.folder_name for t in analysis.trips], ["2024-06 Makarska"])

    def test_trip_is_not_split_by_photo_near_the_limit(self):
        near_limit = (HOME[0] + 0.25, HOME[1])   # about 28 km: "on the way"
        far = (HOME[0] + 0.6, HOME[1])           # about 67 km
        times = [datetime(2024, 5, 1, 10) + timedelta(minutes=10 * i) for i in range(12)]
        for i, when in enumerate(times):
            save_photo(self.folder / f"IMG_{i:02d}.jpg", when, near_limit if i == 6 else far)
        for i in range(20):
            save_photo(self.folder / f"HOME_{i:02d}.jpg", datetime(2024, 2, 1) + timedelta(days=i), HOME)
        photos, *_ = scan_folder(self.folder)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        self.assertEqual(len(analysis.trips), 1)
        self.assertEqual(len(analysis.trips[0].photos), 12)

    def test_same_month_and_place_gets_full_date(self):
        for i in range(20):
            save_photo(self.folder / f"HOME_{i:02d}.jpg", datetime(2024, 2, 1) + timedelta(days=i), HOME)
        for day in (3, 17):
            for i in range(6):
                save_photo(self.folder / f"P{day}_{i}.jpg",
                           datetime(2024, 3, day, 10) + timedelta(minutes=i), PRAGUE)
        photos, *_ = scan_folder(self.folder)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        self.assertEqual([t.folder_name for t in analysis.trips],
                         ["2024-03-03 Praha", "2024-03-17 Praha"])

    def test_no_gps_means_no_trips(self):
        save_photo(self.folder / "a.jpg", datetime(2024, 1, 1))
        photos, *_ = scan_folder(self.folder)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        self.assertEqual((analysis.gps_photos, analysis.trips), (0, []))

    def test_move_trips_and_undo(self):
        self.make_library()
        before = sorted(p.name for p in self.folder.iterdir())
        photos, errors, ignored, _, total = scan_folder(self.folder)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        plan = build_trips_plan(analysis.trips, self.folder, "move", "rename_by_date")
        self.assertEqual(plan.conflicts, [])

        backup = self.temp / "backup.json"
        execute_operations(plan, self.folder, self.temp / "log.txt", backup)

        holiday = self.folder / "2024-06 Makarska"
        self.assertEqual(len(list(holiday.iterdir())), 32)
        self.assertTrue((holiday / "20240610_001.jpg").exists())
        self.assertEqual(len(list((self.folder / "2024-01 Praha").iterdir())), 8)
        # Home photos, the home video and the screenshot stay where they were.
        self.assertTrue((self.folder / "IMG_0001.jpg").exists())
        self.assertTrue((self.folder / "VID_home.mp4").exists())
        self.assertTrue((self.folder / "Screenshot_20240612-120000.jpg").exists())

        self.assertTrue(undo_operations(backup))
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), before)

    def test_trip_stays_in_its_year_folder(self):
        # Photos already sorted by year: the trip folder is created in the year.
        n = 0
        for year, gps, count, step in ((2023, HOME, 15, timedelta(days=3)),
                                       (2024, HOME, 15, timedelta(days=3)),
                                       (2024, SEA, 10, timedelta(hours=2))):
            for i in range(count):
                n += 1
                start = datetime(year, 6 if gps == SEA else 1, 10, 9)
                save_photo(self.folder / str(year) / f"IMG_{n:04d}.jpg", start + i * step, gps)
        backup = self.temp / "backup.json"

        photos, *_ = scan_folder(self.folder, recursive=True)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        plan = build_trips_plan(analysis.trips, self.folder)
        execute_operations(plan, self.folder, self.temp / "log.txt", backup)

        trip_folder = self.folder / "2024" / "2024-06 Makarska"
        self.assertEqual(len(list(trip_folder.iterdir())), 10)
        self.assertFalse((self.folder / "2024-06 Makarska").exists())

        # Running again keeps it there.
        photos, *_ = scan_folder(self.folder, recursive=True)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        plan = build_trips_plan(analysis.trips, self.folder)
        self.assertTrue(all(operation.skipped for operation in plan.operations))

        self.assertTrue(undo_operations(backup))
        self.assertEqual(len(list((self.folder / "2024").iterdir())), 25)

    def test_running_again_changes_nothing(self):
        self.make_library()
        photos, *_ = scan_folder(self.folder)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        plan = build_trips_plan(analysis.trips, self.folder)
        execute_operations(plan, self.folder, self.temp / "log.txt", self.temp / "b.json")

        photos, *_ = scan_folder(self.folder, recursive=True)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        plan = build_trips_plan(analysis.trips, self.folder)
        self.assertTrue(all(operation.skipped for operation in plan.operations))


class RealPlacesTests(unittest.TestCase):
    """Checks against the bundled GeoNames data."""

    def test_known_places(self):
        index = get_place_index()
        self.assertEqual(display_name(index.nearest((50.0870, 14.4210))), "Praha")
        self.assertEqual(display_name(index.nearest((48.8110, 14.3150))), "Český Krumlov")
        self.assertEqual(display_name(index.nearest((50.7270, 15.6090))), "Špindlerův Mlýn")
        self.assertEqual(display_name(index.nearest((50.0870, 14.4210)), czech=False), "Prague")
        self.assertIsNone(index.nearest((40.0, -30.0)))   # Atlantic ocean


if __name__ == "__main__":
    unittest.main()
