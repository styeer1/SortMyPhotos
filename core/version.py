from pathlib import Path

from core.resource_path import resource_path


def get_version() -> str:
    """Return the application version from version.txt, or "" if unavailable."""
    try:
        return Path(resource_path("version.txt")).read_text(encoding="utf-8").strip()
    except OSError:
        return ""
