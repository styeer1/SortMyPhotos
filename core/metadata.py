"""Metadata extraction for media files."""

import os
from datetime import datetime
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from core.filename_date import get_name_date
from core.models import PhotoFile
from core.video_metadata import get_video_date


DATE_SOURCE_EXIF = "EXIF"
DATE_SOURCE_VIDEO = "VIDEO"
DATE_SOURCE_NAME = "NAME"
DATE_SOURCE_FILE = "FILE"


# Optional HEIC/HEIF support. Pillow cannot open HEIC files on its own;
# the pillow-heif package adds that ability. Without it, HEIC files
# fall back to the file modification date.
try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIC_SUPPORTED = True
except ImportError:
    HEIC_SUPPORTED = False


EXIF_SUPPORTED_EXTENSIONS = (
    ".jpg",
    ".jpeg",
    ".tiff",
    ".tif",
    ".png",
    ".webp",
    ".heic",
    ".heif",
)

HEIC_EXTENSIONS = (".heic", ".heif")

# EXIF tag ids
TAG_MAKE = 0x010F
TAG_MODEL = 0x0110
TAG_DATETIME = 0x0132              # IFD0: last modification of the file
TAG_EXIF_IFD_POINTER = 0x8769
TAG_GPS_IFD_POINTER = 0x8825
TAG_DATETIME_ORIGINAL = 0x9003     # Exif IFD: when the photo was taken
TAG_DATETIME_DIGITIZED = 0x9004    # Exif IFD: when the photo was digitized

EXIF_DATE_FORMAT = "%Y:%m:%d %H:%M:%S"


def supports_exif_date(file_path):
    """Return True if the file type can potentially contain readable EXIF date data."""
    extension = Path(file_path).suffix.lower()

    if extension in HEIC_EXTENSIONS and not HEIC_SUPPORTED:
        return False

    return extension in EXIF_SUPPORTED_EXTENSIONS


def _read_exif(photo_path, include_gps=False):
    """
    Return (main_ifd, exif_ifd) dictionaries keyed by tag id
    (with include_gps=True: (main_ifd, exif_ifd, gps_ifd)).

    The date when a photo was taken (DateTimeOriginal) is stored in the
    Exif sub-IFD, not in the main IFD0, so both have to be read.
    Returns two empty dicts when EXIF is unavailable.
    """
    empty = ({}, {}, {}) if include_gps else ({}, {})

    if not supports_exif_date(photo_path):
        return empty

    try:
        with Image.open(photo_path) as image:
            exif_data = image.getexif()
            main_ifd = dict(exif_data.items())
            exif_ifd = dict(exif_data.get_ifd(TAG_EXIF_IFD_POINTER).items())
            gps_ifd = dict(exif_data.get_ifd(TAG_GPS_IFD_POINTER).items()) if include_gps else {}

        return (main_ifd, exif_ifd, gps_ifd) if include_gps else (main_ifd, exif_ifd)

    except UnidentifiedImageError:
        print(f"File is not a valid image: {photo_path}")
    except OSError as error:
        print(f"Error opening file {photo_path}: {error}")
    except Exception as error:
        print(f"Unexpected EXIF read error in {photo_path}: {error}")

    return empty


def _gps_coordinate(value, reference):
    """Convert EXIF degrees/minutes/seconds to decimal degrees."""
    degrees, minutes, seconds = (float(part) for part in value)
    result = degrees + minutes / 60 + seconds / 3600
    if isinstance(reference, bytes):
        reference = reference.decode("ascii", errors="ignore")
    return -result if str(reference).strip().upper() in ("S", "W") else result


def _gps_from_exif(gps_ifd):
    """Return (latitude, longitude) from the EXIF GPS IFD, or None."""
    try:
        latitude = _gps_coordinate(gps_ifd[2], gps_ifd.get(1, "N"))
        longitude = _gps_coordinate(gps_ifd[4], gps_ifd.get(3, "E"))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None

    # 0,0 is written by some apps when the position is unknown.
    if abs(latitude) < 0.0001 and abs(longitude) < 0.0001:
        return None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None

    return (latitude, longitude)


def get_exif_gps(photo_path):
    """Return (latitude, longitude) where the photo was taken, or None."""
    _, _, gps_ifd = _read_exif(photo_path, include_gps=True)
    return _gps_from_exif(gps_ifd)


def _parse_exif_date(value):
    """Parse an EXIF date value. Return None if it is missing or invalid."""
    if isinstance(value, bytes):
        value = value.decode("ascii", errors="ignore")

    if not isinstance(value, str):
        return None

    # Some cameras pad the value with NUL bytes or spaces.
    value = value.strip("\x00 ").strip()

    if not value:
        return None

    try:
        # Only the first 19 characters hold the date and time;
        # some files append sub-seconds or garbage after them.
        return datetime.strptime(value[:19], EXIF_DATE_FORMAT)
    except ValueError:
        # Typical example: "0000:00:00 00:00:00" from a camera without a clock.
        return None


def _date_from_exif(main_ifd, exif_ifd):
    """Return the best available EXIF date, preferring the capture date."""
    candidates = (
        exif_ifd.get(TAG_DATETIME_ORIGINAL),
        exif_ifd.get(TAG_DATETIME_DIGITIZED),
        # Older files sometimes store these in the main IFD.
        main_ifd.get(TAG_DATETIME_ORIGINAL),
        main_ifd.get(TAG_DATETIME_DIGITIZED),
        # Last resort: modification date written by the camera or an editor.
        main_ifd.get(TAG_DATETIME),
    )

    for value in candidates:
        parsed = _parse_exif_date(value)

        if parsed is not None:
            return parsed

    return None


def _text_from_exif(main_ifd, tag):
    """Return a text EXIF value or an empty string."""
    value = main_ifd.get(tag, "")

    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="ignore")

    if isinstance(value, str):
        return value.strip("\x00 ").strip()

    return ""


def _make_from_exif(main_ifd):
    """Return the camera maker from EXIF or an empty string."""
    return _text_from_exif(main_ifd, TAG_MAKE)


def get_exif_date(photo_path):
    """Try to read the photo date from EXIF. Return None if unavailable."""
    main_ifd, exif_ifd = _read_exif(photo_path)
    return _date_from_exif(main_ifd, exif_ifd)


def get_exif_make(photo_path):
    """Try to read camera maker from EXIF. Return empty string if unavailable."""
    main_ifd, _ = _read_exif(photo_path)
    return _make_from_exif(main_ifd)


def get_file_date(photo_path):
    """Return the file modification date."""
    modified_time = os.path.getmtime(photo_path)
    return datetime.fromtimestamp(modified_time)


def _fallback_date(file_path):
    """Return (date, date_source) for a file without an EXIF date."""
    video_date = get_video_date(file_path)

    if video_date is not None:
        return video_date, DATE_SOURCE_VIDEO

    file_date = get_file_date(file_path)
    name_date = get_name_date(file_path, file_date)

    if name_date is not None:
        return name_date, DATE_SOURCE_NAME

    return file_date, DATE_SOURCE_FILE


def extract_metadata(photo_path):
    """
    Build and return a PhotoFile object.

    The date is taken from the first available source:
        EXIF  - photo metadata (capture date)
        VIDEO - video metadata (recording date)
        NAME  - date in the file name (WhatsApp, screenshots, ...)
        FILE  - file modification date
    """
    photo_path = Path(photo_path)

    # Open the file only once and read both values from the same EXIF data.
    main_ifd, exif_ifd, gps_ifd = _read_exif(photo_path, include_gps=True)
    exif_date = _date_from_exif(main_ifd, exif_ifd)
    camera_make = _make_from_exif(main_ifd)
    camera_model = _text_from_exif(main_ifd, TAG_MODEL)

    if exif_date is not None:
        photo_date = exif_date
        date_source = DATE_SOURCE_EXIF
    else:
        photo_date, date_source = _fallback_date(photo_path)

    return PhotoFile(
        path=photo_path,
        filename=photo_path.name,
        extension=photo_path.suffix,
        date=photo_date,
        date_source=date_source,
        camera_make=camera_make,
        camera_model=camera_model,
        gps=_gps_from_exif(gps_ifd),
    )
