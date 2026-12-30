"""Dragging songs and folders to another place in the Player's list (v.8.20.0).

Not Qt's own drag and drop: that one moves rows by itself, and the queue has rules of its own (``ListMenu.move_to``). While the
mouse is down a line shows where the rows would go and a small tag beside the mouse says what is moving. Near the top or bottom
the list scrolls. Esc, or letting go beside the list, changes nothing.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from core import theme
from core.foldertree import GroupItem
from core.folders import songs_text

from . import texts

EDGE = 24                       # px from the top or bottom where the list starts to scroll
SCROLL_EVERY = 50               # ms
BESIDE = 40                     # px beside the list that still count
TAG_AWAY = QPoint(14, 10)       # the tag's place from the mouse
TAG_PAD, TAG_WIDEST = 8, 260    # px
LINE = 2                        # px


@dataclass
class Place:
    """Between which rows: before the row ``at`` of ``parent`` (None: the list itself), and where the line is drawn."""
    parent: GroupItem | None
    at: int
    y: int
    x: int


class DropMark(QWidget):
    """The line and the tag, over the rows. The mouse goes through it."""

    def __init__(self, viewport):
        super().__init__(viewport)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.place: Place | None = None
        self.mouse = QPoint()
        self.words = ''
        self.hide()

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter = QPainter(self)
        palette = theme.PALETTE
        if self.place is not None:
            y = min(max(self.place.y - LINE // 2, 0), self.height() - LINE)
            painter.fillRect(QRect(self.place.x, y, self.width() - self.place.x, LINE), QColor(palette['teal']))
        metrics = self.fontMetrics()
        words = metrics.elidedText(self.words, Qt.TextElideMode.ElideRight, TAG_WIDEST)
        size = metrics.size(0, words)
        tag = QRect(self.mouse + TAG_AWAY, size).adjusted(0, 0, 2 * TAG_PAD, TAG_PAD)
        tag.moveRight(min(tag.right(), self.width() - 2))
        tag.moveBottom(min(tag.bottom(), self.height() - 2))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(palette['control_border']), 1))
        painter.setBrush(QColor(palette['panel']))
        painter.drawRoundedRect(QRectF(tag).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS, theme.RADIUS)
        painter.setPen(QColor(palette['text']))
        painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, words)


class RowDrag(QObject):
    def __init__(self, tab):
        super().__init__(tab)
        self.tab, self.table = tab, tab.table
        self.view = self.table.viewport()
        self.mark = DropMark(self.view)
        self.dragging = False
        self._pressed: QPoint | None = None     # where the mouse went down on a row, while it is down
        self._mouse = QPoint()
        self._scroll = QTimer(self)
        self._scroll.setInterval(SCROLL_EVERY)
        self._scroll.timeout.connect(self._scroll_on)
        self.view.installEventFilter(self)
        self.table.installEventFilter(self)

    def eventFilter(self, part, event):         # noqa: N802 (Qt's name)
        kind = event.type()
        if part is self.table:
            if self.dragging and kind in (QEvent.Type.KeyPress, QEvent.Type.ShortcutOverride):
                if event.key() == Qt.Key.Key_Escape:
                    self.stop()
                event.accept()
                return True                     # no other key does anything meanwhile
            return False
        if kind == QEvent.Type.MouseButtonPress:
            if self.dragging:
                return True                     # another button while the first is down
            plain = event.button() == Qt.MouseButton.LeftButton and not event.modifiers()
            at = event.position().toPoint()
            self._pressed = at if plain and self.table.itemAt(at) is not None and self.table.arrow_at(at) is None else None
        elif kind == QEvent.Type.MouseMove and self._pressed is not None:
            if not event.buttons() & Qt.MouseButton.LeftButton:
                self.stop()                     # let go where the app did not hear it
                return False
            return self._moved(event.position().toPoint())
        elif kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            was, self._pressed = self.dragging, None
            if was:
                self._drop(event.position().toPoint())
            return was
        elif kind in (QEvent.Type.MouseButtonDblClick, QEvent.Type.Hide):
            self.stop()
        return False

    def _moved(self, mouse: QPoint) -> bool:
        if not self.dragging:
            far = (mouse - self._pressed).manhattanLength() >= QApplication.startDragDistance()
            if not far or not self._start():
                return True                     # (Qt would select every row the mouse passes)
        self._mouse = mouse
        self._show()
        near = mouse.y() < EDGE or mouse.y() > self.view.height() - EDGE
        if near != self._scroll.isActive():
            self._scroll.start() if near else self._scroll.stop()
        return True

    def _start(self) -> bool:
        item = self.table.itemAt(self._pressed)
        menu = self.tab.list_menu
        if item is None or not item.isSelected() or not menu.can_move():
            if self.tab.finder.finding:
                self.tab._say(texts.DRAG_FINDING)
            self._pressed = None
            return False
        songs = self.tab.selected_tracks()
        self.mark.words = songs[0].title if len(songs) == 1 else songs_text(len(songs))
        self.dragging = True
        self.tab.row_buttons.away()
        return True

    def stop(self):
        self.dragging, self._pressed = False, None
        self._scroll.stop()
        self.mark.hide()
        self.view.unsetCursor()

    # ----- where to -----
    def _show(self):
        place = self.place(self._mouse)
        self.mark.setGeometry(self.view.rect())
        self.mark.place, self.mark.mouse = place, self._mouse
        self.view.setCursor(Qt.CursorShape.ClosedHandCursor if place is not None else Qt.CursorShape.ForbiddenCursor)
        self.mark.show()
        self.mark.raise_()
        self.mark.update()

    def _scroll_on(self):
        """Faster the further the mouse is past the edge."""
        up, down = EDGE - self._mouse.y(), self._mouse.y() - (self.view.height() - EDGE)
        bar, past = self.table.verticalScrollBar(), max(up, down)
        before = bar.value()
        bar.setValue(before + (-1 if up > down else 1) * bar.singleStep() * (1 + past // EDGE))
        if bar.value() != before:
            self._show()

    def place(self, mouse: QPoint) -> Place | None:
        """Where the rows would go if the mouse let go here; None: nowhere, it is beside the list."""
        table, root = self.table, self.table.invisibleRootItem()
        if not -BESIDE <= mouse.x() <= self.view.width() + BESIDE:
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

    def _drop(self, mouse: QPoint):
        place = self.place(mouse)
        self.stop()
        if place is not None:
            self.tab.list_menu.move_to(place.parent, place.at)
