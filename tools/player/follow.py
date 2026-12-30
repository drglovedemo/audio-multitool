"""The Player's list follows the playing song (v.8.20.0).

When another song starts, the list scrolls to it, unless the person has scrolled the playing song out of sight: then the list
stays where they are looking until they come back to it, by scrolling or with "Go to the playing song". A folder they open that makes
the list scroll counts as looking there, unless the playing song is in it. A closed folder is not
opened by itself: the list goes to its row, which has the play mark.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer, Signal
from PySide6.QtWidgets import QAbstractItemView

MOVES = {QEvent.Type.Wheel, QEvent.Type.KeyPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseMove}
SIZES = {QEvent.Type.Resize, QEvent.Type.Show}


class Follower(QObject):
    away = Signal(bool)                 # is the playing song's row out of sight (scrolled off, or in a closed folder)?

    def __init__(self, tab):
        super().__init__(tab)
        self.tab, self.table = tab, tab.table
        self.following = True
        self._by_hand = False           # the person moved the list since the last look
        self._back = False              # the list was just shown again (another page, the big view)
        self._was_away = None
        self._soon = QTimer(self)       # looks once after a run of changes, when the rows are in their places
        self._soon.setSingleShot(True)
        self._soon.setInterval(0)
        self._soon.timeout.connect(self._look)
        self.bar = self.table.verticalScrollBar()
        self.bar.valueChanged.connect(self.look_soon)
        self.table.itemExpanded.connect(self.look_soon)
        self.table.itemCollapsed.connect(self.look_soon)
        self.table.folder_shown.connect(self._folder_shown)
        for part in (self.table, self.table.viewport(), self.bar):
            part.installEventFilter(self)

    def eventFilter(self, part, event):     # noqa: N802 (Qt's name)
        kind = event.type()
        if kind in MOVES and (part is self.bar or kind in (QEvent.Type.Wheel, QEvent.Type.KeyPress)):
            self._by_hand = True
            self.look_soon()
        elif kind in SIZES and part is not self.bar:
            self._back = self._back or kind == QEvent.Type.Show
            self.look_soon()
        return False

    def _folder_shown(self, group):
        if not self.table.holds_playing(group):
            self._by_hand = True
        self.look_soon()

    def look_soon(self, *_):
        self._soon.start()

    # ----- where the playing song is -----
    def _row(self):
        current = self.tab.queue.current
        return self.table.song_for(current) if current is not None else None

    def _shown_row(self):
        """The playing song's row, or the outermost closed folder it is in."""
        row = self._row()
        above = row.parent() if row is not None else None
        while above is not None:
            if not above.isExpanded():
                row = above
            above = above.parent()
        return row

    def _in_sight(self, row) -> bool:
        rect = self.table.visualItemRect(row)
        return rect.isValid() and 0 <= rect.center().y() < self.table.viewport().height()

    def _look(self):
        if self._back and self.table.isVisible():
            self._back = False
            self.song_changed()                 # songs may have changed meanwhile
        row, shown = self._row(), self._shown_row()
        if self._by_hand:
            self._by_hand = False
            self.following = shown is None or self.tab.finder.finding or self._in_sight(shown)
        away = row is not None and not (row is shown and self._in_sight(row))
        if away != self._was_away:
            self._was_away = away
            self.away.emit(away)

    # ----- following -----
    def song_changed(self):
        """Another song plays: go to it, if the person is not looking elsewhere."""
        row = self._shown_row()
        if (self.following and row is not None and self.table.isVisible() and not self.tab.finder.finding
                and not self.tab.row_drag.dragging and not self._in_sight(row)):
            self.table.scrollToItem(row, QAbstractItemView.ScrollHint.PositionAtCenter)
        self.look_soon()

    def redrawn(self, place: int):
        """The list was redrawn, which put it back at its top: go to where it was scrolled to (``place``)."""
        if place and self.table.isVisible():
            last = self.table.topLevelItem(self.table.topLevelItemCount() - 1)
            if last is not None:
                self.table.visualItemRect(last)         # (puts the rows in their places, so the bar knows its range)
            self.bar.setValue(place)
        self.song_changed()

    def go(self):
        """"Go to the playing song": out of the big view and the search, with its folders opened."""
        if self._row() is None:
            return
        self.tab.set_list_view()
        self.tab.finder.clear()
        row = self._row()
        above = row.parent()
        while above is not None:
            above.setExpanded(True)
            above = above.parent()
        self.following, self._by_hand = True, False
        self.table.scrollToItem(row, QAbstractItemView.ScrollHint.PositionAtCenter)
        self.look_soon()
