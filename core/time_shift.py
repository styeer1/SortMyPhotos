"""Time correction for cameras with a wrongly set clock.

The shift changes only the date the application uses for names and folders.
The photo files themselves (including EXIF) are not modified.

Shift text format: [+|-][<days>d] <hours>:<minutes>, for example
"+1:00", "-0:30", "+2d", "-1d 3:15". A single number means hours ("+2").
"""

import re
from dataclasses import dataclass
from datetime import timedelta

ALL_CAMERAS = "*"
NO_CAMERA = ""   # files without camera info (videos, edited photos, screenshots)

_SHIFT_RE = re.compile(
    r"^\s*(?P<sign>[+-])?\s*"
    r"(?:(?P<days>\d+)\s*d\s*)?"
    r"(?:(?P<hours>\d+)(?::(?P<minutes>[0-5]?\d))?)?\s*$",
    re.IGNORECASE,
)


def parse_time_shift(text):
    """Parse a shift like "+1:30" or "-2d" into a timedelta. Raises ValueError."""
    match = _SHIFT_RE.match(text or "")

    if not match or not (match.group("days") or match.group("hours")):
        raise ValueError(
            f"Invalid time shift: {text!r}. Use e.g. +1:00, -0:30 or +1d 2:00."
        )

    shift = timedelta(
        days=int(match.group("days") or 0),
        hours=int(match.group("hours") or 0),
        minutes=int(match.group("minutes") or 0),
    )
    return -shift if match.group("sign") == "-" else shift


def format_time_shift(shift):
    """Return a shift as text, e.g. "+1:00", "-1d 2:30", or "" for no shift."""
    if not shift:
        return ""

    sign = "-" if shift < timedelta(0) else "+"
    total_minutes = int(abs(shift).total_seconds() // 60)
    days, rest = divmod(total_minutes, 24 * 60)
    hours, minutes = divmod(rest, 60)

    if days and not rest:
        return f"{sign}{days}d"
    if days:
        return f"{sign}{days}d {hours}:{minutes:02d}"
    return f"{sign}{hours}:{minutes:02d}"


@dataclass
class CameraInfo:
    """Summary of photos taken by one camera."""

    name: str          # NO_CAMERA for files without camera info
    count: int
    first_date: object
    last_date: object


def _original_date(photo):
    return photo.date - photo.time_shift


def list_cameras(photos):
    """Return CameraInfo for every camera in the photos (most photos first)."""
    groups = {}

    for photo in photos:
        groups.setdefault(photo.camera_name, []).append(_original_date(photo))

    cameras = [
        CameraInfo(name=name, count=len(dates), first_date=min(dates), last_date=max(dates))
        for name, dates in groups.items()
    ]
    cameras.sort(key=lambda camera: (camera.name == NO_CAMERA, -camera.count, camera.name.lower()))
    return cameras


def apply_time_shifts(photos, shifts):
    """
    Set the time shift of every photo.

    shifts: {camera name: timedelta}; ALL_CAMERAS applies to every photo whose
    camera has no own entry. Calling it again replaces the previous shifts.
    Returns the number of shifted photos.
    """
    shifted = 0

    for photo in photos:
        original = _original_date(photo)
        shift = shifts.get(photo.camera_name, shifts.get(ALL_CAMERAS, timedelta(0)))
        photo.time_shift = shift
        photo.date = original + shift
        if shift:
            shifted += 1

    return shifted
