"""Reading the recording date from MP4 / MOV / M4V / 3GP videos.

The date is stored in the "mvhd" box inside the "moov" box as the number of
seconds since 1904-01-01. No external library is needed. Only reading is
done; the file is never modified.

Time zone handling (verified on real files):
- iPhone videos contain "com.apple.quicktime.creationdate" with the local
  time and time zone of the recording; it is used first.
- Phones (Android, Samsung, ...) store the mvhd time in UTC, as the
  standard requires; it is converted to local time.
- Cameras (old QuickTime MOV without a file type, Panasonic, Canon, Nikon,
  Sony) store the local time directly; it is used as it is.
"""

import struct
from datetime import datetime, timedelta, timezone
from pathlib import Path

VIDEO_CONTAINER_EXTENSIONS = (".mp4", ".mov", ".m4v", ".3gp")

_MP4_EPOCH = datetime(1904, 1, 1)
_MIN_YEAR = 1990
_MAX_BOXES = 10000  # protection against damaged files
_MAX_META_SIZE = 1_000_000

# File type brands of cameras that write local time into mvhd.
_LOCAL_TIME_BRANDS = {
    b"qt  ",   # QuickTime (cameras; iPhones are recognized by the Apple key)
    b"CAEP",   # Canon
    b"NIKO",   # Nikon
    b"XAVC",   # Sony
    b"MSNV",   # Sony
}

_APPLE_CREATION_KEY = b"com.apple.quicktime.creationdate"


def supports_video_date(file_path):
    """Return True if the video format stores a readable creation date."""
    return Path(file_path).suffix.lower() in VIDEO_CONTAINER_EXTENSIONS


def _iter_boxes(file, start, end):
    """Yield (type, payload_start, box_end) for boxes between start and end."""
    position = start
    count = 0

    while position + 8 <= end and count < _MAX_BOXES:
        count += 1
        file.seek(position)
        header = file.read(8)

        if len(header) < 8:
            return

        size, box_type = struct.unpack(">I4s", header)
        payload_start = position + 8

        if size == 1:  # 64-bit size follows
            large = file.read(8)
            if len(large) < 8:
                return
            size = struct.unpack(">Q", large)[0]
            payload_start = position + 16
        elif size == 0:  # box extends to the end
            size = end - position

        if size < 8:
            return

        box_end = position + size
        yield box_type, payload_start, min(box_end, end)
        position = box_end


def _iter_boxes_in_bytes(data, start=0):
    """Yield (type, payload_bytes) for boxes stored in a bytes object."""
    position = start
    count = 0

    while position + 8 <= len(data) and count < _MAX_BOXES:
        count += 1
        size, box_type = struct.unpack(">I4s", data[position:position + 8])

        if size < 8:
            return

        yield box_type, data[position + 8:position + size]
        position += size


def _read_mvhd_creation_time(file, payload_start):
    """Return creation time in seconds since 1904 from an mvhd box, or None."""
    file.seek(payload_start)
    version_flags = file.read(4)

    if len(version_flags) < 4:
        return None

    if version_flags[0] == 1:
        data = file.read(8)
        return struct.unpack(">Q", data)[0] if len(data) == 8 else None

    data = file.read(4)
    return struct.unpack(">I", data)[0] if len(data) == 4 else None


def _parse_apple_creation_date(meta):
    """
    Return the local recording time from QuickTime metadata (iPhone), or None.

    The value looks like "2024-03-21T15:30:45+0100"; the local time part
    is what the iPhone Photos app shows.
    """
    # QuickTime-style meta starts directly with child boxes;
    # ISO-style meta has 4 bytes of version and flags first.
    start = 0 if meta[4:8] == b"hdlr" else 4
    keys = []
    items = {}

    for box_type, payload in _iter_boxes_in_bytes(meta, start):
        if box_type == b"keys" and len(payload) >= 8:
            count = struct.unpack(">I", payload[4:8])[0]
            position = 8
            for _ in range(count):
                if position + 8 > len(payload):
                    break
                key_size = struct.unpack(">I", payload[position:position + 4])[0]
                if key_size < 8:
                    break
                keys.append(payload[position + 8:position + key_size])
                position += key_size

        elif box_type == b"ilst":
            for index_bytes, item in _iter_boxes_in_bytes(payload):
                index = struct.unpack(">I", index_bytes)[0]
                for data_type, data_payload in _iter_boxes_in_bytes(item):
                    if data_type == b"data" and len(data_payload) > 8:
                        items[index] = data_payload[8:]

    for index, key in enumerate(keys, start=1):
        if key != _APPLE_CREATION_KEY or index not in items:
            continue

        text = items[index].decode("utf-8", errors="ignore").strip()

        try:
            return datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            return None

    return None


def _is_plausible(value):
    return _MIN_YEAR <= value.year <= datetime.now().year + 1


def get_video_date(file_path):
    """
    Return the recording date of a video in local time, or None.

    Returns None for unsupported formats, damaged files and videos without
    a date (for example videos sent via WhatsApp often have it set to zero).
    """
    file_path = Path(file_path)

    if not supports_video_date(file_path):
        return None

    try:
        file_size = file_path.stat().st_size
        brand = None
        seconds = None
        apple_date = None

        with file_path.open("rb") as file:
            for box_type, payload_start, box_end in _iter_boxes(file, 0, file_size):
                if box_type == b"ftyp":
                    file.seek(payload_start)
                    brand = file.read(4)
                    continue

                if box_type != b"moov":
                    continue

                for child_type, child_start, child_end in _iter_boxes(file, payload_start, box_end):
                    if child_type == b"mvhd":
                        seconds = _read_mvhd_creation_time(file, child_start)

                    elif child_type == b"meta" and child_end - child_start <= _MAX_META_SIZE:
                        file.seek(child_start)
                        apple_date = _parse_apple_creation_date(
                            file.read(child_end - child_start)
                        )
                break

        if apple_date is not None and _is_plausible(apple_date):
            return apple_date

        if not seconds:
            return None

        value = _MP4_EPOCH + timedelta(seconds=seconds)

        if not _is_plausible(value):
            return None

        # Old QuickTime files from cameras have no file type box at all.
        if brand is None or brand in _LOCAL_TIME_BRANDS:
            return value

        # Phones store UTC; convert to local time.
        return value.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)

    except (OSError, struct.error, OverflowError, ValueError) as error:
        print(f"Could not read video date from {file_path.name}: {error}")

    return None
