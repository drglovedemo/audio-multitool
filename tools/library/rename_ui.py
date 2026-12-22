"""The Rename files… window (v.8.10.0): every file's name now and after, and why some stay as they are (``rename.py``).
It renames nothing itself: the page takes ``chosen()`` and does it in the background."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QHeaderView, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)

from core import theme
from core.toolkit import Context
from core.widgets import RowDelegate, button, label, style_table

from . import logic, rename, texts


def pattern_box(chosen: str) -> QComboBox:
    """The drop-down with the patterns ("Artist - Title"); also in the export window."""
    box = QComboBox()
    box.setAccessibleName(texts.NAME_PATTERN)
    for key in rename.PATTERNS:
        box.addItem(texts.NAME_PATTERNS[key], key)
    box.setCurrentIndex(max(0, box.findData(chosen)))
    return box


class _Relay(QObject):
    ready = Signal(object)          # rename.Look, read on a helper thread (or the error)


class RenameDialog(QDialog):
    def __init__(self, parent, ctx: Context, tracks: list[logic.Track], pattern: str):
        super().__init__(parent)
        self.songs = list(tracks)
        self.seen: rename.Look | None = None
        self.planned: list[rename.Planned] = []
        self.setWindowTitle(texts.RENAME_WINDOW_TITLE)
        self.resize(820, 520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(8)
        name = label(texts.NAME_PATTERN)
        row.addWidget(name)
        self.pattern = pattern_box(pattern)
        name.setBuddy(self.pattern)
        self.pattern.currentIndexChanged.connect(lambda _index: self.look())
        row.addWidget(self.pattern)
        row.addStretch(1)
        self.status = label(texts.RENAME_LOOKING, 'dim')
        row.addWidget(self.status)
        layout.addLayout(row)

        self.list = QTreeWidget()
        self.list.setAccessibleName(texts.RENAME_LIST_NAME)
        self.list.setHeaderLabels(list(texts.RENAME_COLUMNS))
        style_table(self.list)
        self.list.setRootIsDecorated(False)
        self.list.setUniformRowHeights(True)
        self.list.setAllColumnsShowFocus(True)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setItemDelegate(RowDelegate(self.list))
        self.list.header().setStretchLastSection(False)
        for column in range(2):
            self.list.header().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.list, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(label(texts.RENAME_NOTE, 'dim', wrap=True), 1)
        bottom.addWidget(button(texts.CANCEL, self.reject, 'ghost'))
        self.ok_button = button(texts.RENAME_NONE, self.accept, 'primary')
        self.ok_button.setEnabled(False)
        self.ok_button.setDefault(True)
        bottom.addWidget(self.ok_button)
        layout.addLayout(bottom)

        self._relay = _Relay()
        self._relay.ready.connect(self._looked)
        guard, paths = ctx.guard(), [track.path for track in self.songs]

        def read():                                 # folders and the app's list: never on the window's thread
            try:
                found = rename.look(paths, guard)
            except Exception as error:              # said in the window, whatever it was
                found = error
            try:
                self._relay.ready.emit(found)
            except RuntimeError:                    # the window was closed meanwhile
                pass
        threading.Thread(target=read, name='rename preview', daemon=True).start()

    def _looked(self, found):
        if isinstance(found, Exception):
            self.status.setText(texts.RENAME_NO_LOOK.format(reason=found))
            return
        self.seen = found
        self.look()

    def look(self):
        """Work out the names again for the pattern chosen."""
        if self.seen is None:
            return
        self.planned = rename.plan(self.songs, self.pattern.currentData(), self.seen)
        self.list.clear()
        rows = []
        for one in self.planned:
            item = QTreeWidgetItem([one.track.path.name, one.name or one.why])
            item.setToolTip(0, str(one.track.path))
            item.setToolTip(1, item.text(1))
            if one.name:
                item.setBackground(1, QColor(theme.CHANGED))
            else:
                item.setForeground(1, QColor(theme.LIST_DIM))
            rows.append(item)
        self.list.addTopLevelItems(rows)
        count = len(self.chosen())
        self.status.setText(texts.RENAME_COUNT.format(count=count, total=len(self.songs)))
        self.ok_button.setText(texts.RENAME_APPLY.format(count=count) if count else texts.RENAME_NONE)
        self.ok_button.setEnabled(bool(count))

    def chosen(self) -> list[tuple[logic.Track, str]]:
        """The songs whose files get a new name, with that name, in the order of the list."""
        return [(one.track, one.name) for one in self.planned if one.name]
