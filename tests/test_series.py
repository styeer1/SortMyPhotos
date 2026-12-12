"""Tests for finding series of similar photos.

Run from the project folder:
    python -m unittest discover -s tests -v
"""

import os
import random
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

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from core.planner import build_series_plan  # noqa: E402
from core.renamer import execute_operations, undo_operations  # noqa: E402
from core.scanner import scan_folder  # noqa: E402
from core.similarity import (  # noqa: E402
    REJECTED_FOLDER_NAME,
    analyze_series,
    compute_fingerprint,
    hamming_distance,
)

START = datetime(2024, 6, 1, 10, 30, 0)


def scene(kind, shift=0, brightness=0, seed=1):
    """Draw a synthetic photo. kind 'a' and 'b' are different scenes."""
    image = Image.new("RGB", (640, 480))
    draw = ImageDraw.Draw(image)

    for x in range(640):
        value = int(x / 640 * 200) if kind == "a" else int((1 - x / 640) * 200)
        draw.line([(x, 0), (x, 479)], fill=(value, 120, 255 - value))

    if kind == "a":
        draw.rectangle([100 + shift, 80, 300 + shift, 400], fill=(250, 240, 30))
        draw.ellipse([380 + shift, 150, 560 + shift, 330], fill=(20, 20, 20))
    else:
        draw.rectangle([20, 300, 620, 460], fill=(10, 140, 30))
        draw.ellipse([250, 40, 400, 190], fill=(255, 255, 255))

    rng = random.Random(seed)
    for _ in range(400):  # fine texture, so blur lowers sharpness
        x, y = rng.randrange(640), rng.randrange(480)
        draw.point((x, y), fill=(255, 255, 255))

    if brightness:
        image = image.point(lambda value: max(0, min(255, value + brightness)))

    return image


def save_photo(path, image, taken, blur=0):
    if blur:
        image = image.filter(ImageFilter.GaussianBlur(blur))
    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = taken.strftime("%Y:%m:%d %H:%M:%S")
    image.save(path, quality=92, exif=exif)


class SeriesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sortmyphotos_series_"))
        self.folder = self.tmp / "photos"
        self.folder.mkdir()
        self.backup = self.tmp / "data" / "rename_backup.json"
        self.log = self.tmp / "data" / "rename_log.txt"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_burst(self, gap_seconds=1):
        """Burst of 4 similar photos (one blurred), then a different scene."""
        save_photo(self.folder / "IMG_0001.jpg", scene("a", 0, 0, 1), START, blur=3)
        save_photo(self.folder / "IMG_0002.jpg", scene("a", 2, 4, 2), START + timedelta(seconds=gap_seconds))
        save_photo(self.folder / "IMG_0003.jpg", scene("a", 4, -4, 3), START + timedelta(seconds=2 * gap_seconds), blur=1.5)
        save_photo(self.folder / "IMG_0004.jpg", scene("a", 1, 2, 4), START + timedelta(seconds=3 * gap_seconds), blur=2)
        save_photo(self.folder / "IMG_0005.jpg", scene("b"), START + timedelta(seconds=4 * gap_seconds))

    def analyze(self, **kwargs):
        photos, *_ = scan_folder(self.folder)
        return analyze_series(photos, **kwargs)

    def names(self, items):
        return sorted(item.photo.filename for item in items)

    def test_fingerprints_similar_and_different(self):
        self.make_burst()
        fp = {p.name: compute_fingerprint(p) for p in self.folder.iterdir()}
        self.assertLessEqual(hamming_distance(fp["IMG_0001.jpg"].hash_value, fp["IMG_0002.jpg"].hash_value), 10)
        self.assertGreater(hamming_distance(fp["IMG_0002.jpg"].hash_value, fp["IMG_0005.jpg"].hash_value), 16)

    def test_burst_keeps_sharpest_and_ignores_other_scene(self):
        self.make_burst()
        analysis = self.analyze(keep_count=1)

        self.assertEqual(len(analysis.series), 1)
        series = analysis.series[0]
        self.assertEqual(
            self.names(series.photos),
            ["IMG_0001.jpg", "IMG_0002.jpg", "IMG_0003.jpg", "IMG_0004.jpg"],
        )
        self.assertEqual(self.names(series.kept), ["IMG_0002.jpg"])  # the only sharp one

    def test_keep_two(self):
        self.make_burst()
        series = self.analyze(keep_count=2).series[0]
        self.assertEqual(self.names(series.kept), ["IMG_0002.jpg", "IMG_0003.jpg"])

    def test_time_limit(self):
        self.make_burst(gap_seconds=120)
        self.assertEqual(self.analyze(max_gap_seconds=60).series, [])
        self.assertEqual(len(self.analyze(max_gap_seconds=None).series), 1)

    def test_rotated_copy_is_still_similar(self):
        # Same photo saved rotated with EXIF orientation must match.
        image = scene("a")
        save_photo(self.folder / "IMG_0001.jpg", image, START)
        rotated = image.rotate(90, expand=True)  # stored turned counter-clockwise
        exif = Image.Exif()
        exif.get_ifd(0x8769)[0x9003] = (START + timedelta(seconds=1)).strftime("%Y:%m:%d %H:%M:%S")
        exif[0x0112] = 6  # viewer must turn it 90 degrees clockwise
        rotated.save(self.folder / "IMG_0002.jpg", quality=92, exif=exif)

        self.assertEqual(len(self.analyze().series), 1)

    def test_execute_moves_rejected_and_undo_restores(self):
        self.make_burst()
        before = sorted(p.name for p in self.folder.iterdir())
        analysis = self.analyze(keep_count=1)
        plan = build_series_plan(analysis.series, self.folder)
        self.assertEqual(plan.conflicts, [])

        execute_operations(plan, self.folder, self.log, self.backup)

        rejected_folder = self.folder / REJECTED_FOLDER_NAME
        self.assertEqual(
            sorted(p.name for p in rejected_folder.iterdir()),
            ["IMG_0001.jpg", "IMG_0003.jpg", "IMG_0004.jpg"],
        )
        self.assertTrue((self.folder / "IMG_0002.jpg").exists())
        self.assertTrue((self.folder / "IMG_0005.jpg").exists())

        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), before)

    def test_manual_selection_is_respected(self):
        self.make_burst()
        series = self.analyze(keep_count=1).series[0]
        for item in series.photos:
            item.keep = item.photo.filename == "IMG_0004.jpg"

        plan = build_series_plan([series], self.folder)
        moved = sorted(op.original_name for op in plan.operations if not op.skipped)
        self.assertEqual(moved, ["IMG_0001.jpg", "IMG_0002.jpg", "IMG_0003.jpg"])

    def test_existing_file_in_rejected_folder_is_conflict(self):
        self.make_burst()
        (self.folder / REJECTED_FOLDER_NAME).mkdir()
        (self.folder / REJECTED_FOLDER_NAME / "IMG_0001.jpg").write_bytes(b"older")

        plan = build_series_plan(self.analyze().series, self.folder)
        self.assertEqual(len(plan.conflicts), 1)

    def test_videos_are_skipped(self):
        self.make_burst()
        (self.folder / "VID_0001.mp4").write_bytes(b"\x00" * 100)
        analysis = self.analyze()
        self.assertEqual(analysis.skipped_videos, 1)
        self.assertEqual(analysis.analyzed_images, 5)


class SeriesGuiTest(unittest.TestCase):
    def test_series_page_shows_tiles_and_follows_clicks(self):
        try:
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 is not installed")

        from core.similarity import make_thumbnail
        from gui.pages.series_page import SeriesPage

        tmp = Path(tempfile.mkdtemp(prefix="sortmyphotos_series_gui_"))
        try:
            case = SeriesTests()
            case.folder = tmp
            case.make_burst()
            photos, *_ = scan_folder(tmp)
            analysis = analyze_series(photos, keep_count=1)
            thumbs = {
                str(item.photo.path): make_thumbnail(item.photo.path, 150)
                for item in analysis.series[0].photos
            }

            app = QApplication.instance() or QApplication([])
            page = SeriesPage()
            page.load_analysis(analysis, thumbs, str(tmp), 1, "log.txt", "backup.json")

            self.assertEqual(len(page.tiles), 4)
            self.assertIn("Keep: 1", page.summary_label.text())

            blurred = next(t for t in page.tiles if t.series_item.photo.filename == "IMG_0001.jpg")
            blurred.click()  # keep the blurred one too
            self.assertTrue(blurred.series_item.keep)
            self.assertIn("Keep: 2", page.summary_label.text())

            page._reset_selection()
            self.assertIn("Keep: 1", page.summary_label.text())
            app.processEvents()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
