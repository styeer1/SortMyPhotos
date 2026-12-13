"""Tests for finding the same photo in another size or quality (e.g. from WhatsApp)."""

import random
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from PIL import Image  # noqa: E402

from core.constants import DUPLICATES_FOLDER_NAME  # noqa: E402
from core.duplicates import content_fingerprint, find_duplicates  # noqa: E402
from core.planner import build_duplicates_plan  # noqa: E402
from core.renamer import undo_operations  # noqa: E402
from core.scanner import scan_folder  # noqa: E402
from test_features_v12 import TAG_DATETIME_ORIGINAL, TAG_EXIF_IFD, TempFolderTest, tree  # noqa: E402

TAG_ORIENTATION = 0x0112


def scene(seed, size=(1200, 900)):
    """Return a photo-like image: smooth random shapes, different for every seed."""
    rng = random.Random(seed)
    small = Image.new("RGB", (12, 9))
    small.putdata([tuple(rng.randrange(256) for _ in range(3)) for _ in range(12 * 9)])
    return small.resize(size, Image.Resampling.BICUBIC)


def save_original(path, image, taken, orientation=None):
    """Save a full-size photo with an EXIF date, as a phone does."""
    path.parent.mkdir(parents=True, exist_ok=True)
    exif = Image.Exif()
    exif.get_ifd(TAG_EXIF_IFD)[TAG_DATETIME_ORIGINAL] = taken.strftime("%Y:%m:%d %H:%M:%S")
    if orientation:
        exif[TAG_ORIENTATION] = orientation
    image.save(path, "JPEG", quality=92, exif=exif)


def save_whatsapp_copy(path, image):
    """Save a smaller copy with a lower quality and without EXIF, as WhatsApp does."""
    path.parent.mkdir(parents=True, exist_ok=True)
    copy = image.copy()
    copy.thumbnail((400, 400))
    copy.save(path, "JPEG", quality=45)


class SimilarDuplicateTests(TempFolderTest):
    taken = datetime(2024, 8, 23, 14, 6, 17)

    def scan(self):
        photos, *_ = scan_folder(self.folder, recursive=True)
        return photos

    def test_whatsapp_copy_is_found_and_original_kept(self):
        save_original(self.folder / "Trip" / "20240823_029.jpg", scene(1), self.taken)
        save_whatsapp_copy(self.folder / "20241204_072.JPG", scene(1))
        save_original(self.folder / "Trip" / "other.jpg", scene(2), self.taken + timedelta(hours=1))
        save_whatsapp_copy(self.folder / "other_copy.jpg", scene(3))

        photos = self.scan()
        self.assertEqual(find_duplicates(photos).groups, [])

        analysis = find_duplicates(photos, similar=True)
        self.assertEqual(len(analysis.groups), 1)
        group = analysis.groups[0]
        self.assertTrue(group.similar)
        self.assertEqual(
            sorted(item.photo.filename for item in group.files),
            ["20240823_029.jpg", "20241204_072.JPG"],
        )
        self.assertEqual([item.photo.filename for item in group.kept], ["20240823_029.jpg"])
        kept = group.kept[0]
        self.assertEqual((kept.width, kept.height), (1200, 900))
        self.assertEqual(analysis.wasted_bytes, group.removable[0].size)

        before = tree(self.folder)
        self.execute(build_duplicates_plan(analysis.groups, self.folder))
        after = tree(self.folder)
        self.assertIn(f"{DUPLICATES_FOLDER_NAME}/20241204_072.JPG", after)
        self.assertIn("Trip/20240823_029.jpg", after)
        self.assertTrue(undo_operations(self.backup))
        self.assertEqual(tree(self.folder), before)

    def test_exact_copies_and_resized_copy_form_one_group(self):
        save_original(self.folder / "IMG_1.jpg", scene(1), self.taken)
        (self.folder / "IMG_1 (1).jpg").write_bytes((self.folder / "IMG_1.jpg").read_bytes())
        save_whatsapp_copy(self.folder / "IMG-WA0001.jpg", scene(1))

        analysis = find_duplicates(self.scan(), similar=True)
        self.assertEqual(len(analysis.groups), 1)
        group = analysis.groups[0]
        self.assertTrue(group.similar)
        self.assertEqual(len(group.files), 3)
        self.assertEqual([item.photo.filename for item in group.kept], ["IMG_1.jpg"])

    def test_shots_with_different_dates_are_never_joined(self):
        # Two shots of a series look the same but each has its own EXIF date.
        save_original(self.folder / "A.jpg", scene(1), self.taken)
        save_original(self.folder / "B.jpg", scene(1), self.taken + timedelta(seconds=2))
        save_whatsapp_copy(self.folder / "copy.jpg", scene(1))

        analysis = find_duplicates(self.scan(), similar=True)
        self.assertEqual(len(analysis.groups), 1)
        names = sorted(item.photo.filename for item in analysis.groups[0].files)
        self.assertEqual(len(names), 2)
        self.assertIn("copy.jpg", names)
        self.assertEqual([item.photo.filename for item in analysis.groups[0].removable], ["copy.jpg"])

    def test_rotated_original_matches_upright_copy(self):
        # The phone stores the picture lying and an EXIF rotation; the copy is upright.
        upright = scene(4, (900, 1200))
        save_original(
            self.folder / "portrait.jpg",
            upright.transpose(Image.Transpose.ROTATE_90),
            self.taken,
            orientation=6,
        )
        save_whatsapp_copy(self.folder / "portrait_wa.jpg", upright)

        self.assertEqual(content_fingerprint(self.folder / "portrait.jpg")[1:], (900, 1200))
        analysis = find_duplicates(self.scan(), similar=True)
        self.assertEqual(len(analysis.groups), 1)
        self.assertEqual([item.photo.filename for item in analysis.groups[0].kept], ["portrait.jpg"])

    def test_cancel_stops_the_comparison(self):
        from core.similarity import AnalysisCancelled

        save_original(self.folder / "a.jpg", scene(1), self.taken)
        save_whatsapp_copy(self.folder / "b.jpg", scene(1))

        with self.assertRaises(AnalysisCancelled):
            find_duplicates(self.scan(), similar=True, should_cancel=lambda: True)


if __name__ == "__main__":
    unittest.main()
