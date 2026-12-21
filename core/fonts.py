"""The app's own fonts (v.8.5.0, "Hi-fi silver"), shipped in ``assets/fonts`` so Windows and macOS look the same.

- **Schibsted Grotesk** 400/500/600: every word of the app.
- **Doto** 900 (dot-matrix): only the two dark display strips (the Player's sidebar panel and the status bar).
- **Red Hat Mono** 500: times and other numbers that must line up.

All three are OFL (licences beside the files, listed in THIRD-PARTY-NOTICES.md). Static weights were cut from the
Google Fonts variable files (docs/design.md, "Fonts"). Loading takes a few milliseconds; it runs once, before the
style sheet is set. A font that fails to load is logged and Qt falls back to the system font: the app still works.
"""
from __future__ import annotations

import logging
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / 'assets' / 'fonts'   # also right inside the packaged app
SKIN_FOLDER = FOLDER / 'skins'       # the other skins' fonts: loaded when a skin is first used, never at start-up
UI, DISPLAY, MONO = 'Schibsted Grotesk', 'Doto', 'Red Hat Mono'
_loaded: list[str] | None = None


def load() -> list[str]:
    """Register the fonts with Qt (once; needs a QGuiApplication). Returns the families that loaded."""
    global _loaded
    if _loaded is not None:
        return _loaded
    from PySide6.QtGui import QFontDatabase
    families: set[str] = set()
    for file in sorted(FOLDER.glob('*.ttf')):
        font_id = QFontDatabase.addApplicationFont(str(file))
        if font_id < 0:
            logging.getLogger(__name__).warning('Font not loaded: %s', file.name)
            continue
        families.update(QFontDatabase.applicationFontFamilies(font_id))
    _loaded = sorted(families)
    return _loaded


_skin_files: set[str] = set()


def load_files(names) -> None:
    """Register a skin's font files (``core.skins.base.Skin.font_files``), each one once."""
    from PySide6.QtGui import QFontDatabase, QGuiApplication
    if QGuiApplication.instance() is None:
        return
    for name in names:
        if name in _skin_files:
            continue
        _skin_files.add(name)
        if QFontDatabase.addApplicationFont(str(SKIN_FOLDER / name)) < 0:
            logging.getLogger(__name__).warning('Font not loaded: %s', name)
