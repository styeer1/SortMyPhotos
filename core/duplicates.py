"""Finding exact duplicates: files with identical content.

Files are compared in three steps, so large folders stay fast:
1. by size (files of different size cannot be identical),
2. by a hash of the first 64 KB,
3. by a SHA-256 hash of the whole file.

Works for photos and videos. Files are only read here.
"""

import hashlib
import re
from dataclasses import dataclass, field

from core.i18n import tr
from core.similarity import AnalysisCancelled

PARTIAL_HASH_BYTES = 64 * 1024
CHUNK_SIZE = 1024 * 1024

# File names that look like a copy, e.g. "IMG_0001 (1).jpg",
# "IMG_0001 - Copy.jpg", "IMG_0001 – kopie.jpg" (Czech Windows), "IMG_0001_copy.jpg".
_COPY_NAME_RE = re.compile(
    r"(\(\d+\)$)|([ _\-–]+(copy|kopie)( \(\d+\))?$)|(^copy of )|(^kopie )",
    re.IGNORECASE,
)


@dataclass
class DuplicateItem:
    """One file of a duplicate group."""

    photo: object        # PhotoFile
    size: int
    keep: bool = False


@dataclass
class DuplicateGroup:
    """Files with identical content."""

    files: list = field(default_factory=list)   # list[DuplicateItem]

    @property
    def size(self):
        return self.files[0].size if self.files else 0

    @property
    def kept(self):
        return [item for item in self.files if item.keep]

    @property
    def removable(self):
        return [item for item in self.files if not item.keep]


@dataclass
class DuplicateAnalysis:
    groups: list = field(default_factory=list)   # list[DuplicateGroup]
    checked_files: int = 0
    unreadable: list = field(default_factory=list)

    @property
    def wasted_bytes(self):
        return sum(group.size * len(group.removable) for group in self.groups)


def looks_like_copy(file_name):
    """Return True if the file name looks like a copy of another file."""
    stem = file_name.rsplit(".", 1)[0]
    return bool(_COPY_NAME_RE.search(stem))


def _hash_file(path, limit=None):
    """Return SHA-256 of the file (or of its first `limit` bytes)."""
    digest = hashlib.sha256()
    remaining = limit

    with open(path, "rb") as file:
        while True:
            size = CHUNK_SIZE if remaining is None else min(CHUNK_SIZE, remaining)
            if size <= 0:
                break
            chunk = file.read(size)
            if not chunk:
                break
            digest.update(chunk)
            if remaining is not None:
                remaining -= len(chunk)

    return digest.hexdigest()


def choose_original(group):
    """
    Mark one file of the group to keep.

    Preference: a name that does not look like a copy, then the oldest file
    (modification date), then the shorter path, then alphabetical order.
    """
    def sort_key(item):
        path = item.photo.path
        try:
            modified = path.stat().st_mtime
        except OSError:
            modified = float("inf")
        return (
            looks_like_copy(path.name),
            modified,
            len(str(path)),
            str(path).lower(),
        )

    best = min(group.files, key=sort_key)

    for item in group.files:
        item.keep = item is best


def find_duplicates(photos, progress_callback=None, should_cancel=None):
    """Find groups of files with identical content among scanned PhotoFile objects."""
    analysis = DuplicateAnalysis(checked_files=len(photos))

    def check_cancel():
        if should_cancel is not None and should_cancel():
            raise AnalysisCancelled()

    # Step 1: group by size.
    by_size = {}

    for photo in photos:
        try:
            size = photo.path.stat().st_size
        except OSError:
            analysis.unreadable.append(photo.filename)
            continue
        if size > 0:
            by_size.setdefault(size, []).append(photo)

    candidates = [(size, group) for size, group in by_size.items() if len(group) > 1]
    total = sum(len(group) for _, group in candidates)
    done = 0
    groups = []

    for size, same_size in candidates:
        # Step 2: hash of the beginning of the file.
        by_partial = {}

        for photo in same_size:
            check_cancel()
            done += 1
            if progress_callback is not None:
                progress_callback(done, total, tr("Comparing {name}").format(name=photo.filename))
            try:
                key = _hash_file(photo.path, PARTIAL_HASH_BYTES)
            except OSError:
                analysis.unreadable.append(photo.filename)
                continue
            by_partial.setdefault(key, []).append(photo)

        # Step 3: hash of the whole file (only when the beginnings match).
        for same_start in by_partial.values():
            if len(same_start) < 2:
                continue

            by_full = {}

            for photo in same_start:
                check_cancel()
                try:
                    key = (
                        _hash_file(photo.path)
                        if size > PARTIAL_HASH_BYTES
                        else "small"   # whole file was already hashed in step 2
                    )
                except OSError:
                    analysis.unreadable.append(photo.filename)
                    continue
                by_full.setdefault(key, []).append(photo)

            for same_content in by_full.values():
                if len(same_content) > 1:
                    group = DuplicateGroup(
                        files=[DuplicateItem(photo=photo, size=size) for photo in same_content]
                    )
                    choose_original(group)
                    groups.append(group)

    groups.sort(key=lambda group: min(str(item.photo.path).lower() for item in group.files))
    analysis.groups = groups
    return analysis
