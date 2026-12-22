"""The Tidy names… window (v.8.10.0): what ``tidy.py`` proposes, before and after, with a tick for every song. It changes
nothing itself: the page takes ``chosen()`` as ordinary unsaved edits."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLineEdit,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from core import theme
from core.flow import FlowRow
from core.widgets import EmptyState, RowDelegate, button, label, style_table

from . import logic, texts, tidy

TITLE_NOW, TITLE_NEW, ARTIST_NOW, ARTIST_NEW, OTHERS = range(5)
OTHERS_WIDTH, OTHERS_WIDE = 130, 270      # px; wide once a track number and an album artist can stand there
TYPING_MS = 200                 # the list follows the find and replace boxes this long after the last letter


class TidyDialog(QDialog):
    def __init__(self, parent, tracks: list[logic.Track], *, all_shown: bool = True):
        """``all_shown``: False while Find hides songs, when numbering would leave them out."""
        super().__init__(parent)
        self.songs = list(tracks)
        self.proposals: dict[int, tidy.Proposal] = {}       # id(track) -> what would change
        self._ticks: dict[int, bool] = {}                   # ticks set by hand: they stay when a switch changes the list
        self.setWindowTitle(texts.TIDY_WINDOW_TITLE)
        self.resize(900, 540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        switches = FlowRow(spacing=16)
        self.switches = {}
        for name, on in (('extras', True), ('split', True), ('fill', True), ('capitals', False),
                         ('album_artist', False), ('number', False), ('totals', False)):
            box = self.switches[name] = QCheckBox(texts.TIDY_SWITCHES[name])
            box.setToolTip(texts.TIDY_SWITCH_TIPS[name])
            box.setChecked(on)
            box.toggled.connect(lambda _on: self.look())
            switches.addWidget(box)
        layout.addLayout(switches)
        self.switches['number'].setEnabled(all_shown)
        if not all_shown:
            self.switches['number'].setToolTip(texts.TIDY_NUMBER_FINDING)
        self.switches['totals'].setEnabled(False)
        self.switches['number'].toggled.connect(self.switches['totals'].setEnabled)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.find, self.replace = QLineEdit(), QLineEdit()
        self._typing = QTimer(self, singleShot=True, interval=TYPING_MS)
        self._typing.timeout.connect(self.look)
        for words, box in ((texts.FIND_WORDS, self.find), (texts.REPLACE_WORDS, self.replace)):
            name = label(words)
            name.setBuddy(box)
            box.setAccessibleName(words)
            box.textChanged.connect(lambda _text: self._typing.start())
            row.addWidget(name)
            row.addWidget(box, 1)
        self.where = QComboBox()
        self.where.setAccessibleName(texts.REPLACE_WHERE)
        self.where.setToolTip(texts.REPLACE_WHERE)
        self.where.addItem(texts.TITLE_AND_ARTIST, 'title artist')
        for key in tidy.TEXT_FIELDS:
            self.where.addItem(texts.FIELD_LABELS[key], key)
        self.where.currentIndexChanged.connect(lambda _index: self.look())
        row.addWidget(self.where)
        layout.addLayout(row)

        self.list = QTreeWidget()
        self.list.setAccessibleName(texts.TIDY_LIST_NAME)
        self.list.setColumnCount(len(texts.TIDY_COLUMNS))
        self.list.setHeaderLabels(list(texts.TIDY_COLUMNS))
        style_table(self.list)
        self.list.setRootIsDecorated(False)
        self.list.setUniformRowHeights(True)
        self.list.setAllColumnsShowFocus(True)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setItemDelegate(RowDelegate(self.list))
        header = self.list.header()
        header.setStretchLastSection(False)
        for column in range(OTHERS):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(OTHERS, QHeaderView.ResizeMode.Interactive)
        self.list.setColumnWidth(OTHERS, OTHERS_WIDTH)
        self.empty = EmptyState(self.list, texts.TIDY_NOTHING, 'check')
        self.list.itemChanged.connect(self._ticked)
        layout.addWidget(self.list, 1)

        under = QHBoxLayout()
        self.status = label('', 'dim', wrap=True)
        under.addWidget(self.status, 1)
        self.all_button = button(texts.SELECT_ALL, lambda: self._tick_all(True), 'ghost')
        self.none_button = button(texts.SELECT_NONE, lambda: self._tick_all(False), 'ghost')
        under.addWidget(self.all_button)
        under.addWidget(self.none_button)
        layout.addLayout(under)

        bottom = QHBoxLayout()
        bottom.addWidget(label(texts.TIDY_NOTE, 'dim', wrap=True), 1)
        bottom.addWidget(button(texts.CANCEL, self.reject, 'ghost'))
        self.ok_button = button(texts.TIDY_NONE_TICKED, self.accept, 'primary')
        self.ok_button.setDefault(True)
        bottom.addWidget(self.ok_button)
        layout.addLayout(bottom)
        self.look()

    def options(self) -> tidy.Options:
        return tidy.Options(**{name: box.isChecked() for name, box in self.switches.items()}, find=self.find.text(),
                            replace=self.replace.text(), where=tuple(self.where.currentData().split()))

    def look(self):
        """Work out the names again and show the songs that would change."""
        self._typing.stop()
        options, rows = self.options(), []
        self.proposals = {}
        proposed = [(track, tidy.propose(track.current, track.path.stem, options)) for track in self.songs]
        if options.number:
            tidy.number_albums(proposed, options.totals)
        for track, proposal in proposed:
            if proposal.changes:
                self.proposals[id(track)] = proposal
                rows.append(self._row(track, proposal))
        if (options.album_artist or options.number) and self.list.columnWidth(OTHERS) < OTHERS_WIDE:
            self.list.setColumnWidth(OTHERS, OTHERS_WIDE)
        blocked = self.list.blockSignals(True)
        self.list.clear()
        self.list.addTopLevelItems(rows)
        self.list.blockSignals(blocked)
        self.empty.refresh()
        self._count()

    def _row(self, track: logic.Track, proposal: tidy.Proposal) -> QTreeWidgetItem:
        now, new = track.current, proposal.changes
        others = '  ·  '.join(f'{texts.FIELD_LABELS[key]}: {new[key] or texts.NONE_TEXT}'         # the short ones first
                              for key in sorted(new, key=lambda key: key not in ('track', 'disc'))
                              if key not in ('title', 'artist'))
        cells = [now.get('title', '') or texts.NO_TITLE.format(name=track.path.name), new.get('title', ''),
                 now.get('artist', ''), new.get('artist', ''), others]
        for column, key in ((TITLE_NEW, 'title'), (ARTIST_NEW, 'artist')):
            if key in new and not new[key]:
                cells[column] = texts.NONE_TEXT
        item = QTreeWidgetItem(cells)
        item.setData(0, Qt.ItemDataRole.UserRole, track)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        ticked = self._ticks.get(id(track), proposal.sure)
        item.setCheckState(0, Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked)
        for column, text in enumerate(cells):
            item.setToolTip(column, text)
        item.setToolTip(TITLE_NOW, str(track.path))
        for column, key in ((TITLE_NEW, 'title'), (ARTIST_NEW, 'artist'), (OTHERS, None)):
            if key in new or key is None and others:
                item.setBackground(column, QColor(theme.CHANGED))       # the tint of an unsaved edit in the list
        if not now.get('title'):
            item.setForeground(TITLE_NOW, QColor(theme.LIST_DIM))
        if not proposal.sure:
            item.setToolTip(ARTIST_NEW, texts.TIDY_GUESS.format(artist=now.get('artist', '')))
        return item

    def _rows(self) -> list[QTreeWidgetItem]:
        return [self.list.topLevelItem(row) for row in range(self.list.topLevelItemCount())]

    def _ticked(self, item: QTreeWidgetItem, column: int):
        if column == 0:
            self._ticks[id(item.data(0, Qt.ItemDataRole.UserRole))] = item.checkState(0) == Qt.CheckState.Checked
            self._count()

    def _tick_all(self, on: bool):
        blocked = self.list.blockSignals(True)
        for item in self._rows():
            item.setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            self._ticks[id(item.data(0, Qt.ItemDataRole.UserRole))] = on
        self.list.blockSignals(blocked)
        self.list.viewport().update()
        self._count()

    def _count(self):
        rows = self._rows()
        ticked = sum(item.checkState(0) == Qt.CheckState.Checked for item in rows)
        guesses = sum(not proposal.sure for proposal in self.proposals.values())
        self.status.setText(texts.TIDY_COUNT.format(count=len(rows), total=len(self.songs)) + (
            ' ' + texts.TIDY_GUESSES.format(count=guesses) if guesses else ''))
        self.ok_button.setText(texts.TIDY_APPLY.format(count=ticked) if ticked else texts.TIDY_NONE_TICKED)
        self.ok_button.setEnabled(bool(ticked))
        for widget in (self.all_button, self.none_button):
            widget.setEnabled(bool(rows))

    def accept(self):
        if self._typing.isActive():             # Enter right after typing: show it first, it was not seen yet
            self.look()
            return
        super().accept()

    def chosen(self) -> list[tuple[logic.Track, dict[str, str]]]:
        """The ticked songs with the fields to change."""
        ticked = [item.data(0, Qt.ItemDataRole.UserRole) for item in self._rows()
                  if item.checkState(0) == Qt.CheckState.Checked]
        return [(track, self.proposals[id(track)].changes) for track in ticked]
