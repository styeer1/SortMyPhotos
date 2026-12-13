"""Spotting dates that may be wrong.

A file without a date of capture (no EXIF, no video date, no date in its
name) gets the date it was last changed. That is often the day it was
copied, downloaded or received (e.g. photos sent via WhatsApp), not the day
it was taken. Such dates are "uncertain" and the preview points them out.

Many such files changed within a few minutes of each other were most likely
saved at once (a batch received or copied together), so their dates are
almost certainly wrong.
"""

from dataclasses import dataclass
from datetime import timedelta

from core.metadata import DATE_SOURCE_FILE

UNCERTAIN_DATE_SOURCES = {DATE_SOURCE_FILE}

# Files changed at most this long one after another belong to one batch.
BATCH_GAP = timedelta(minutes=10)
BATCH_MIN_FILES = 5


@dataclass
class SavedBatch:
    """Files with uncertain dates that were saved at about the same time."""

    start: object   # datetime
    end: object     # datetime
    count: int


def has_uncertain_date(date_source):
    """Return True if a date from this source may be wrong."""
    return date_source in UNCERTAIN_DATE_SOURCES


def find_saved_batches(dates, gap=BATCH_GAP, min_files=BATCH_MIN_FILES):
    """Return batches of dates close to each other, the biggest first.

    dates: datetimes of files with uncertain dates (their change dates).
    A batch is a run of dates where each follows the previous one within `gap`.
    """
    batches = []
    current = []

    for date in sorted(dates):
        if current and date - current[-1] > gap:
            batches.append(current)
            current = []
        current.append(date)

    if current:
        batches.append(current)

    result = [
        SavedBatch(start=batch[0], end=batch[-1], count=len(batch))
        for batch in batches
        if len(batch) >= min_files
    ]
    result.sort(key=lambda batch: (-batch.count, batch.start))
    return result
