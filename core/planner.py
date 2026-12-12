"""Planning rename operations."""

import os
from collections import Counter
from pathlib import Path

from core.constants import DUPLICATES_FOLDER_NAME, REJECTED_FOLDER_NAME
from core.i18n import tr
from core.models import RenameOperation, RenamePlan, RunStats
from core.sorter import build_target_folder, SORT_BY_YEAR
from core.source_detector import detect_source_prefix
from core.time_shift import apply_time_shifts


def _path_key(path):
    """Normalized path for comparing (case-insensitive on Windows)."""
    return os.path.normcase(os.path.abspath(str(path)))


def sort_photos(photos):
    """Return photos sorted by date, then by file name for a stable order."""
    return sorted(photos, key=lambda photo: (photo.date, photo.filename.lower(), str(photo.path).lower()))


def build_rename_operations(
    photos,
    folder_path,
    sort_mode=SORT_BY_YEAR,
    operation_mode="move",
    naming_mode="rename_by_date",
    target_folder_for=None,
):
    """Build rename operations based on selected naming mode.

    target_folder_for(photo) can return the target folder of each photo
    (used for trips); otherwise it follows operation_mode and sort_mode.
    """
    operations = []
    name_counters = {}

    for photo in photos:
        date_for_name = photo.date.strftime("%Y%m%d")

        if naming_mode == "rename_by_date":
            base_name = date_for_name

        elif naming_mode == "rename_by_datetime":
            time_part = photo.date.strftime("%H%M%S")
            base_name = f"{date_for_name}_{time_part}"

        elif naming_mode == "rename_by_short_date":
            short_date = photo.date.strftime("%y%m%d")
            base_name = short_date

        elif naming_mode == "rename_by_source_date":
            source_prefix = detect_source_prefix(photo)
            base_name = f"{source_prefix}_{date_for_name}"

        elif naming_mode == "keep_original_name":
            base_name = None

        else:
            raise ValueError(f"Unsupported naming mode: {naming_mode}")

        if target_folder_for is not None:
            target_folder = target_folder_for(photo)
        elif operation_mode == "rename":
            target_folder = photo.path.parent
        else:
            target_folder = build_target_folder(folder_path, photo.date, sort_mode)

        if naming_mode == "keep_original_name":
            new_name = photo.filename
        else:
            # Numbering is separate for every target folder, so subfolders
            # renamed in place each start at _001.
            counter_key = (_path_key(target_folder), base_name)
            name_counters[counter_key] = name_counters.get(counter_key, 0) + 1
            sequence = name_counters[counter_key]
            new_name = f"{base_name}_{sequence:03d}{photo.extension}"

        target_path = target_folder / new_name

        skipped = (
            photo.filename == new_name
            and _path_key(photo.path.parent) == _path_key(target_folder)
        )

        operation = RenameOperation(
            source_path=photo.path,
            target_path=target_path,
            target_folder=target_folder,
            original_name=photo.filename,
            new_name=new_name,
            date_source=photo.date_source,
            photo_date=photo.date,
            operation_mode=operation_mode,
            naming_mode=naming_mode,
            skipped=skipped,
            skip_reason=tr("Already has the correct name in the correct folder.")
            if skipped
            else "",
            time_shift=photo.time_shift,
        )
        operations.append(operation)

    return operations


def check_name_conflicts(operations):
    """Check for duplicate target names and existing file conflicts."""
    conflicts = []
    planned_targets = set()
    active = [operation for operation in operations if not operation.skipped]
    operation_mode = active[0].operation_mode if active else "move"

    # In rename/move mode, a target may be the current place of another file
    # of the plan, because that file is moved away first. Files that stay
    # (skipped) or copy mode do not free their place.
    if operation_mode == "copy":
        freed_paths = set()
    else:
        freed_paths = {_path_key(operation.source_path) for operation in active}

    for operation in operations:
        target_key = _path_key(operation.target_path)

        if target_key in planned_targets:
            conflicts.append(
                tr("Duplicate target path in plan: {path}").format(path=operation.target_path)
            )
        else:
            planned_targets.add(target_key)

        if (
            not operation.skipped
            and operation.target_path.exists()
            and target_key not in freed_paths
        ):
            conflicts.append(
                tr("Target file already exists: {path}").format(path=operation.target_path)
            )

    return conflicts


def build_run_stats(
    photos,
    operations,
    conflicts,
    scan_errors,
    ignored_files=None,
    total_files=0,
):
    """Build summary statistics for the current run."""
    stats = RunStats()
    stats.files_found = total_files
    stats.exif_dates = sum(1 for photo in photos if photo.date_source == "EXIF")
    stats.video_dates = sum(1 for photo in photos if photo.date_source == "VIDEO")
    stats.name_dates = sum(1 for photo in photos if photo.date_source == "NAME")
    stats.file_dates = sum(1 for photo in photos if photo.date_source == "FILE")
    stats.planned_operations = len(operations)
    stats.skipped = sum(1 for operation in operations if operation.skipped)
    stats.conflicts = len(conflicts)
    stats.errors = scan_errors
    stats.ignored_files = len(ignored_files or [])
    return stats


def build_set_aside_plan(groups, folder_path, aside_folder_name, keep_reason):
    """
    Build a RenamePlan that moves photos not marked to keep into a subfolder.

    groups: lists of items with .photo (PhotoFile) and .keep (bool).
    The relative subfolder path is preserved inside the aside folder, so
    files with the same name from different subfolders do not collide.
    Kept photos are included as skipped operations. Move mode = undo works.
    """
    folder_path = Path(folder_path)
    aside_folder = folder_path / aside_folder_name
    operations = []
    photos = []

    for group in groups:
        for item in group:
            photo = item.photo
            photos.append(photo)

            if item.keep:
                target_folder = photo.path.parent
            else:
                try:
                    relative_parent = photo.path.parent.relative_to(folder_path)
                except ValueError:
                    relative_parent = Path()
                target_folder = aside_folder / relative_parent

            operations.append(
                RenameOperation(
                    source_path=photo.path,
                    target_path=target_folder / photo.filename,
                    target_folder=target_folder,
                    original_name=photo.filename,
                    new_name=photo.filename,
                    date_source=photo.date_source,
                    photo_date=photo.date,
                    operation_mode="move",
                    naming_mode="keep_original_name",
                    skipped=item.keep,
                    skip_reason=keep_reason if item.keep else "",
                )
            )

    conflicts = check_name_conflicts(operations)
    stats = build_run_stats(photos, operations, conflicts, 0, None, len(photos))
    return RenamePlan(photos=photos, operations=operations, conflicts=conflicts, stats=stats)


def build_series_plan(series_list, folder_path):
    """Plan moving rejected photos of series into "_Vyřazené série"."""
    return build_set_aside_plan(
        [series.photos for series in series_list],
        folder_path,
        REJECTED_FOLDER_NAME,
        tr("Kept (best photo of the series)."),
    )


def build_duplicates_plan(duplicate_groups, folder_path):
    """Plan moving extra copies of identical files into "_Duplicity"."""
    return build_set_aside_plan(
        [group.files for group in duplicate_groups],
        folder_path,
        DUPLICATES_FOLDER_NAME,
        tr("Kept (original)."),
    )


def trip_parent_folder(trip):
    """Folder in which the trip's folder is created.

    It is the folder where most of the trip's photos are now, so after sorting
    by year a trip lands in its year: "2024/2024-08 Horní Planá". When the
    photos already are in the trip's folder (running again), its parent is used.
    """
    parents = Counter(photo.path.parent for photo in trip.photos)
    parent = parents.most_common(1)[0][0]
    if parent.name.lower() == trip.folder_name.lower():
        parent = parent.parent
    return parent


def trip_display_folder(trip, folder_path):
    """Trip folder relative to the selected folder, e.g. "2024\\2024-08 Praha"."""
    target = trip_parent_folder(trip) / trip.folder_name
    try:
        return str(target.relative_to(Path(folder_path)))
    except ValueError:
        return str(target)


def build_trips_plan(trips, folder_path, operation_mode="move", naming_mode="keep_original_name",
                     scan_errors=0, ignored_files=None, total_files=0):
    """Plan moving (or copying) photos of each trip into its own folder.

    The trip folder is created where most of its photos are (see
    trip_parent_folder). Photos taken at home are not in the plan.
    """
    folder_path = Path(folder_path)
    folder_by_photo = {}
    photos = []

    for trip in trips:
        target = trip_parent_folder(trip) / trip.folder_name
        for photo in trip.photos:
            folder_by_photo[id(photo)] = target
            photos.append(photo)

    sorted_photos = sort_photos(photos)
    operations = build_rename_operations(
        sorted_photos,
        folder_path,
        SORT_BY_YEAR,
        operation_mode,
        naming_mode,
        target_folder_for=lambda photo: folder_by_photo[id(photo)],
    )
    conflicts = check_name_conflicts(operations)
    stats = build_run_stats(sorted_photos, operations, conflicts, scan_errors,
                            ignored_files, total_files)
    return RenamePlan(photos=sorted_photos, operations=operations,
                      conflicts=conflicts, stats=stats)


def plan_operations(
    photos,
    folder_path,
    scan_errors=0,
    ignored_files=None,
    total_files=0,
    sort_mode=SORT_BY_YEAR,
    operation_mode="move",
    naming_mode="rename_by_date",
):
    """Prepare and validate rename operations."""
    if operation_mode == "rename" and naming_mode == "keep_original_name":
        raise ValueError(
            "Invalid combination: rename in place cannot be used with keep original name."
        )

    sorted_photos = sort_photos(photos)
    operations = build_rename_operations(
        sorted_photos,
        folder_path,
        sort_mode,
        operation_mode,
        naming_mode,
    )
    conflicts = check_name_conflicts(operations)
    stats = build_run_stats(
        sorted_photos,
        operations,
        conflicts,
        scan_errors,
        ignored_files,
        total_files,
    )
    return RenamePlan(
        photos=sorted_photos,
        operations=operations,
        conflicts=conflicts,
        stats=stats,
        settings={
            "folder_path": folder_path,
            "scan_errors": scan_errors,
            "ignored_files": ignored_files,
            "total_files": total_files,
            "sort_mode": sort_mode,
            "operation_mode": operation_mode,
            "naming_mode": naming_mode,
        },
    )


def replan_with_time_shifts(rename_plan, shifts):
    """Apply time shifts ({camera: timedelta}) and build the plan again."""
    apply_time_shifts(rename_plan.photos, shifts)
    return plan_operations(rename_plan.photos, **rename_plan.settings)
