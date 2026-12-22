"""How wide the Download list's columns are: the title always has room to say which song it is (v.8.10.0)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QHeaderView

from core.widgets import RowDelegate

TITLE, STATUS, PROGRESS, SPEED, ETA, FILE, PLAY = range(7)
NARROW = 900             # px: in a smaller list Speed and File stay away (the file is named after the title anyway)
TITLE_SHARE = 0.6        # of the room that is left; File gets the rest


class TitleDelegate(RowDelegate):
    """A long title loses its end, a long address its middle: the end of a link says which one it is."""

    def initStyleOption(self, option, index):     # noqa: N802 (Qt's name)
        super().initStyleOption(option, index)
        address = str(index.data() or '').startswith(('http://', 'https://'))
        option.textElideMode = Qt.TextElideMode.ElideMiddle if address else Qt.TextElideMode.ElideRight


class FitColumns(QObject):
    """Shares the list's width out again whenever it (or the look) changes. ``play`` is a Play button of the list, never
    shown: its words need more room in Spanish."""

    def __init__(self, table, play):
        super().__init__(table)
        self.table, self.play = table, play
        play.setParent(table)
        play.hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table.viewport().installEventFilter(self)
        self.fit()

    def eventFilter(self, viewport, event):     # noqa: N802 (Qt's name)
        if event.type() == QEvent.Type.StyleChange or (
                event.type() == QEvent.Type.Resize and event.size().width() != event.oldSize().width()):
            self.fit()
        return False

    def fit(self):
        table, room = self.table, self.table.viewport().width()
        narrow = room < NARROW
        widths = {STATUS: 160 if narrow else 200, PROGRESS: 120 if narrow else 150, ETA: 60,
                  PLAY: max(84, self.play.sizeHint().width() + 8)}
        if not narrow:
            widths[SPEED] = 90
        spare = max(200, room - sum(widths.values()))
        widths[TITLE] = spare if narrow else int(spare * TITLE_SHARE)
        if not narrow:
            widths[FILE] = spare - widths[TITLE]
        for column in range(table.columnCount()):
            table.setColumnHidden(column, column not in widths)
            if column in widths:
                table.setColumnWidth(column, widths[column])
