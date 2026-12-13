from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.constants import DUPLICATES_FOLDER_NAME, REJECTED_FOLDER_NAME
from core.i18n import LANGUAGE_CS, LANGUAGE_EN, get_language, tr


def bold_label(text: str, tooltip: str = "") -> QLabel:
    """Return a bold QLabel with an optional tooltip."""
    label = QLabel(text)
    font = label.font()
    font.setBold(True)
    label.setFont(font)
    if tooltip:
        label.setToolTip(tooltip)
    return label


def make_progress_dialog(parent, title: str) -> QProgressDialog:
    """Return a modal progress dialog with a Cancel button."""
    dialog = QProgressDialog(tr("Preparing..."), tr("Cancel"), 0, 100, parent)
    dialog.setWindowTitle(title)
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumDuration(0)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    dialog.setMinimumWidth(420)
    return dialog


class SetupPage(QWidget):
    """Main setup page for selecting action and options."""

    preview_requested = Signal(object, str)
    series_preview_requested = Signal(object, object, str, int)
    duplicates_preview_requested = Signal(object, object, str)
    undo_requested = Signal()
    language_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._build_ui()
        self._set_options_stack_stable_height()
        self._update_selected_action_label()
        self._update_options_page()
        self._update_primary_button_text()
        self._update_rename_only_format_help()
        self._update_combined_format_help()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        """Create and arrange widgets for the setup page."""
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 14, 20, 14)
        main_layout.setSpacing(10)
        self.setLayout(main_layout)

        title_row = QHBoxLayout()
        title_label = QLabel("SortMyPhotos")
        title_font = title_label.font()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_row.addWidget(title_label)
        title_row.addStretch()

        title_row.addWidget(QLabel(tr("Language:")))
        self.language_combo = QComboBox()
        self.language_combo.addItem("Čeština", LANGUAGE_CS)
        self.language_combo.addItem("English", LANGUAGE_EN)
        self.language_combo.setCurrentIndex(0 if get_language() == LANGUAGE_CS else 1)
        self.language_combo.currentIndexChanged.connect(
            lambda: self.language_changed.emit(self.language_combo.currentData())
        )
        title_row.addWidget(self.language_combo)
        main_layout.addLayout(title_row)

        # Input folder
        source_frame = QFrame()
        source_frame.setFrameShape(QFrame.StyledPanel)
        source_layout = QVBoxLayout()
        source_layout.setContentsMargins(12, 12, 12, 12)
        source_layout.setSpacing(10)
        source_frame.setLayout(source_layout)

        source_layout.addWidget(bold_label(
            tr("Input folder"),
            tr("Select the folder that contains the photos and videos you want to process."),
        ))

        source_row = QHBoxLayout()
        source_row.setSpacing(8)

        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText(tr("Select folder with photos and videos..."))
        self.path_input.setToolTip(
            tr("Path to the folder that will be scanned for supported media files.")
        )
        source_row.addWidget(self.path_input)

        self.browse_button = QPushButton(tr("Browse..."))
        self.browse_button.setToolTip(tr("Open a folder picker and choose the input folder."))
        self.browse_button.clicked.connect(self._choose_folder)
        source_row.addWidget(self.browse_button)
        source_layout.addLayout(source_row)

        self.subfolders_checkbox = QCheckBox(tr("Include subfolders"))
        self.subfolders_checkbox.setToolTip(
            tr(
                "Also process photos in all subfolders of the selected folder.\n"
                "Renamed files stay in their own subfolder. Organize actions move "
                "files from all subfolders into the date folders of the selected folder.\n"
                "Folders created by the application (\"{rejected}\", \"{duplicates}\") are skipped."
            ).format(rejected=REJECTED_FOLDER_NAME, duplicates=DUPLICATES_FOLDER_NAME)
        )
        source_layout.addWidget(self.subfolders_checkbox)

        main_layout.addWidget(source_frame)

        # Action
        action_frame = QFrame()
        action_frame.setFrameShape(QFrame.StyledPanel)
        action_layout = QVBoxLayout()
        action_layout.setContentsMargins(12, 8, 12, 8)
        action_layout.setSpacing(4)
        action_frame.setLayout(action_layout)

        action_layout.addWidget(bold_label(
            tr("Action"), tr("Choose what the application should do with your files.")
        ))

        self.action_group = QButtonGroup(self)

        self.rename_radio = QRadioButton(tr("Rename photos"))
        self.rename_radio.setToolTip(tr("Rename files in the same folder using the photo date."))

        self.organize_radio = QRadioButton(tr("Organize photos"))
        self.organize_radio.setToolTip(
            tr("Keep original file names and place files into date-based folders.")
        )

        self.rename_and_organize_radio = QRadioButton(tr("Rename and organize"))
        self.rename_and_organize_radio.setToolTip(
            tr("Rename files by date and place them into date-based folders.")
        )

        self.series_radio = QRadioButton(tr("Remove similar photos (series)"))
        self.series_radio.setToolTip(
            tr("Find series of similar photos taken one after another "
               "and keep only the best one(s).")
        )

        self.trips_radio = QRadioButton(tr("Sort trips by location"))
        self.trips_radio.setToolTip(
            tr("Move photos from trips and holidays into folders named after the place, "
               "e.g. \"2024-08 Český Krumlov\". Photos taken at home stay where they are.")
        )

        self.duplicates_radio = QRadioButton(tr("Remove duplicates"))
        self.duplicates_radio.setToolTip(
            tr("Find the same photo or video saved more than once, also in another size or "
               "quality, and keep only one copy.")
        )

        self.undo_radio = QRadioButton(tr("Undo"))
        self.undo_radio.setToolTip(
            tr("Restore the last rename or move operation using the backup file.")
        )

        for radio in (
            self.rename_radio,
            self.organize_radio,
            self.rename_and_organize_radio,
            self.trips_radio,
            self.series_radio,
            self.duplicates_radio,
            self.undo_radio,
        ):
            self.action_group.addButton(radio)
            action_layout.addWidget(radio)

        self.rename_radio.setChecked(True)
        self.action_group.buttonClicked.connect(self._on_action_changed)
        main_layout.addWidget(action_frame)

        self.selected_action_label = QLabel()
        self.selected_action_label.setToolTip(tr("Shows the action currently selected above."))
        main_layout.addWidget(self.selected_action_label)

        # Options
        options_frame = QFrame()
        options_frame.setFrameShape(QFrame.StyledPanel)
        options_layout = QVBoxLayout()
        options_layout.setContentsMargins(12, 10, 12, 10)
        options_layout.setSpacing(8)
        options_frame.setLayout(options_layout)

        options_layout.addWidget(bold_label(
            tr("Options"), tr("These options change depending on the selected action.")
        ))

        self.options_stack = QStackedWidget()
        self.options_stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.rename_page = self._build_rename_page()
        self.organize_page = self._build_organize_page()
        self.rename_and_organize_page = self._build_rename_and_organize_page()
        self.trips_options_page = self._build_trips_page()
        self.series_options_page = self._build_series_page()
        self.duplicates_options_page = self._build_duplicates_page()
        self.undo_page = self._build_undo_page()

        for page in self._option_pages():
            self.options_stack.addWidget(page)

        options_layout.addWidget(self.options_stack)
        main_layout.addWidget(options_frame)

        button_row = QHBoxLayout()
        button_row.addStretch()

        self.preview_button = QPushButton(tr("Preview"))
        self.preview_button.clicked.connect(self._handle_preview)
        button_row.addWidget(self.preview_button)

        main_layout.addStretch()
        main_layout.addLayout(button_row)

    def _option_pages(self):
        return [
            self.rename_page,
            self.organize_page,
            self.rename_and_organize_page,
            self.trips_options_page,
            self.series_options_page,
            self.duplicates_options_page,
            self.undo_page,
        ]

    @staticmethod
    def _new_options_page(spacing: int = 10):
        page = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(spacing)
        page.setLayout(layout)
        return page, layout

    def _make_format_combo(self) -> QComboBox:
        combo = QComboBox()
        combo.addItem(tr("Date (YYYYMMDD_001)"), "rename_by_date")
        combo.addItem(tr("Date and time (YYYYMMDD_HHMMSS_001)"), "rename_by_datetime")
        combo.addItem(tr("Short date (YYMMDD_001)"), "rename_by_short_date")
        combo.addItem(tr("Source and date (source_YYYYMMDD_001)"), "rename_by_source_date")
        return combo

    def _make_structure_combo(self, tooltip: str) -> QComboBox:
        combo = QComboBox()
        combo.addItem(tr("YEAR"), "year")
        combo.addItem(tr("YEAR / MONTH"), "year_month")
        combo.addItem(tr("YEAR / MONTH / DAY"), "year_month_day")
        combo.setToolTip(tooltip)
        return combo

    def _add_operation_radios(self, layout):
        """Add Move / Copy radio buttons; return (group, move_radio, copy_radio)."""
        layout.addWidget(bold_label(
            tr("File operation"), tr("Choose whether files should be moved or copied.")
        ))
        group = QButtonGroup(self)

        move_radio = QRadioButton(tr("Move files"))
        move_radio.setToolTip(
            tr("Move files to the target folders. Original files will no longer "
               "stay in the source folder.")
        )
        copy_radio = QRadioButton(tr("Copy files"))
        copy_radio.setToolTip(
            tr("Copy files to the target folders and keep the original files unchanged.")
        )

        group.addButton(move_radio)
        group.addButton(copy_radio)
        move_radio.setChecked(True)
        layout.addWidget(move_radio)
        layout.addWidget(copy_radio)
        return group, move_radio, copy_radio

    def _build_rename_page(self) -> QWidget:
        """Create options page for rename action."""
        page, layout = self._new_options_page(8)

        layout.addWidget(bold_label(tr("Rename format"), tr("Choose how files should be renamed.")))

        self.rename_only_format_combo = self._make_format_combo()
        self.rename_only_format_combo.currentIndexChanged.connect(
            self._update_rename_only_format_help
        )
        layout.addWidget(self.rename_only_format_combo)

        self.rename_help_label = QLabel("")
        self.rename_help_label.setWordWrap(True)
        layout.addWidget(self.rename_help_label)

        layout.addStretch()
        return page

    def _build_organize_page(self) -> QWidget:
        """Create options page for organize action."""
        page, layout = self._new_options_page()

        layout.addWidget(bold_label(
            tr("Folder structure"), tr("Choose how destination folders should be created.")
        ))
        self.organize_only_structure_combo = self._make_structure_combo(
            tr("YEAR creates folders like 2024. YEAR / MONTH creates folders like 2024/03.")
        )
        layout.addWidget(self.organize_only_structure_combo)

        (
            self.organize_only_operation_group,
            self.organize_only_move_radio,
            self.organize_only_copy_radio,
        ) = self._add_operation_radios(layout)

        help_label = QLabel(tr("Organize actions can move or copy files into date-based folders."))
        help_label.setWordWrap(True)
        help_label.setToolTip(tr("Copy is safer because it keeps the original files untouched."))
        layout.addWidget(help_label)

        layout.addStretch()
        return page

    def _build_rename_and_organize_page(self) -> QWidget:
        """Create options page for rename and organize action."""
        page, layout = self._new_options_page()

        layout.addWidget(bold_label(
            tr("Folder structure"), tr("Choose how destination folders should be created.")
        ))
        self.combined_structure_combo = self._make_structure_combo(
            tr("YEAR creates folders like 2024. YEAR / MONTH / DAY creates folders like 2024/03/15.")
        )
        layout.addWidget(self.combined_structure_combo)

        (
            self.combined_operation_group,
            self.combined_move_radio,
            self.combined_copy_radio,
        ) = self._add_operation_radios(layout)

        layout.addWidget(bold_label(
            tr("Rename format"),
            tr("Choose how files should be renamed before being placed into folders."),
        ))
        self.combined_format_combo = self._make_format_combo()
        self.combined_format_combo.currentIndexChanged.connect(self._update_combined_format_help)
        layout.addWidget(self.combined_format_combo)

        self.combined_help_label = QLabel("")
        self.combined_help_label.setWordWrap(True)
        layout.addWidget(self.combined_help_label)

        layout.addStretch()
        return page

    def _build_trips_page(self) -> QWidget:
        """Create options page for sorting trips by location."""
        from core.trips import DEFAULT_MIN_DISTANCE_KM, DEFAULT_MIN_PHOTOS

        page, layout = self._new_options_page(6)

        row = QHBoxLayout()
        row.addWidget(bold_label(
            tr("Minimum distance from home"),
            tr("Photos taken closer to home are considered home photos and are not moved."),
        ))
        self.trips_distance_combo = QComboBox()
        for km in (10, 30, 50, 100):
            self.trips_distance_combo.addItem(f"{km} km", km)
        self.trips_distance_combo.setCurrentIndex(
            self.trips_distance_combo.findData(DEFAULT_MIN_DISTANCE_KM)
        )
        row.addWidget(self.trips_distance_combo)
        row.addSpacing(20)

        row.addWidget(bold_label(
            tr("Minimum files in a trip"),
            tr("Smaller groups of photos away from home stay where they are."),
        ))
        self.trips_min_photos_spin = QSpinBox()
        self.trips_min_photos_spin.setRange(1, 500)
        self.trips_min_photos_spin.setValue(DEFAULT_MIN_PHOTOS)
        row.addWidget(self.trips_min_photos_spin)
        row.addStretch()
        layout.addLayout(row)

        (
            self.trips_operation_group,
            self.trips_move_radio,
            self.trips_copy_radio,
        ) = self._add_operation_radios(layout)

        layout.addWidget(bold_label(tr("Rename format"), tr("Choose how files should be renamed.")))
        self.trips_format_combo = self._make_format_combo()
        self.trips_format_combo.addItem(tr("Keep original names"), "keep_original_name")
        layout.addWidget(self.trips_format_combo)

        help_label = QLabel(
            tr("Home is found automatically (the place where you take photos on most days). "
               "Trips are found from the GPS position of photos; videos and photos without "
               "position are added to a trip by the time they were taken.")
        )
        help_label.setWordWrap(True)
        layout.addWidget(help_label)

        layout.addStretch()
        return page

    def _build_series_page(self) -> QWidget:
        """Create options page for the similar photos (series) action."""
        page, layout = self._new_options_page(8)

        layout.addWidget(bold_label(
            tr("Photos to keep from each series"),
            tr("The sharpest photos are pre-selected. You can change the selection in the preview."),
        ))
        self.series_keep_combo = QComboBox()
        self.series_keep_combo.addItem(tr("1 photo"), 1)
        self.series_keep_combo.addItem(tr("2 photos"), 2)
        self.series_keep_combo.addItem(tr("3 photos"), 3)
        layout.addWidget(self.series_keep_combo)

        layout.addWidget(bold_label(
            tr("Similarity"), tr("How similar photos must look to be considered one series.")
        ))
        self.series_similarity_combo = QComboBox()
        self.series_similarity_combo.addItem(tr("Strict – almost identical photos only"), "strict")
        self.series_similarity_combo.addItem(tr("Normal (recommended)"), "normal")
        self.series_similarity_combo.addItem(tr("Loose – also slightly different shots"), "loose")
        self.series_similarity_combo.setCurrentIndex(1)
        layout.addWidget(self.series_similarity_combo)

        layout.addWidget(bold_label(
            tr("Maximum time between photos"),
            tr("Similar photos taken further apart are not joined into one series."),
        ))
        self.series_gap_combo = QComboBox()
        self.series_gap_combo.addItem(tr("3 seconds"), 3)
        self.series_gap_combo.addItem(tr("10 seconds"), 10)
        self.series_gap_combo.addItem(tr("1 minute (recommended)"), 60)
        self.series_gap_combo.addItem(tr("5 minutes"), 300)
        self.series_gap_combo.addItem(tr("No limit"), 0)
        self.series_gap_combo.setCurrentIndex(2)
        layout.addWidget(self.series_gap_combo)

        help_label = QLabel(
            tr("Photos are compared by their content. Nothing is deleted: rejected photos "
               "are moved to the folder \"{folder}\" and Undo can restore them. "
               "Videos are not analyzed.").format(folder=REJECTED_FOLDER_NAME)
        )
        help_label.setWordWrap(True)
        layout.addWidget(help_label)

        layout.addStretch()
        return page

    def _build_duplicates_page(self) -> QWidget:
        """Create options page for the duplicates action."""
        page, layout = self._new_options_page(8)

        layout.addWidget(bold_label(tr("Duplicates")))

        help_label = QLabel(
            tr("Finds photos and videos whose content is exactly the same, even when "
               "their names differ (e.g. IMG_0001.jpg and IMG_0001 (1).jpg). "
               "Nothing is deleted: extra copies are moved to the folder \"{folder}\" "
               "and Undo can restore them.").format(folder=DUPLICATES_FOLDER_NAME)
        )
        help_label.setWordWrap(True)
        help_label.setToolTip(
            tr("One copy of each file is kept: preferably the one whose name does not "
               "look like a copy, otherwise the oldest one.\n"
               "Tip: turn on \"Include subfolders\" to find the same photo stored "
               "in different folders.")
        )
        layout.addWidget(help_label)

        self.similar_duplicates_checkbox = QCheckBox(
            tr("Also find the same photo in another size or quality (e.g. sent via WhatsApp)")
        )
        self.similar_duplicates_checkbox.setChecked(True)
        self.similar_duplicates_checkbox.setToolTip(
            tr("Photos are compared by their content, so also a smaller copy without the date "
               "is found. The version with the date and the highest resolution is kept.\n"
               "Photos with text or stickers added may count as the same photo too: check "
               "the preview. Comparing takes longer for many photos.")
        )
        layout.addWidget(self.similar_duplicates_checkbox)

        layout.addStretch()
        return page

    def _build_undo_page(self) -> QWidget:
        """Create options page for undo action."""
        page, layout = self._new_options_page(8)

        layout.addWidget(bold_label(tr("Undo"), tr("Undo restores the last supported operation.")))

        undo_info = QLabel(
            tr("This action restores the last rename or move operation "
               "(including moved series and duplicates).")
        )
        undo_info.setWordWrap(True)
        layout.addWidget(undo_info)

        undo_help = QLabel(tr("Copy operations are not affected."))
        undo_help.setWordWrap(True)
        undo_help.setToolTip(tr("Copy mode keeps original files unchanged, so undo is not needed."))
        layout.addWidget(undo_help)

        layout.addStretch()
        return page

    def _set_options_stack_stable_height(self) -> None:
        """Keep options area height stable when switching action."""
        max_height = max(page.sizeHint().height() for page in self._option_pages())
        self.options_stack.setMinimumHeight(max_height)

    # ------------------------------------------------------- format help

    def _build_format_tooltip_text(self, naming_mode: str) -> str:
        """Return tooltip text for a naming format."""
        examples = {
            "rename_by_date": (
                tr("Rename files using the full date and daily sequence number."),
                "20240321_001.jpg",
            ),
            "rename_by_datetime": (
                tr("Rename files using date, time, and daily sequence number."),
                "20240321_153045_001.jpg",
            ),
            "rename_by_short_date": (
                tr("Rename files using the short date and daily sequence number."),
                "240321_001.jpg",
            ),
            "rename_by_source_date": (
                tr("Rename files using detected source and date."),
                "whatsapp_20240321_001.jpg\nsignal_20260314_001.jpg\n"
                "messenger_20240321_001.jpg\nscreenshot_20240321_001.png\n"
                "iphone_20240321_001.jpg\nphoto_20240321_001.jpg",
            ),
        }

        if naming_mode not in examples:
            return tr("Choose how files should be renamed.")

        description, example = examples[naming_mode]
        return f"{description}\n\n{tr('Example:')}\n{example}"

    def _build_format_help_text(self, naming_mode: str) -> str:
        """Return help label text for a naming format."""
        if naming_mode == "rename_by_source_date":
            return tr(
                "The application tries to detect the source of files "
                "(WhatsApp, Signal, Messenger, screenshot, camera maker).\n"
                "If detection fails, files will use the \"photo\" prefix."
            )

        return tr("Files will be renamed using the selected naming format.")

    def _update_format_help(self, combo, label) -> None:
        naming_mode = combo.currentData()
        tooltip_text = self._build_format_tooltip_text(naming_mode)
        combo.setToolTip(tooltip_text)
        label.setText(self._build_format_help_text(naming_mode))
        label.setToolTip(tooltip_text)

    def _update_rename_only_format_help(self) -> None:
        self._update_format_help(self.rename_only_format_combo, self.rename_help_label)

    def _update_combined_format_help(self) -> None:
        self._update_format_help(self.combined_format_combo, self.combined_help_label)

    # ------------------------------------------------------- selections

    def _choose_folder(self) -> None:
        """Open folder selection dialog and store the selected path."""
        selected_folder = QFileDialog.getExistingDirectory(self, tr("Select input folder"))

        if selected_folder:
            self.path_input.setText(selected_folder)

    def _get_selected_action_key(self) -> str:
        """Return internal action key based on selected radio button."""
        if self.rename_radio.isChecked():
            return "rename_photos"
        if self.organize_radio.isChecked():
            return "organize_photos"
        if self.rename_and_organize_radio.isChecked():
            return "rename_and_organize"
        if self.trips_radio.isChecked():
            return "sort_trips"
        if self.series_radio.isChecked():
            return "find_series"
        if self.duplicates_radio.isChecked():
            return "find_duplicates"
        if self.undo_radio.isChecked():
            return "undo"
        return ""

    def _get_selected_action_text(self) -> str:
        """Return user-facing label for the currently selected action."""
        action_map = {
            "rename_photos": tr("Rename photos"),
            "organize_photos": tr("Organize photos"),
            "rename_and_organize": tr("Rename and organize"),
            "sort_trips": tr("Sort trips by location"),
            "find_series": tr("Remove similar photos (series)"),
            "find_duplicates": tr("Remove duplicates"),
            "undo": tr("Undo"),
        }
        return action_map.get(self._get_selected_action_key(), "")

    def _get_selected_sort_mode(self) -> str:
        """Return selected folder structure value for current action."""
        action_key = self._get_selected_action_key()

        if action_key == "organize_photos":
            return self.organize_only_structure_combo.currentData()

        if action_key == "rename_and_organize":
            return self.combined_structure_combo.currentData()

        return "year"

    def _get_selected_operation_mode(self) -> str:
        """Return selected file operation mode for current action."""
        action_key = self._get_selected_action_key()

        if action_key == "organize_photos" and self.organize_only_copy_radio.isChecked():
            return "copy"

        if action_key == "rename_and_organize" and self.combined_copy_radio.isChecked():
            return "copy"

        return "move"

    def _get_selected_naming_mode(self) -> str:
        """Return selected naming mode for current action."""
        action_key = self._get_selected_action_key()

        if action_key == "rename_photos":
            return self.rename_only_format_combo.currentData()

        if action_key == "rename_and_organize":
            return self.combined_format_combo.currentData()

        return "rename_by_date"

    def _include_subfolders(self) -> bool:
        return self.subfolders_checkbox.isChecked()

    def _on_action_changed(self) -> None:
        """Handle UI updates after action selection changes."""
        self._update_selected_action_label()
        self._update_options_page()
        self._update_primary_button_text()

    def _update_selected_action_label(self) -> None:
        """Refresh text showing which action is currently selected."""
        self.selected_action_label.setText(
            tr("Selected action: {action}").format(action=self._get_selected_action_text())
        )

    def _update_options_page(self) -> None:
        """Switch options page based on selected action."""
        pages = {
            "rename_photos": self.rename_page,
            "organize_photos": self.organize_page,
            "rename_and_organize": self.rename_and_organize_page,
            "sort_trips": self.trips_options_page,
            "find_series": self.series_options_page,
            "find_duplicates": self.duplicates_options_page,
        }
        self.options_stack.setCurrentWidget(
            pages.get(self._get_selected_action_key(), self.undo_page)
        )
        self.subfolders_checkbox.setEnabled(self._get_selected_action_key() != "undo")

    def _update_primary_button_text(self) -> None:
        """Update primary button label based on selected action."""
        action_key = self._get_selected_action_key()

        if action_key == "undo":
            self.preview_button.setText(tr("Undo"))
            self.preview_button.setToolTip(tr("Restore the last supported operation."))
        elif action_key == "find_series":
            self.preview_button.setText(tr("Find series"))
            self.preview_button.setToolTip(
                tr("Analyze photos and show series of similar photos. No files are changed.")
            )
        elif action_key == "find_duplicates":
            self.preview_button.setText(tr("Find duplicates"))
            self.preview_button.setToolTip(
                tr("Compare files and show duplicates. No files are changed.")
            )
        else:
            self.preview_button.setText(tr("Preview"))
            self.preview_button.setToolTip(
                tr("Create a preview of planned operations before files are changed.")
            )

    def _validate_input_folder(self) -> bool:
        """Validate that the input folder exists when required."""
        if self._get_selected_action_key() == "undo":
            return True

        folder_text = self.path_input.text().strip()

        if not folder_text:
            QMessageBox.warning(self, tr("Missing folder"), tr("Please select an input folder."))
            return False

        folder_path = Path(folder_text)

        if not folder_path.exists():
            QMessageBox.warning(
                self, tr("Folder not found"), tr("The selected folder does not exist.")
            )
            return False

        if not folder_path.is_dir():
            QMessageBox.warning(
                self, tr("Invalid folder"), tr("The selected path is not a folder.")
            )
            return False

        return True

    # ------------------------------------------------------- actions

    def _scan_with_dialog(self, folder_path, dialog, step_text):
        """Scan the folder while updating a progress dialog. Returns scan_folder() result."""
        from core.scanner import scan_folder

        return scan_folder(
            folder_path,
            self._progress_callback(dialog, step_text),
            recursive=self._include_subfolders(),
        )

    @staticmethod
    def _progress_callback(dialog, step_text):
        from core.similarity import AnalysisCancelled

        def callback(current, total, message):
            if dialog.wasCanceled():
                raise AnalysisCancelled()
            dialog.setMaximum(max(1, total))
            dialog.setValue(current)
            dialog.setLabelText(f"{step_text}\n{message}")
            QApplication.processEvents()

        return callback

    def _build_plan_from_gui(self, dialog=None):
        """Create RenamePlan from current GUI selections."""
        from core.planner import plan_operations
        from core.scanner import scan_folder
        from core.sorter import SORT_BY_DAY, SORT_BY_MONTH, SORT_BY_YEAR

        folder_path = self.path_input.text().strip()
        action_key = self._get_selected_action_key()

        if action_key == "undo":
            raise ValueError("Undo does not use preview plan.")

        if dialog is not None:
            scan_result = self._scan_with_dialog(folder_path, dialog, tr("Reading dates"))
        else:
            scan_result = scan_folder(folder_path, recursive=self._include_subfolders())

        photos, scan_errors, ignored_files, file_type_counts, total_files = scan_result

        if not photos:
            return None

        sort_map = {
            "year": SORT_BY_YEAR,
            "year_month": SORT_BY_MONTH,
            "year_month_day": SORT_BY_DAY,
        }
        sort_mode = sort_map.get(self._get_selected_sort_mode(), SORT_BY_YEAR)

        if action_key == "rename_photos":
            operation_mode = "rename"
            naming_mode = self._get_selected_naming_mode()
        elif action_key == "organize_photos":
            operation_mode = self._get_selected_operation_mode()
            naming_mode = "keep_original_name"
        elif action_key == "rename_and_organize":
            operation_mode = self._get_selected_operation_mode()
            naming_mode = self._get_selected_naming_mode()
        else:
            raise ValueError(f"Unsupported action: {action_key}")

        return plan_operations(
            photos,
            folder_path,
            scan_errors,
            ignored_files,
            total_files,
            sort_mode,
            operation_mode,
            naming_mode,
        )

    def _handle_find_series(self, folder_path: str) -> None:
        """Analyze the folder for series of similar photos with a progress dialog."""
        from core.similarity import AnalysisCancelled, analyze_series, make_thumbnail
        from gui.pages.series_page import THUMBNAIL_SIZE

        keep_count = self.series_keep_combo.currentData()
        similarity = self.series_similarity_combo.currentData()
        max_gap = self.series_gap_combo.currentData() or None
        dialog = make_progress_dialog(self, tr("Finding series"))

        try:
            photos, *_ = self._scan_with_dialog(
                folder_path, dialog, tr("Step 1 of 3: reading dates")
            )

            analysis = analyze_series(
                photos,
                keep_count=keep_count,
                similarity=similarity,
                max_gap_seconds=max_gap,
                progress_callback=self._progress_callback(
                    dialog, tr("Step 2 of 3: comparing photos")
                ),
                should_cancel=dialog.wasCanceled,
            )

            items = [item for series in analysis.series for item in series.photos]
            thumbnails = self._make_thumbnails(
                items, dialog, tr("Step 3 of 3: creating previews"), make_thumbnail, THUMBNAIL_SIZE
            )

        except AnalysisCancelled:
            dialog.close()
            return
        except Exception as error:
            dialog.close()
            QMessageBox.critical(
                self,
                tr("Analysis error"),
                tr("An error occurred during analysis:\n\n{error}").format(error=error),
            )
            return

        dialog.close()

        if not analysis.series:
            QMessageBox.information(
                self,
                tr("No series found"),
                tr("Analyzed photos: {count}\n\n"
                   "No series of similar photos were found with the current settings.")
                .format(count=analysis.analyzed_images),
            )
            return

        self.series_preview_requested.emit(analysis, thumbnails, folder_path, keep_count)

    def _handle_sort_trips(self, folder_path: str) -> None:
        """Find trips and show a preview of moving them into place folders."""
        from core.planner import build_trips_plan, trip_display_folder
        from core.similarity import AnalysisCancelled
        from core.trips import find_trips

        dialog = make_progress_dialog(self, tr("Finding trips"))

        try:
            photos, scan_errors, ignored_files, _, total_files = self._scan_with_dialog(
                folder_path, dialog, tr("Step 1 of 2: reading dates and positions")
            )
            dialog.setLabelText(tr("Step 2 of 2: finding trips and place names"))
            QApplication.processEvents()

            analysis = find_trips(
                photos,
                min_distance_km=self.trips_distance_combo.currentData(),
                min_photos=self.trips_min_photos_spin.value(),
            )
            operation_mode = "copy" if self.trips_copy_radio.isChecked() else "move"
            plan = build_trips_plan(
                analysis.trips,
                folder_path,
                operation_mode,
                self.trips_format_combo.currentData(),
                scan_errors,
                ignored_files,
                total_files,
            )
        except AnalysisCancelled:
            dialog.close()
            return
        except Exception as error:
            dialog.close()
            QMessageBox.critical(
                self,
                tr("Analysis error"),
                tr("An error occurred during analysis:\n\n{error}").format(error=error),
            )
            return

        dialog.close()

        if analysis.gps_photos == 0:
            QMessageBox.information(
                self,
                tr("No trips found"),
                tr("None of the photos contains a GPS position, so trips cannot be found."),
            )
            return

        if not analysis.trips:
            QMessageBox.information(
                self,
                tr("No trips found"),
                tr("Photos with position: {gps}\nHome: {home} ({count} photos)\n\n"
                   "No trips were found with the current settings.")
                .format(gps=analysis.gps_photos, home=analysis.home_name or "?",
                        count=analysis.home_photos),
            )
            return

        trip_list = ", ".join(
            tr("{folder} ({count})").format(folder=trip_display_folder(trip, folder_path),
                                            count=len(trip.photos))
            for trip in analysis.trips
        )
        plan.notes = tr(
            "Home: {home} – {count} photos taken at home stay where they are.\n"
            "Trips found: {trips}: {list}"
        ).format(
            home=analysis.home_name or "?",
            count=analysis.home_photos,
            trips=len(analysis.trips),
            list=trip_list,
        )
        self.preview_requested.emit(plan, folder_path)

    def _handle_find_duplicates(self, folder_path: str) -> None:
        """Find duplicates with a progress dialog."""
        from core.duplicates import find_duplicates
        from core.similarity import AnalysisCancelled, make_thumbnail
        from gui.pages.series_page import THUMBNAIL_SIZE

        dialog = make_progress_dialog(self, tr("Finding duplicates"))

        try:
            photos, *_ = self._scan_with_dialog(
                folder_path, dialog, tr("Step 1 of 3: reading files")
            )

            analysis = find_duplicates(
                photos,
                progress_callback=self._progress_callback(
                    dialog, tr("Step 2 of 3: comparing files")
                ),
                should_cancel=dialog.wasCanceled,
                similar=self.similar_duplicates_checkbox.isChecked(),
            )

            # Identical files look the same: one thumbnail per group is enough.
            # Versions of one photo may differ (e.g. added text): every file gets one.
            items = [
                item for group in analysis.groups
                for item in (group.files if group.similar else group.files[:1])
            ]
            made_thumbnails = self._make_thumbnails(
                items, dialog, tr("Step 3 of 3: creating previews"), make_thumbnail, THUMBNAIL_SIZE
            )
            thumbnails = {}
            for group in analysis.groups:
                for item in group.files:
                    source = item if group.similar else group.files[0]
                    thumbnails[str(item.photo.path)] = made_thumbnails.get(str(source.photo.path))

        except AnalysisCancelled:
            dialog.close()
            return
        except Exception as error:
            dialog.close()
            QMessageBox.critical(
                self,
                tr("Analysis error"),
                tr("An error occurred during analysis:\n\n{error}").format(error=error),
            )
            return

        dialog.close()

        if not analysis.groups:
            QMessageBox.information(
                self,
                tr("No duplicates found"),
                tr("Checked files: {count}\n\nNo duplicates were found.")
                .format(count=analysis.checked_files),
            )
            return

        self.duplicates_preview_requested.emit(analysis, thumbnails, folder_path)

    def _make_thumbnails(self, items, dialog, step_text, make_thumbnail, size):
        """Create thumbnails {path string: PIL image} for items with .photo."""
        progress = self._progress_callback(dialog, step_text)
        thumbnails = {}

        for index, item in enumerate(items, start=1):
            if item.photo.media_type == "image":
                thumbnails[str(item.photo.path)] = make_thumbnail(item.photo.path, size)
            else:
                thumbnails[str(item.photo.path)] = None
            progress(index, len(items), item.photo.filename)

        return thumbnails

    def _handle_preview(self) -> None:
        """Build preview plan or trigger undo flow."""
        if not self._validate_input_folder():
            return

        folder_path = self.path_input.text().strip()
        action_key = self._get_selected_action_key()

        if action_key == "undo":
            self.undo_requested.emit()
            return

        if action_key == "find_series":
            self._handle_find_series(folder_path)
            return

        if action_key == "find_duplicates":
            self._handle_find_duplicates(folder_path)
            return

        if action_key == "sort_trips":
            self._handle_sort_trips(folder_path)
            return

        from core.similarity import AnalysisCancelled

        dialog = make_progress_dialog(self, tr("Preview"))

        try:
            rename_plan = self._build_plan_from_gui(dialog)
        except AnalysisCancelled:
            dialog.close()
            return
        except Exception as error:
            dialog.close()
            QMessageBox.critical(
                self,
                tr("Preview error"),
                tr("An error occurred during preview:\n\n{error}").format(error=error),
            )
            return

        dialog.close()

        if rename_plan is None:
            QMessageBox.information(
                self,
                tr("No files"),
                tr("No supported media files were found in the selected folder."),
            )
            return

        self.preview_requested.emit(rename_plan, folder_path)
