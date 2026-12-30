"""Dragging songs and folders to another place in the Player's list (v.8.20.0): what may move and where to. How it works and
looks is in ``core/rowdrag.py``; the queue's own rules are in ``ListMenu.move_to``.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint

from core import rowdrag
from core.foldertree import GroupItem
from core.folders import songs_text
from core.rowdrag import Place

from . import texts


class RowDrag(rowdrag.RowDrag):
    def __init__(self, tab):
        super().__init__(tab.table, tab)
        self.tab = tab

    def takes(self, at: QPoint) -> bool:
        return super().takes(at) and self.table.arrow_at(at) is None

    def words(self) -> str | None:
        if not self.tab.list_menu.can_move():
            if self.tab.finder.finding:
                self.tab._say(texts.DRAG_FINDING)
            return None
        songs = self.tab.selected_tracks()
        return songs[0].title if len(songs) == 1 else songs_text(len(songs))

    def started(self):
        self.tab.row_buttons.away()

    def place(self, mouse: QPoint) -> Place | None:
        """Where the rows would go if the mouse let go here; None: nowhere, it is beside the list."""
        table, root = self.table, self.table.invisibleRootItem()
        if self.beside(mouse):
            return None
        bar, y = table.verticalScrollBar(), mouse.y()
        below = y >= self.view.height() and bar.value() == bar.maximum()
        item = None if below else table.itemAt(QPoint(1, min(max(y, 0), self.view.height() - 1)))
        if item is None:                        # under the last row
            last = root.child(root.childCount() - 1)
            while isinstance(last, GroupItem) and last.isExpanded() and last.childCount():
                last = last.child(last.childCount() - 1)
            return Place(None, root.childCount(), table.visualItemRect(last).bottom() + 1, 0)
        rect = table.visualItemRect(item)
        lower = y > rect.center().y()
        if lower and isinstance(item, GroupItem) and item.isExpanded() and item.childCount():
            parent, at = item, 0                # right under an open folder's row: before its first song
        else:
            above = item.parent()
            parent, at = above, (above or root).indexOfChild(item) + lower
        line = rect.bottom() + 1 if lower else rect.top()
        # At a folder's first or last place, only its own songs go inside. Others go before or after the whole folder.
        rows = self.tab.list_menu._chosen_rows()
        above = parent
        while above is not None:                # inside a folder that is itself moving: that is where it already is
            if any(above is row for row in rows):
                parent, at = above.parent(), (above.parent() or root).indexOfChild(above)
                line = table.visualItemRect(above).top()
            above = above.parent()
        while parent is not None and at in (0, parent.childCount()):
            if any(self.tab.list_menu.belongs(row, parent) for row in rows):
                break
            if at == 0:
                line = table.visualItemRect(parent).top()
            above = parent.parent()
            parent, at = above, (above or root).indexOfChild(parent) + (at > 0)
        left = table.visualItemRect(parent).left() + table.indentation() if parent is not None else 0
        return Place(parent, at, line, left)

    def drop(self, place: Place):
        self.tab.list_menu.move_to(place.parent, place.at)
