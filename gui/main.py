from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from core.i18n import LANGUAGE_CS, detect_language, get_language, set_language, tr
from core.resource_path import resource_path

_qt_translator = None


def _install_qt_translation(app, language) -> None:
    """Translate Qt's own texts (Yes/No/Cancel buttons, file dialogs)."""
    global _qt_translator

    if _qt_translator is not None:
        app.removeTranslator(_qt_translator)
        _qt_translator = None

    if language != LANGUAGE_CS:
        QLocale.setDefault(QLocale(QLocale.English))
        return

    QLocale.setDefault(QLocale(QLocale.Czech))
    translator = QTranslator(app)
    folders = [QLibraryInfo.path(QLibraryInfo.TranslationsPath)]

    try:
        # In the frozen EXE the translations are bundled next to PySide6.
        import PySide6

        folders.append(str(Path(PySide6.__file__).resolve().parent / "translations"))
    except Exception:
        pass

    for folder in folders:
        if translator.load("qtbase_cs", folder):
            app.installTranslator(translator)
            _qt_translator = translator
            return


def _create_window(app, previous=None):
    """Create the main window; when switching language, keep the entered folder."""
    from gui.window import MainWindow

    window = MainWindow()
    window.language_change_requested.connect(
        lambda language: _switch_language(app, window, language)
    )

    if previous is not None:
        window.setup_page.path_input.setText(previous.setup_page.path_input.text())
        window.setup_page.subfolders_checkbox.setChecked(
            previous.setup_page.subfolders_checkbox.isChecked()
        )
        window.setGeometry(previous.geometry())

    window.show()
    app.main_window = window
    return window


def _switch_language(app, window, language) -> None:
    if language == get_language():
        return

    if window.is_busy():
        QMessageBox.information(
            window, tr("Please wait"), tr("The language can be changed after the operation ends.")
        )
        return

    set_language(language)
    _install_qt_translation(app, language)
    _create_window(app, previous=window)
    window.close()
    window.deleteLater()


def main() -> int:
    """Start the SortMyPhotos GUI application."""
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(resource_path("assets/app_icon.ico")))

    language = detect_language()
    set_language(language)
    _install_qt_translation(app, language)

    _create_window(app)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
