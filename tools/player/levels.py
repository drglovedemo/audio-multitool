"""The playing song's level marks in the Player's list (v.8.2.0, as in the redesign mock-up): three small bars in the
"playing" teal (v.8.5.0; amber before) beside its title that rise and fall while it plays and stand still, where they are, while it is paused.

- ``heights(seconds)``: the movement (no Qt): each bar goes from 3 to 11 px and back, 0.9 s each way, ease-in-out, each
  0.3 s ahead of the one before (the mock-up's ``lv`` keyframes). At 0 s they stand at 3, 5 and 9 px, a small staircase:
  the still look without motion.
- ``LevelClock``: counts the seconds of playing the marks have shown. Its timer runs only while a song plays, the list
  is on screen (not on another page, in the big view or with the window minimized) and motion is on (``core.motion``);
  with Reduce Motion or the Animations setting off the marks stand still. Each frame redraws only the one cell.
- ``LevelDelegate``: draws the marks in the title cell's icon room of the playing song (the cell whose ``LEVEL_ROLE`` is
  set). That song's icon is a still picture of the marks (``still_icon``), so its room is kept and anything else that
  draws the icon shows the marks too.

A looping movement is the one exception to "never looping" in ``core.motion``: it shows that sound is playing, as the
mock-up asks, and stops whenever the song does.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QEvent, QObject, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem

from core import motion, theme
from core.widgets import CELL_PAD, RowDelegate, row_line

PERIOD = 0.9                    # s: one rise (or fall)
OFFSETS = (0.0, 0.3, 0.6)       # s: how far each bar is ahead
LOW, HIGH = 3.0, 11.0           # px: a bar's lowest and highest
BAR, GAP = 2.0, 2.0             # px: a bar's width and the room between bars
FRAME_MS = 33                   # about 30 frames a second: plenty for bars a few pixels tall
LONGEST_STEP = 0.25             # s: after a pause of the whole app (a slow moment) the bars carry on, they don't jump
LEVEL_ROLE = Qt.ItemDataRole.UserRole + 30      # True on the playing song's title cell
ICON = 14                       # px: the room beside the title (the list's icon size)


def heights(seconds: float) -> tuple[float, float, float]:
    """The three bars' heights in px after ``seconds`` of playing."""
    found = []
    for offset in OFFSETS:
        t = (seconds + offset) % (2 * PERIOD)
        rising = t / PERIOD if t < PERIOD else (2 * PERIOD - t) / PERIOD
        found.append(LOW + (HIGH - LOW) * (1 - math.cos(math.pi * rising)) / 2)       # ease-in-out
    return tuple(found)


def paint_marks(painter: QPainter, room: QRectF, levels, colour: str):
    """The bars standing on a common floor, in the middle of ``room``."""
    width = len(levels) * BAR + (len(levels) - 1) * GAP
    left = room.center().x() - width / 2
    floor = room.center().y() + HIGH / 2
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colour))
    for number, height in enumerate(levels):
        painter.drawRoundedRect(QRectF(left + number * (BAR + GAP), floor - height, BAR, height), 1, 1)
    painter.restore()


_icons: dict[str, QIcon] = {}


def forget_icons():
    """The still marks are drawn in the palette's teal: made again after a theme switch."""
    _icons.clear()


def still_icon() -> QIcon:
    """A still picture of the marks (at 0 s), sharp on high-resolution screens too."""
    if 'still' not in _icons:
        scale = 2
        pixmap = QPixmap(ICON * scale, ICON * scale)
        pixmap.setDevicePixelRatio(scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        paint_marks(painter, QRectF(0, 0, ICON, ICON), heights(0.0), theme.PALETTE['playing'])
        painter.end()
        _icons['still'] = QIcon(pixmap)
    return _icons['still']


def _blank_icon() -> QIcon:
    """Keeps the icon's room while the delegate draws the moving marks there itself."""
    if 'blank' not in _icons:
        pixmap = QPixmap(ICON, ICON)
        pixmap.fill(Qt.GlobalColor.transparent)
        _icons['blank'] = QIcon(pixmap)
    return _icons['blank']


class LevelClock(QObject):
    """The seconds of playing the marks have shown, moved on by a timer that runs only while it should (module text).
    ``cell()`` gives the playing song's title cell (an invalid index while there is none)."""

    def __init__(self, view, cell):
        super().__init__(view)
        self.view = view
        self.cell = cell
        self.playing = False
        self.seconds = 0.0
        self.clock = time.monotonic          # tests put a clock of their own here
        self._last: float | None = None
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self._tick)
        view.installEventFilter(self)        # shown, hidden (another page, the big view, minimized: Qt tells it)

    def set_playing(self, playing: bool):
        if playing != self.playing:
            self.playing = playing
            self.refresh()

    def should_move(self) -> bool:
        return (self.playing and self.view.isVisible() and not self.view.window().isMinimized()
                and motion.enabled())

    def refresh(self):
        """Start or stop the timer to match what is going on now."""
        moving = self.should_move()
        if moving and not self.timer.isActive():
            self._last = self.clock()
            self.timer.start()
        elif not moving and self.timer.isActive():
            self._advance()                  # stand still where they got to
            self.timer.stop()
            self._last = None
            self.redraw()

    def _advance(self):
        now = self.clock()
        if self._last is not None:
            self.seconds += max(0.0, min(now - self._last, LONGEST_STEP))
        self._last = now

    def _tick(self):
        if not self.should_move():
            self.refresh()
            return
        self._advance()
        self.redraw()

    def redraw(self):
        index = self.cell()
        if index.isValid():
            rect = self.view.visualRect(index)
            if not rect.isEmpty():
                self.view.viewport().update(rect)

    def eventFilter(self, view, event):     # noqa: N802 (Qt's name)
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            self.refresh()
        return False


class LevelDelegate(RowDelegate):
    """The title cells of the Player's list: as always, plus the moving marks for the playing song."""

    def __init__(self, view, clock: LevelClock):
        super().__init__(view)
        self.clock = clock

    def paint(self, painter, option, index):
        if not index.data(LEVEL_ROLE):
            super().paint(painter, option, index)
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.icon = _blank_icon()
        widget = option.widget
        style = widget.style() if widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        opt.rect = option.rect.adjusted(CELL_PAD, 0, -CELL_PAD, 0)      # where core.style draws a list cell's words
        room = QRectF(style.subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, opt, widget))
        paint_marks(painter, room, heights(self.clock.seconds), theme.PALETTE['playing'])
        row_line(painter, option.rect)

