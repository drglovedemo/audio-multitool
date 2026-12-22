"""The Download list's progress bars, painted by a delegate (v.8.6.1).

Until v.8.6.0 every row had its own progress-bar widget; a 1,000-song playlist made thousands of widgets, which slowed
adding rows and the light/dark switch. Now a row's Progress cell only holds a number (``BAR_ROLE``) and
``ProgressDelegate`` paints the bar. It draws with Qt's own progress-bar drawing through one hidden bar
(``template``), so the app's style sheet (``core.theme``) gives it exactly the old look in light and dark mode, read
at paint time (no ``retheme`` needed). A busy bar ("working, no percentage yet") slides as Qt's did: a half-width
chunk moving right 8 px a step, 30 steps a second, coming round again at the left. A timer runs only while a busy bar
is on screen, and repaints just those cells.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QProgressBar, QStyle, QStyledItemDelegate, QStyleOptionProgressBar

from core.widgets import row_line

BAR_ROLE = Qt.ItemDataRole.UserRole + 30     # the Progress cell's value: 0-100, BUSY or BLANK
BUSY = -1                                    # working, no percentage yet: the sliding bar
BLANK = -2                                   # stopped while busy (Cancel): an empty bar without a number
STOP_ROLE = Qt.ItemDataRole.UserRole + 31    # what a busy bar shows if it stops: 0, or BLANK when it had a number
LEFT, RIGHT = 6, 10                          # px between the bar and the cell's sides (as the old widget had)
STEPS, STEP_PX = 30, 8                       # the busy chunk's movement: steps a second, px a step (as Qt's)


def set_value(cell, progress) -> None:
    """Show ``progress`` (0-100, or None for busy) in a Progress cell (a ``QTableWidgetItem``)."""
    if progress is None:
        before = cell.data(BAR_ROLE)
        if before != BUSY:      # as Qt's own bar: going busy from a number forgets it (Cancel then shows no number)
            cell.setData(STOP_ROLE, 0 if before in (None, 0) else BLANK)
        value = BUSY
    else:
        value = max(0, min(100, int(progress)))
    if cell.data(BAR_ROLE) != value:
        cell.setData(BAR_ROLE, value)
        cell.setData(Qt.ItemDataRole.AccessibleTextRole, bar_text(value))


def stop(cell) -> None:
    """A busy Progress cell stops sliding (Cancel); a bar with a number keeps it."""
    if cell.data(BAR_ROLE) == BUSY:
        cell.setData(BAR_ROLE, cell.data(STOP_ROLE) or 0)
        cell.setData(Qt.ItemDataRole.AccessibleTextRole, bar_text(cell.data(BAR_ROLE)))


def bar_text(value) -> str:
    """What a screen reader says for a Progress cell (the bar shows the same number)."""
    return f'{value}%' if isinstance(value, int) and value >= 0 else ''


class ProgressDelegate(QStyledItemDelegate):
    """Paints the Progress column of the Download list from ``BAR_ROLE``: the cell's background and selection as any
    cell, then the bar, 14 px high and vertically centred, with its percentage inside (as the style sheet says)."""

    def __init__(self, view, column: int):
        super().__init__(view)
        self.view = view
        self.column = column
        self.template = QProgressBar(view.viewport())    # never shown: it only gives the drawing its style rules
        self.template.setObjectName('ProgressTemplate')
        self.template.hide()
        self.template.setRange(0, 100)
        self._chunk: tuple[tuple, QPixmap] | None = None    # the busy chunk, drawn once per size and look
        self._started = time.monotonic()
        self.clock = QTimer(self)                          # repaints the busy bars on screen, only while there are any
        self.clock.setInterval(1000 // STEPS)
        self.clock.timeout.connect(self._tick)

    def bar_rect(self, cell: QRect) -> QRect:
        """Where the bar goes in a cell: the old widget's place (6 px in, 10 px from the right, centred)."""
        height = max(1, min(self.template.maximumHeight(), cell.height()))
        return QRect(cell.left() + LEFT, cell.top() + (cell.height() - height) // 2,
                     max(0, cell.width() - LEFT - RIGHT), height)

    def paint(self, painter, option, index):
        super().paint(painter, option, index)            # background, hover and selection (the cell has no words)
        row_line(painter, option.rect)
        value = index.data(BAR_ROLE)
        if not isinstance(value, int):
            return
        bar = self.template
        bar.ensurePolished()
        opt = QStyleOptionProgressBar()
        opt.initFrom(bar)
        opt.styleObject = None          # (initFrom names the hidden bar: Qt would keep animation state for it)
        opt.state |= QStyle.StateFlag.State_Horizontal
        opt.rect = self.bar_rect(option.rect)
        opt.minimum, opt.maximum = 0, 100
        opt.progress = value if value >= 0 else (0 if value == BUSY else -1)
        opt.text = bar_text(value)
        opt.textVisible = True
        opt.textAlignment = bar.alignment()
        style = bar.style()
        painter.save()
        painter.setFont(bar.font())                      # the bar's own (smaller, semi-bold) type, as before
        style.drawControl(QStyle.ControlElement.CE_ProgressBar, opt, painter, bar)
        if value == BUSY:
            self._draw_busy(painter, opt, style)
        painter.restore()

    def _draw_busy(self, painter, opt, style):
        """The sliding chunk of a busy bar, over the empty bar just drawn (as Qt draws one: half the bar wide, coming
        round again at the left)."""
        contents = style.subElementRect(QStyle.SubElement.SE_ProgressBarContents, opt, self.template)
        width = contents.width()
        if width <= 0 or contents.height() <= 0:
            return
        chunk = self._chunk_pixmap(opt, style, contents)
        offset = int((time.monotonic() - self._started) * STEPS) * STEP_PX % width
        painter.setClipRect(contents, Qt.ClipOperation.IntersectClip)
        for left in (contents.left() + offset, contents.left() + offset - width + 1):
            painter.drawPixmap(left, contents.top(), chunk)
        if not self.clock.isActive():
            self.clock.start()

    def _chunk_pixmap(self, opt, style, contents: QRect) -> QPixmap:
        """The bar's own chunk at half way, drawn by the style sheet into a see-through picture of the bar's inside."""
        ratio = self.view.devicePixelRatioF()
        key = (contents.size().toTuple(), ratio, opt.palette.cacheKey(), self.template.styleSheet(),
               id(self.template.style()), bar_fill())
        if self._chunk is None or self._chunk[0] != key:
            picture = QPixmap(contents.size() * ratio)
            picture.setDevicePixelRatio(ratio)
            picture.fill(Qt.GlobalColor.transparent)
            half = QStyleOptionProgressBar(opt)
            half.rect = QRect(0, 0, contents.width(), contents.height())
            half.progress, half.text = 50, ''
            painter = QPainter(picture)
            style.drawControl(QStyle.ControlElement.CE_ProgressBarContents, half, painter, self.template)
            painter.end()
            self._chunk = (key, picture)
        return self._chunk[1]

    # ----- the busy bars' animation -----
    def _tick(self):
        if not self.repaint_busy():
            self.clock.stop()               # the next busy bar painted starts it again

    def repaint_busy(self) -> bool:
        """Repaint the busy bars on screen; False when there are none (nothing left to animate)."""
        view = self.view
        if not view.isVisible():
            return False
        model = view.model()
        first = view.rowAt(0)
        if first < 0:
            return False
        last = view.rowAt(view.viewport().height() - 1)
        last = model.rowCount() - 1 if last < 0 else last
        found = False
        for row in range(first, last + 1):
            index = model.index(row, self.column)
            if index.data(BAR_ROLE) == BUSY:
                view.viewport().update(view.visualRect(index))
                found = True
        return found

    def busy_running(self) -> bool:
        return self.clock.isActive()


def bar_fill() -> str:
    """The chunk's colour now (light or dark), so the busy chunk is drawn again after the look changes."""
    from core import theme
    return theme.PALETTE.get('bar_fill', '')
