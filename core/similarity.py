"""Finding series of similar photos (bursts) and choosing the best ones.

How it works:
1. Every photo gets a small "fingerprint" (difference hash, 64 bits) computed
   from a tiny grayscale version of the image. Similar-looking photos have
   fingerprints that differ in only a few bits.
2. Photos are sorted by time. Consecutive photos that look similar (and,
   optionally, were taken within a time limit) form a series.
3. In every series the sharpest photos are kept; the rest are proposed
   for removal (they are moved to a separate folder, never deleted).

Only Pillow is needed. Files are only read here.
"""

from dataclasses import dataclass, field
from datetime import datetime

from PIL import Image, ImageFilter, ImageOps, ImageStat

from core.constants import REJECTED_FOLDER_NAME  # noqa: F401  (re-exported)
from core.i18n import tr

HASH_SIZE = 8                 # 8 x 8 = 64-bit fingerprint
SHARPNESS_SIZE = 512          # sharpness is measured on an image this large

# Maximum number of different fingerprint bits (out of 64) for "similar".
SIMILARITY_THRESHOLDS = {
    "strict": 6,
    "normal": 10,
    "loose": 16,
}
DEFAULT_SIMILARITY = "normal"
DEFAULT_MAX_GAP_SECONDS = 60


class AnalysisCancelled(Exception):
    """The user cancelled the analysis."""


@dataclass
class ImageFingerprint:
    """Fingerprint and sharpness of one image."""

    hash_value: int
    sharpness: float


@dataclass
class SeriesPhoto:
    """One photo inside a series."""

    photo: object            # PhotoFile
    fingerprint: ImageFingerprint
    keep: bool = False


@dataclass
class PhotoSeries:
    """A series of similar photos taken one after another."""

    photos: list = field(default_factory=list)   # list[SeriesPhoto], by time

    @property
    def start(self) -> datetime:
        return self.photos[0].photo.date

    @property
    def end(self) -> datetime:
        return self.photos[-1].photo.date

    @property
    def kept(self):
        return [item for item in self.photos if item.keep]

    @property
    def rejected(self):
        return [item for item in self.photos if not item.keep]


@dataclass
class SeriesAnalysis:
    """Result of the series analysis of one folder."""

    series: list = field(default_factory=list)   # list[PhotoSeries]
    analyzed_images: int = 0
    skipped_videos: int = 0
    unreadable: list = field(default_factory=list)


def hamming_distance(first: int, second: int) -> int:
    """Return the number of different bits between two fingerprints."""
    return (first ^ second).bit_count()


def _load_oriented_gray(path, min_size):
    """Open an image, reduce it quickly, apply EXIF rotation, convert to gray."""
    with Image.open(path) as image:
        # For JPEG this decodes a smaller version directly (much faster).
        image.draft("L", (min_size, min_size))
        image = ImageOps.exif_transpose(image)
        gray = image.convert("L")

    gray.thumbnail((min_size, min_size))
    return gray


def compute_fingerprint(path):
    """Return ImageFingerprint for an image, or None if it cannot be read."""
    try:
        gray = _load_oriented_gray(path, SHARPNESS_SIZE)
    except Exception as error:  # damaged or unsupported image
        print(f"Could not analyze image {path}: {error}")
        return None

    # Difference hash: compare neighbouring pixels of a 9 x 8 image.
    small = gray.resize((HASH_SIZE + 1, HASH_SIZE), Image.Resampling.LANCZOS)
    pixels = small.tobytes()
    hash_value = 0

    for row in range(HASH_SIZE):
        offset = row * (HASH_SIZE + 1)
        for column in range(HASH_SIZE):
            hash_value <<= 1
            if pixels[offset + column] > pixels[offset + column + 1]:
                hash_value |= 1

    # Sharpness: variance of edges (Laplacian). Blurry photos have weak edges.
    edges = gray.filter(ImageFilter.FIND_EDGES)
    sharpness = float(ImageStat.Stat(edges).var[0])

    return ImageFingerprint(hash_value=hash_value, sharpness=sharpness)


def make_thumbnail(path, size=160):
    """Return a small RGB thumbnail (PIL image) with correct rotation, or None."""
    try:
        with Image.open(path) as image:
            image.draft("RGB", (size * 2, size * 2))
            image = ImageOps.exif_transpose(image)
            image = image.convert("RGB")
        image.thumbnail((size, size))
        return image
    except Exception as error:
        print(f"Could not create thumbnail for {path}: {error}")
        return None


def group_into_series(items, max_distance, max_gap_seconds=None):
    """
    Group fingerprinted photos into series.

    items: list of (PhotoFile, ImageFingerprint).
    A photo joins the current series when it looks similar to the previous
    photo and to the first photo of the series, and (if max_gap_seconds is
    set) was taken at most that many seconds after the previous photo.
    Returns only series with at least 2 photos.
    """
    ordered = sorted(items, key=lambda item: (item[0].date, item[0].filename.lower()))
    groups = []
    current = []

    for photo, fingerprint in ordered:
        if current:
            previous_photo, previous_fp = current[-1]
            first_fp = current[0][1]
            gap = (photo.date - previous_photo.date).total_seconds()

            similar = (
                hamming_distance(previous_fp.hash_value, fingerprint.hash_value) <= max_distance
                # Protection against slow drift (e.g. a slow panorama).
                and hamming_distance(first_fp.hash_value, fingerprint.hash_value) <= max_distance * 2
            )
            close_in_time = max_gap_seconds is None or 0 <= gap <= max_gap_seconds

            if similar and close_in_time:
                current.append((photo, fingerprint))
                continue

            groups.append(current)

        current = [(photo, fingerprint)]

    if current:
        groups.append(current)

    return [
        PhotoSeries(photos=[SeriesPhoto(photo=p, fingerprint=f) for p, f in group])
        for group in groups
        if len(group) >= 2
    ]


def choose_best(series, keep_count):
    """Mark the sharpest keep_count photos of a series as kept."""
    ranked = sorted(
        series.photos,
        key=lambda item: (-item.fingerprint.sharpness, item.photo.date, item.photo.filename),
    )
    keep_ids = {id(item) for item in ranked[:max(1, keep_count)]}

    for item in series.photos:
        item.keep = id(item) in keep_ids


def analyze_series(
    photos,
    keep_count=1,
    similarity=DEFAULT_SIMILARITY,
    max_gap_seconds=DEFAULT_MAX_GAP_SECONDS,
    progress_callback=None,
    should_cancel=None,
):
    """
    Find series of similar photos among scanned PhotoFile objects.

    Videos are not analyzed. Series in which nothing would be removed
    (not more photos than keep_count) are not returned.
    """
    max_distance = SIMILARITY_THRESHOLDS.get(similarity, SIMILARITY_THRESHOLDS[DEFAULT_SIMILARITY])
    images = [photo for photo in photos if photo.media_type == "image"]
    analysis = SeriesAnalysis(skipped_videos=len(photos) - len(images))
    items = []

    for index, photo in enumerate(images, start=1):
        if should_cancel is not None and should_cancel():
            raise AnalysisCancelled()

        fingerprint = compute_fingerprint(photo.path)

        if fingerprint is None:
            analysis.unreadable.append(photo.filename)
        else:
            items.append((photo, fingerprint))

        if progress_callback is not None:
            progress_callback(index, len(images), tr("Analyzing {name}").format(name=photo.filename))

    analysis.analyzed_images = len(items)

    # Series are searched within each folder separately (matters when
    # subfolders are scanned): photos in different folders are not joined.
    by_folder = {}
    for item in items:
        by_folder.setdefault(str(item[0].path.parent).lower(), []).append(item)

    series_list = []
    for folder_items in by_folder.values():
        series_list.extend(group_into_series(folder_items, max_distance, max_gap_seconds))
    series_list.sort(key=lambda series: (series.start, str(series.photos[0].photo.path).lower()))

    for series in series_list:
        choose_best(series, keep_count)

    analysis.series = [series for series in series_list if series.rejected]
    return analysis
