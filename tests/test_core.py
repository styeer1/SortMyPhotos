"""Automatic tests for SortMyPhotos core logic.

Run from the project folder:
    python -m unittest discover -s tests -v

All tests work on copies in a temporary folder. The undo backup and the log
are redirected to a temporary folder too, so real data is never touched.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

# Must be set before core.app_paths / cli.main are imported.
_DATA_DIR = tempfile.mkdtemp(prefix="sortmyphotos_test_data_")
os.environ["SORTMYPHOTOS_DATA_DIR"] = _DATA_DIR

from PIL import Image  # noqa: E402

from core.metadata import extract_metadata, get_exif_date  # noqa: E402
from core.planner import plan_operations  # noqa: E402
from core.renamer import (  # noqa: E402
    OperationRolledBackError,
    PlanOutdatedError,
    execute_operations,
    get_backup_summary,
    undo_operations,
)
from core.scanner import scan_folder  # noqa: E402

# Real photos from cameras and phones. They are personal photos, so they are
# not in the public repository: tests that need them are skipped without them.
TEST_PHOTOS = PROJECT_DIR / "tests" / "photos_test"


def make_jpeg(path, datetime_ifd0=None, datetime_original=None):
    """Create a small JPEG with the given EXIF dates."""
    exif = Image.Exif()

    if datetime_ifd0:
        exif[0x0132] = datetime_ifd0

    if datetime_original:
        exif.get_ifd(0x8769)[0x9003] = datetime_original

    Image.new("RGB", (8, 8)).save(path, exif=exif)


def folder_state(folder):
    """Return {relative path: file size} of all files in a folder."""
    folder = Path(folder)
    return {
        str(path.relative_to(folder)): path.stat().st_size
        for path in folder.rglob("*")
        if path.is_file()
    }


def make_plan(folder, operation_mode="rename", naming_mode="rename_by_date", sort_mode="year"):
    photos, errors, ignored, _, total = scan_folder(folder)
    return plan_operations(
        photos, folder, errors, ignored, total, sort_mode, operation_mode, naming_mode
    )


class TempFolderTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sortmyphotos_test_"))
        self.photos = self.tmp / "photos"
        self.photos.mkdir()
        self.backup = self.tmp / "data" / "rename_backup.json"
        self.log = self.tmp / "data" / "rename_log.txt"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def real_photo(self, name):
        """Return the path of a real test photo; skip the test without them."""
        if not TEST_PHOTOS.is_dir():
            self.skipTest("real test photos (tests/photos_test) are not available")
        return TEST_PHOTOS / name

    def copy_test_photos(self, names=None):
        self.real_photo("")
        for photo in sorted(TEST_PHOTOS.iterdir()):
            if names is None or photo.name in names:
                shutil.copy2(photo, self.photos / photo.name)

    def execute(self, plan):
        execute_operations(plan, self.photos, self.log, self.backup)


class ExifTests(TempFolderTestCase):
    def test_capture_date_wins_over_edit_date(self):
        path = self.photos / "edited.jpg"
        make_jpeg(path, "2025:06:01 10:00:00", "2020:01:15 08:30:00")
        self.assertEqual(get_exif_date(path), datetime(2020, 1, 15, 8, 30, 0))

    def test_capture_date_only(self):
        path = self.photos / "original_only.jpg"
        make_jpeg(path, datetime_original="2020:01:15 08:30:00")
        self.assertEqual(get_exif_date(path), datetime(2020, 1, 15, 8, 30, 0))

    def test_invalid_capture_date_falls_back_to_datetime(self):
        path = self.photos / "bad.jpg"
        make_jpeg(path, "2019:05:05 05:05:05", "0000:00:00 00:00:00")
        self.assertEqual(get_exif_date(path), datetime(2019, 5, 5, 5, 5, 5))

    def test_no_exif_uses_file_date(self):
        path = self.photos / "plain.jpg"
        make_jpeg(path)
        photo = extract_metadata(path)
        self.assertEqual(photo.date_source, "FILE")

    def test_heic_capture_date(self):
        from core.metadata import HEIC_SUPPORTED

        if not HEIC_SUPPORTED:
            self.skipTest("pillow-heif is not installed")

        exif = Image.Exif()
        exif[0x010F] = "Apple"
        exif[0x0132] = "2025:06:01 10:00:00"
        exif.get_ifd(0x8769)[0x9003] = "2021:07:04 18:20:00"
        path = self.photos / "IMG_0001.HEIC"
        Image.new("RGB", (64, 64)).save(path, format="HEIF", exif=exif)

        photo = extract_metadata(path)
        self.assertEqual(photo.date, datetime(2021, 7, 4, 18, 20, 0))
        self.assertEqual(photo.date_source, "EXIF")
        self.assertEqual(photo.camera_make, "Apple")

    def test_real_test_photos(self):
        expected = {
            "DSC00668.jpg": (datetime(2015, 3, 31, 3, 42, 38), "SONY"),
            "IMG_E4292.JPG": (datetime(2024, 12, 28, 8, 57, 58), "Apple"),
            "P1030098.JPG": (datetime(2010, 8, 5, 13, 3, 59), "Panasonic"),
        }

        for name, (date, make) in expected.items():
            photo = extract_metadata(self.real_photo(name))
            self.assertEqual(photo.date, date, name)
            self.assertEqual(photo.date_source, "EXIF", name)
            self.assertEqual(photo.camera_make, make, name)


class RenameAndUndoTests(TempFolderTestCase):
    def test_rename_then_undo_restores_everything(self):
        self.copy_test_photos()
        before = folder_state(self.photos)

        self.execute(make_plan(self.photos))
        self.assertNotEqual(folder_state(self.photos), before)
        self.assertTrue(self.backup.exists())

        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(folder_state(self.photos), before)

    def test_undo_cannot_run_twice(self):
        self.copy_test_photos({"DSC00668.jpg", "P1030098.JPG"})
        self.execute(make_plan(self.photos))
        self.assertTrue(undo_operations(self.backup))

        with self.assertRaises(FileNotFoundError):
            undo_operations(self.backup)

    def test_undo_after_second_rename_with_older_photo(self):
        self.copy_test_photos({"P1030101.JPG", "DSC00668.jpg", "20250101_001.jpg"})
        self.execute(make_plan(self.photos))

        # An older photo from the same day is added and the folder is renamed again.
        shutil.copy2(self.real_photo("P1030098.JPG"), self.photos / "P1030098.JPG")
        before_second = folder_state(self.photos)
        plan = make_plan(self.photos)
        self.assertEqual(plan.conflicts, [])
        self.execute(plan)

        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(folder_state(self.photos), before_second)

    def test_move_then_undo_removes_empty_folders(self):
        self.copy_test_photos({"DSC00668.jpg", "P1030098.JPG", "IMG_E4292.JPG"})
        before = folder_state(self.photos)

        self.execute(make_plan(self.photos, "move", "rename_by_date", "year_month_day"))
        self.assertTrue((self.photos / "2015" / "03" / "31").is_dir())

        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(folder_state(self.photos), before)
        self.assertEqual([p.name for p in self.photos.iterdir() if p.is_dir()], [])

    @unittest.skipUnless(os.name == "nt", "file locking works this way only on Windows")
    def test_locked_file_rolls_back_everything(self):
        self.copy_test_photos()
        before = folder_state(self.photos)
        plan = make_plan(self.photos)

        # A file late in the order is open in "another program".
        with open(self.photos / "IMG_E4292.JPG", "rb"):
            with self.assertRaises(OperationRolledBackError):
                self.execute(plan)

        self.assertEqual(folder_state(self.photos), before)
        self.assertFalse(self.backup.exists())
        self.assertFalse(Path(str(self.backup) + ".pending").exists())

    @unittest.skipUnless(os.name == "nt", "file locking works this way only on Windows")
    def test_failed_run_keeps_previous_backup(self):
        self.copy_test_photos({"DSC00668.jpg", "P1030098.JPG"})
        self.execute(make_plan(self.photos))
        previous_backup = self.backup.read_text(encoding="utf-8")

        shutil.copy2(self.real_photo("IMG_E4292.JPG"), self.photos / "IMG_E4292.JPG")
        plan = make_plan(self.photos, "move", "keep_original_name")

        with open(self.photos / "IMG_E4292.JPG", "rb"):
            with self.assertRaises(OperationRolledBackError):
                self.execute(plan)

        self.assertEqual(self.backup.read_text(encoding="utf-8"), previous_backup)

    def test_stale_preview_is_refused(self):
        self.copy_test_photos({"DSC00668.jpg", "P1030098.JPG"})
        plan = make_plan(self.photos)
        (self.photos / "DSC00668.jpg").unlink()
        before = folder_state(self.photos)

        with self.assertRaises(PlanOutdatedError):
            self.execute(plan)

        self.assertEqual(folder_state(self.photos), before)


class CopyTests(TempFolderTestCase):
    def test_copy_keeps_previous_undo_backup(self):
        self.copy_test_photos({"DSC00668.jpg", "P1030098.JPG"})
        before = folder_state(self.photos)
        self.execute(make_plan(self.photos, "move", "keep_original_name"))

        other = self.tmp / "other"
        other.mkdir()
        shutil.copy2(self.real_photo("IMG_E4292.JPG"), other / "IMG_E4292.JPG")
        execute_operations(
            make_plan(other, "copy", "keep_original_name"), other, self.log, self.backup
        )
        self.assertTrue((other / "2024" / "IMG_E4292.JPG").exists())

        # Undo still restores the earlier move.
        self.assertEqual(get_backup_summary(self.backup)["operation_mode"], "move")
        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(folder_state(self.photos), before)

    def test_copy_never_overwrites_existing_file(self):
        self.copy_test_photos({"DSC00668.jpg"})
        plan = make_plan(self.photos, "copy", "keep_original_name")

        # A file appears at the target after the preview.
        (self.photos / "2015").mkdir()
        (self.photos / "2015" / "DSC00668.jpg").write_bytes(b"do not overwrite")

        with self.assertRaises(PlanOutdatedError):
            self.execute(plan)

        self.assertEqual(
            (self.photos / "2015" / "DSC00668.jpg").read_bytes(), b"do not overwrite"
        )


class BackupFileTests(TempFolderTestCase):
    def test_backup_contents(self):
        self.copy_test_photos({"DSC00668.jpg"})
        self.execute(make_plan(self.photos))
        data = json.loads(self.backup.read_text(encoding="utf-8"))
        self.assertEqual(Path(data["base_folder"]), self.photos.resolve())
        self.assertEqual(data["operations"][0]["new_name"], "20150331_001.jpg")


class CliTests(unittest.TestCase):
    def test_cli_undo_without_backup_reports_missing_file(self):
        from cli import main as cli_main

        self.assertTrue(cli_main.BACKUP_FILE.startswith(_DATA_DIR))

        with self.assertRaises(FileNotFoundError):
            cli_main.handle_undo(ask_for_confirmation=False)


class GuiSmokeTest(unittest.TestCase):
    def test_main_window_starts(self):
        try:
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 is not installed")

        from gui.window import MainWindow

        app = QApplication.instance() or QApplication([])
        window = MainWindow()
        self.assertTrue(window.backup_file_path.startswith(_DATA_DIR))
        self.assertIn("SortMyPhotos", window.windowTitle())
        window.close()
        app.processEvents()


def tearDownModule():
    shutil.rmtree(_DATA_DIR, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
