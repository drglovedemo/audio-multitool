"""How big the rows and covers of the Player's list are (v.8.33.0): the small grip in the list's header, above the covers.

Dragged (or moved with the arrow keys) it gives the covers any size from ``LEAST`` to ``MOST`` px; the rows, the letters, the note and
the playing marks go along. A double-click goes back to the usual size. The size is remembered as ``row_cover``; None means the usual one:
compact, or roomy for whoever chose that in Settings before v.9.1.1 (``folder_rows``; the choice itself is gone, the grip does it all).

While it is dragged the row that was at the top stays there, and covers already read are only drawn bigger or smaller: they are read
again at their final size once the grip is let go (``Thumbs.hold``).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPersistentModelIndex, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractItemView

from core import theme
from core.settings import ROWS_ROOMY
from core.widgets import PaintedSlider

from . import logic, texts
from .logic import ROW_COVER_LEAST as LEAST, ROW_COVER_MOST as MOST

SIDE = 24                       # px: the grip
LEFT = 4                        # px: from the list's edge
LINES = ((18, 7, 7, 18), (18, 13, 13, 18))      # the two lines of a corner, as on the page's cover
STEP = 4                        # px per arrow key
KEYS = {Qt.Key.Key_Down: STEP, Qt.Key.Key_Right: STEP, Qt.Key.Key_Plus: STEP,
        Qt.Key.Key_Up: -STEP, Qt.Key.Key_Left: -STEP, Qt.Key.Key_Minus: -STEP}
RESET_KEYS = (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space)


class RowSize(PaintedSlider):
    """The grip, and the size it sets."""

    def __init__(self, tab):
        self.header = tab.table.header()
        super().__init__(self.header)
        self.tab, self.table = tab, tab.table
        self.shown = 0                          # what the list has now (None: compact)
        self._from = None                       # (where the mouse was pressed, the covers' size then)
        self._top = None                        # the row to keep at the top while dragging, and how much of it was scrolled away
        self.setProperty('takes_double_click', True)        # core.widgets: also where every click arrives twice
        self.setFixedSize(SIDE, SIDE)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(texts.ROW_GRIP)
        self.asked.connect(self.choose_for_good)
        self.setToolTip(texts.ROW_GRIP_TIP)
        self.header.lead = {0: LEFT + SIDE}      # the word "Title" makes room
        self.header.installEventFilter(self)
        theme.bind(self, self.update)
        self.show_saved()
        tab.ctx.settings.on_change(lambda key: self.show_saved() if key == 'player' else None)

    @property
    def dragging(self) -> bool:
        return self._from is not None

    @property
    def side(self) -> int:
        """The covers' size in px."""
        return self.tab.titles.cover_side()

    # ----- the size -----
    def show_saved(self):
        """The size remembered, or the usual one."""
        if self.dragging:                       # (something else was remembered meanwhile)
            return
        options = logic.options()
        try:
            self.show_size(options['row_cover'] or (theme.ROOMY_COVER if options['folder_rows'] == ROWS_ROOMY else None))
        except RuntimeError:                    # the window is gone
            pass

    def show_size(self, side: int | None):
        if side == self.shown:
            return
        self.shown = side
        table = self.table
        top, away = self._top or self._row_at_top()
        table.end_slide()                       # pictures of the rows as they were (core/rowfold.py, core/rowshift.py)
        table.end_shift()
        table.itemDelegate().cover = self.tab.titles.cover = side
        self.tab.columns.fit()
        table.doItemsLayout()
        if top.isValid():
            table.scrollTo(table.model().index(top.row(), 0, top.parent()), QAbstractItemView.ScrollHint.PositionAtTop)
            bar = table.verticalScrollBar()
            bar.setValue(bar.value() + round(away * table.visualRect(table.model().index(top.row(), 0, top.parent())).height()))
        self.setAccessibleDescription(texts.ROW_GRIP_SIZE.format(size=self.side))
        self.show_value(self.side, LEAST, MOST)

    def _row_at_top(self) -> tuple[QPersistentModelIndex, float]:
        """(the row, the share of it that is above the list's edge)"""
        row = self.table.indexAt(self.table.viewport().rect().topLeft()).siblingAtColumn(0)
        place = self.table.visualRect(row)
        return QPersistentModelIndex(row), max(0.0, -place.top() / place.height()) if place.height() > 0 else 0.0

    def choose(self, side: float):
        self.show_size(round(max(LEAST, min(MOST, side))))

    def choose_for_good(self, side: float):
        self.choose(side)
        logic.save_options(row_cover=self.side)

    def reset(self):
        """Back to the usual size."""
        self._let_go()
        logic.save_options(row_cover=None)
        self.show_saved()

    def _let_go(self):
        self._from = self._top = None
        self.tab.thumbs.hold = False
        self.table.viewport().update()          # the covers are read again at their size now
        self.update()

    # ----- the mouse and the keyboard -----
    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton:
            self._from = event.globalPosition(), self.side
            self._top = self._row_at_top()
            self.tab.thumbs.hold = True
            self.update()

    def mouseMoveEvent(self, event):        # noqa: N802
        if self.dragging and event.buttons() & Qt.MouseButton.LeftButton:
            moved = event.globalPosition() - self._from[0]
            if moved.manhattanLength() >= 1:
                self.choose(self._from[1] + logic.dragged(moved.x(), moved.y()))

    def mouseReleaseEvent(self, _event):    # noqa: N802
        if self.dragging:
            before = self._from[1]
            self._let_go()
            if self.side != before:
                logic.save_options(row_cover=self.side)

    def mouseDoubleClickEvent(self, _event):        # noqa: N802
        self.reset()

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() in KEYS:
            self.choose_for_good(self.side + KEYS[event.key()])
        elif event.key() in RESET_KEYS:
            self.reset()
        else:
            super().keyPressEvent(event)

    # ----- its look -----
    def eventFilter(self, header, event):   # noqa: N802
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.move(LEFT, (header.height() - SIDE) // 2)
            self.raise_()
        return False

    def event(self, event):
        if event.type() in (QEvent.Type.Enter, QEvent.Type.Leave):
            self.update()
        elif event.type() == QEvent.Type.ShortcutOverride and (event.key() in KEYS or event.key() in RESET_KEYS):
            event.accept()                      # here the arrows change the size, not the place in the song
            return True
        return super().event(event)

    def paintEvent(self, _event):           # noqa: N802
        used = self.underMouse() or self.dragging
        colour = QColor(theme.PALETTE[theme.skin().header_ink])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if used:
            painter.setPen(QPen(QColor(theme.PALETTE['line']), 1))
            painter.setBrush(QColor(theme.PALETTE['panel']))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS_SMALL, theme.RADIUS_SMALL)
            colour = QColor(theme.PALETTE['text'])
        pen = QPen(colour, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for x1, y1, x2, y2 in LINES:
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
