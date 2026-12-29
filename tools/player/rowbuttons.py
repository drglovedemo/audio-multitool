"""Two small buttons on the song under the mouse in the Player's list: Play next and Remove (v.8.21.0).

They lie over the end of the title, only while the mouse is there; the right-click menu and the keys do the same. One pair serves the
whole list. After a click it stays where it is for as long as a double-click lasts and does nothing: the next song has moved up under
the mouse, and a second click must not take that one too, or play it.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, QTimer
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout

from core.foldertree import SongItem
from core.widgets import button, set_icon

from . import texts

SIZE, ROOM = 24, 4              # px: a button at most, and what stays free of the row's height
LEAST_TITLE = 170               # px: with a narrower title column there would be no title left to read
AWAY = {QEvent.Type.Leave, QEvent.Type.Wheel, QEvent.Type.Hide, QEvent.Type.Resize, QEvent.Type.MouseButtonPress}


class RowButtons(QFrame):
    def __init__(self, tab):
        super().__init__(tab.table.viewport())
        self.tab, self.table = tab, tab.table
        self.view = self.table.viewport()
        self.song = None
        self.setObjectName('RowButtons')
        self.setCursor(Qt.CursorShape.ArrowCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(1, 1, 1, 1)
        row.setSpacing(0)
        self.next_button = button('', self._play_next, 'icon', texts.MENU_PLAY_NEXT)
        self.remove_button = button('', self._remove, 'icon', texts.ROW_REMOVE)
        for widget, name, words in ((self.next_button, 'play_next', texts.MENU_PLAY_NEXT),
                                    (self.remove_button, 'close', texts.ROW_REMOVE)):
            set_icon(widget, name, 14)
            widget.setAccessibleName(words)
            widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)       # the mouse only: the list has keys for both
            row.addWidget(widget)
        self._rest = QTimer(self)
        self._rest.setSingleShot(True)
        self._rest.timeout.connect(self._look)
        self.hide()
        self.view.setMouseTracking(True)
        self.view.installEventFilter(self)
        self.table.verticalScrollBar().valueChanged.connect(self.away)
        self.table.model().rowsRemoved.connect(self.away)
        self.table.model().rowsInserted.connect(self.away)
        self.table.model().modelReset.connect(self.away)

    def eventFilter(self, _view, event):        # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.Enter or kind == QEvent.Type.MouseMove and not event.buttons():
            self.over(event.position().toPoint())
        elif kind in AWAY and not (kind == QEvent.Type.Leave and self.underMouse()):
            self.away()
        return False

    def leaveEvent(self, event):        # noqa: N802 (Qt's name)
        super().leaveEvent(event)
        if not self._rest.isActive():
            self._look()

    def away(self, *_):
        if not self._rest.isActive():
            self.song = None
            self.hide()

    def _look(self):
        """Where is the mouse now?"""
        at = self.view.mapFromGlobal(self.cursor().pos())
        self.over(at) if self.view.rect().contains(at) else self.away()

    def over(self, at: QPoint):
        """The mouse is here: show the buttons on that song."""
        if self._rest.isActive():
            return
        item = self.table.itemAt(at)
        wide = self.table.columnWidth(0)
        if not isinstance(item, SongItem) or wide < LEAST_TITLE or self.tab.row_drag.dragging:
            self.away()
            return
        if item.payload is self.song and self.isVisible():
            return
        self.song = item.payload
        rect = self.table.visualItemRect(item)
        side = min(SIZE, rect.height() - ROOM)
        for widget in (self.next_button, self.remove_button):
            widget.setFixedSize(side, side)
        self.next_button.setVisible(self.song is not self.tab.queue.current)
        self.layout().activate()
        size: QSize = self.layout().sizeHint()
        end = self.table.columnViewportPosition(0) + wide
        self.setGeometry(end - size.width() - ROOM, rect.top() + (rect.height() - size.height()) // 2, size.width(), size.height())
        self.show()
        self.raise_()

    # ----- the buttons -----
    def _do(self, what):
        song = self.song
        if song is None or self._rest.isActive():
            return
        self._rest.start(QApplication.doubleClickInterval())
        self.song = None
        self.tab.list_menu.select([song])
        what()

    def _play_next(self):
        self._do(self.tab.list_menu.play_next)

    def _remove(self):
        self._do(self.tab.remove_selected)
