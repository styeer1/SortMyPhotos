"""CLI entry point for SortMyPhotos."""

import argparse

from core.app_paths import get_backup_file_path, get_log_file_path
from core.constants import DUPLICATES_FOLDER_NAME
from core.duplicates import find_duplicates
from core.planner import (
    build_duplicates_plan,
    build_series_plan,
    build_trips_plan,
    plan_operations,
    trip_display_folder,
)
from core.renamer import execute_operations, undo_operations
from core.scanner import scan_folder
from core.similarity import REJECTED_FOLDER_NAME, analyze_series
from core.sorter import SORT_BY_DAY, SORT_BY_MONTH, SORT_BY_YEAR
from core.trips import find_trips
from core.time_shift import ALL_CAMERAS, apply_time_shifts, format_time_shift, list_cameras, parse_time_shift


RESET = "\033[0m"
BOLD = "\033[1m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
CYAN = "\033[36m"

# Shared with the GUI, so undo works no matter which one made the change.
LOG_FILE = str(get_log_file_path())
BACKUP_FILE = str(get_backup_file_path())


def color_text(text, color):
    """Return text wrapped in ANSI color codes."""
    return f"{color}{text}{RESET}"


def success_text(text):
    """Return success-colored text."""
    return color_text(text, GREEN)


def warning_text(text):
    """Return warning-colored text."""
    return color_text(text, YELLOW)


def error_text(text):
    """Return error-colored text."""
    return color_text(text, RED)


def info_text(text):
    """Return info-colored text."""
    return color_text(text, CYAN)


def section_title(text):
    """Return a styled section title."""
    return f"\n{BOLD}{text}{RESET}\n"


def parse_arguments():
    """Parse command-line arguments for CLI mode."""
    parser = argparse.ArgumentParser(
        description="SortMyPhotos CLI tool for renaming and organizing media files."
    )

    parser.add_argument(
        "--path",
        help="Path to the folder with media files. If omitted, you will be asked.",
    )

    parser.add_argument(
        "--action",
        choices=["rename", "organize", "rename_and_organize", "trips", "series", "duplicates"],
        help=(
            "Action to perform: "
            "rename = rename files in place, "
            "organize = move/copy into folders and keep original names, "
            "rename_and_organize = move/copy into folders and rename by date, "
            "series = move away similar photos from series, keep the sharpest, "
            "duplicates = move away extra copies of identical files, "
            "trips = move photos from trips into folders named after the place."
        ),
    )

    parser.add_argument(
        "--min-distance",
        type=int,
        default=30,
        help="Trips action: minimum distance from home in km (default 30).",
    )

    parser.add_argument(
        "--min-photos",
        type=int,
        default=6,
        help="Trips action: minimum number of files in a trip (default 6).",
    )

    parser.add_argument(
        "--rename",
        action="store_true",
        help="Trips action: rename files by date (YYYYMMDD_001) instead of keeping names.",
    )

    parser.add_argument(
        "--subfolders",
        action="store_true",
        help="Also process files in all subfolders.",
    )

    parser.add_argument(
        "--similar",
        action="store_true",
        help=(
            "Duplicates action: also find the same photo in another size or quality "
            "(e.g. sent via WhatsApp). The version with the date and the highest "
            "resolution is kept."
        ),
    )

    parser.add_argument(
        "--time-shift",
        action="append",
        default=[],
        metavar="[CAMERA=]SHIFT",
        help=(
            "Correct the time of a camera with a wrong clock, e.g. "
            "--time-shift \"Canon EOS 450D=+1:00\" or --time-shift -0:30 (all files). "
            "Can be used more times. Only names/folders use it, files are not changed. "
            "Use --list-cameras to see camera names."
        ),
    )

    parser.add_argument(
        "--list-cameras",
        action="store_true",
        help="Only list cameras found in the folder (for --time-shift) and exit.",
    )

    parser.add_argument(
        "--keep",
        type=int,
        choices=[1, 2, 3],
        default=1,
        help="Series action: how many photos to keep from each series (default 1).",
    )

    parser.add_argument(
        "--similarity",
        choices=["strict", "normal", "loose"],
        default="normal",
        help="Series action: how similar photos must look (default normal).",
    )

    parser.add_argument(
        "--max-gap",
        type=int,
        default=60,
        help="Series action: maximum seconds between photos, 0 = no limit (default 60).",
    )

    parser.add_argument(
        "--structure",
        choices=["year", "year_month", "year_month_day"],
        help="Folder structure for organize actions.",
    )

    parser.add_argument(
        "--copy",
        action="store_true",
        help="Use copy mode instead of move mode for organize actions.",
    )

    parser.add_argument(
        "--preview",
        action="store_true",
        help="Show preview only without changing files.",
    )

    parser.add_argument(
        "--undo",
        action="store_true",
        help="Undo the last operation.",
    )

    return parser.parse_args()


def print_header():
    """Print the program header."""
    print(f"\n{BOLD}SortMyPhotos{RESET}")
    print("----------------")
    
    
def print_photos(photos, title):
    """Print a list of photos with date and date source."""
    print(f"\n{title}\n")

    for photo in photos:
        print(
            f"{photo.filename} -> "
            f"{photo.date.strftime('%Y-%m-%d %H:%M:%S')} "
            f"[{photo.date_source}]"
        )


def print_preview(rename_plan):
    """Print the planned file operations in a table layout."""
    print("\nPreview:\n")

    old_width = 30
    new_width = 22
    target_width = 30
    source_width = 6
    status_width = 6

    header = (
        f"{'OLD NAME':<{old_width}} "
        f"{'NEW NAME':<{new_width}} "
        f"{'TARGET':<{target_width}} "
        f"{'SRC':<{source_width}} "
        f"{'STATUS':<{status_width}}"
    )
    print(header)
    print("-" * len(header))

    for operation in rename_plan.operations:
        status = "SKIP" if operation.skipped else "OK"

        if operation.operation_mode == "rename":
            target_text = "same folder"
        else:
            target_text = str(operation.target_folder)

        old_name = operation.original_name[:old_width - 1]
        new_name = operation.new_name[:new_width - 1]
        target_text = target_text[:target_width - 1]

        print(
            f"{old_name:<{old_width}} "
            f"{new_name:<{new_width}} "
            f"{target_text:<{target_width}} "
            f"{operation.date_source:<{source_width}} "
            f"{status:<{status_width}}"
        )


def print_conflicts(conflicts):
    """Print detected naming conflicts."""
    print(section_title("Conflicts were found:"))

    for conflict in conflicts:
        print(error_text(f"- {conflict}"))


def print_ignored_files(ignored_files):
    """Print ignored unsupported files."""
    if not ignored_files:
        return

    print(section_title("Ignored unsupported files:"))

    for file_name in ignored_files:
        print(warning_text(f"- {file_name}"))


def print_file_type_stats(file_type_counts):
    """Print statistics for supported file types."""
    if not file_type_counts:
        return

    print(section_title("Supported file type statistics:"))

    for extension, count in file_type_counts.items():
        print(info_text(f"{extension}: {count}"))


def print_stats(stats):
    """Print summary statistics for the current run."""
    print(section_title("Run statistics:"))
    print(info_text(f"Files found: {stats.files_found}"))
    print(info_text(f"EXIF dates: {stats.exif_dates}"))
    print(info_text(f"Video dates: {stats.video_dates}"))
    print(info_text(f"File name dates: {stats.name_dates}"))
    print(info_text(f"File modification dates: {stats.file_dates}"))
    print(info_text(f"Planned operations: {stats.planned_operations}"))
    print(info_text(f"Skipped: {stats.skipped}"))
    print(info_text(f"Ignored unsupported files: {stats.ignored_files}"))
    print(info_text(f"Conflicts: {stats.conflicts}"))
    print(info_text(f"Errors: {stats.errors}"))

    if stats.file_dates:
        print(warning_text(
            f"Warning: {stats.file_dates} file(s) have no date of capture and use the file "
            "modification date. It is often the day the file was copied, downloaded or "
            "received (e.g. via WhatsApp), not the day it was taken. They are marked FILE."
        ))


def print_operation_summary(rename_plan):
    """Print a short operation summary before confirmation."""
    total_files = len(rename_plan.operations)
    skipped_files = sum(1 for operation in rename_plan.operations if operation.skipped)
    active_files = total_files - skipped_files

    operation_mode = (
        rename_plan.operations[0].operation_mode
        if rename_plan.operations
        else "unknown"
    )
    naming_mode = (
        rename_plan.operations[0].naming_mode
        if rename_plan.operations
        else "unknown"
    )

    print(section_title("Operation summary:"))
    print(info_text(f"Files to process: {total_files}"))
    print(info_text(f"Files with changes: {active_files}"))
    print(info_text(f"Files skipped: {skipped_files}"))
    print(info_text(f"Operation mode: {operation_mode}"))
    print(info_text(f"Naming mode: {naming_mode}"))


def print_completion_summary(rename_plan):
    """Print a short summary after successful execution."""
    total_files = len(rename_plan.operations)
    skipped_files = sum(1 for operation in rename_plan.operations if operation.skipped)
    changed_files = total_files - skipped_files

    print(section_title("Completed operation summary:"))
    print(success_text(f"Processed files: {total_files}"))
    print(success_text(f"Changed files: {changed_files}"))
    print(success_text(f"Skipped files: {skipped_files}"))


def get_sort_mode_label(sort_mode):
    """Return a user-friendly label for the selected folder structure."""
    labels = {
        SORT_BY_YEAR: "YEAR",
        SORT_BY_MONTH: "YEAR/MONTH",
        SORT_BY_DAY: "YEAR/MONTH/DAY",
    }
    return labels.get(sort_mode, sort_mode)


def get_action_label(action):
    """Return a user-friendly label for the selected action."""
    labels = {
        "rename_photos": "Rename photos",
        "organize_photos": "Organize photos into folders",
        "rename_and_organize": "Rename and organize photos",
        "find_series": "Remove similar photos (series)",
        "find_duplicates": "Remove duplicates",
        "sort_trips": "Sort trips by location",
        "undo": "Undo last operation",
    }
    return labels.get(action, action)


def ask_action():
    """Ask the user what they want to do."""
    print("\nChoose action:")
    print("1 - Rename photos")
    print("2 - Organize photos into folders")
    print("3 - Rename and organize photos")
    print("4 - Undo last operation")
    print("5 - Remove similar photos (series)")
    print("6 - Remove exact duplicates")
    print("7 - Sort trips by location")

    choice = input("Enter choice (1/2/3/4/5/6/7): ").strip()

    if choice == "7":
        return "sort_trips"
    if choice == "5":
        return "find_series"
    if choice == "6":
        return "find_duplicates"

    if choice == "1":
        return "rename_photos"
    if choice == "2":
        return "organize_photos"
    if choice == "3":
        return "rename_and_organize"
    if choice == "4":
        return "undo"

    print(error_text("Invalid choice."))
    return None


def ask_sort_mode():
    """Ask the user which folder structure should be used."""
    print("\nChoose folder structure:")
    print("1 - YEAR")
    print("2 - YEAR/MONTH")
    print("3 - YEAR/MONTH/DAY")

    choice = input("Enter choice (1/2/3): ").strip()

    if choice == "1":
        return SORT_BY_YEAR
    if choice == "2":
        return SORT_BY_MONTH
    if choice == "3":
        return SORT_BY_DAY

    print("Invalid choice. Defaulting to YEAR.")
    return SORT_BY_YEAR


def print_selected_options(action, sort_mode=None, operation_mode=None):
    """Print a summary of the selected options."""
    print(section_title("Selected options:"))
    print(info_text(f"Action: {get_action_label(action)}"))

    if sort_mode is not None:
        print(info_text(f"Folder structure: {get_sort_mode_label(sort_mode)}"))

    if operation_mode is not None:
        print(info_text(f"File operation: {operation_mode}"))


def resolve_modes_from_action(action):
    """Map the selected action to internal core modes."""
    if action == "rename_photos":
        return "rename", "rename_by_date"

    if action == "organize_photos":
        return "move", "keep_original_name"

    if action == "rename_and_organize":
        return "move", "rename_by_date"

    raise ValueError(f"Unsupported action: {action}")


def resolve_cli_action(action):
    """Map CLI action names to internal action names."""
    mapping = {
        "rename": "rename_photos",
        "organize": "organize_photos",
        "rename_and_organize": "rename_and_organize",
        "series": "find_series",
        "duplicates": "find_duplicates",
        "trips": "sort_trips",
    }
    return mapping.get(action)


def apply_copy_mode_if_needed(action, operation_mode, args):
    """Override operation mode with copy for organize actions when requested."""
    if not args.copy:
        return operation_mode

    if action in {"organize_photos", "rename_and_organize"}:
        return "copy"

    return operation_mode


def validate_cli_arguments(args):
    """Validate command-line argument combinations."""
    if args.undo and args.action:
        raise ValueError("Cannot use --undo together with --action.")

    if args.undo and args.structure:
        raise ValueError("Cannot use --undo together with --structure.")

    if args.undo and args.copy:
        raise ValueError("Cannot use --undo together with --copy.")

    if args.action == "rename" and args.structure:
        raise ValueError("The --structure option can only be used with organize actions.")

    if args.action == "trips" and args.structure:
        raise ValueError("--structure cannot be used with the trips action.")

    if args.action in {"series", "duplicates"} and (args.structure or args.copy):
        raise ValueError("--structure and --copy cannot be used with the series or duplicates action.")

    if args.action in {"series", "duplicates", "trips"} and args.time_shift:
        raise ValueError("--time-shift can only be used with rename and organize actions.")

    if args.action == "rename" and args.copy:
        raise ValueError("The --copy option can only be used with organize actions.")

    if args.action in {"organize", "rename_and_organize"} and not args.structure:
        raise ValueError(
            "The --structure option is required for organize actions in command-line mode."
        )

    parse_time_shift_arguments(args.time_shift)


def parse_time_shift_arguments(values):
    """Turn ["Canon EOS 450D=+1:00", "-0:30"] into {camera: timedelta}."""
    shifts = {}

    for value in values:
        camera, separator, shift_text = value.rpartition("=")
        if not separator:
            camera, shift_text = ALL_CAMERAS, value
        shifts[camera.strip()] = parse_time_shift(shift_text)

    return shifts


def handle_undo(ask_for_confirmation=True):
    """Handle undo flow."""
    if ask_for_confirmation:
        confirmation = input(
            "Do you really want to restore the last operation? (yes/no): "
        ).strip().lower()

        if confirmation != "yes":
            print("Undo was cancelled.")
            return

    undo_success = undo_operations(BACKUP_FILE)

    if undo_success:
        print("\nUndo completed successfully.")


def handle_series(args):
    """Find series of similar photos and move the rejected ones away."""
    print(section_title("Analyzing photos (this may take a while)..."))

    photos, *_ = scan_folder(args.path, recursive=args.subfolders)

    def progress(current, total, message):
        if current == total or current % 25 == 0:
            print(f"\r  {current}/{total}", end="", flush=True)

    analysis = analyze_series(
        photos,
        keep_count=args.keep,
        similarity=args.similarity,
        max_gap_seconds=args.max_gap or None,
        progress_callback=progress,
    )
    print()

    if not analysis.series:
        print(warning_text(f"No series found among {analysis.analyzed_images} photos."))
        return

    print(section_title(f"Found {len(analysis.series)} series:"))

    for number, series in enumerate(analysis.series, start=1):
        print(f"\nSeries {number} ({len(series.photos)} photos, {series.start:%Y-%m-%d %H:%M:%S})")
        for item in series.photos:
            mark = success_text("KEEP") if item.keep else warning_text("MOVE")
            print(f"  {mark}  {item.photo.filename}  sharpness {item.fingerprint.sharpness:.0f}")

    plan = build_series_plan(analysis.series, args.path)
    moved = sum(1 for operation in plan.operations if not operation.skipped)

    if plan.conflicts:
        print_conflicts(plan.conflicts)
        print(error_text("\nOperation was cancelled for safety reasons."))
        return

    print(info_text(f"\nPhotos to move to \"{REJECTED_FOLDER_NAME}\": {moved}"))

    if args.preview:
        print("\nPreview mode enabled. No files will be changed.")
        return

    confirmation = input("\nDo you want to continue? (yes/no): ").strip().lower()

    if confirmation != "yes":
        print(warning_text("Operation was cancelled."))
        return

    execute_operations(plan, args.path, LOG_FILE, BACKUP_FILE)
    print(success_text(f"\nDone. {moved} photo(s) moved to \"{REJECTED_FOLDER_NAME}\"."))
    print(success_text("Use undo to restore them."))


def handle_duplicates(args):
    """Find duplicates and move the extra copies away."""
    print(section_title("Comparing files..."))
    photos, *_ = scan_folder(args.path, recursive=args.subfolders)
    analysis = find_duplicates(photos, similar=args.similar)

    if not analysis.groups:
        print(warning_text(f"No duplicates found among {analysis.checked_files} files."))
        return

    print(section_title(f"Found {len(analysis.groups)} groups of duplicates:"))

    for number, group in enumerate(analysis.groups, start=1):
        if group.similar:
            print(f"\nGroup {number} (the same photo in {len(group.files)} versions)")
        else:
            print(f"\nGroup {number} ({len(group.files)} identical files, "
                  f"{group.size / 1024 / 1024:.1f} MB each)")
        for item in group.files:
            mark = success_text("KEEP") if item.keep else warning_text("MOVE")
            size = f"  ({item.width}x{item.height})" if item.pixels else ""
            print(f"  {mark}  {item.photo.path}{size}")

    plan = build_duplicates_plan(analysis.groups, args.path)
    moved = sum(1 for operation in plan.operations if not operation.skipped)

    if plan.conflicts:
        print_conflicts(plan.conflicts)
        print(error_text("\nOperation was cancelled for safety reasons."))
        return

    print(info_text(
        f"\nFiles to move to \"{DUPLICATES_FOLDER_NAME}\": {moved} "
        f"({analysis.wasted_bytes / 1024 / 1024:.1f} MB)"
    ))

    if args.preview:
        print("\nPreview mode enabled. No files will be changed.")
        return

    confirmation = input("\nDo you want to continue? (yes/no): ").strip().lower()

    if confirmation != "yes":
        print(warning_text("Operation was cancelled."))
        return

    execute_operations(plan, args.path, LOG_FILE, BACKUP_FILE)
    print(success_text(f"\nDone. {moved} file(s) moved to \"{DUPLICATES_FOLDER_NAME}\"."))
    print(success_text("Use undo to restore them."))


def handle_trips(args):
    """Find trips by GPS and move their photos into folders named after the place."""
    print(section_title("Reading photos and positions..."))
    photos, scan_errors, ignored_files, _, total_files = scan_folder(
        args.path, recursive=args.subfolders
    )
    analysis = find_trips(photos, min_distance_km=args.min_distance, min_photos=args.min_photos)

    if not analysis.trips:
        print(warning_text(
            f"No trips found (photos with GPS: {analysis.gps_photos}, "
            f"home: {analysis.home_name or '?'})."
        ))
        return

    print(info_text(
        f"Home: {analysis.home_name} - {analysis.home_photos} photos taken at home stay where they are."
    ))
    print(section_title(f"Found {len(analysis.trips)} trips:"))
    for trip in analysis.trips:
        print(f"  {trip_display_folder(trip, args.path)}  ({len(trip.photos)} files, "
              f"{trip.start:%Y-%m-%d} - {trip.end:%Y-%m-%d})")

    operation_mode = "copy" if args.copy else "move"
    naming_mode = "rename_by_date" if args.rename else "keep_original_name"
    plan = build_trips_plan(analysis.trips, args.path, operation_mode, naming_mode,
                            scan_errors, ignored_files, total_files)

    if plan.conflicts:
        print_conflicts(plan.conflicts)
        print(error_text("\nOperation was cancelled for safety reasons."))
        return

    if args.preview:
        print_preview(plan)
        print("\nPreview mode enabled. No files will be changed.")
        return

    confirmation = input("\nDo you want to continue? (yes/no): ").strip().lower()

    if confirmation != "yes":
        print(warning_text("Operation was cancelled."))
        return

    execute_operations(plan, args.path, LOG_FILE, BACKUP_FILE)
    print(success_text("\nDone."))
    print_completion_summary(plan)


def print_cameras(photos):
    """Print cameras found among the photos."""
    print(section_title("Cameras:"))
    for camera in list_cameras(photos):
        name = camera.name or "(no camera info)"
        print(f"  {name}: {camera.count} file(s), "
              f"{camera.first_date:%Y-%m-%d %H:%M} - {camera.last_date:%Y-%m-%d %H:%M}")


def main():
    """Run the command-line interface."""
    try:
        args = parse_arguments()
        validate_cli_arguments(args)
        print_header()

        if args.undo:
            handle_undo(ask_for_confirmation=False)
            return

        if args.action:
            action = resolve_cli_action(args.action)
        elif args.list_cameras:
            action = "list_cameras"
        else:
            action = ask_action()

        if action is None:
            return

        if action == "undo":
            handle_undo(ask_for_confirmation=True)
            return

        if not args.path:
            args.path = input("\nEnter folder with photos: ").strip().strip('"')

        if not args.path:
            print(error_text("No folder was entered."))
            return

        if args.list_cameras:
            photos, *_ = scan_folder(args.path, recursive=args.subfolders)
            print_cameras(photos)
            return

        if action == "find_series":
            handle_series(args)
            return

        if action == "find_duplicates":
            handle_duplicates(args)
            return

        if action == "sort_trips":
            handle_trips(args)
            return

        sort_mode = None

        if action in {"organize_photos", "rename_and_organize"}:

            if args.structure:
                structure_map = {
                    "year": SORT_BY_YEAR,
                    "year_month": SORT_BY_MONTH,
                    "year_month_day": SORT_BY_DAY,
                }
                sort_mode = structure_map.get(args.structure)
            else:
                sort_mode = ask_sort_mode()

        operation_mode, naming_mode = resolve_modes_from_action(action)
        operation_mode = apply_copy_mode_if_needed(action, operation_mode, args)

        print_selected_options(action, sort_mode, operation_mode)

        photos, scan_errors, ignored_files, file_type_counts, total_files = scan_folder(
            args.path, recursive=args.subfolders
        )

        shifts = parse_time_shift_arguments(args.time_shift)
        if shifts:
            shifted = apply_time_shifts(photos, shifts)
            for camera, shift in shifts.items():
                label = "all files" if camera == ALL_CAMERAS else camera
                print(info_text(f"Time correction {format_time_shift(shift)}: {label}"))
            print(info_text(f"Time-corrected files: {shifted}"))
                
        if not photos:
            print(warning_text("No supported media files were found in the folder."))
            print_ignored_files(ignored_files)
            return

        print_photos(photos, "Photos before sorting:")
        print_file_type_stats(file_type_counts)
        print_ignored_files(ignored_files)

        if sort_mode is None:
            sort_mode = SORT_BY_YEAR

        rename_plan = plan_operations(
            photos,
            args.path,
            scan_errors,
            ignored_files,
            total_files,
            sort_mode,
            operation_mode,
            naming_mode,
        )

        print_photos(rename_plan.photos, "Photos after sorting:")
        print_preview(rename_plan)
        print_stats(rename_plan.stats)

        if rename_plan.conflicts:
            print_conflicts(rename_plan.conflicts)
            print(error_text("\nOperation was cancelled for safety reasons."))
            return

        print_operation_summary(rename_plan)

        if args.preview:
            print("\nPreview mode enabled. No files will be changed.")
            return

        preview_only = input(
            "\nDo you want preview only without file changes? (yes/no): "
        ).strip().lower()

        if preview_only == "yes":
            print(warning_text("Program finished without changing files."))
            return

        confirmation = input(
            "\nDo you want to continue? (yes/no): "
        ).strip().lower()

        if confirmation != "yes":
            print(warning_text("Operation was cancelled."))
            return

        execute_operations(
            rename_plan,
            args.path,
            LOG_FILE,
            BACKUP_FILE,
        )

        print(success_text("\nDone."))
        print_completion_summary(rename_plan)
        print(success_text(f"Log saved to: {LOG_FILE}"))

        if operation_mode != "copy":
            print(success_text(f"Backup saved to: {BACKUP_FILE}"))

    except KeyboardInterrupt:
        print(warning_text("\nCancelled by user."))
    except FileNotFoundError as error:
        print(error_text(f"Error: {error}"))
    except NotADirectoryError as error:
        print(error_text(f"Error: {error}"))
    except PermissionError as error:
        print(error_text(f"Permission error: {error}"))
    except OSError as error:
        print(error_text(f"System error: {error}"))
    except Exception as error:
        print(error_text(f"Unexpected program error: {error}"))


if __name__ == "__main__":
    main()