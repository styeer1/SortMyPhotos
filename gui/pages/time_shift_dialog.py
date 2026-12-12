"""Dialog for correcting the time of photos from a camera with a wrong clock."""

from __future__ import annotations

from datetime import timedelta

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.i18n import tr
from core.time_shift import NO_CAMERA


class ShiftEditor(QWidget):
    """Sign + days + hours + minutes editor for one camera."""

    def __init__(self, shift: timedelta, on_change) -> None:
        super().__init__()
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.setLayout(layout)

        self.sign_combo = QComboBox()
        self.sign_combo.addItem("+", 1)
        self.sign_combo.addItem("−", -1)
        self.sign_combo.setToolTip(tr("+ moves the time later, − moves it earlier."))

        self.days_spin = QSpinBox()
        self.days_spin.setRange(0, 9999)
        self.days_spin.setSuffix(tr(" d"))

        self.hours_spin = QSpinBox()
        self.hours_spin.setRange(0, 23)
        self.hours_spin.setSuffix(tr(" h"))

        self.minutes_spin = QSpinBox()
        self.minutes_spin.setRange(0, 59)
        self.minutes_spin.setSuffix(tr(" min"))

        for widget in (self.sign_combo, self.days_spin, self.hours_spin, self.minutes_spin):
            layout.addWidget(widget)

        self.set_shift(shift)

        self.sign_combo.currentIndexChanged.connect(on_change)
        for spin in (self.days_spin, self.hours_spin, self.minutes_spin):
            spin.valueChanged.connect(on_change)

    def set_shift(self, shift: timedelta) -> None:
        negative = shift < timedelta(0)
        total_minutes = int(abs(shift).total_seconds() // 60)
        days, rest = divmod(total_minutes, 24 * 60)
        hours, minutes = divmod(rest, 60)
        self.sign_combo.setCurrentIndex(1 if negative else 0)
        self.days_spin.setValue(days)
        self.hours_spin.setValue(hours)
        self.minutes_spin.setValue(minutes)

    def shift(self) -> timedelta:
        value = timedelta(
            days=self.days_spin.value(),
            hours=self.hours_spin.value(),
            minutes=self.minutes_spin.value(),
        )
        return value * self.sign_combo.currentData()


class TimeShiftDialog(QDialog):
    """Lists cameras found in the preview and lets the user shift their time."""

    def __init__(self, cameras, current_shifts: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Time correction"))
        self.setMinimumWidth(820)
        self.cameras = cameras
        self.editors = {}
        self.result_labels = {}

        layout = QVBoxLayout()
        self.setLayout(layout)

        info = QLabel(
            tr("Use this when a camera had a wrongly set clock, for example after a battery "
               "change, or it was not switched to summer time or to the time zone of a trip.\n"
               "Tip: find a photo of the same moment taken with a phone and compare the times.\n\n"
               "The corrected time is used only for the new names and folders. "
               "The files themselves (including EXIF) are not changed.")
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        grid_widget = QWidget()
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid_widget.setLayout(grid)

        headers = [tr("Camera"), tr("Files"), tr("Taken (original time)"), tr("Shift"),
                   tr("First photo after correction")]
        for column, text in enumerate(headers):
            label = QLabel(f"<b>{text}</b>")
            grid.addWidget(label, 0, column)

        for row, camera in enumerate(cameras, start=1):
            name = camera.name or tr("Without camera info (videos, edited photos, screenshots)")
            name_label = QLabel(name)
            name_label.setWordWrap(True)
            grid.addWidget(name_label, row, 0)
            grid.addWidget(QLabel(str(camera.count)), row, 1)
            grid.addWidget(QLabel(
                f"{camera.first_date:%Y-%m-%d %H:%M}\n– {camera.last_date:%Y-%m-%d %H:%M}"
            ), row, 2)

            editor = ShiftEditor(
                current_shifts.get(camera.name, timedelta(0)),
                lambda *_, key=camera.name: self._update_result(key),
            )
            self.editors[camera.name] = editor
            grid.addWidget(editor, row, 3)

            result = QLabel("")
            self.result_labels[camera.name] = result
            grid.addWidget(result, row, 4)
            self._update_result(camera.name)

        grid.setRowStretch(len(cameras) + 1, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(grid_widget)
        scroll.setMinimumHeight(min(420, 90 + 60 * len(cameras)))
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(tr("Apply"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("Cancel"))
        reset_button = QPushButton(tr("Reset all"))
        reset_button.clicked.connect(self._reset_all)
        buttons.addButton(reset_button, QDialogButtonBox.ResetRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_result(self, camera_name) -> None:
        camera = next(c for c in self.cameras if c.name == camera_name)
        shift = self.editors[camera_name].shift()
        label = self.result_labels[camera_name]
        new_date = camera.first_date + shift
        label.setText(f"{new_date:%Y-%m-%d %H:%M}")
        font = label.font()
        font.setBold(bool(shift))
        label.setFont(font)

    def _reset_all(self) -> None:
        for editor in self.editors.values():
            editor.set_shift(timedelta(0))

    def shifts(self) -> dict:
        """Return {camera name: timedelta} for cameras with a non-zero shift."""
        return {
            name: editor.shift()
            for name, editor in self.editors.items()
            if editor.shift()
        }


__all__ = ["TimeShiftDialog", "NO_CAMERA"]
