"""Tests for subfolders, exact duplicates, time correction and translations.

Run from the project folder:
    python -m unittest discover -s tests -v
"""

import ast
import os
import re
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

from core.constants import DUPLICATES_FOLDER_NAME, REJECTED_FOLDER_NAME  # noqa: E402
from core.duplicates import find_duplicates, looks_like_copy  # noqa: E402
from core.i18n import CS_TEXTS, LANGUAGE_CS, LANGUAGE_EN, set_language, tr  # noqa: E402
from core.planner import (  # noqa: E402
    build_duplicates_plan,
    plan_operations,
    replan_with_time_shifts,
)
from core.renamer import execute_operations, undo_operations  # noqa: E402
from core.scanner import scan_folder  # noqa: E402
from core.sorter import SORT_BY_YEAR  # noqa: E402
from core.time_shift import (  # noqa: E402
    ALL_CAMERAS,
    apply_time_shifts,
    format_time_shift,
    list_cameras,
    parse_time_shift,
)

TAG_MAKE, TAG_MODEL, TAG_EXIF_IFD, TAG_DATETIME_ORIGINAL = 0x010F, 0x0110, 0x8769, 0x9003


def save_photo(path, taken, make="", model="", color=(200, 30, 30)):
    """Save a small JPEG with EXIF date (and camera) to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (64, 48), color)
    exif = Image.Exif()
    if make:
        exif[TAG_MAKE] = make
    if model:
        exif[TAG_MODEL] = model
    exif.get_ifd(TAG_EXIF_IFD)[TAG_DATETIME_ORIGINAL] = taken.strftime("%Y:%m:%d %H:%M:%S")
    image.save(path, "JPEG", exif=exif)


def tree(folder):
    """Return sorted relative file paths in folder."""
    return sorted(
        str(path.relative_to(folder)).replace("\\", "/")
        for path in folder.rglob("*")
        if path.is_file()
    )


class TempFolderTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="sortmyphotos_v12_"))
        self.folder = self.temp / "photos"
        self.folder.mkdir()
        self.backup = self.temp / "backup.json"
        self.log = self.temp / "log.txt"

    def tearDown(self):
        shutil.rmtree(self.temp, ignore_errors=True)

    def execute(self, plan):
        self.assertEqual(plan.conflicts, [])
        execute_operations(plan, self.folder, self.log, self.backup)


class SubfolderTests(TempFolderTest):
    def make_tree(self):
        save_photo(self.folder / "a.jpg", datetime(2024, 5, 1, 10, 0))
        save_photo(self.folder / "Trip" / "b.jpg", datetime(2024, 5, 2, 10, 0))
        save_photo(self.folder / "Trip" / "c.jpg", datetime(2024, 5, 2, 11, 0))
        save_photo(self.folder / "Trip" / "Day 2" / "d.jpg", datetime(2024, 5, 2, 12, 0))
        save_photo(self.folder / REJECTED_FOLDER_NAME / "x.jpg", datetime(2024, 5, 2, 10, 0))
        save_photo(self.folder / DUPLICATES_FOLDER_NAME / "y.jpg", datetime(2024, 5, 2, 10, 0))
        (self.folder / "Trip" / "notes.txt").write_text("hello")

    def test_non_recursive_scan_sees_only_top_folder(self):
        self.make_tree()
        photos, errors, ignored, _, total = scan_folder(self.folder)
        self.assertEqual([p.filename for p in photos], ["a.jpg"])
        self.assertEqual(total, 1)

    def test_recursive_scan_skips_app_folders(self):
        self.make_tree()
        photos, errors, ignored, _, total = scan_folder(self.folder, recursive=True)
        self.assertEqual(sorted(p.filename for p in photos), ["a.jpg", "b.jpg", "c.jpg", "d.jpg"])
        self.assertEqual(ignored, [str(Path("Trip/notes.txt"))])
        self.assertEqual(total, 5)

    def test_rename_in_place_keeps_subfolders_and_numbers_per_folder(self):
        self.make_tree()
        before = tree(self.folder)
        photos, errors, ignored, _, total = scan_folder(self.folder, recursive=True)
        plan = plan_operations(photos, self.folder, errors, ignored, total,
                               SORT_BY_YEAR, "rename", "rename_by_date")
        self.execute(plan)

        after = tree(self.folder)
        self.assertIn("20240501_001.jpg", after)
        self.assertIn("Trip/20240502_001.jpg", after)
        self.assertIn("Trip/20240502_002.jpg", after)
        # A different folder starts its own numbering.
        self.assertIn("Trip/Day 2/20240502_001.jpg", after)
        self.assertIn(f"{REJECTED_FOLDER_NAME}/x.jpg", after)

        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(tree(self.folder), before)

    def test_organize_moves_files_from_subfolders(self):
        self.make_tree()
        before = tree(self.folder)
        photos, errors, ignored, _, total = scan_folder(self.folder, recursive=True)
        plan = plan_operations(photos, self.folder, errors, ignored, total,
                               SORT_BY_YEAR, "move", "keep_original_name")
        self.execute(plan)

        after = tree(self.folder)
        for name in ("a.jpg", "b.jpg", "c.jpg", "d.jpg"):
            self.assertIn(f"2024/{name}", after)

        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(tree(self.folder), before)

    def test_same_name_in_two_subfolders_is_a_conflict_when_organizing(self):
        save_photo(self.folder / "A" / "IMG_1.jpg", datetime(2024, 1, 1, 10, 0))
        save_photo(self.folder / "B" / "IMG_1.jpg", datetime(2024, 1, 1, 11, 0))
        photos, errors, ignored, _, total = scan_folder(self.folder, recursive=True)
        plan = plan_operations(photos, self.folder, errors, ignored, total,
                               SORT_BY_YEAR, "move", "keep_original_name")
        self.assertEqual(len(plan.conflicts), 1)

    def test_series_are_not_joined_across_folders(self):
        from core.similarity import analyze_series

        taken = datetime(2024, 1, 1, 10, 0)
        save_photo(self.folder / "A" / "1.jpg", taken)
        save_photo(self.folder / "B" / "2.jpg", taken + timedelta(seconds=1))
        photos, *_ = scan_folder(self.folder, recursive=True)
        self.assertEqual(analyze_series(photos).series, [])


class DuplicateTests(TempFolderTest):
    def test_copy_names(self):
        for name in ("IMG_1 (1).jpg", "IMG_1 - Copy.jpg", "IMG_1 – kopie.jpg",
                     "IMG_1_copy.jpg", "Copy of IMG_1.jpg", "IMG_1 - kopie (2).jpg"):
            self.assertTrue(looks_like_copy(name), name)
        for name in ("IMG_1.jpg", "20240101_001.jpg", "Kopřivnice.jpg"):
            self.assertFalse(looks_like_copy(name), name)

    def test_find_and_move_duplicates(self):
        save_photo(self.folder / "IMG_1.jpg", datetime(2024, 1, 1, 10, 0))
        shutil.copy2(self.folder / "IMG_1.jpg", self.folder / "IMG_1 (1).jpg")
        (self.folder / "Backup").mkdir()
        shutil.copy2(self.folder / "IMG_1.jpg", self.folder / "Backup" / "IMG_1.jpg")
        # Same size and same beginning, different content at the end.
        data = (self.folder / "IMG_1.jpg").read_bytes()
        (self.folder / "almost.jpg").write_bytes(data[:-2] + b"\x00\x00")
        save_photo(self.folder / "other.jpg", datetime(2024, 1, 1, 10, 0), color=(0, 0, 200))
        os.utime(self.folder / "Backup" / "IMG_1.jpg", (1_600_000_000, 1_600_000_000))

        photos, *_ = scan_folder(self.folder, recursive=True)
        analysis = find_duplicates(photos)

        self.assertEqual(len(analysis.groups), 1)
        group = analysis.groups[0]
        self.assertEqual(len(group.files), 3)
        kept = [item.photo.path for item in group.files if item.keep]
        # Names that do not look like a copy win; then the oldest file.
        self.assertEqual(kept, [self.folder / "Backup" / "IMG_1.jpg"])

        before = tree(self.folder)
        plan = build_duplicates_plan(analysis.groups, self.folder)
        self.execute(plan)
        after = tree(self.folder)
        # The relative subfolder is kept inside the duplicates folder.
        self.assertIn(f"{DUPLICATES_FOLDER_NAME}/IMG_1.jpg", after)
        self.assertIn(f"{DUPLICATES_FOLDER_NAME}/IMG_1 (1).jpg", after)
        self.assertIn("Backup/IMG_1.jpg", after)
        self.assertIn("almost.jpg", after)

        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(tree(self.folder), before)

    def test_duplicates_in_subfolder_keep_relative_path(self):
        save_photo(self.folder / "A" / "IMG_1.jpg", datetime(2024, 1, 1, 10, 0))
        (self.folder / "B").mkdir()
        shutil.copy2(self.folder / "A" / "IMG_1.jpg", self.folder / "B" / "IMG_1.jpg")
        os.utime(self.folder / "A" / "IMG_1.jpg", (1_600_000_000, 1_600_000_000))

        photos, *_ = scan_folder(self.folder, recursive=True)
        plan = build_duplicates_plan(find_duplicates(photos).groups, self.folder)
        self.execute(plan)
        self.assertIn(f"{DUPLICATES_FOLDER_NAME}/B/IMG_1.jpg", tree(self.folder))

    def test_empty_files_are_ignored(self):
        (self.folder / "a.jpg").write_bytes(b"")
        (self.folder / "b.jpg").write_bytes(b"")
        photos, *_ = scan_folder(self.folder)
        self.assertEqual(find_duplicates(photos).groups, [])


class TimeShiftTests(TempFolderTest):
    def test_parse_and_format(self):
        cases = {
            "+1:00": timedelta(hours=1),
            "-0:30": timedelta(minutes=-30),
            "+2": timedelta(hours=2),
            "+1d": timedelta(days=1),
            "-1d 3:15": -timedelta(days=1, hours=3, minutes=15),
            "1:05": timedelta(hours=1, minutes=5),
        }
        for text, expected in cases.items():
            self.assertEqual(parse_time_shift(text), expected, text)
            self.assertEqual(parse_time_shift(format_time_shift(expected)), expected)

        for bad in ("", "abc", "+", "1:75", "+-1"):
            with self.assertRaises(ValueError, msg=bad):
                parse_time_shift(bad)

        self.assertEqual(format_time_shift(timedelta(0)), "")
        self.assertEqual(format_time_shift(timedelta(hours=-1)), "-1:00")

    def test_shift_one_camera_and_replan(self):
        save_photo(self.folder / "canon.jpg", datetime(2024, 12, 31, 23, 30), "Canon", "Canon EOS 450D")
        save_photo(self.folder / "phone.jpg", datetime(2025, 1, 1, 0, 40), "samsung", "SM-A356B")

        photos, errors, ignored, _, total = scan_folder(self.folder)
        cameras = {camera.name: camera.count for camera in list_cameras(photos)}
        self.assertEqual(cameras, {"Canon EOS 450D": 1, "samsung SM-A356B": 1})

        plan = plan_operations(photos, self.folder, errors, ignored, total,
                               SORT_BY_YEAR, "rename", "rename_by_datetime")
        names = {op.original_name: op.new_name for op in plan.operations}
        self.assertEqual(names["canon.jpg"], "20241231_233000_001.jpg")

        plan = replan_with_time_shifts(plan, {"Canon EOS 450D": timedelta(hours=1)})
        names = {op.original_name: op.new_name for op in plan.operations}
        self.assertEqual(names["canon.jpg"], "20250101_003000_001.jpg")
        self.assertEqual(names["phone.jpg"], "20250101_004000_001.jpg")

        # Applying again replaces the shift (it does not add up).
        plan = replan_with_time_shifts(plan, {"Canon EOS 450D": timedelta(hours=1)})
        names = {op.original_name: op.new_name for op in plan.operations}
        self.assertEqual(names["canon.jpg"], "20250101_003000_001.jpg")

        # Removing the shift restores the original date; cameras show original times.
        plan = replan_with_time_shifts(plan, {})
        names = {op.original_name: op.new_name for op in plan.operations}
        self.assertEqual(names["canon.jpg"], "20241231_233000_001.jpg")

        # The file itself is not modified by the correction.
        self.execute(replan_with_time_shifts(plan, {"Canon EOS 450D": timedelta(hours=1)}))
        self.assertIn("20250101_003000_001.jpg", tree(self.folder))
        self.assertIn("+1:00", self.log.read_text(encoding="utf-8"))

    def test_all_cameras_shift(self):
        save_photo(self.folder / "a.jpg", datetime(2024, 1, 1, 10, 0), "Canon", "EOS")
        save_photo(self.folder / "b.jpg", datetime(2024, 1, 1, 11, 0))
        photos, *_ = scan_folder(self.folder)
        self.assertEqual(apply_time_shifts(photos, {ALL_CAMERAS: timedelta(minutes=-5)}), 2)
        self.assertEqual(
            sorted(p.date for p in photos),
            [datetime(2024, 1, 1, 9, 55), datetime(2024, 1, 1, 10, 55)],
        )


class TranslationTests(unittest.TestCase):
    def tearDown(self):
        set_language(LANGUAGE_EN)

    def test_every_text_is_translated_with_same_placeholders(self):
        from gui.pages.preview_page import DATE_SOURCE_DESCRIPTIONS

        texts = set(DATE_SOURCE_DESCRIPTIONS.values())
        non_constant = []

        for path in list((PROJECT_DIR / "core").glob("*.py")) + list((PROJECT_DIR / "gui").rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr":
                    argument = node.args[0]
                    if isinstance(argument, ast.Constant):
                        texts.add(argument.value)
                    else:
                        non_constant.append(f"{path.name}:{node.lineno}")

        # Only the date source tooltip (DATE_SOURCE_DESCRIPTIONS) uses a computed text.
        self.assertTrue(all(item.startswith("preview_page.py:") for item in non_constant))
        self.assertLessEqual(len(non_constant), 1)
        missing = sorted(text for text in texts if text not in CS_TEXTS)
        self.assertEqual(missing, [])

        placeholder = re.compile(r"\{(\w*)\}")
        for english, czech in CS_TEXTS.items():
            self.assertEqual(
                sorted(placeholder.findall(english)), sorted(placeholder.findall(czech)), english
            )

    def test_tr_switches_language(self):
        set_language(LANGUAGE_CS)
        self.assertEqual(tr("Back"), "Zpět")
        self.assertEqual(tr("Text without translation"), "Text without translation")
        set_language(LANGUAGE_EN)
        self.assertEqual(tr("Back"), "Back")


if __name__ == "__main__":
    unittest.main()
