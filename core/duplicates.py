"""Finding duplicates: the same photo or video saved more than once.

Exact duplicates (files with identical content) are compared in three steps,
so large folders stay fast:
1. by size (files of different size cannot be identical),
2. by a hash of the first 64 KB,
3. by a SHA-256 hash of the whole file.

Optionally also the same photo in another size or quality is found, e.g. a
copy sent via WhatsApp or Messenger: it is smaller, saved again with a lower
quality and usually has no EXIF date. Such files differ in every byte, so
photos are compared by their content instead:
- every photo gets a 256-bit "fingerprint" (difference hash) computed from
  a tiny grayscale version of the image; resizing and compression change it
  only a little,
- photos with nearly the same fingerprint and the same aspect ratio are the
  same photo,
- two photos that both have an EXIF date, each a different one, are never
  the same photo (they are two shots of a series, not copies).
The version with the EXIF date and the highest resolution is kept.

Files are only read here.
"""

import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from PIL import Image, ImageOps

from core.i18n import tr
from core.metadata import DATE_SOURCE_EXIF
from core.similarity import AnalysisCancelled

PARTIAL_HASH_BYTES = 64 * 1024
CHUNK_SIZE = 1024 * 1024

CONTENT_HASH_SIZE = 16          # 16 x 16 = 256-bit fingerprint
CONTENT_HASH_BITS = CONTENT_HASH_SIZE * CONTENT_HASH_SIZE
# Maximum number of different fingerprint bits (out of 256) for "the same photo".
# Tested on real photos: WhatsApp copies differ by 1-9 bits, different shots of
# the same scene by 15 and more.
MAX_CONTENT_DISTANCE = 10
MAX_ASPECT_DIFFERENCE = 0.02
CONTENT_WORKERS = 4

_ROTATED_ORIENTATIONS = {5, 6, 7, 8}   # EXIF orientations that swap width and height
_TAG_ORIENTATION = 0x0112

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
    width: int = 0       # pixels (only known for photos compared by content)
    height: int = 0

    @property
    def pixels(self):
        return self.width * self.height


@dataclass
class DuplicateGroup:
    """The same photo or file saved more than once.

    similar=False: all files have exactly the same content.
    similar=True: the same photo in different sizes or qualities.
    """

    files: list = field(default_factory=list)   # list[DuplicateItem]
    similar: bool = False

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
        return sum(item.size for group in self.groups for item in group.removable)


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


def content_fingerprint(path):
    """Return (fingerprint, width, height) of an image, or None if it cannot be read.

    Width and height are the real size of the photo as it is displayed
    (after EXIF rotation).
    """
    try:
        with Image.open(path) as image:
            width, height = image.size
            if image.getexif().get(_TAG_ORIENTATION) in _ROTATED_ORIENTATIONS:
                width, height = height, width
            # For JPEG this decodes a smaller version directly (much faster).
            image.draft("L", (CONTENT_HASH_SIZE * 8, CONTENT_HASH_SIZE * 8))
            image = ImageOps.exif_transpose(image)
            small = image.convert("L").resize(
                (CONTENT_HASH_SIZE + 1, CONTENT_HASH_SIZE), Image.Resampling.LANCZOS
            )
    except Exception as error:  # damaged or unsupported image
        print(f"Could not analyze image {path}: {error}")
        return None

    if not width or not height:
        return None

    # Difference hash: compare neighbouring pixels in every row.
    pixels = small.tobytes()
    value = 0
    for row in range(CONTENT_HASH_SIZE):
        offset = row * (CONTENT_HASH_SIZE + 1)
        for column in range(CONTENT_HASH_SIZE):
            value <<= 1
            if pixels[offset + column] > pixels[offset + column + 1]:
                value |= 1

    return value, width, height


def _sort_key(item, similar):
    path = item.photo.path
    try:
        modified = path.stat().st_mtime
    except OSError:
        modified = float("inf")

    key = (
        looks_like_copy(path.name),
        modified,
        len(str(path)),
        str(path).lower(),
    )

    if similar:
        # The original has the EXIF date and the highest resolution.
        key = (item.photo.date_source != DATE_SOURCE_EXIF, -item.pixels, -item.size) + key

    return key


def choose_original(group):
    """
    Mark one file of the group to keep.

    For the same photo in different versions: the one with the EXIF date,
    then the highest resolution, then the largest file.
    Then (and for exact copies): a name that does not look like a copy,
    then the oldest file (modification date), then the shorter path,
    then alphabetical order.
    """
    best = min(group.files, key=lambda item: _sort_key(item, group.similar))

    for item in group.files:
        item.keep = item is best


def _find_exact_groups(photos, analysis, progress_callback, check_cancel):
    """Return lists of (photo, size) with identical content, single files included."""
    by_size = {}

    for photo in photos:
        try:
            size = photo.path.stat().st_size
        except OSError:
            analysis.unreadable.append(photo.filename)
            continue
        if size > 0:
            by_size.setdefault(size, []).append(photo)

    result = []
    candidates = []

    for size, group in by_size.items():
        if len(group) > 1:
            candidates.append((size, group))
        else:
            result.append([(group[0], size)])

    total = sum(len(group) for _, group in candidates)
    done = 0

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
                result.append([(same_start[0], size)])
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
                result.append([(photo, size) for photo in same_content])

    return result


def _exif_date(photo):
    return photo.date if photo.date_source == DATE_SOURCE_EXIF else None


def _similar_pairs(nodes):
    """Return (distance, i, j) for nodes that look like the same photo, closest first.

    nodes: list of (fingerprint, width, height). Two fingerprints differing in
    at most MAX_CONTENT_DISTANCE bits have at least one of MAX_CONTENT_DISTANCE + 1
    parts identical, so only nodes sharing a part are compared (fast also for
    tens of thousands of photos).
    """
    parts = MAX_CONTENT_DISTANCE + 1
    bounds = [CONTENT_HASH_BITS * k // parts for k in range(parts + 1)]
    buckets = {}

    for index, (value, _, _) in enumerate(nodes):
        for part in range(parts):
            low, high = bounds[part], bounds[part + 1]
            key = (part, (value >> low) & ((1 << (high - low)) - 1))
            buckets.setdefault(key, []).append(index)

    checked = set()
    pairs = []

    for members in buckets.values():
        for position, first in enumerate(members):
            for second in members[position + 1:]:
                if (first, second) in checked:
                    continue
                checked.add((first, second))
                value_a, width_a, height_a = nodes[first]
                value_b, width_b, height_b = nodes[second]
                distance = (value_a ^ value_b).bit_count()
                if distance > MAX_CONTENT_DISTANCE:
                    continue
                if abs(width_a / height_a - width_b / height_b) > MAX_ASPECT_DIFFERENCE:
                    continue
                pairs.append((distance, first, second))

    pairs.sort()
    return pairs


def _merge_similar(exact_groups, progress_callback, check_cancel):
    """Join exact groups that contain the same photo in another size or quality.

    Returns ([(indexes of exact groups, similar flag)], {group index: (width, height)}).
    """
    # One fingerprint per exact group is enough: its files are identical.
    images = [
        index for index, group in enumerate(exact_groups)
        if group[0][0].media_type == "image"
    ]
    nodes = []          # (fingerprint, width, height)
    node_groups = []    # index into exact_groups
    total = len(images)

    with ThreadPoolExecutor(max_workers=CONTENT_WORKERS) as executor:
        results = executor.map(
            lambda index: content_fingerprint(exact_groups[index][0][0].path), images
        )
        try:
            for done, (index, fingerprint) in enumerate(zip(images, results), start=1):
                check_cancel()
                if progress_callback is not None:
                    progress_callback(done, total, tr("Comparing content of {name}").format(
                        name=exact_groups[index][0][0].filename))
                if fingerprint is not None:
                    nodes.append(fingerprint)
                    node_groups.append(index)
        except AnalysisCancelled:
            executor.shutdown(wait=True, cancel_futures=True)
            raise

    # Join the closest pairs first. A joined group never gets two different
    # EXIF dates: those are two different shots, not copies of one photo.
    parent = list(range(len(nodes)))
    dates = [
        {_exif_date(photo) for photo, _ in exact_groups[group]} - {None}
        for group in node_groups
    ]

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for _, first, second in _similar_pairs(nodes):
        root_a, root_b = find(first), find(second)
        if root_a == root_b or len(dates[root_a] | dates[root_b]) > 1:
            continue
        parent[root_b] = root_a
        dates[root_a] |= dates[root_b]

    components = {}
    for node, group in enumerate(node_groups):
        components.setdefault(find(node), []).append(group)

    merged = []
    joined = set()

    for groups in components.values():
        if len(groups) > 1:
            merged.append((groups, True))
            joined.update(groups)

    merged.extend(([index], False) for index in range(len(exact_groups)) if index not in joined)

    sizes = {group: (width, height) for group, (_, width, height) in zip(node_groups, nodes)}
    return merged, sizes


def find_duplicates(photos, progress_callback=None, should_cancel=None, similar=False):
    """Find groups of duplicates among scanned PhotoFile objects.

    similar=True also finds the same photo in another size or quality.
    """
    analysis = DuplicateAnalysis(checked_files=len(photos))

    def check_cancel():
        if should_cancel is not None and should_cancel():
            raise AnalysisCancelled()

    exact_groups = _find_exact_groups(photos, analysis, progress_callback, check_cancel)

    if similar:
        merged, sizes = _merge_similar(exact_groups, progress_callback, check_cancel)
    else:
        merged, sizes = [([index], False) for index in range(len(exact_groups))], {}

    groups = []

    for indexes, is_similar in merged:
        items = []
        for index in indexes:
            width, height = sizes.get(index, (0, 0))
            items.extend(
                DuplicateItem(photo=photo, size=size, width=width, height=height)
                for photo, size in exact_groups[index]
            )
        if len(items) < 2:
            continue
        group = DuplicateGroup(files=items, similar=is_similar)
        choose_original(group)
        groups.append(group)

    groups.sort(key=lambda group: min(str(item.photo.path).lower() for item in group.files))
    analysis.groups = groups
    return analysis
