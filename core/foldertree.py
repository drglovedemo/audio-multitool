"""A list of songs in which a folder you added is one row that opens to show its songs.

Used by Convert, BPM & Key and the Player. Library & Tags has its own tree because it sorts and
reorders the songs. The list keeps no song data of its own: every song row carries the object the
page keeps for it (``payload``) and the page works with those objects, never with row numbers.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

from . import icons, theme
from .folders import folder_title, songs_text
from .widgets import style_table

SORT_ROLE = Qt.ItemDataRole.UserRole + 1        # what a cell sorts by, when that is not its text


def folder_icon(colour: str | None = None, size: int = 16) -> QIcon:
    colour = colour or theme.PALETTE['muted']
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
        self.setIcon(0, folder_icon())
        font = self.font(0)
        font.setBold(True)
        self.setFont(0, font)
        if folder is not None:
            self.setToolTip(0, str(folder))
        self.refresh()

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
        self.setText(0, f'{folder_title(self.folder)}  ·  {songs_text(self.song_count)}' if self.folder else '')


class FolderTree(QTreeWidget):
    def __init__(self, columns: list[str], accessible_name: str):
        super().__init__()
        self.setAccessibleName(accessible_name)
        self.setColumnCount(len(columns))
        self.setHeaderLabels(columns)
        self.setRootIsDecorated(True)
        self.setIndentation(20)
        self.setAllColumnsShowFocus(True)
        self.setExpandsOnDoubleClick(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        style_table(self)
        self._by_payload: dict[int, SongItem] = {}
        self._by_folder: dict[Path, GroupItem] = {}

    # ----- adding -----
    def add_group(self, folder: Path, parent: GroupItem | None = None) -> GroupItem:
        """A new folder row (closed) at the end of the list."""
        group = GroupItem(folder)
        (parent or self.invisibleRootItem()).addChild(group)
        return group

    def group_for(self, folder: Path) -> GroupItem:
        """The row of this folder, made (closed) if it is not in the list yet."""
        group = self._by_folder.get(folder)
        if group is None:
            group = self._by_folder[folder] = self.add_group(folder)
        return group

    def add_song(self, texts, payload, group: GroupItem | None = None) -> SongItem:
        song = SongItem(texts, payload)
        (group or self.invisibleRootItem()).addChild(song)
        self._by_payload[id(payload)] = song
        while group is not None:
            group.song_count += 1
            group.refresh()
            group = group.parent()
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
