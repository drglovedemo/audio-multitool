"""How the rows of the Player's list look (v.8.21.0): the playing song's row has a light tint across its whole width, and songs the
music has already gone past are quieter. A closed folder with the playing song inside has the same tint (v.8.23.0), and a skin with
``plain_queue`` has one ground with thin lines here instead of stripes.

"Past" is the order of play (``Queue.behind``), so with shuffle on it is the songs already heard, wherever they stand. Both are decided
while drawing, for the rows on screen only: another song changes no other row, however long the list is.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

from core import theme
from core.foldertree import FolderTree, GroupItem, SongItem
from core.widgets import RowDelegate

TINT = 0.10                     # how far the playing row's ground goes from the list's towards the "playing" colour:
                                # always lighter than a selected row
LINE = 0.65                     # how far the line between rows goes from the ground towards the palette's line
PAST_COVER = 0.45               # how strongly the cover of a song that is past is drawn


def playing_ground() -> str:
    return theme.mix(theme.PALETTE['panel'], theme.PALETTE['playing'], TINT)


def draw_line(painter, rect):
    """The faint line under a row, in the skins whose list has no stripes."""
    if theme.skin().plain_queue:
        colour = theme.mix(theme.PALETTE['list_ground'], theme.PALETTE['line'], LINE)
        painter.fillRect(rect.left(), rect.bottom(), rect.width(), 1, QColor(colour))


class QueueTree(FolderTree):
    """The Player's list: it knows which song plays and which are past."""

    def __init__(self, columns, accessible_name):
        super().__init__(columns, accessible_name)
        self.playing = None                 # the current song
        self.past: frozenset[int] = frozenset()     # id() of the songs the music has gone past
        self.setProperty('queue', True)             # for the skins' style sheets
        self._covers: dict[int, tuple] = {}         # id(folder row) -> (has a cover's place, the song whose cover it shows)
        model = self.model()
        for changed in (model.rowsInserted, model.rowsRemoved, model.layoutChanged, model.modelReset):
            changed.connect(self._forget_covers)
        theme.bind(self, lambda: self.setAlternatingRowColors(not theme.skin().plain_queue))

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
        """The song playing, the list or its order may have changed."""
        past = frozenset(id(track) for track in queue.behind())
        if queue.current is not self.playing or past != self.past:
            self.playing, self.past = queue.current, past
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
        super().__init__(view)
        self.view = view

    def initStyleOption(self, option, index):       # noqa: N802 (Qt's name)
        super().initStyleOption(option, index)
        song = self.song(index)
        if song is None:
            item = self.view.itemFromIndex(index)
            if item is not None and item is self.view.shown_playing():
                option.backgroundBrush = QColor(playing_ground())
            return
        if song is self.view.playing:
            option.backgroundBrush = QColor(playing_ground())
        elif id(song) in self.view.past and not (song.problem and index.column() == 0):
            option.palette.setColor(QPalette.ColorRole.Text, QColor(theme.PALETTE['faint']))

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        draw_line(painter, option.rect)
