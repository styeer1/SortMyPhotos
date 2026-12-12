"""Tests for dates read from file names and video metadata.

Run from the project folder:
    python -m unittest discover -s tests -v
"""

import os
import shutil
import struct
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from core.filename_date import get_name_date, parse_datetime_from_name  # noqa: E402
from core.metadata import extract_metadata  # noqa: E402
from core.video_metadata import get_video_date  # noqa: E402

MP4_EPOCH = datetime(1904, 1, 1, tzinfo=timezone.utc)


def utc_to_local(value):
    return value.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)


def box(box_type, payload):
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


def apple_meta(creation_text):
    """Build a QuickTime meta box with com.apple.quicktime.creationdate."""
    keys_list = [b"com.apple.quicktime.make", b"com.apple.quicktime.creationdate"]
    keys_payload = struct.pack(">II", 0, len(keys_list)) + b"".join(
        struct.pack(">I4s", 8 + len(key), b"mdta") + key for key in keys_list
    )
    items = box(struct.pack(">I", 1), box(b"data", struct.pack(">II", 1, 0) + b"Apple"))
    items += box(
        struct.pack(">I", 2),
        box(b"data", struct.pack(">II", 1, 0) + creation_text.encode("utf-8")),
    )
    hdlr = box(b"hdlr", b"\x00" * 8 + b"mdta" + b"\x00" * 12)
    return box(b"meta", hdlr + box(b"keys", keys_payload) + box(b"ilst", items))


def make_mp4(path, created=None, version=0, moov_last=True, brand=b"isom", extra_moov=b""):
    """Write a minimal MP4 file with an mvhd creation time (None = zero).

    brand=None writes no ftyp box (old QuickTime files from cameras).
    """
    seconds = 0 if created is None else int((created - MP4_EPOCH.replace(tzinfo=None)).total_seconds())

    if version == 1:
        mvhd_payload = bytes([1, 0, 0, 0]) + struct.pack(">QQ", seconds, seconds) + b"\x00" * 88
    else:
        mvhd_payload = bytes([0, 0, 0, 0]) + struct.pack(">II", seconds, seconds) + b"\x00" * 88

    ftyp = box(b"ftyp", brand + b"\x00\x00\x02\x00" + brand) if brand else b""
    mdat = box(b"mdat", b"\x00" * 5000)
    moov = box(b"moov", box(b"mvhd", mvhd_payload) + extra_moov + box(b"trak", b"\x00" * 50))
    content = ftyp + (mdat + moov if moov_last else moov + mdat)
    Path(path).write_bytes(content)


class FileNameDateTests(unittest.TestCase):
    DATETIME_CASES = {
        "20240321_153045.jpg": datetime(2024, 3, 21, 15, 30, 45),
        "20240321_153045(0).jpg": datetime(2024, 3, 21, 15, 30, 45),
        "IMG_20240321_153045.jpg": datetime(2024, 3, 21, 15, 30, 45),
        "VID_20240321_153045.mp4": datetime(2024, 3, 21, 15, 30, 45),
        "signal-2024-03-21-153045.jpg": datetime(2024, 3, 21, 15, 30, 45),
        "signal-2024-03-21-15-30-45-123.jpg": datetime(2024, 3, 21, 15, 30, 45),
        "Screenshot_20240321-153045_Chrome.jpg": datetime(2024, 3, 21, 15, 30, 45),
        "Screenshot_2024-03-21-15-30-45-123_com.app.jpg": datetime(2024, 3, 21, 15, 30, 45),
        "Snímek obrazovky 2024-03-21 153045.png": datetime(2024, 3, 21, 15, 30, 45),
        "Screenshot 2024-03-21 at 15.30.45.png": datetime(2024, 3, 21, 15, 30, 45),
        "2024-03-21 15.30.45.jpg": datetime(2024, 3, 21, 15, 30, 45),
        "20240321_153045_001.jpg": datetime(2024, 3, 21, 15, 30, 45),
    }

    DATE_ONLY_CASES = {
        "IMG-20240321-WA0001.jpg": datetime(2024, 3, 21),
        "VID-20240321-WA0012.mp4": datetime(2024, 3, 21),
        "20240321_001.jpg": datetime(2024, 3, 21),
        "whatsapp_20240321_001.jpg": datetime(2024, 3, 21),
    }

    NO_DATE_CASES = [
        "IMG_1234.HEIC",
        "DSC00668.jpg",
        "P1030098.JPG",
        "XVBX5884.JPG",
        "received_1234567890123456.jpeg",
        "394613775_728351226000051_5623033438554924321_n.jpg",
        "20241345_120000.jpg",   # month 13
        "18990321_120000.jpg",   # implausible year
        "photo_12345678.jpg",
    ]

    def test_names_with_date_and_time(self):
        for name, expected in self.DATETIME_CASES.items():
            with self.subTest(name=name):
                self.assertEqual(parse_datetime_from_name(name), (expected, True))

    def test_names_with_date_only(self):
        for name, expected in self.DATE_ONLY_CASES.items():
            with self.subTest(name=name):
                self.assertEqual(parse_datetime_from_name(name), (expected, False))

    def test_names_without_date(self):
        for name in self.NO_DATE_CASES:
            with self.subTest(name=name):
                self.assertIsNone(parse_datetime_from_name(name))

    def test_pixel_names_are_utc(self):
        value, has_time = parse_datetime_from_name("PXL_20240321_153045123.jpg")
        self.assertTrue(has_time)
        self.assertEqual(value, utc_to_local(datetime(2024, 3, 21, 15, 30, 45)))

    def test_whatsapp_uses_time_of_same_day(self):
        received = datetime(2024, 3, 21, 18, 5, 0)
        self.assertEqual(get_name_date("IMG-20240321-WA0001.jpg", received), received)

    def test_whatsapp_other_day_uses_midnight(self):
        copied_later = datetime(2025, 1, 2, 9, 0, 0)
        self.assertEqual(
            get_name_date("IMG-20240321-WA0001.jpg", copied_later),
            datetime(2024, 3, 21),
        )


class VideoDateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sortmyphotos_video_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_mvhd_version_0_moov_at_end(self):
        path = self.tmp / "clip.mp4"
        make_mp4(path, datetime(2023, 7, 4, 10, 0, 0), version=0, moov_last=True)
        self.assertEqual(get_video_date(path), utc_to_local(datetime(2023, 7, 4, 10, 0, 0)))

    def test_mvhd_version_1_moov_first(self):
        path = self.tmp / "clip.mov"
        make_mp4(path, datetime(2021, 12, 24, 18, 30, 15), version=1, moov_last=False)
        self.assertEqual(get_video_date(path), utc_to_local(datetime(2021, 12, 24, 18, 30, 15)))

    def test_old_quicktime_camera_video_is_local_time(self):
        # Panasonic MOV files have no ftyp box and store local time.
        path = self.tmp / "P1000025.MOV"
        make_mp4(path, datetime(2009, 2, 28, 11, 26, 48), brand=None)
        self.assertEqual(get_video_date(path), datetime(2009, 2, 28, 11, 26, 48))

    def test_quicktime_and_camera_brands_are_local_time(self):
        for brand in (b"qt  ", b"CAEP", b"NIKO", b"XAVC"):
            with self.subTest(brand=brand):
                path = self.tmp / "camera.mov"
                make_mp4(path, datetime(2015, 5, 1, 12, 0, 0), brand=brand)
                self.assertEqual(get_video_date(path), datetime(2015, 5, 1, 12, 0, 0))

    def test_phone_mp4_is_converted_from_utc(self):
        path = self.tmp / "20240601_120000.mp4"
        make_mp4(path, datetime(2024, 6, 1, 10, 0, 0), brand=b"mp42")
        self.assertEqual(get_video_date(path), utc_to_local(datetime(2024, 6, 1, 10, 0, 0)))

    def test_iphone_creation_date_with_time_zone(self):
        # mvhd holds UTC (08:30), the Apple key holds local time in Croatia (10:30).
        path = self.tmp / "IMG_1234.MOV"
        make_mp4(
            path,
            datetime(2024, 6, 1, 8, 30, 0),
            brand=b"qt  ",
            extra_moov=apple_meta("2024-06-01T10:30:00+0200"),
        )
        self.assertEqual(get_video_date(path), datetime(2024, 6, 1, 10, 30, 0))

    def test_zero_date_is_ignored(self):
        path = self.tmp / "clip.mp4"
        make_mp4(path, None)
        self.assertIsNone(get_video_date(path))

    def test_damaged_file_does_not_crash(self):
        path = self.tmp / "broken.mp4"
        path.write_bytes(b"\x00\x00\x00\x10moov\xff\xff")
        self.assertIsNone(get_video_date(path))

    def test_not_a_video(self):
        path = self.tmp / "text.mp4"
        path.write_text("hello", encoding="utf-8")
        self.assertIsNone(get_video_date(path))

    def test_extract_metadata_prefers_video_date_over_name(self):
        path = self.tmp / "VID_20240321_153045.mp4"
        make_mp4(path, datetime(2023, 7, 4, 10, 0, 0))
        photo = extract_metadata(path)
        self.assertEqual(photo.date_source, "VIDEO")
        self.assertEqual(photo.date, utc_to_local(datetime(2023, 7, 4, 10, 0, 0)))

    def test_whatsapp_video_without_date_uses_name(self):
        path = self.tmp / "VID-20240321-WA0001.mp4"
        make_mp4(path, None)
        later = (datetime(2025, 1, 2, 9, 0, 0)).timestamp()
        os.utime(path, (later, later))
        photo = extract_metadata(path)
        self.assertEqual(photo.date_source, "NAME")
        self.assertEqual(photo.date, datetime(2024, 3, 21))

    def test_image_without_exif_uses_name(self):
        from PIL import Image

        path = self.tmp / "Screenshot_20240321-153045.png"
        Image.new("RGB", (8, 8)).save(path)
        photo = extract_metadata(path)
        self.assertEqual(photo.date_source, "NAME")
        self.assertEqual(photo.date, datetime(2024, 3, 21, 15, 30, 45))

    def test_no_source_falls_back_to_file_date(self):
        path = self.tmp / "IMG_1234.mp4"
        make_mp4(path, None)
        photo = extract_metadata(path)
        self.assertEqual(photo.date_source, "FILE")


if __name__ == "__main__":
    unittest.main()
