"""Page for reviewing groups of photos before moving some of them away.

Used for two actions:
- series of similar photos ("series"),
- duplicates, also the same photo in another size or quality ("duplicates").
Green tiles are kept, red tiles are moved into a subfolder (Undo works).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.constants import DUPLICATES_FOLDER_NAME, REJECTED_FOLDER_NAME
from core.duplicates import choose_original
from core.i18n import tr
from core.planner import build_duplicates_plan, build_series_plan
from core.similarity import choose_best
from gui.pages.preview_page import build_execution_error_message

THUMBNAIL_SIZE = 150
COLUMNS = 4  # fits the minimum window width (900 px) without horizontal scrolling

KIND_SERIES = "series"
KIND_DUPLICATES = "duplicates"

TILE_STYLE = """
QToolButton {
    border: 3px solid #c0392b;
    border-radius: 6px;
    padding: 4px;
    background: #fbeaea;
    color: #1e1e1e;   /* dark text also in the dark Windows theme */
}
QToolButton:checked {
    border: 3px solid #27ae60;
    background: #e9f7ef;
}
"""


def pil_to_pixmap(image) -> QPixmap:
    """Convert a PIL RGB image to QPixmap."""
    if image is None:
        return QPixmap()

    data = image.tobytes("raw", "RGB")
    qimage = QImage(data, image.width, image.height, 3 * image.width, QImage.Format_RGB888)
    return QPixmap.fromImage(qimage.copy())


def format_size(size_bytes: int) -> str:
    """Return a human-readable file size."""
    if size_bytes >= 1024 ** 3:
        return f"{size_bytes / 1024 ** 3:.1f} GB"
    if size_bytes >= 1024 ** 2:
        return f"{size_bytes / 1024 ** 2:.1f} MB"
    return f"{size_bytes / 1024:.0f} kB"


class PhotoTile(QToolButton):
    """One photo of a group. Checked = keep, unchecked = move away."""

    def __init__(self, series_item, thumbnail, on_change, detail_text="", tooltip_extra="") -> None:
        super().__init__()
        self.series_item = series_item
        self._on_change = on_change
        self._detail_text = detail_text

        self.setCheckable(True)
        self.setChecked(series_item.keep)
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setIconSize(QSize(THUMBNAIL_SIZE, THUMBNAIL_SIZE))
        if thumbnail is not None:
            self.setIcon(QIcon(pil_to_pixmap(thumbnail)))
        else:
            # Videos and unreadable files: keep the tile size, show a placeholder.
            placeholder = QPixmap(THUMBNAIL_SIZE, THUMBNAIL_SIZE // 2)
            placeholder.fill(Qt.lightGray)
            self.setIcon(QIcon(placeholder))
        self.setStyleSheet(TILE_STYLE)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu)

        photo = series_item.photo
        self.setToolTip(
            f"{photo.path}\n"
            + tr("Taken: {date} ({source})").format(
                date=f"{photo.date:%Y-%m-%d %H:%M:%S}", source=photo.date_source
            )
            + (f"\n{tooltip_extra}" if tooltip_extra else "")
            + "\n\n"
            + tr("Click to switch between Keep and Move.\nRight-click to open the photo.")
        )

        self.toggled.connect(self._toggled)
        self._update_text()

    def _update_text(self) -> None:
        photo = self.series_item.photo
        state = tr("✔ Keep") if self.isChecked() else tr("✖ Move away")
        self.setText(f"{state}\n{photo.filename}\n{self._detail_text}")

    def _toggled(self, checked: bool) -> None:
        self.series_item.keep = checked
        self._update_text()
        self._on_change()

    def set_keep(self, keep: bool) -> None:
        self.setChecked(keep)
        self._update_text()

    def _show_menu(self, position) -> None:
        menu = QMenu(self)
        open_action = menu.addAction(tr("Open photo"))
        folder_action = menu.addAction(tr("Open folder"))
        chosen = menu.exec(self.mapToGlobal(position))
        path = self.series_item.photo.path

        if chosen == open_action:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        elif chosen == folder_action:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


class SeriesPage(QWidget):
    """Page showing groups (series or duplicates) with thumbnails."""

    back_requested = Signal()
    execute_requested = Signal(object, str, str, str)
    execution_finished = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.kind = KIND_SERIES
        self.analysis = None
        self.groups = []
        self.folder_path = ""
        self.log_file_path = ""
        self.backup_file_path = ""
        self.keep_count = 1
        self.tiles = []
        self.current_plan = None
        self.is_executing = False
        self._build_ui()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(12)
        self.setLayout(main_layout)

        self.title_label = QLabel("")
        title_font = self.title_label.font()
        title_font.setPointSize(16)
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        main_layout.addWidget(self.title_label)

        self.info_label = QLabel("")
        self.info_label.setWordWrap(True)
        main_layout.addWidget(self.info_label)

        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        summary_font = self.summary_label.font()
        summary_font.setBold(True)
        self.summary_label.setFont(summary_font)
        main_layout.addWidget(self.summary_label)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.series_container = QWidget()
        self.series_layout = QVBoxLayout()
        self.series_layout.setSpacing(14)
        self.series_container.setLayout(self.series_layout)
        self.scroll_area.setWidget(self.series_container)
        main_layout.addWidget(self.scroll_area, 1)

        self.progress_status_label = QLabel("")
        self.progress_status_label.setVisible(False)
        main_layout.addWidget(self.progress_status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)

        button_row = QHBoxLayout()

        self.back_button = QPushButton(tr("Back"))
        self.back_button.clicked.connect(self.back_requested.emit)
        button_row.addWidget(self.back_button)

        self.auto_button = QPushButton("")
        self.auto_button.clicked.connect(self._reset_selection)
        button_row.addWidget(self.auto_button)

        button_row.addStretch()

        self.execute_button = QPushButton("")
        self.execute_button.clicked.connect(self._handle_execute)
        button_row.addWidget(self.execute_button)

        main_layout.addLayout(button_row)

    @property
    def target_folder_name(self) -> str:
        return DUPLICATES_FOLDER_NAME if self.kind == KIND_DUPLICATES else REJECTED_FOLDER_NAME

    def _apply_kind_texts(self) -> None:
        folder = self.target_folder_name

        if self.kind == KIND_DUPLICATES:
            self.title_label.setText(tr("Duplicates"))
            self.info_label.setText(
                tr("Every group is the same photo or file saved more than once. Green files will "
                   "be kept, red files will be moved to the folder \"{folder}\" inside the selected "
                   "folder; nothing is deleted and Undo can restore them. Click a file to "
                   "change it, right-click to open it.").format(folder=folder)
            )
            self.auto_button.setText(tr("Select originals again"))
            self.auto_button.setToolTip(
                tr("Reset the selection: keep one original of every group.")
            )
            self.execute_button.setText(tr("Move duplicates"))
        else:
            self.title_label.setText(tr("Series of similar photos"))
            self.info_label.setText(
                tr("Green photos will be kept. Red photos will be moved to the folder "
                   "\"{folder}\" inside the selected folder; nothing is deleted and Undo can "
                   "restore them. Click a photo to change it, right-click to open it.")
                .format(folder=folder)
            )
            self.auto_button.setText(tr("Select sharpest again"))
            self.auto_button.setToolTip(
                tr("Reset the selection: keep the sharpest photo(s) of every series.")
            )
            self.execute_button.setText(tr("Move rejected photos"))

        self.execute_button.setToolTip(
            tr("Move red photos to the \"{folder}\" folder.").format(folder=folder)
        )

    def _clear_series(self) -> None:
        while self.series_layout.count():
            item = self.series_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.tiles = []

    def _group_items(self, group):
        return group.files if self.kind == KIND_DUPLICATES else group.photos

    def _relative_folder(self, path: Path) -> str:
        try:
            relative = path.parent.relative_to(self.folder_path)
        except ValueError:
            return str(path.parent)
        return str(relative) if str(relative) != "." else tr("(selected folder)")

    def _group_header(self, number: int, group) -> str:
        if self.kind == KIND_DUPLICATES and group.similar:
            return tr("Group {number}  ·  the same photo in {count} versions").format(
                number=number, count=len(group.files)
            )

        if self.kind == KIND_DUPLICATES:
            return tr("Group {number}  ·  {count} identical files  ·  {size} each").format(
                number=number, count=len(group.files), size=format_size(group.size)
            )

        duration = (group.end - group.start).total_seconds()
        return tr("Series {number}  ·  {count} photos  ·  {start}  ·  within {seconds} s").format(
            number=number,
            count=len(group.photos),
            start=f"{group.start:%Y-%m-%d %H:%M:%S}",
            seconds=f"{duration:.0f}",
        )

    def _make_tile(self, item, thumbnails) -> PhotoTile:
        photo = item.photo

        if self.kind == KIND_DUPLICATES:
            detail = self._relative_folder(photo.path)
            extra = ""
            if item.pixels:
                size = f"{item.width}×{item.height}, {format_size(item.size)}"
                detail = f"{size}\n{detail}"
                extra = tr("Size: {size}").format(size=size)
        else:
            detail = f"{photo.date:%H:%M:%S}"
            extra = tr("Sharpness: {value}").format(value=f"{item.fingerprint.sharpness:.0f}")

        return PhotoTile(
            item, thumbnails.get(str(photo.path)), self._update_summary, detail, extra
        )

    def _load_groups(self, kind, analysis, groups, thumbnails, folder_path,
                     keep_count, log_file_path, backup_file_path) -> None:
        self.kind = kind
        self.analysis = analysis
        self.groups = groups
        self.folder_path = folder_path
        self.keep_count = keep_count
        self.log_file_path = log_file_path
        self.backup_file_path = backup_file_path
        self._apply_kind_texts()
        self._clear_series()

        for number, group in enumerate(groups, start=1):
            frame = QFrame()
            frame.setFrameShape(QFrame.StyledPanel)
            frame_layout = QVBoxLayout()
            frame.setLayout(frame_layout)

            header = QLabel(self._group_header(number, group))
            header_font = header.font()
            header_font.setBold(True)
            header.setFont(header_font)
            frame_layout.addWidget(header)

            grid = QGridLayout()
            grid.setSpacing(8)
            grid.setAlignment(Qt.AlignLeft | Qt.AlignTop)

            for index, item in enumerate(self._group_items(group)):
                tile = self._make_tile(item, thumbnails)
                self.tiles.append(tile)
                grid.addWidget(tile, index // COLUMNS, index % COLUMNS)

            frame_layout.addLayout(grid)
            self.series_layout.addWidget(frame)

        self.series_layout.addStretch()
        self._reset_execution_ui()
        self._update_summary()
        self.scroll_area.verticalScrollBar().setValue(0)

    def load_analysis(self, analysis, thumbnails: dict, folder_path: str, keep_count: int,
                      log_file_path: str, backup_file_path: str) -> None:
        """Show found series. thumbnails: {path string: PIL image}."""
        self._load_groups(KIND_SERIES, analysis, analysis.series, thumbnails, folder_path,
                          keep_count, log_file_path, backup_file_path)

    def load_duplicates(self, analysis, thumbnails: dict, folder_path: str,
                        log_file_path: str, backup_file_path: str) -> None:
        """Show found groups of duplicates."""
        self._load_groups(KIND_DUPLICATES, analysis, analysis.groups, thumbnails, folder_path,
                          1, log_file_path, backup_file_path)

    def _update_summary(self) -> None:
        if self.analysis is None:
            return

        items = [item for group in self.groups for item in self._group_items(group)]
        total = len(items)
        kept = sum(1 for item in items if item.keep)
        empty = sum(
            1 for group in self.groups if not any(i.keep for i in self._group_items(group))
        )

        if self.kind == KIND_DUPLICATES:
            freed = sum(item.size for group in self.groups for item in group.files if not item.keep)
            text = tr(
                "Groups: {groups}  |  Files: {total}  |  Keep: {kept}  |  "
                "Move away: {moved}  |  Space freed: {size}"
            ).format(groups=len(self.groups), total=total, kept=kept,
                     moved=total - kept, size=format_size(freed))
        else:
            text = tr(
                "Series: {groups}  |  Photos in series: {total}  |  Keep: {kept}  |  "
                "Move away: {moved}"
            ).format(groups=len(self.groups), total=total, kept=kept, moved=total - kept)

        if empty:
            text += "  |  " + tr("⚠ {count} group(s) without any kept file").format(count=empty)

        self.summary_label.setText(text)

    def _reset_selection(self) -> None:
        for group in self.groups:
            if self.kind == KIND_DUPLICATES:
                choose_original(group)
            else:
                choose_best(group, self.keep_count)

        for tile in self.tiles:
            tile.blockSignals(True)
            tile.set_keep(tile.series_item.keep)
            tile.blockSignals(False)

        self._update_summary()

    # ------------------------------------------------------------- execute

    def _set_controls_enabled(self, enabled: bool) -> None:
        self.back_button.setEnabled(enabled)
        self.auto_button.setEnabled(enabled)
        self.execute_button.setEnabled(enabled)
        for tile in self.tiles:
            tile.setEnabled(enabled)

    def _reset_execution_ui(self) -> None:
        self.is_executing = False
        self.progress_bar.setVisible(False)
        self.progress_status_label.setVisible(False)
        self.progress_bar.setValue(0)
        self._set_controls_enabled(True)

    def _build_plan(self):
        if self.kind == KIND_DUPLICATES:
            return build_duplicates_plan(self.groups, self.folder_path)
        return build_series_plan(self.groups, self.folder_path)

    def _handle_execute(self) -> None:
        if self.analysis is None:
            return

        folder = self.target_folder_name
        empty = [
            number
            for number, group in enumerate(self.groups, start=1)
            if not any(item.keep for item in self._group_items(group))
        ]

        if empty:
            answer = QMessageBox.warning(
                self,
                tr("Group without kept file"),
                tr("In these groups no file is kept: {numbers}\n\n"
                   "All their files will be moved away. Continue?")
                .format(numbers=", ".join(str(number) for number in empty)),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        plan = self._build_plan()
        moved = sum(1 for operation in plan.operations if not operation.skipped)

        if moved == 0:
            QMessageBox.information(self, tr("Nothing to do"), tr("All files are marked to keep."))
            return

        if plan.conflicts:
            QMessageBox.warning(
                self,
                tr("Execution blocked"),
                tr("Some files cannot be moved because a file with the same name already "
                   "exists in \"{folder}\":").format(folder=folder)
                + "\n\n" + "\n".join(plan.conflicts[:15]),
            )
            return

        confirmation = QMessageBox.question(
            self,
            tr("Confirm"),
            tr("Move {count} file(s) to the folder \"{folder}\"?\n\n"
               "Folder: {path}\n\n"
               "Nothing will be deleted. You can restore the files with Undo, "
               "or delete the folder yourself once you are happy with the result.")
            .format(count=moved, folder=folder, path=self.folder_path),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if confirmation != QMessageBox.Yes:
            return

        self.current_plan = plan
        self.start_execution_ui()
        self.execute_requested.emit(
            plan, self.folder_path, self.log_file_path, self.backup_file_path
        )

    def start_execution_ui(self) -> None:
        self.is_executing = True
        self._set_controls_enabled(False)
        self.progress_bar.setVisible(True)
        self.progress_status_label.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_status_label.setText(tr("Moving files..."))

    def update_execution_progress(self, current: int, total: int, message: str) -> None:
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(current)
        self.progress_status_label.setText(f"{message} ({current}/{total})")

    def finish_execution_success(self) -> None:
        self.is_executing = False
        moved = sum(1 for operation in self.current_plan.operations if not operation.skipped)
        summary = tr(
            "{count} file(s) were moved to \"{folder}\".\n\n"
            "Check the folder and delete it when you are sure. Undo restores the files."
        ).format(count=moved, folder=self.target_folder_name)
        QMessageBox.information(self, tr("Done"), summary)
        self._reset_execution_ui()
        self.execution_finished.emit(summary)

    def finish_execution_error(self, error_kind: str, error_message: str) -> None:
        self.is_executing = False
        self._set_controls_enabled(True)
        # Files may have changed: a new analysis is required.
        self.execute_button.setEnabled(False)
        self.auto_button.setEnabled(False)
        for tile in self.tiles:
            tile.setEnabled(False)
        self.progress_status_label.setText(
            tr("Execution failed. Go back and run the analysis again.")
        )
        QMessageBox.critical(
            self,
            tr("Execution failed"),
            build_execution_error_message(error_kind, error_message, self.log_file_path),
        )
