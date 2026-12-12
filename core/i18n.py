"""Simple translations of user-visible texts (English / Czech).

Texts in the code are written in English and wrapped in tr(). When the
language is Czech, tr() returns the Czech text from CS_TEXTS; a text that
has no translation is shown in English.

Formatted texts use named placeholders:
    tr("Files found: {count}").format(count=10)
"""

import locale
import os

LANGUAGE_EN = "en"
LANGUAGE_CS = "cs"

_language = LANGUAGE_EN


def detect_language():
    """Return "cs" on a Czech system, otherwise "en".

    SORTMYPHOTOS_LANG=cs / en overrides the detection.
    """
    override = os.environ.get("SORTMYPHOTOS_LANG", "").strip().lower()

    if override in (LANGUAGE_EN, LANGUAGE_CS):
        return override

    names = []

    try:
        import ctypes

        buffer = ctypes.create_unicode_buffer(85)
        if ctypes.windll.kernel32.GetUserDefaultLocaleName(buffer, len(buffer)):
            names.append(buffer.value)
    except Exception:
        pass

    try:
        names.append(locale.getlocale()[0] or "")
    except Exception:
        pass

    for name in names:
        lowered = name.lower()
        if lowered.startswith("cs") or lowered.startswith("czech"):
            return LANGUAGE_CS

    return LANGUAGE_EN


def set_language(language):
    """Set the current language ("en" or "cs")."""
    global _language
    _language = language if language in (LANGUAGE_EN, LANGUAGE_CS) else LANGUAGE_EN


def get_language():
    return _language


def tr(text):
    """Return the text in the current language."""
    if _language == LANGUAGE_CS:
        return CS_TEXTS.get(text, text)
    return text


# Czech translations, keyed by the English text.
from core.translations_cs import CS_TEXTS  # noqa: E402
