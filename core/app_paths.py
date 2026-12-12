"""Locations of files the application writes (undo backup, log)."""

import os
from pathlib import Path


APP_FOLDER_NAME = "SortMyPhotos"
BACKUP_FILE_NAME = "rename_backup.json"
LOG_FILE_NAME = "rename_log.txt"


def get_app_data_dir() -> Path:
    """
    Return a writable folder for the undo backup and the log.

    The folder next to the program cannot be used: the installed EXE lives in
    Program Files (not writable for normal users) and the one-file EXE runs
    from a temporary folder that is deleted when the program closes.

    The SORTMYPHOTOS_DATA_DIR environment variable overrides the location
    (useful for tests).
    """
    override = os.environ.get("SORTMYPHOTOS_DATA_DIR")

    if override:
        data_dir = Path(override)
    else:
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / ".local" / "share"
        data_dir = base / APP_FOLDER_NAME

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_backup_file_path() -> Path:
    """Return the path of the undo backup file."""
    return get_app_data_dir() / BACKUP_FILE_NAME


def get_log_file_path() -> Path:
    """Return the path of the log file."""
    return get_app_data_dir() / LOG_FILE_NAME
