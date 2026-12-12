"""Executing rename and undo operations.

All operations that move or rename files are done in two phases
(source -> temporary name -> final name). If anything fails in the middle,
every change already made in that run is rolled back, so the folder ends up
exactly as it was before the run.
"""

import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from core.i18n import tr
from core.time_shift import format_time_shift


def shift_text(operation):
    """Return " +1:00" for a time-corrected operation, otherwise ""."""
    text = format_time_shift(getattr(operation, "time_shift", None))
    return f" {text}" if text else ""


TEMP_PREFIX = "__smp_tmp__"
PENDING_SUFFIX = ".pending"
UNDONE_SUFFIX = ".undone"


class OperationRolledBackError(RuntimeError):
    """The operation failed, but every change was reverted successfully."""


class RollbackFailedError(RuntimeError):
    """The operation failed and some files could not be moved back."""

    def __init__(self, message, leftovers):
        super().__init__(message)
        self.leftovers = leftovers


class PlanOutdatedError(RuntimeError):
    """Files changed on disk after the preview was created."""


def _path_key(path):
    """Return a normalized key for comparing paths (case-insensitive on Windows)."""
    return os.path.normcase(os.path.abspath(str(path)))


def _report_progress(progress_callback, current, total, message):
    """Call optional progress callback."""
    if progress_callback is not None:
        progress_callback(current, total, message)


# ---------------------------------------------------------------------------
# Log and backup files
# ---------------------------------------------------------------------------


def write_rename_log(rename_plan, log_path):
    """Append the rename plan to the log file."""
    run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write("=" * 50 + "\n")
        log_file.write(f"Run time: {run_time}\n")
        log_file.write("-" * 50 + "\n")

        for operation in rename_plan.operations:
            log_file.write(
                f"{operation.operation_mode.upper()} | "
                f"{operation.naming_mode.upper()} | "
                f"{operation.original_name} -> {operation.new_name} | "
                f"target folder: {operation.target_folder} "
                f"[{operation.date_source}{shift_text(operation)}]\n"
            )

        log_file.write("\n")


def _append_log_result(log_path, result_text):
    """Append the result of a run to the log file."""
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write(f"Result: {result_text}\n\n")


def _build_backup_data(rename_plan, base_folder):
    """Return the backup dictionary for a plan."""
    backup_data = {
        "base_folder": str(Path(base_folder).resolve()),
        "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "operations": [],
    }

    for operation in rename_plan.operations:
        backup_data["operations"].append(
            {
                "operation_mode": operation.operation_mode,
                "naming_mode": operation.naming_mode,
                "old_path": str(operation.source_path),
                "new_path": str(operation.target_path),
                "old_name": operation.original_name,
                "new_name": operation.new_name,
            }
        )

    return backup_data


def _write_json(path, data):
    """Write JSON data to a file, creating the parent folder if needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as json_file:
        json.dump(data, json_file, indent=4, ensure_ascii=False)


def write_backup_file(rename_plan, backup_path, base_folder):
    """Save base folder and file operations into a backup JSON file."""
    _write_json(backup_path, _build_backup_data(rename_plan, base_folder))


def _pending_path(backup_path):
    """Return the path of the pending backup written before execution."""
    backup_path = Path(backup_path)
    return backup_path.with_name(backup_path.name + PENDING_SUFFIX)


# ---------------------------------------------------------------------------
# Safe two-phase move with rollback
# ---------------------------------------------------------------------------


def _create_missing_folders(folder):
    """Create folder (and parents). Return the folders that were newly created."""
    folder = Path(folder)
    missing = []
    current = folder

    while not current.exists():
        missing.append(current)

        if current.parent == current:
            break

        current = current.parent

    folder.mkdir(parents=True, exist_ok=True)
    # Deepest folder last, so reversing gives the removal order.
    return list(reversed(missing))


def _remove_created_folders(created_folders):
    """Remove folders created by this run if they are empty."""
    for folder in reversed(created_folders):
        try:
            folder.rmdir()
        except OSError:
            pass


def _rollback_moves(items, created_folders):
    """
    Move every item back to its original location.

    Each item is a dict with source, temp, target and state
    ("source", "temp" or "target"). Returns a list of text descriptions
    of files that could not be moved back.
    """
    leftovers = []

    # Phase 1 of rollback: target -> temp (frees the final names first).
    for item in reversed(items):
        if item["state"] != "target":
            continue
        try:
            item["target"].rename(item["temp"])
            item["state"] = "temp"
        except OSError as error:
            leftovers.append(
                f"{item['target']} (should be {item['source']}): {error}"
            )

    # Phase 2 of rollback: temp -> original source.
    for item in reversed(items):
        if item["state"] != "temp":
            continue
        try:
            item["temp"].rename(item["source"])
            item["state"] = "source"
        except OSError as error:
            leftovers.append(
                f"{item['temp']} (should be {item['source']}): {error}"
            )

    _remove_created_folders(created_folders)
    return leftovers


def _safe_move_files(moves, progress_callback=None, total=None, progress_offset=0):
    """
    Move files from source to target in two phases with full rollback.

    moves: list of (source_path, target_path, progress_message) tuples.
    Raises OperationRolledBackError if something failed and all changes
    were reverted, or RollbackFailedError if some files could not be reverted.
    """
    if not moves:
        return

    total = total if total is not None else len(moves)
    token = uuid.uuid4().hex[:8]
    items = []

    # Check everything before touching any file.
    for index, (source, target, message) in enumerate(moves):
        source = Path(source)
        target = Path(target)

        if not source.exists():
            raise FileNotFoundError(f"File does not exist: {source}")

        temp = source.parent / f"{TEMP_PREFIX}{token}_{index}{source.suffix}"

        if temp.exists():
            raise FileExistsError(f"Temporary file already exists: {temp}")

        items.append(
            {
                "source": source,
                "temp": temp,
                "target": target,
                "message": message,
                "state": "source",
            }
        )

    created_folders = []

    try:
        # Phase 1: source -> temporary name.
        for item in items:
            item["source"].rename(item["temp"])
            item["state"] = "temp"

        # Phase 2: temporary name -> final name.
        for position, item in enumerate(items, start=1):
            created_folders.extend(_create_missing_folders(item["target"].parent))

            if item["target"].exists():
                raise FileExistsError(
                    f"Target file already exists: {item['target']}"
                )

            item["temp"].rename(item["target"])
            item["state"] = "target"

            _report_progress(
                progress_callback,
                progress_offset + position,
                total,
                item["message"],
            )

    except BaseException as error:
        leftovers = _rollback_moves(items, created_folders)

        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            raise

        if leftovers:
            raise RollbackFailedError(
                f"Operation failed: {error}\n\n"
                "Some files could not be moved back automatically:\n"
                + "\n".join(f"- {text}" for text in leftovers),
                leftovers,
            ) from error

        raise OperationRolledBackError(
            f"Operation failed and all changes were reverted.\n\nReason: {error}"
        ) from error


# ---------------------------------------------------------------------------
# Executing a plan
# ---------------------------------------------------------------------------


def validate_plan_before_execute(rename_plan):
    """
    Check that the files on disk still match the preview.

    Raises PlanOutdatedError when something changed since the preview,
    so no file is touched on the basis of outdated information.
    """
    if rename_plan.conflicts:
        raise PlanOutdatedError(
            "The plan contains conflicts. Execution is blocked."
        )

    active = [operation for operation in rename_plan.operations if not operation.skipped]

    if not active:
        return

    operation_mode = active[0].operation_mode
    source_keys = {_path_key(operation.source_path) for operation in active}
    target_keys = set()
    problems = []

    for operation in active:
        if not operation.source_path.exists():
            problems.append(f"Source file no longer exists: {operation.source_path}")

        target_key = _path_key(operation.target_path)

        if target_key in target_keys:
            problems.append(f"Duplicate target path: {operation.target_path}")
        target_keys.add(target_key)

        if operation.target_path.exists():
            # In rename/move mode a target may be another file of this plan,
            # because that file will be moved away first.
            if operation_mode == "copy" or target_key not in source_keys:
                problems.append(f"Target file already exists: {operation.target_path}")

    if problems:
        raise PlanOutdatedError(
            "Files changed since the preview was created. "
            "Please create a new preview.\n\n"
            + "\n".join(f"- {problem}" for problem in problems[:20])
        )


def _skip_message(operation):
    print(f"Skipped: {operation.original_name} ({operation.skip_reason})")
    return tr("Skipped: {name}").format(name=operation.original_name)


def _move_message(operation):
    if operation.operation_mode == "rename":
        return tr("Renamed: {old} -> {new}").format(old=operation.original_name, new=operation.new_name)

    if operation.naming_mode == "keep_original_name":
        return tr("Moved: {name}").format(name=operation.original_name)

    return tr("Moved and renamed: {name}").format(name=operation.original_name)


def _execute_moves(rename_plan, progress_callback=None):
    """Execute rename or move operations of a plan safely."""
    operations = rename_plan.operations
    total = len(operations)
    skipped = [operation for operation in operations if operation.skipped]
    active = [operation for operation in operations if not operation.skipped]

    for position, operation in enumerate(skipped, start=1):
        _report_progress(progress_callback, position, total, _skip_message(operation))

    moves = [
        (operation.source_path, operation.target_path, _move_message(operation))
        for operation in active
    ]
    _safe_move_files(moves, progress_callback, total, progress_offset=len(skipped))

    for operation in active:
        print(f"{_move_message(operation)} -> {operation.target_path}")


def execute_rename_in_place(rename_plan, base_folder=None, progress_callback=None):
    """Rename files inside the same folder using a safe two-phase rename."""
    _execute_moves(rename_plan, progress_callback)


def execute_move_to_folders(rename_plan, base_folder=None, progress_callback=None):
    """Move and rename files into target folders using a safe two-phase rename."""
    _execute_moves(rename_plan, progress_callback)


def execute_copy_to_folders(rename_plan, progress_callback=None):
    """Copy files into target folders. On failure, copies made so far are removed."""
    total_operations = len(rename_plan.operations)
    created_files = []
    created_folders = []

    try:
        for index, operation in enumerate(rename_plan.operations):
            if operation.skipped:
                _report_progress(
                    progress_callback,
                    index + 1,
                    total_operations,
                    _skip_message(operation),
                )
                continue

            created_folders.extend(_create_missing_folders(operation.target_folder))

            # Never overwrite an existing file.
            if operation.target_path.exists():
                raise FileExistsError(
                    f"Target file already exists: {operation.target_path}"
                )

            # Register before copying so a partially written file is removed too.
            created_files.append(operation.target_path)
            shutil.copy2(operation.source_path, operation.target_path)

            if operation.naming_mode == "keep_original_name":
                message = tr("Copied: {name}").format(name=operation.original_name)
            else:
                message = tr("Copied and renamed: {name}").format(name=operation.original_name)

            print(f"[{index + 1}/{total_operations}] {message} -> {operation.target_path}")
            _report_progress(progress_callback, index + 1, total_operations, message)

    except BaseException as error:
        leftovers = []

        for copied_file in reversed(created_files):
            try:
                if copied_file.exists():
                    copied_file.unlink()
            except OSError as remove_error:
                leftovers.append(f"{copied_file}: {remove_error}")

        _remove_created_folders(created_folders)

        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            raise

        if leftovers:
            raise RollbackFailedError(
                f"Copy failed: {error}\n\n"
                "Some copied files could not be removed:\n"
                + "\n".join(f"- {text}" for text in leftovers),
                leftovers,
            ) from error

        raise OperationRolledBackError(
            "Copy failed. Copies made in this run were removed; "
            f"original files were not changed.\n\nReason: {error}"
        ) from error


def execute_file_operations(rename_plan, base_folder, progress_callback=None):
    """Execute planned file operations according to operation mode."""
    if not rename_plan.operations:
        return

    operation_mode = rename_plan.operations[0].operation_mode

    if operation_mode == "rename":
        execute_rename_in_place(rename_plan, base_folder, progress_callback)
        return

    if operation_mode == "move":
        execute_move_to_folders(rename_plan, base_folder, progress_callback)
        return

    if operation_mode == "copy":
        execute_copy_to_folders(rename_plan, progress_callback)
        return

    raise ValueError(f"Unsupported operation mode: {operation_mode}")


def execute_operations(
    rename_plan,
    folder_path,
    log_path,
    backup_path,
    progress_callback=None,
):
    """
    Validate the plan, execute it, and save the undo backup.

    - The backup of the previous operation is replaced only after this
      operation finished successfully.
    - Copy mode does not replace the backup, because there is nothing to
      undo; the previous rename/move stays undoable.
    """
    if not rename_plan.operations:
        return

    validate_plan_before_execute(rename_plan)

    operation_mode = rename_plan.operations[0].operation_mode
    uses_backup = operation_mode in {"rename", "move"}
    pending_path = _pending_path(backup_path)

    write_rename_log(rename_plan, log_path)

    if uses_backup:
        # Written before any file is touched, so even after a crash there is
        # a record of what was planned.
        _write_json(pending_path, _build_backup_data(rename_plan, folder_path))

    try:
        execute_file_operations(rename_plan, folder_path, progress_callback)

    except RollbackFailedError:
        # Keep the pending backup: it documents the original paths.
        _append_log_result(log_path, "FAILED - some files could not be moved back")
        raise

    except BaseException:
        if uses_backup and pending_path.exists():
            pending_path.unlink()
        _append_log_result(log_path, "FAILED - all changes were reverted")
        raise

    if uses_backup:
        os.replace(pending_path, backup_path)

    _append_log_result(log_path, "OK")


# ---------------------------------------------------------------------------
# Undo
# ---------------------------------------------------------------------------


def remove_empty_parent_folders(folder_path, stop_folder):
    """Remove empty parent folders up to the stop folder."""
    folder_path = Path(folder_path)
    stop_folder = Path(stop_folder).resolve()

    current_folder = folder_path.resolve()

    if not _path_is_within(current_folder, stop_folder):
        return

    while _path_key(current_folder) != _path_key(stop_folder):
        if not current_folder.exists() or not current_folder.is_dir():
            break

        try:
            current_folder.rmdir()
        except OSError:
            break

        current_folder = current_folder.parent


def _path_is_within(path_to_check: Path, parent_path: Path) -> bool:
    """Return True if path_to_check is inside parent_path or equal to it."""
    try:
        Path(path_to_check).resolve().relative_to(Path(parent_path).resolve())
        return True
    except ValueError:
        return False


def validate_backup_data(backup_data):
    """Validate backup structure and basic path safety before undo."""
    if not isinstance(backup_data, dict):
        raise ValueError(
            "Backup file uses an older or invalid format. "
            "Expected a JSON object with base_folder and operations."
        )

    base_folder_text = backup_data.get("base_folder")
    operations = backup_data.get("operations")

    if not base_folder_text:
        raise ValueError(
            "Backup file does not contain base_folder. "
            "Undo cannot continue safely."
        )

    if operations is None:
        raise ValueError(
            "Backup file does not contain operations. "
            "Undo cannot continue safely."
        )

    if not isinstance(operations, list):
        raise ValueError(
            "Backup file has invalid operations format. "
            "Expected a list of operations."
        )

    if not operations:
        return Path(base_folder_text).resolve(), operations

    base_folder = Path(base_folder_text).resolve()

    for index, item in enumerate(operations, start=1):
        if not isinstance(item, dict):
            raise ValueError(
                f"Backup operation #{index} has invalid format. "
                "Expected an object."
            )

        required_keys = {"operation_mode", "old_path", "new_path", "new_name"}
        missing_keys = required_keys - set(item.keys())

        if missing_keys:
            missing_text = ", ".join(sorted(missing_keys))
            raise ValueError(
                f"Backup operation #{index} is missing required fields: {missing_text}."
            )

        operation_mode = item["operation_mode"]
        old_path = Path(item["old_path"])
        new_path = Path(item["new_path"])

        if operation_mode not in {"rename", "move", "copy"}:
            raise ValueError(
                f"Backup operation #{index} has unsupported operation_mode: "
                f"{operation_mode}"
            )

        if not old_path.is_absolute():
            raise ValueError(
                f"Backup operation #{index} has non-absolute old_path: {old_path}"
            )

        if not new_path.is_absolute():
            raise ValueError(
                f"Backup operation #{index} has non-absolute new_path: {new_path}"
            )

        if not _path_is_within(old_path.parent, base_folder):
            raise ValueError(
                f"Backup operation #{index} is outside base_folder: {old_path}"
            )

        if operation_mode == "rename":
            if _path_key(old_path.parent) != _path_key(new_path.parent):
                raise ValueError(
                    f"Backup operation #{index} is invalid for rename mode: "
                    "old_path and new_path must stay in the same folder."
                )

        if operation_mode in {"move", "copy"}:
            if not _path_is_within(new_path.parent, base_folder):
                raise ValueError(
                    f"Backup operation #{index} is outside base_folder: {new_path}"
                )

    return base_folder, operations


def _load_backup(backup_path):
    """Load and validate a backup file. Return (base_folder, operations)."""
    backup_path = Path(backup_path)

    if not backup_path.exists():
        raise FileNotFoundError(
            f"Backup file does not exist: {backup_path}"
        )

    with backup_path.open("r", encoding="utf-8") as backup_file:
        backup_data = json.load(backup_file)

    return validate_backup_data(backup_data)


def get_backup_summary(backup_path):
    """
    Return a short description of the operation that undo would restore,
    or None if there is no usable backup.
    """
    try:
        base_folder, operations = _load_backup(backup_path)
    except (OSError, ValueError):
        return None

    if not operations:
        return None

    return {
        "base_folder": str(base_folder),
        "operation_mode": operations[0].get("operation_mode", ""),
        "file_count": len(operations),
    }


def undo_operations(backup_path):
    """Restore original file paths using the backup JSON file."""
    backup_path = Path(backup_path)
    base_folder, operations = _load_backup(backup_path)

    if not operations:
        print("Backup file is empty.")
        return False

    operation_mode = operations[0].get("operation_mode", "move")

    if operation_mode == "copy":
        print("\nUndo is not needed for copy mode.")
        print("Original files were not modified.")
        return False

    restore_items = []

    for item in operations:
        old_path = Path(item["old_path"])
        new_path = Path(item["new_path"])

        if operation_mode == "rename":
            current_path = old_path.parent / item["new_name"]
        else:
            current_path = new_path

        if _path_key(old_path) == _path_key(current_path):
            continue  # This file was skipped, nothing to restore.

        restore_items.append((current_path, old_path))

    current_keys = {_path_key(current) for current, _ in restore_items}
    conflicts = []

    for current_path, original_path in restore_items:
        if not current_path.exists():
            conflicts.append(f"File for restore does not exist: {current_path}")

        # The original name may be used by another file of the same operation;
        # that file is moved away first, so it is not a conflict.
        if original_path.exists() and _path_key(original_path) not in current_keys:
            conflicts.append(f"Original path is already occupied: {original_path}")

    if conflicts:
        print("\nUndo cannot continue because of these problems:\n")
        for conflict in conflicts:
            print(f"- {conflict}")
        return False

    moves = [
        (current, original, f"Restored: {current.name} -> {original.name}")
        for current, original in restore_items
    ]
    _safe_move_files(moves)

    for current_path, original_path in restore_items:
        remove_empty_parent_folders(current_path.parent, base_folder)
        print(f"Restored: {current_path.name} -> {original_path}")

    # Mark the backup as used, so the same undo cannot run twice.
    os.replace(backup_path, backup_path.with_name(backup_path.name + UNDONE_SUFFIX))

    return True
