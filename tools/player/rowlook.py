"""How the rows of the Player's list look (v.8.21.0): the playing song's row has a light tint across its whole width, and songs the
music has already gone past are quieter.

"Past" is the order of play (``Queue.behind``), so with shuffle on it is the songs already heard, wherever they stand. Both are decided
while drawing, for the rows on screen only: another song changes no other row, however long the list is.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

from core import theme
from core.foldertree import FolderTree, SongItem
from core.widgets import RowDelegate

TINT = 0.10                     # how far the playing row's ground goes from the list's towards the "playing" colour:
                                # always lighter than a selected row
PAST_COVER = 0.45               # how strongly the cover of a song that is past is drawn


def playing_ground() -> str:
    return theme.mix(theme.PALETTE['panel'], theme.PALETTE['playing'], TINT)


class QueueTree(FolderTree):
    """The Player's list: it knows which song plays and which are past."""

    def __init__(self, columns, accessible_name):
        super().__init__(columns, accessible_name)
        self.playing = None                 # the current song
        self.past: frozenset[int] = frozenset()     # id() of the songs the music has gone past

    def show_order(self, queue):
        """The song playing, the list or its order may have changed."""
        past = frozenset(id(track) for track in queue.behind())
        if queue.current is not self.playing or past != self.past:
            self.playing, self.past = queue.current, past
            self.viewport().update()

    def drawBranches(self, painter, rect, index):       # noqa: N802 (Qt's name)
        """The tint starts at the list's edge, not at the song's indent."""
        item = self.itemFromIndex(index)
        if isinstance(item, SongItem) and item.payload is self.playing and not item.isSelected():
            painter.fillRect(rect, QColor(playing_ground()))
        super().drawBranches(painter, rect, index)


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
            return
        if song is self.view.playing:
            option.backgroundBrush = QColor(playing_ground())
        elif id(song) in self.view.past and not (song.problem and index.column() == 0):
            option.palette.setColor(QPalette.ColorRole.Text, QColor(theme.PALETTE['faint']))
