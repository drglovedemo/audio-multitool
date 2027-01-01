"""How the rows of the Player's list look (v.8.21.0): the playing song's row has a light tint across its whole width. (Until
v.8.25.0 the songs before it were quieter: they looked as if they could not be played.) A closed folder with the playing song inside has the same tint (v.8.23.0), and a skin with
``plain_queue`` has one ground with thin lines here instead of stripes.

It is decided while drawing, for the rows on screen only: another song changes no other row, however long the list is.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QFontMetrics, QPalette

from core import theme
from core.foldertree import FolderTree, GroupItem, SongItem
from core.widgets import RowDelegate

TINT = 0.10                     # how far the playing row's ground goes from the list's towards the "playing" colour:
                                # always lighter than a selected row
LINE = 0.65                     # how far the line between rows goes from the ground towards the palette's line


def row_height(side: int) -> int:
    """A row's height for covers of ``side`` px: 24 -> 30 (compact), 32 -> 46 (roomy), and as much room as there from then on."""
    room = theme.ROOMY_ROW - theme.ROOMY_COVER
    return side + max(theme.LIST_COVER_ROOM, min(room, side - theme.ROOMY_COVER + room))


def text_growth(side: int | None) -> float:
    """How much bigger the letters are beside covers of this size: from the roomy one on as much as the row (v.8.39.0: hardly at
    all before). Pixel letters only in whole steps: between them they are not sharp."""
    if side is None or side <= theme.ROOMY_COVER:
        return 1
    grown = row_height(side) / theme.ROOMY_ROW
    return int(grown) if theme.skin().text_step else grown


def playing_ground() -> str:
    return theme.mix(theme.PALETTE['panel'], theme.PALETTE['playing'], TINT)


def draw_line(painter, rect):
    """The faint line under a row, in the skins whose list has no stripes."""
    if theme.skin().plain_queue:
        colour = theme.mix(theme.PALETTE['list_ground'], theme.PALETTE['line'], LINE)
        painter.fillRect(rect.left(), rect.bottom(), rect.width(), 1, QColor(colour))


class QueueTree(FolderTree):
    """The Player's list: it knows which song plays."""

    reveals = True                      # a folder opened near the bottom shows its songs (core/rowfold.py)
    folder_shown = Signal(object)       # the list was scrolled for the folder row just opened

    def __init__(self, columns, accessible_name):
        super().__init__(columns, accessible_name)
        self.playing = None                 # the current song
        self.setProperty('queue', True)             # for the skins' style sheets
        self._covers: dict[int, tuple] = {}         # id(folder row) -> (has a cover's place, the song whose cover it shows)
        model = self.model()
        for changed in (model.rowsInserted, model.rowsRemoved, model.layoutChanged, model.modelReset):
            changed.connect(self._forget_covers)
        theme.bind(self, lambda: self.setAlternatingRowColors(not theme.skin().plain_queue))

    def revealed(self, row):
        self.folder_shown.emit(self.itemFromIndex(row.model().index(row.row(), 0, row.parent())))

    def _forget_covers(self, *_args):
        self._covers.clear()

    def folder_cover(self, group) -> tuple:
        """Whether this folder row has a cover's place, and the first song in it that has a cover (None: no song has). A folder at the
        top that holds other folders (a whole music folder) keeps its folder icon: no one cover stands for it."""
        found = self._covers.get(id(group))
        if found is None:
            children = [group.child(i) for i in range(group.childCount())]
            placed = group.parent() is not None or not any(isinstance(child, GroupItem) for child in children)
            song = next((s.payload for s in group.songs() if s.payload.has_cover), None) if placed else None
            found = self._covers[id(group)] = placed, song
        return found

    def shown_playing(self):
        """The row that stands for the playing song: its own, or the closed folder it is in (None: nothing plays)."""
        row = self.song_for(self.playing) if self.playing is not None else None
        above = row.parent() if row is not None else None
        while above is not None:
            if not above.isExpanded():
                row = above
            above = above.parent()
        return row

    def holds_playing(self, group) -> bool:
        row = self.song_for(self.playing) if self.playing is not None else None
        while row is not None:
            row = row.parent()
            if row is group:
                return True
        return False

    def show_order(self, queue):
        """The song playing may have changed."""
        if queue.current is not self.playing:
            self.playing = queue.current
            self.viewport().update()

    def drawBranches(self, painter, rect, index):       # noqa: N802 (Qt's name)
        """The tint starts at the list's edge, not at the row's indent."""
        item = self.itemFromIndex(index)
        if item is not None and not item.isSelected() and item is self.shown_playing():
            painter.fillRect(rect, QColor(playing_ground()))
        super().drawBranches(painter, rect, index)
        draw_line(painter, rect)


class SongDelegate(RowDelegate):
    """Every cell of the list. Only for a ``QueueTree``."""

    def song(self, index):
        item = self.view.itemFromIndex(index)
        return item.payload if isinstance(item, SongItem) else None

    def __init__(self, view):
        self.cover: int | None = None       # px: the covers' size (None: compact rows); every delegate of the list has the same
        super().__init__(view)
        self.view = view

    @property
    def row_height(self) -> int:
        """Before the skin takes its ``row_trim`` off, which only compact rows give."""
        return self._usual if self.cover is None else row_height(self.cover) + theme.skin().row_trim

    @row_height.setter
    def row_height(self, height: int):
        self._usual = height

    def initStyleOption(self, option, index):       # noqa: N802 (Qt's name)
        super().initStyleOption(option, index)
        if (grown := text_growth(self.cover)) != 1:
            option.font.setPointSizeF(option.font.pointSizeF() * grown)
            option.fontMetrics = QFontMetrics(option.font)
        song = self.song(index)
        if song is None:
            item = self.view.itemFromIndex(index)
            if item is not None and item is self.view.shown_playing():
                option.backgroundBrush = QColor(playing_ground())
                option.palette.setColor(QPalette.ColorRole.Text, QColor(theme.LIST_TEXT))      # like the song's own row: no quiet words on the tint
            return
        if song is self.view.playing:
            option.backgroundBrush = QColor(playing_ground())

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        draw_line(painter, option.rect)
