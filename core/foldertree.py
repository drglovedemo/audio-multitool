"""A list of songs in which a folder you added is one row that opens to show its songs.

Used by Convert, BPM & Key and the Player. Library & Tags has its own tree because it sorts and
reorders the songs. The list keeps no song data of its own: every song row carries the object the
page keeps for it (``payload``) and the page works with those objects, never with row numbers.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

from . import icons, theme
from .folders import folder_title, songs_text
from .rowfold import FoldingRows
from .rowshift import ShiftingRows
from .widgets import style_table

SORT_ROLE = Qt.ItemDataRole.UserRole + 1        # what a cell sorts by, when that is not its text


def folder_icon(colour: str | None = None, size: int = 16) -> QIcon:
    colour = colour or theme.PALETTE['list_dim']
    result = QIcon()
    result.addPixmap(icons.line_icon('folder', colour, size), QIcon.Mode.Normal)
    return result


class _Row(QTreeWidgetItem):
    """Sorting: folders stay on top in the order they were added; songs sort by the clicked column."""

    def __lt__(self, other):
        tree = self.treeWidget()
        descending = tree is not None and tree.header().sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
        mine, theirs = isinstance(self, GroupItem), isinstance(other, GroupItem)
        if mine and theirs:
            return False                    # folders keep the order they were added in
        if mine:
            return not descending           # a folder comes before a song, whichever way the list is sorted
        if theirs:
            return descending
        column = tree.sortColumn() if tree is not None else 0
        a, b = self.data(column, SORT_ROLE), other.data(column, SORT_ROLE)
        if a is None or b is None:
            a, b = self.text(column).casefold(), other.text(column).casefold()
        return a < b


class SongItem(_Row):
    def __init__(self, texts, payload):
        super().__init__(texts)
        self.payload = payload


class GroupItem(_Row):
    def __init__(self, folder: Path | None):
        super().__init__()
        self.song_count = 0
        self.folder = folder
        self._title = folder_title(folder) if folder else ''    # worked out once, not at every song added
        self.setIcon(0, folder_icon())
        font = self.font(0)
        font.setBold(True)
        self.setFont(0, font)
        if folder is not None:
            self.setToolTip(0, str(folder))
        self.refresh()

    @property
    def title(self) -> str:
        """The folder's name, without the number of songs."""
        return self._title

    def songs(self) -> list[SongItem]:
        found = []
        for i in range(self.childCount()):
            child = self.child(i)
            if isinstance(child, GroupItem):
                found.extend(child.songs())
            else:
                found.append(child)
        return found

    def refresh(self):
        self.setText(0, f'{self._title}  ·  {songs_text(self.song_count)}' if self.folder else '')


class FolderTree(ShiftingRows, FoldingRows, QTreeWidget):
    def __init__(self, columns: list[str], accessible_name: str):
        super().__init__()
        self.setAccessibleName(accessible_name)
        self.setColumnCount(len(columns))
        self.setHeaderLabels(columns)
        self.setRootIsDecorated(True)
        self.setIndentation(20)
        self.viewport().setMouseTracking(True)      # the arrows show when the mouse is on them
        self.setAllColumnsShowFocus(True)
        self.setExpandsOnDoubleClick(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        style_table(self)
        self._by_payload: dict[int, SongItem] = {}
        self._by_folder: dict[Path, GroupItem] = {}
        self.forget_names()
        self._batch = None              # while ``adding()``: rows waiting to go in, folder rows to retitle

    # ----- what a row stands for, also when the list is drawn again meanwhile (core/rowshift.py) -----
    def row_key(self, item):
        """A song's entry in the list; a folder row has the name it got in ``name_rows``, by any song in it from then."""
        if not isinstance(item, GroupItem):
            return id(item.payload)
        songs = [id(song.payload) for song in item.songs()]
        names = self._row_names
        return next((names[song, item.folder] for song in songs if (song, item.folder) in names),
                    (item.folder, songs[0] if songs else None))

    def name_rows(self) -> set:
        """Before a change: name every row. Returns the names."""
        names, members = {}, {}
        waiting = self.groups()
        for group in waiting:                       # grows while it is read
            waiting.extend(child for child in (group.child(i) for i in range(group.childCount()))
                           if isinstance(child, GroupItem))
            name = self.row_key(group)
            while name in members:                  # a folder that was split in two: the second part gets its own
                name = (name, 'again')
            members[name] = group.folder, [id(song.payload) for song in group.songs()]
            names.update(((song, group.folder), name) for song in members[name][1])
        self._row_names, self._row_members = names, members
        self._held.update((key, song.payload) for key, song in self._by_payload.items())    # (an id is good while its song lives)
        return {*self._by_payload, *members}

    def forget_names(self):
        self._row_names, self._row_members, self._held = {}, {}, {}

    def row_of(self, key):
        """The row with this name now, or None."""
        if key not in self._row_members:
            return self._by_payload.get(key)
        folder, songs = self._row_members[key]
        item = next((self._by_payload[song] for song in songs if song in self._by_payload), None)
        while item is not None and not (isinstance(item, GroupItem) and item.folder == folder):
            item = item.parent()
        return item

    # ----- adding -----
    @contextmanager
    def adding(self):
        """Add many rows at once (v.8.6.1, speed round): inside this, new rows are built off the list and go in
        together at the end, one insert per folder row they join instead of one per song (each insert made the
        list update), and every folder row's title is written once, not at every song. The rows, their order and
        titles are the same as when added one by one."""
        if self._batch is not None:         # already adding: the outer one finishes
            yield
            return
        self._batch = {'waiting': {}, 'parents': {}, 'retitle': {}}
        try:
            yield
        finally:
            batch, self._batch = self._batch, None
            for group in batch['retitle'].values():
                group.refresh()
            for parent, rows in batch['waiting'].values():
                parent.addChildren(rows)

    def _put(self, item, parent):
        """Put a row under ``parent`` (a folder row or None, the top), at once or, while adding, when it is done."""
        parent = parent or self.invisibleRootItem()
        batch = self._batch
        if batch is None or parent.treeWidget() is None:    # a folder row still off the list takes it at once
            parent.addChild(item)
            return
        batch['waiting'].setdefault(id(parent), (parent, []))[1].append(item)
        batch['parents'][id(item)] = parent

    def _parent(self, item):
        """The folder row above ``item`` (None at the top), also for a row still waiting to go in."""
        parent = item.parent()
        if parent is None and self._batch is not None:
            parent = self._batch['parents'].get(id(item))
        return None if parent is None or parent is self.invisibleRootItem() else parent

    def add_group(self, folder: Path, parent: GroupItem | None = None) -> GroupItem:
        """A new folder row (closed) at the end of the list."""
        group = GroupItem(folder)
        self._put(group, parent)
        return group

    def group_for(self, folder: Path) -> GroupItem:
        """The row of this folder, made (closed) if it is not in the list yet."""
        group = self._by_folder.get(folder)
        if group is None:
            group = self._by_folder[folder] = self.add_group(folder)
        return group

    def add_song(self, texts, payload, group: GroupItem | None = None) -> SongItem:
        song = SongItem(texts, payload)
        self._put(song, group)
        self._by_payload[id(payload)] = song
        while group is not None:
            group.song_count += 1
            if self._batch is None:
                group.refresh()
            else:
                self._batch['retitle'][id(group)] = group
            group = self._parent(group)
        return song

    # ----- reading -----
    def groups(self) -> list[GroupItem]:
        return [self.topLevelItem(i) for i in range(self.topLevelItemCount())
                if isinstance(self.topLevelItem(i), GroupItem)]

    def songs(self) -> list[SongItem]:
        """Every song row in the order shown (closed folders included)."""
        found = []
        for i in range(self.topLevelItemCount()):
            item = self.topLevelItem(i)
            found.extend(item.songs() if isinstance(item, GroupItem) else [item])
        return found

    def payloads(self) -> list:
        return [song.payload for song in self.songs()]

    def song_for(self, payload) -> SongItem | None:
        return self._by_payload.get(id(payload))

    def selected_songs(self) -> list[SongItem]:
        """The selected song rows in display order; a selected folder counts as all its songs."""
        chosen: set[int] = set()
        for item in self.selectedItems():
            for song in (item.songs() if isinstance(item, GroupItem) else [item]):
                chosen.add(id(song))
        return [song for song in self.songs() if id(song) in chosen]

    def selected_payloads(self) -> list:
        return [song.payload for song in self.selected_songs()]

    # ----- removing -----
    def remove_payloads(self, payloads):
        for payload in payloads:
            song = self._by_payload.pop(id(payload), None)
            if song is None:
                continue
            group = song.parent()
            (group or self.invisibleRootItem()).removeChild(song)
            while group is not None:
                parent = group.parent()
                group.song_count -= 1
                if group.song_count:
                    group.refresh()
                else:
                    (parent or self.invisibleRootItem()).removeChild(group)
                    if self._by_folder.get(group.folder) is group:
                        del self._by_folder[group.folder]
                group = parent

    def clear_all(self):
        self.clear()
        self._by_payload.clear()
        self._by_folder.clear()
