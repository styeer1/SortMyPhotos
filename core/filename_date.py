"""Reading the date from a file name.

Used when a file has no EXIF / video date, which is typical for photos
received via WhatsApp or Signal, screenshots and edited copies.

Examples of recognized names:
    20240321_153045.jpg                 Samsung and most Android phones
    IMG_20240321_153045.jpg             Android
    VID_20240321_153045.mp4             Android video
    PXL_20240321_153045123.jpg          Google Pixel (time in UTC)
    IMG-20240321-WA0001.jpg             WhatsApp (date only)
    signal-2024-03-21-153045.jpg        Signal
    Screenshot_20240321-153045_Chrome.jpg
    Screenshot_2024-03-21-15-30-45-123_com.app.jpg
    Snímek obrazovky 2024-03-21 153045.png
    Screenshot 2024-03-21 at 15.30.45.png
    2024-03-21 15.30.45.jpg
"""

import re
from datetime import datetime, timezone
from pathlib import Path

MIN_YEAR = 1990

# Date: YYYY MM DD, either without separators or with the same separator twice.
_DATE = r"(?P<y>(?:19|20)\d{2})(?P<ds>[-_.]?)(?P<mo>\d{2})(?P=ds)(?P<d>\d{2})"

# Time: HH MM SS (optionally followed by milliseconds), either without
# separators or with the same separator twice.
_TIME = r"(?P<h>\d{2})(?P<ts>[-_.:]?)(?P<mi>\d{2})(?P=ts)(?P<s>\d{2})(?:[-_.]?\d{3})?"

_DATETIME_RE = re.compile(
    r"(?<!\d)" + _DATE + r"(?:[-_ T]|\s+at\s+)" + _TIME + r"(?!\d)",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"(?<!\d)" + _DATE + r"(?!\d)")

# File names whose time is stored in UTC instead of local time.
_UTC_PREFIXES = ("pxl_",)


def _is_plausible(value):
    """Reject dates that are clearly not capture dates."""
    return MIN_YEAR <= value.year <= datetime.now().year + 1


def _utc_to_local(value):
    """Convert a naive UTC datetime to naive local time."""
    return value.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)


def parse_datetime_from_name(file_name):
    """
    Return (datetime, has_time) parsed from a file name, or None.

    has_time is False when the name contains only a date (e.g. WhatsApp).
    """
    stem = Path(file_name).stem

    for match in _DATETIME_RE.finditer(stem):
        try:
            value = datetime(
                int(match["y"]),
                int(match["mo"]),
                int(match["d"]),
                int(match["h"]),
                int(match["mi"]),
                int(match["s"]),
            )
        except ValueError:
            continue

        if not _is_plausible(value):
            continue

        if stem.lower().startswith(_UTC_PREFIXES):
            value = _utc_to_local(value)

        return value, True

    for match in _DATE_RE.finditer(stem):
        try:
            value = datetime(int(match["y"]), int(match["mo"]), int(match["d"]))
        except ValueError:
            continue

        if _is_plausible(value):
            return value, False

    return None


def get_name_date(file_path, file_date=None):
    """
    Return the date from the file name, or None.

    When the name contains only a date, the time is taken from the file
    modification date if it is the same day (often the moment the file
    was received); otherwise midnight is used.
    """
    result = parse_datetime_from_name(Path(file_path).name)

    if result is None:
        return None

    value, has_time = result

    if has_time:
        return value

    if file_date is not None and file_date.date() == value.date():
        return file_date

    return value
