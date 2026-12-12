from __future__ import annotations

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMainWindow, QMessageBox, QScrollArea, QStackedWidget

from core.app_paths import get_backup_file_path, get_log_file_path
from core.i18n import tr
from core.renamer import get_backup_summary, undo_operations
from core.resource_path import resource_path
from core.version import get_version
from gui.pages.preview_page import PreviewPage
from gui.pages.series_page import SeriesPage
from gui.pages.setup_page import SetupPage
from gui.workers.execute_worker import ExecuteWorker


class MainWindow(QMainWindow):
    """Main window that switches between setup page and preview page."""

    # Emitted when the user picks another language; gui.main rebuilds the window.
    language_change_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        version = get_version()
        self.setWindowTitle(f"SortMyPhotos {version}".strip())
        self.setWindowIcon(QIcon(resource_path("assets/app_icon.ico")))
        self.resize(900, 785)
        self.setMinimumSize(900, 700)

        # Stored in %LOCALAPPDATA%\SortMyPhotos, so undo keeps working
        # after the program is closed (also for the installed EXE).
        self.log_file_path = str(get_log_file_path())
        self.backup_file_path = str(get_backup_file_path())

        self.execute_thread = None
        self.execute_worker = None

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.setup_page = SetupPage()

        self.setup_scroll = QScrollArea()
        self.setup_scroll.setWidgetResizable(True)
        self.setup_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setup_scroll.setWidget(self.setup_page)

        self.preview_page = PreviewPage()
        # Shows series of similar photos and exact duplicates.
        self.series_page = SeriesPage()

        # The page that started the current execution (preview or series page).
        self.execution_page = self.preview_page

        self.stack.addWidget(self.setup_scroll)
        self.stack.addWidget(self.preview_page)
        self.stack.addWidget(self.series_page)

        self.setup_page.preview_requested.connect(self._show_preview_page)
        self.setup_page.series_preview_requested.connect(self._show_series_page)
        self.setup_page.duplicates_preview_requested.connect(self._show_duplicates_page)
        self.setup_page.undo_requested.connect(self._handle_undo_request)
        self.setup_page.language_changed.connect(self.language_change_requested.emit)

        for page in (self.preview_page, self.series_page):
            page.back_requested.connect(self._show_setup_page)
            page.execution_finished.connect(self._handle_execution_finished)

        self.preview_page.execute_requested.connect(
            lambda *args: self._start_execute_worker(self.preview_page, *args)
        )
        self.series_page.execute_requested.connect(
            lambda *args: self._start_execute_worker(self.series_page, *args)
        )

        self._show_setup_page()

    def is_busy(self) -> bool:
        """Return True while files are being changed."""
        return self.execute_thread is not None

    def _show_setup_page(self) -> None:
        """Switch to the setup page."""
        self.stack.setCurrentWidget(self.setup_scroll)
        self.statusBar().showMessage(tr("Ready"))

    def _show_preview_page(self, rename_plan, folder_path: str) -> None:
        """Load preview data and switch to preview page."""
        self.preview_page.load_rename_plan(
            rename_plan,
            folder_path,
            self.log_file_path,
            self.backup_file_path,
        )
        self.stack.setCurrentWidget(self.preview_page)

        if rename_plan.conflicts:
            self.statusBar().showMessage(
                tr("Preview loaded with {count} conflict(s)").format(
                    count=len(rename_plan.conflicts)
                )
            )
        else:
            self.statusBar().showMessage(
                tr("Preview loaded: {count} operations").format(
                    count=len(rename_plan.operations)
                )
            )

    def _show_series_page(self, analysis, thumbnails, folder_path: str, keep_count: int) -> None:
        """Load found series and switch to the series page."""
        self.series_page.load_analysis(
            analysis,
            thumbnails,
            folder_path,
            keep_count,
            self.log_file_path,
            self.backup_file_path,
        )
        self.stack.setCurrentWidget(self.series_page)
        self.statusBar().showMessage(
            tr("Found {count} series of similar photos").format(count=len(analysis.series))
        )

    def _show_duplicates_page(self, analysis, thumbnails, folder_path: str) -> None:
        """Load found duplicates and switch to the series page."""
        self.series_page.load_duplicates(
            analysis,
            thumbnails,
            folder_path,
            self.log_file_path,
            self.backup_file_path,
        )
        self.stack.setCurrentWidget(self.series_page)
        self.statusBar().showMessage(
            tr("Found {count} groups of exact duplicates").format(count=len(analysis.groups))
        )

    def _start_execute_worker(
        self,
        page,
        rename_plan,
        folder_path: str,
        log_file_path: str,
        backup_file_path: str,
    ) -> None:
        """Start background worker for execute operations."""
        if self.execute_thread is not None:
            return

        self.execution_page = page
        self.execute_thread = QThread()
        self.execute_worker = ExecuteWorker(
            rename_plan,
            folder_path,
            log_file_path,
            backup_file_path,
        )
        self.execute_worker.moveToThread(self.execute_thread)

        self.execute_thread.started.connect(self.execute_worker.run)
        self.execute_worker.progress_changed.connect(page.update_execution_progress)
        self.execute_worker.finished.connect(self._handle_worker_finished)
        self.execute_worker.error.connect(self._handle_worker_error)

        self.execute_worker.finished.connect(self.execute_thread.quit)
        self.execute_worker.error.connect(self.execute_thread.quit)
        self.execute_thread.finished.connect(self._cleanup_execute_worker)

        self.execute_thread.start()
        self.statusBar().showMessage(tr("Executing file operations..."))

    def _handle_worker_finished(self) -> None:
        """Handle successful worker completion."""
        self.statusBar().showMessage(tr("Execution completed successfully"))
        self.execution_page.finish_execution_success()

    def _handle_worker_error(self, error_kind: str, error_message: str) -> None:
        """Handle worker execution error."""
        self.statusBar().showMessage(tr("Execution failed"))
        self.execution_page.finish_execution_error(error_kind, error_message)

    def _cleanup_execute_worker(self) -> None:
        """Clean up execute worker and thread after completion."""
        if self.execute_worker is not None:
            self.execute_worker.deleteLater()
            self.execute_worker = None

        if self.execute_thread is not None:
            self.execute_thread.deleteLater()
            self.execute_thread = None

    def _handle_execution_finished(self, summary_text: str) -> None:
        """Handle successful execution and return to setup page."""
        self._show_setup_page()
        self.statusBar().showMessage(tr("Execution completed successfully"))

    def _build_user_friendly_undo_error(self, error: Exception) -> str:
        """Convert technical undo error into a user-friendly message."""
        error_text = str(error)
        lower_text = error_text.lower()

        if isinstance(error, FileNotFoundError):
            return tr(
                "The backup file was not found.\n\n"
                "Undo cannot continue because there is no saved operation to restore."
            )

        if "older or invalid format" in lower_text:
            return tr(
                "The backup file format is not supported.\n\n"
                "It may have been created by an older version of the application."
            )

        if "does not contain base_folder" in lower_text:
            return tr(
                "The backup file is incomplete.\n\n"
                "Undo cannot continue safely because important information is missing."
            )

        if "does not contain operations" in lower_text:
            return tr(
                "The backup file is incomplete.\n\n"
                "Undo cannot continue safely because the operation list is missing."
            )

        if "invalid operations format" in lower_text:
            return tr(
                "The backup file is damaged or was modified manually.\n\n"
                "Undo cannot continue safely."
            )

        if "missing required fields" in lower_text:
            return tr(
                "The backup file is incomplete or was modified manually.\n\n"
                "Undo cannot continue safely."
            )

        if "non-absolute" in lower_text:
            return tr(
                "The backup file contains invalid file paths.\n\n"
                "Undo cannot continue safely."
            )

        if "outside base_folder" in lower_text:
            return tr(
                "The backup file contains inconsistent folder data.\n\n"
                "Undo cannot continue safely."
            )

        if "invalid for rename mode" in lower_text:
            return tr(
                "The backup file contains inconsistent rename data.\n\n"
                "Undo cannot continue safely."
            )

        if "unsupported operation_mode" in lower_text:
            return tr(
                "The backup file contains an unsupported operation type.\n\n"
                "Undo cannot continue safely."
            )

        return tr(
            "Undo could not be completed safely.\n\n"
            "Technical details:\n{details}"
        ).format(details=error_text)

    def _build_undo_not_performed_message(self) -> str:
        """Return a more user-friendly message for safe undo stop."""
        return tr(
            "Undo was not performed.\n\n"
            "Possible reasons:\n"
            "- the backup file is empty\n"
            "- the last operation used copy mode\n"
            "- files were already restored\n"
            "- undo detected a problem and stopped safely"
        )

    def _handle_undo_request(self) -> None:
        """Handle undo flow from setup page."""
        summary = get_backup_summary(self.backup_file_path)

        if summary is None:
            QMessageBox.information(
                self,
                tr("Nothing to undo"),
                tr("There is no saved operation that could be restored."),
            )
            self.statusBar().showMessage(tr("Nothing to undo"))
            return

        mode_labels = {
            "rename": tr("Rename in place"),
            "move": tr("Move into folders"),
            "copy": tr("Copy into folders"),
        }
        mode_text = mode_labels.get(summary["operation_mode"], summary["operation_mode"])

        confirmation = QMessageBox.question(
            self,
            tr("Confirm undo"),
            tr(
                "Do you really want to restore the last operation?\n\n"
                "Operation: {operation}\nFolder: {folder}\nFiles: {count}"
            ).format(
                operation=mode_text,
                folder=summary["base_folder"],
                count=summary["file_count"],
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if confirmation != QMessageBox.Yes:
            return

        try:
            undo_success = undo_operations(self.backup_file_path)

            if undo_success:
                QMessageBox.information(
                    self,
                    tr("Undo completed"),
                    tr("The last operation was restored successfully."),
                )
                self.statusBar().showMessage(tr("Undo completed successfully"))
            else:
                QMessageBox.information(
                    self,
                    tr("Undo not performed"),
                    self._build_undo_not_performed_message(),
                )
                self.statusBar().showMessage(tr("Undo was not performed"))

        except Exception as error:
            QMessageBox.critical(
                self,
                tr("Undo failed"),
                self._build_user_friendly_undo_error(error),
            )
            self.statusBar().showMessage(tr("Undo failed"))
