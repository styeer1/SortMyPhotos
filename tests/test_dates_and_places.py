"""Tests for the uncertain date warning, Czech villages and kept trip folders."""

import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from PIL import Image  # noqa: E402

from core.date_check import find_saved_batches, has_uncertain_date  # noqa: E402
from core.places import display_name, get_place_index  # noqa: E402
from core.planner import build_trips_plan, plan_operations  # noqa: E402
from core.scanner import scan_folder  # noqa: E402
from core.trips import find_trips  # noqa: E402
from core.i18n import LANGUAGE_CS, LANGUAGE_EN, set_language  # noqa: E402
from test_trips import HOME, SEA, TEST_PLACES, save_photo  # noqa: E402

STRIBRNA_SKALICE = (49.8985, 14.8440)
SAZAVA = (49.8720, 14.8970)


class TempFolderTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="sortmyphotos_dates_"))
        self.folder = self.temp / "photos"
        self.folder.mkdir()
        set_language(LANGUAGE_CS)

    def tearDown(self):
        set_language(LANGUAGE_EN)
        shutil.rmtree(self.temp, ignore_errors=True)


class SavedBatchTests(unittest.TestCase):
    def test_uncertain_sources(self):
        self.assertTrue(has_uncertain_date("FILE"))
        for source in ("EXIF", "VIDEO", "NAME"):
            self.assertFalse(has_uncertain_date(source))

    def test_batch_of_files_saved_at_once(self):
        start = datetime(2024, 12, 4, 21, 35)
        batch = [start + timedelta(minutes=minute) for minute in (0, 0, 1, 3, 9, 15)]
        lonely = [datetime(2024, 5, 1, 10), datetime(2024, 8, 1, 10)]

        batches = find_saved_batches(lonely + batch)
        self.assertEqual(len(batches), 1)
        self.assertEqual(batches[0].count, 6)
        self.assertEqual((batches[0].start, batches[0].end), (start, start + timedelta(minutes=15)))

    def test_few_files_are_no_batch(self):
        start = datetime(2024, 12, 4, 21, 35)
        self.assertEqual(find_saved_batches([start + timedelta(minutes=i) for i in range(4)]), [])
        self.assertEqual(find_saved_batches([]), [])


class PreviewWarningTests(TempFolderTest):
    """The preview highlights files whose date is only the file change date."""

    def test_warning_and_filter(self):
        try:
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 is not installed")

        from gui.pages.preview_page import UNCERTAIN_ROW_BACKGROUND, PreviewPage

        save_photo(self.folder / "camera.jpg", datetime(2024, 8, 20, 11, 28))
        changed = datetime(2024, 12, 4, 21, 35).timestamp()
        for number in range(6):
            path = self.folder / f"received_{number}.jpg"
            Image.new("RGB", (8, 8), (number * 30, 0, 0)).save(path, "JPEG")
            os.utime(path, (changed + number * 60, changed + number * 60))

        photos, errors, ignored, _, total = scan_folder(self.folder)
        plan = plan_operations(photos, self.folder, errors, ignored, total,
                               "year", "rename", "rename_by_date")

        app = QApplication.instance() or QApplication([])  # noqa: F841
        page = PreviewPage()
        page.load_rename_plan(plan, str(self.folder), "", "")

        self.assertFalse(page.date_warning_label.isHidden())
        text = page.date_warning_label.text()
        self.assertIn("6", text)
        self.assertIn("WhatsApp", text)
        self.assertIn("2024-12-04 21:35", text)

        uncertain_rows = [
            row for row, operation in enumerate(plan.operations)
            if has_uncertain_date(operation.date_source)
        ]
        self.assertEqual(len(uncertain_rows), 6)
        for row in uncertain_rows:
            self.assertEqual(page.preview_table.item(row, 0).background().color(),
                             UNCERTAIN_ROW_BACKGROUND)

        page.uncertain_only_checkbox.setChecked(True)
        hidden = [row for row in range(len(plan.operations)) if page.preview_table.isRowHidden(row)]
        self.assertEqual(len(hidden), 1)
        page.uncertain_only_checkbox.setChecked(False)
        self.assertFalse(any(page.preview_table.isRowHidden(row)
                             for row in range(len(plan.operations))))


class KeptTripFolderTests(TempFolderTest):
    def make_sea_trip(self, folder_name):
        n = 0
        for gps, count, start, step in ((HOME, 15, datetime(2024, 1, 10, 9), timedelta(days=3)),
                                        (SEA, 10, datetime(2024, 6, 10, 9), timedelta(hours=2))):
            for _ in range(count):
                n += 1
                target = self.folder if gps == HOME else self.folder / folder_name
                save_photo(target / f"IMG_{n:04d}.jpg", start + (n - 1) * step, gps)

    def plan(self):
        photos, *_ = scan_folder(self.folder, recursive=True)
        analysis = find_trips(photos, place_index=TEST_PLACES)
        return analysis, build_trips_plan(analysis.trips, self.folder)

    def test_renamed_trip_folder_is_kept(self):
        self.make_sea_trip("2024-06 Dovolená u moře")
        analysis, plan = self.plan()
        self.assertEqual([trip.folder_name for trip in analysis.trips], ["2024-06 Dovolená u moře"])
        self.assertTrue(all(operation.skipped for operation in plan.operations))

    def test_folder_of_another_month_is_not_used(self):
        self.make_sea_trip("2023-01 Něco jiného")
        analysis, _ = self.plan()
        self.assertEqual([trip.folder_name for trip in analysis.trips], ["2024-06 Makarska"])

    def test_folder_without_date_is_not_used(self):
        self.make_sea_trip("Dovolená")
        analysis, _ = self.plan()
        self.assertEqual([trip.folder_name for trip in analysis.trips], ["2024-06 Makarska"])


class CzechVillageTests(unittest.TestCase):
    """The bundled data contain also small Czech villages."""

    def test_small_village_is_found(self):
        index = get_place_index()
        self.assertEqual(display_name(index.nearest(STRIBRNA_SKALICE)), "Stříbrná Skalice")
        self.assertEqual(display_name(index.nearest(SAZAVA)), "Sázava")


if __name__ == "__main__":
    unittest.main()
