"""Data models for SortMyPhotos."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


@dataclass
class PhotoFile:
    """Represents one scanned photo file."""

    path: Path
    filename: str
    extension: str
    date: datetime
    date_source: str
    camera_make: str = ""
    media_type: str = "image"
    camera_model: str = ""
    # Correction applied to the date (e.g. a camera with a wrong clock).
    time_shift: timedelta = field(default_factory=timedelta)
    # (latitude, longitude) where the photo was taken, from EXIF GPS.
    gps: Optional[tuple] = None

    @property
    def camera_name(self) -> str:
        """Camera maker and model, e.g. "Canon Canon EOS 450D" -> "Canon EOS 450D"."""
        make = self.camera_make.strip()
        model = self.camera_model.strip()

        if model.lower().startswith(make.lower()):
            return model
        return f"{make} {model}".strip()

    @property
    def full_path(self) -> Path:
        return self.path

    @property
    def stem(self) -> str:
        return self.path.stem


@dataclass
class RenameOperation:
    """Represents one planned file operation."""

    source_path: Path
    target_path: Path
    target_folder: Path
    original_name: str
    new_name: str
    date_source: str
    photo_date: datetime
    operation_mode: str
    naming_mode: str
    skipped: bool = False
    skip_reason: str = ""
    time_shift: timedelta = field(default_factory=timedelta)


@dataclass
class RunStats:
    """Represents summary statistics for one program run."""

    files_found: int = 0
    exif_dates: int = 0
    video_dates: int = 0
    name_dates: int = 0
    file_dates: int = 0
    planned_operations: int = 0
    skipped: int = 0
    conflicts: int = 0
    errors: int = 0
    ignored_files: int = 0


@dataclass
class RenamePlan:
    """Represents the full rename plan."""

    photos: list[PhotoFile] = field(default_factory=list)
    operations: list[RenameOperation] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    stats: RunStats = field(default_factory=RunStats)
    # Arguments plan_operations() was called with, so the plan can be rebuilt
    # (e.g. after a time correction) without scanning the folder again.
    settings: dict = field(default_factory=dict)
    # Extra information shown in the preview (e.g. the list of found trips).
    notes: str = ""