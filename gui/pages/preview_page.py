from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.date_check import find_saved_batches, has_uncertain_date
from core.i18n import tr
from core.time_shift import format_time_shift, list_cameras


# English texts; translated with tr() when shown.
DATE_SOURCE_DESCRIPTIONS = {
    "EXIF": "Date taken, read from the photo's EXIF metadata.",
    "VIDEO": "Recording date, read from the video's metadata.",
    "NAME": "Date read from the file name (e.g. WhatsApp, screenshots).",
    "FILE": "File modification date. It may be the date the file was copied or "
            "downloaded, not the date it was taken.",
}

# Rows with an uncertain date: light yellow with dark text (readable also
# in the dark Windows theme).
UNCERTAIN_ROW_BACKGROUND = QColor("#fff3cd")
UNCERTAIN_ROW_TEXT = QColor("#3d2e00")
WARNING_STYLE = (
    "QLabel { background: #fff3cd; color: #3d2e00; border: 1px solid #e0b84c; "
    "border-radius: 4px; padding: 8px; }"
)


def build_execution_error_message(
    error_kind: str, error_message: str, log_file_path: str = ""
) -> str:
    """Convert technical execute error text into a user-friendly message."""
    lower_message = error_message.lower()

    if error_kind == "PlanOutdatedError":
        return tr(
            "No files were changed.\n\n"
            "Files in the folder changed after the preview was created. "
            "Please go back and create a new preview.\n\n"
            "Details:\n{details}"
        ).format(details=error_message)

    if error_kind == "RollbackFailedError":
        return tr(
            "The operation failed and some files could not be returned "
            "to their original place automatically.\n\n"
            "Please check the files listed below.\n\n"
            "{details}\n\n"
            "The list of planned changes is saved in the log:\n{log}"
        ).format(details=error_message, log=log_file_path)

    if error_kind == "OperationRolledBackError":
        hint = ""

        if "permission" in lower_message or "winerror 32" in lower_message:
            hint = tr(
                "A file is probably open in another program. Close it and try again."
            ) + "\n\n"

        return tr(
            "The operation failed, but all files were returned to their "
            "original state. Nothing was changed.\n\n"
            "{hint}Technical details:\n{details}"
        ).format(hint=hint, details=error_message)

    if "temporary file already exists" in lower_message:
        return tr(
            "The operation could not continue because a temporary working file "
            "already exists in the selected folder.\n\n"
            "Try removing old temporary files and run the operation again."
        )

    if "permission" in lower_message:
        return tr(
            "The operation could not continue because the application does not "
            "have permission to access one or more files.\n\n"
            "Close any programs that may be using the files and try again."
        )

    if "file not found" in lower_message or "no such file" in lower_message:
        return tr(
            "The operation could not continue because one or more files were not found.\n\n"
            "The selected folder may have changed since preview was created. "
            "Please go back, create a new preview, and try again."
        )

    return tr(
        "The operation could not be completed.\n\n"
        "Please review the selected folder and try again.\n\n"
        "Technical details:\n{details}"
    ).format(details=error_message)


class PreviewPage(QWidget):
    """Page showing preview table, summary and conflicts."""

    back_requested = Signal()
    execute_requested = Signal(object, str, str, str)
    execution_finished = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.current_rename_plan = None
        self.current_folder_path = ""
        self.log_file_path = ""
        self.backup_file_path = ""
        self.is_executing = False
        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange widgets for the preview page."""
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)
        self.setLayout(main_layout)

        def bold(text, tooltip=""):
            label = QLabel(text)
            font = label.font()
            font.setBold(True)
            label.setFont(font)
            label.setToolTip(tooltip)
            return label

        title_label = bold(
            tr("Preview operations"),
            tr("This page shows all planned file operations before execution."),
        )
        title_font = title_label.font()
        title_font.setPointSize(16)
        title_label.setFont(title_font)
        main_layout.addWidget(title_label)

        subtitle_label = QLabel(tr("Review planned operations before execution."))
        subtitle_label.setWordWrap(True)
        main_layout.addWidget(subtitle_label)

        preview_frame = QFrame()
        preview_frame.setFrameShape(QFrame.StyledPanel)

        preview_layout = QVBoxLayout()
        preview_layout.setContentsMargins(12, 12, 12, 12)
        preview_layout.setSpacing(10)
        preview_frame.setLayout(preview_layout)

        preview_layout.addWidget(bold(
            tr("Planned operations"),
            tr("Each row shows one planned rename, move, or copy operation."),
        ))

        self.date_warning_label = QLabel("")
        self.date_warning_label.setWordWrap(True)
        self.date_warning_label.setStyleSheet(WARNING_STYLE)
        self.date_warning_label.setVisible(False)
        preview_layout.addWidget(self.date_warning_label)

        self.uncertain_only_checkbox = QCheckBox(tr("Show only files with an uncertain date"))
        self.uncertain_only_checkbox.setVisible(False)
        self.uncertain_only_checkbox.toggled.connect(self._apply_row_filter)
        preview_layout.addWidget(self.uncertain_only_checkbox)

        self.preview_table = QTableWidget()
        self.preview_table.setColumnCount(6)
        self.preview_table.setHorizontalHeaderLabels(
            [
                tr("Old name"),
                tr("New name"),
                tr("Date"),
                tr("Date source"),
                tr("Target folder"),
                tr("Status"),
            ]
        )
        self.preview_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.preview_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.preview_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.preview_table.setAlternatingRowColors(True)
        self.preview_table.verticalHeader().setVisible(False)
        self.preview_table.setToolTip(
            tr("Preview of all planned operations. Status OK means the file will be processed. "
               "Status SKIP means no change is needed.")
        )

        header = self.preview_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Interactive)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.preview_table.setColumnWidth(4, 160)

        preview_layout.addWidget(self.preview_table, 1)

        preview_layout.addWidget(bold(
            tr("Preview summary"),
            tr("Summary of detected files, planned operations, skipped files, and errors."),
        ))

        self.notes_label = QLabel("")
        self.notes_label.setWordWrap(True)
        self.notes_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.notes_label.setVisible(False)
        preview_layout.addWidget(self.notes_label)

        self.summary_label = QLabel(tr("No preview loaded."))
        self.summary_label.setWordWrap(True)
        preview_layout.addWidget(self.summary_label)

        preview_layout.addWidget(bold(
            tr("Conflicts"),
            tr("If conflicts are listed here, execution will be blocked until they are resolved."),
        ))

        self.conflicts_label = QLabel(tr("No conflicts."))
        self.conflicts_label.setWordWrap(True)
        preview_layout.addWidget(self.conflicts_label)

        self.progress_title_label = bold(
            tr("Execution progress"), tr("Shows progress while files are being processed.")
        )
        preview_layout.addWidget(self.progress_title_label)

        self.progress_status_label = QLabel("")
        self.progress_status_label.setWordWrap(True)
        preview_layout.addWidget(self.progress_status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setValue(0)
        preview_layout.addWidget(self.progress_bar)

        main_layout.addWidget(preview_frame, 1)

        button_row = QHBoxLayout()

        self.time_shift_button = QPushButton(tr("Time correction..."))
        self.time_shift_button.setToolTip(
            tr("Shift the time of photos from a camera that had a wrongly set clock.")
        )
        self.time_shift_button.clicked.connect(self._handle_time_shift)
        button_row.addWidget(self.time_shift_button)

        button_row.addStretch()

        self.back_button = QPushButton(tr("Back"))
        self.back_button.setToolTip(tr("Return to the setup page without changing any files."))
        self.back_button.clicked.connect(self.back_requested.emit)
        button_row.addWidget(self.back_button)

        self.execute_button = QPushButton(tr("Execute"))
        self.execute_button.setToolTip(tr("Run the planned operations shown in this preview."))
        self.execute_button.clicked.connect(self._handle_execute)
        button_row.addWidget(self.execute_button)

        main_layout.addLayout(button_row)

        self._reset_progress_ui()

    def _set_table_item(self, row: int, column: int, text: str, tooltip: str = "") -> None:
        """Create and assign a non-editable table item."""
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        item.setToolTip(tooltip or text)
        self.preview_table.setItem(row, column, item)

    def _display_name(self, path: Path) -> str:
        """File name, with its subfolder when it is not in the selected folder."""
        try:
            relative = path.relative_to(self.current_folder_path)
        except ValueError:
            return path.name
        return str(relative)

    def _display_folder(self, folder: Path) -> str:
        """Target folder relative to the selected folder."""
        try:
            relative = Path(folder).relative_to(self.current_folder_path)
        except ValueError:
            return str(folder)
        return str(relative) if str(relative) != "." else tr("(selected folder)")

    def _fill_preview_table(self, rename_plan) -> None:
        """Fill preview table from RenamePlan operations."""
        self.preview_table.setRowCount(len(rename_plan.operations))

        for row, operation in enumerate(rename_plan.operations):
            status_text = tr("SKIP") if operation.skipped else "OK"
            date_text = operation.photo_date.strftime("%Y-%m-%d %H:%M:%S")
            date_tooltip = date_text
            shift_text = format_time_shift(operation.time_shift)

            if shift_text:
                original = operation.photo_date - operation.time_shift
                date_text = f"{date_text}  ({shift_text})"
                date_tooltip = tr("Corrected time. Original time: {date}").format(
                    date=f"{original:%Y-%m-%d %H:%M:%S}"
                )

            self._set_table_item(row, 0, self._display_name(operation.source_path),
                                 str(operation.source_path))
            self._set_table_item(row, 1, operation.new_name)
            self._set_table_item(row, 2, date_text, date_tooltip)
            self._set_table_item(
                row, 3, operation.date_source,
                tr(DATE_SOURCE_DESCRIPTIONS.get(operation.date_source, operation.date_source)),
            )
            self._set_table_item(row, 4, self._display_folder(operation.target_folder),
                                 str(operation.target_folder))
            self._set_table_item(
                row, 5, status_text, operation.skip_reason if operation.skipped else ""
            )

            if has_uncertain_date(operation.date_source):
                for column in range(self.preview_table.columnCount()):
                    item = self.preview_table.item(row, column)
                    item.setBackground(UNCERTAIN_ROW_BACKGROUND)
                    item.setForeground(UNCERTAIN_ROW_TEXT)

        self._apply_row_filter()
        self.preview_table.scrollToTop()

    def _apply_row_filter(self) -> None:
        """Hide rows with a reliable date when only uncertain dates are wanted."""
        plan = self.current_rename_plan
        only_uncertain = self.uncertain_only_checkbox.isChecked()

        for row in range(self.preview_table.rowCount()):
            uncertain = plan is not None and has_uncertain_date(plan.operations[row].date_source)
            self.preview_table.setRowHidden(row, only_uncertain and not uncertain)

    def _update_date_warning(self, rename_plan) -> None:
        """Warn about files whose date is only the date the file was changed."""
        uncertain = [
            operation for operation in rename_plan.operations
            if has_uncertain_date(operation.date_source)
        ]

        self.date_warning_label.setVisible(bool(uncertain))
        self.uncertain_only_checkbox.setVisible(bool(uncertain))
        if not uncertain:
            self.uncertain_only_checkbox.setChecked(False)
            return

        text = tr(
            "⚠ {count} file(s) have no date of capture. Their date is the date the file was "
            "last changed, which is often the day it was copied, downloaded or received (e.g. "
            "via WhatsApp), not the day it was taken. They are highlighted in the table."
        ).format(count=len(uncertain))

        batches = find_saved_batches(
            operation.photo_date - operation.time_shift for operation in uncertain
        )
        if batches:
            batch = batches[0]
            start, end = f"{batch.start:%Y-%m-%d %H:%M}", f"{batch.end:%Y-%m-%d %H:%M}"
            if end == start:
                period = start
            elif batch.end.date() == batch.start.date():
                period = f"{start} – {batch.end:%H:%M}"
            else:
                period = f"{start} – {end}"
            text += "\n" + tr(
                "{count} of them were saved at about the same time ({period}): they were "
                "probably received or copied at once, so their dates are most likely wrong."
            ).format(count=batch.count, period=period)

        self.date_warning_label.setText(text)

    def _update_summary_labels(self, rename_plan) -> None:
        """Update summary and conflicts labels from RenamePlan."""
        stats = rename_plan.stats

        summary_text = tr(
            "Files found: {files} | EXIF dates: {exif} | Video dates: {video} | "
            "Name dates: {name} | File dates: {file} | Planned operations: {planned} | "
            "Skipped: {skipped} | Ignored files: {ignored} | Conflicts: {conflicts} | "
            "Errors: {errors}"
        ).format(
            files=stats.files_found,
            exif=stats.exif_dates,
            video=stats.video_dates,
            name=stats.name_dates,
            file=stats.file_dates,
            planned=stats.planned_operations,
            skipped=stats.skipped,
            ignored=stats.ignored_files,
            conflicts=stats.conflicts,
            errors=stats.errors,
        )

        shifted = sum(1 for photo in rename_plan.photos if photo.time_shift)
        if shifted:
            summary_text += " | " + tr("Time-corrected: {count}").format(count=shifted)

        self.summary_label.setText(summary_text)
        self.notes_label.setText(rename_plan.notes)
        self.notes_label.setVisible(bool(rename_plan.notes))

        if rename_plan.conflicts:
            self.conflicts_label.setText("\n".join(rename_plan.conflicts))
        else:
            self.conflicts_label.setText(tr("No conflicts."))

    def _set_execution_controls_enabled(self, enabled: bool) -> None:
        """Enable or disable page buttons during execution."""
        self.back_button.setEnabled(enabled)
        self.execute_button.setEnabled(enabled)
        can_shift = bool(self.current_rename_plan and self.current_rename_plan.settings)
        self.time_shift_button.setEnabled(enabled and can_shift)

    def _reset_progress_ui(self) -> None:
        """Hide and reset execution progress widgets."""
        self.progress_title_label.setVisible(False)
        self.progress_status_label.setVisible(False)
        self.progress_bar.setVisible(False)
        self.progress_status_label.setText("")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.is_executing = False
        self._set_execution_controls_enabled(True)

    def load_rename_plan(
        self,
        rename_plan,
        folder_path: str,
        log_file_path: str,
        backup_file_path: str,
    ) -> None:
        """Load RenamePlan data into preview page."""
        self.current_rename_plan = rename_plan
        self.current_folder_path = folder_path
        self.log_file_path = log_file_path
        self.backup_file_path = backup_file_path
        self._update_date_warning(rename_plan)
        self._fill_preview_table(rename_plan)
        self._update_summary_labels(rename_plan)
        self._reset_progress_ui()

    # ------------------------------------------------------- time shift

    def _handle_time_shift(self) -> None:
        """Let the user shift the time per camera and rebuild the preview."""
        from core.planner import replan_with_time_shifts
        from gui.pages.time_shift_dialog import TimeShiftDialog

        plan = self.current_rename_plan
        if plan is None or not plan.settings:
            return

        current = {}
        for photo in plan.photos:
            if photo.time_shift:
                current[photo.camera_name] = photo.time_shift

        dialog = TimeShiftDialog(list_cameras(plan.photos), current, self)

        if dialog.exec() != TimeShiftDialog.Accepted:
            return

        try:
            new_plan = replan_with_time_shifts(plan, dialog.shifts())
        except Exception as error:
            QMessageBox.critical(
                self,
                tr("Preview error"),
                tr("An error occurred during preview:\n\n{error}").format(error=error),
            )
            return

        self.load_rename_plan(new_plan, self.current_folder_path,
                              self.log_file_path, self.backup_file_path)

    # ------------------------------------------------------- execution

    def _count_changes(self):
        total_files = len(self.current_rename_plan.operations)
        skipped_files = sum(
            1 for operation in self.current_rename_plan.operations if operation.skipped
        )
        return total_files, total_files - skipped_files, skipped_files

    def _build_completion_summary(self) -> str:
        """Build summary text after successful execution."""
        total_files, changed_files, skipped_files = self._count_changes()
        return tr(
            "Operation completed successfully.\n\n"
            "Processed files: {total}\nChanged files: {changed}\nSkipped files: {skipped}"
        ).format(total=total_files, changed=changed_files, skipped=skipped_files)

    def _build_user_friendly_execution_error(self, error_kind: str, error_message: str) -> str:
        """Convert technical execute error text into a user-friendly message."""
        return build_execution_error_message(error_kind, error_message, self.log_file_path)

    def start_execution_ui(self) -> None:
        """Prepare progress UI before worker execution starts."""
        self.is_executing = True
        self._set_execution_controls_enabled(False)
        self.progress_title_label.setVisible(True)
        self.progress_status_label.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_status_label.setText(tr("Preparing file operations..."))

    def update_execution_progress(self, current: int, total: int, message: str) -> None:
        """Update progress widgets during execution."""
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(current)
        else:
            self.progress_bar.setRange(0, 0)

        self.progress_status_label.setText(f"{message} ({current}/{total})")

    def finish_execution_success(self) -> None:
        """Show success message and emit completion signal."""
        self.is_executing = False
        self._set_execution_controls_enabled(True)

        if self.progress_bar.maximum() > 0:
            self.progress_bar.setValue(self.progress_bar.maximum())

        self.progress_status_label.setText(tr("Execution completed successfully."))
        summary_text = self._build_completion_summary()
        QMessageBox.information(self, tr("Execution completed"), summary_text)
        self.execution_finished.emit(summary_text)

    def finish_execution_error(self, error_kind: str, error_message: str) -> None:
        """Show execution error and keep user on preview page."""
        self.is_executing = False
        self._set_execution_controls_enabled(True)

        # The preview no longer matches the files on disk:
        # a new preview is required before executing again.
        self.execute_button.setEnabled(False)
        self.time_shift_button.setEnabled(False)
        self.progress_status_label.setText(
            tr("Execution failed. Go back and create a new preview.")
        )

        QMessageBox.critical(
            self,
            tr("Execution failed"),
            self._build_user_friendly_execution_error(error_kind, error_message),
        )

    def _handle_execute(self) -> None:
        """Validate execution and request background execution."""
        if self.current_rename_plan is None:
            QMessageBox.information(self, tr("Missing preview"), tr("No preview data is loaded."))
            return

        if self.current_rename_plan.conflicts:
            QMessageBox.warning(
                self,
                tr("Execution blocked"),
                tr("Conflicts were detected. Execution is blocked until conflicts are resolved."),
            )
            return

        total_files, changed_files, skipped_files = self._count_changes()

        confirmation = QMessageBox.question(
            self,
            tr("Confirm execution"),
            tr(
                "Do you want to execute these operations?\n\n"
                "Processed files: {total}\nFiles with changes: {changed}\nSkipped files: {skipped}"
            ).format(total=total_files, changed=changed_files, skipped=skipped_files),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if confirmation != QMessageBox.Yes:
            return

        self.start_execution_ui()

        self.execute_requested.emit(
            self.current_rename_plan,
            self.current_folder_path,
            self.log_file_path,
            self.backup_file_path,
        )
