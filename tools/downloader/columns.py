"""How wide the Download list's columns are: the title always has room to say which song it is (v.8.10.0)."""
from __future__ import annotations

from PySide6.QtCore import Qt

from core.columns import Columns
from core.widgets import RowDelegate

TITLE, STATUS, PROGRESS, SPEED, ETA, FILE, PLAY = range(7)
KEYS = ['Title', 'Status', 'Progress', 'Speed', 'ETA', 'File', 'Play']      # remembered under these, whatever the language
NARROW = 900             # px: in a smaller list Speed and File stay away (the file is named after the title anyway)


class TitleDelegate(RowDelegate):
    """A long title loses its end, a long address its middle: the end of a link says which one it is."""

    def initStyleOption(self, option, index):     # noqa: N802 (Qt's name)
        super().initStyleOption(option, index)
        address = str(index.data() or '').startswith(('http://', 'https://'))
        option.textElideMode = Qt.TextElideMode.ElideMiddle if address else Qt.TextElideMode.ElideRight


def list_columns(table, names: list[str], play) -> Columns:
    """The list's columns (``core.columns``). ``play`` is a Play button of the list, never shown: its words need more
    room in Spanish."""
    play.setParent(table)
    play.hide()
    return Columns(table, names, keys=KEYS, key=('downloader', 'hidden_columns'), identity=(TITLE,), fill=FILE,
                   widths={STATUS: 160, PROGRESS: 120, SPEED: 90, ETA: 60, FILE: 140,
                           PLAY: lambda: max(84, play.sizeHint().width() + 8)},
                   weights={TITLE: 1.5, FILE: 1, STATUS: 0.8}, fixed=(PLAY,), aside={SPEED: NARROW, FILE: NARROW})
