"""Names shared by several modules."""

# Folders created by the application inside the selected folder.
# They are never scanned, so set-aside photos are not processed again.
REJECTED_FOLDER_NAME = "_Vyřazené série"
DUPLICATES_FOLDER_NAME = "_Duplicity"

APP_FOLDER_NAMES = {REJECTED_FOLDER_NAME, DUPLICATES_FOLDER_NAME}

# System folders that are never scanned.
SYSTEM_FOLDER_NAMES = {"$recycle.bin", "system volume information"}
