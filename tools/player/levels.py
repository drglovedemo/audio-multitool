"""The playing song's level marks in the Player's list (v.8.2.0, as in the redesign mock-up): three small bars in the
"playing" teal (v.8.5.0; amber before) beside its title that rise and fall while it plays and stand still, where they are, while it is paused.

- ``heights(seconds)``: the movement (no Qt): each bar goes from 3 to 11 px and back, 0.9 s each way, ease-in-out, each
  0.3 s ahead of the one before (the mock-up's ``lv`` keyframes). At 0 s they stand at 3, 5 and 9 px, a small staircase:
  the still look without motion.
- ``LevelClock``: counts the seconds of playing the marks have shown. Its timer runs only while a song plays, the list
  is on screen (not on another page, in the big view or with the window minimized) and motion is on (``core.motion``);
  with Reduce Motion or the Animations setting off the marks stand still. Each frame redraws only the one cell.
- ``LevelDelegate``: draws each song's small cover before its title (v.8.11.0, ``covers``), and the marks on the cover of
  the playing song (the cell whose ``LEVEL_ROLE`` is set). That song's icon is a still picture of the marks
  (``still_icon``), so anything else that draws the icon shows them too.

A looping movement is the one exception to "never looping" in ``core.motion``: it shows that sound is playing, as the
mock-up asks, and stops whenever the song does.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QEvent, QObject, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem

from core import motion, theme
from core.foldertree import GroupItem, SongItem
from core.folders import songs_text
from core.widgets import CELL_PAD

from . import covers
from .rowlook import SongDelegate

PERIOD = 0.9                    # s: one rise (or fall)
OFFSETS = (0.0, 0.3, 0.6)       # s: how far each bar is ahead
LOW, HIGH = 3.0, 11.0           # px: a bar's lowest and highest
BAR, GAP = 2.0, 2.0             # px: a bar's width and the room between bars
FRAME_MS = 33                   # about 30 frames a second: plenty for bars a few pixels tall
LONGEST_STEP = 0.25             # s: after a pause of the whole app (a slow moment) the bars carry on, they don't jump
LEVEL_ROLE = Qt.ItemDataRole.UserRole + 30      # True on the playing song's title cell
TWO_LINES = 30                  # px: from covers of this size on, a folder's number of songs stands under its name
MARKS_GROW = 40                 # px: the marks grow with covers bigger than this
SMALLER = 0.9                   # the size of a roomy folder's second line, of its name's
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
    """The bars standing on a common floor, in the middle of ``room``; bigger in a big one."""
    size = max(1.0, room.width() / MARKS_GROW)
    width = len(levels) * BAR + (len(levels) - 1) * GAP
    painter.save()
    painter.translate(room.center())
    painter.scale(size, size)
    left, floor = -width / 2, HIGH / 2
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


class LevelDelegate(SongDelegate):
    """The title cells of the Player's list: a song's small cover (``covers``, v.8.11.0) before its title, and the moving
    marks on the playing song's. A folder row has the cover of a song in it (v.8.23.0, ``QueueTree.folder_cover``). In
    rows high enough (``roomy``) a folder's number of songs stands under its name."""

    def __init__(self, view, clock: LevelClock, thumbs):
        super().__init__(view)
        self.clock = clock
        self.thumbs = thumbs

    @property
    def roomy(self) -> bool:
        """Is there room for a folder's two lines?"""
        return self.cover is not None and self.cover >= TWO_LINES

    def cover_side(self) -> int:
        """The cover's size in px: smaller in the lower rows of some skins, bigger in roomy rows."""
        if self.cover is not None:
            return self.cover
        return min(theme.LIST_COVER, self.row_height - theme.skin().row_trim - theme.LIST_COVER_ROOM)

    def initStyleOption(self, option, index):     # noqa: N802 (Qt's name)
        """The icon is an empty one that keeps the cover's room; a roomy folder's words are drawn in ``paint``."""
        super().initStyleOption(option, index)
        item = self.view.itemFromIndex(index)
        side = self._side(item)
        if side:
            if self.roomy and isinstance(item, GroupItem):
                option.text = ''
            option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
            option.icon = _blank_icon()
            option.decorationSize = QSize(side + theme.LIST_COVER_GAP, side)

    def _side(self, item) -> int:
        """The size of this row's cover (0: it has none, only an icon)."""
        if isinstance(item, GroupItem) and not self.view.folder_cover(item)[0]:
            return 0
        return self.cover_side() if isinstance(item, (GroupItem, SongItem)) else 0

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        item = self.view.itemFromIndex(index)
        side = self._side(item)
        if not side:
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        style = option.widget.style() if option.widget else QApplication.style()
        opt.rect = option.rect.adjusted(CELL_PAD, 0, -CELL_PAD, 0)      # where core.style draws a list cell's words
        room = style.subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, opt, option.widget)
        folder = isinstance(item, GroupItem)
        track = self.view.folder_cover(item)[1] if folder else item.payload
        playing = self.view.holds_playing(item) if folder else bool(index.data(LEVEL_ROLE))
        square = QRectF(room.left(), option.rect.top() + (option.rect.height() - side) // 2, side, side)
        cover = self.thumbs.get(track, side, painter.device().devicePixelRatioF()) if track is not None else None
        colour = covers.draw(painter, square, cover, playing)
        if playing:
            # an open folder's marks stand still: the song's own move
            paint_marks(painter, square, heights(0.0 if folder and item.isExpanded() else self.clock.seconds), colour)
        if folder and self.roomy:
            self._two_lines(painter, opt, item, square.right() + 2 * theme.LIST_COVER_GAP, item is self.view.shown_playing())

    @staticmethod
    def _two_lines(painter, option, group, left: float, tinted: bool = False):
        """A roomy folder row's name and, under it, how many songs it has. ``tinted``: it stands for the playing song."""
        small = QFont(option.font)
        small.setBold(False)
        if not theme.skin().text_step:              # (pixel letters are only sharp at their own size)
            small.setPointSizeF(option.font.pointSizeF() * SMALLER)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        lines = [(option.font, group.title, theme.PALETTE['text'] if selected else theme.LIST_TEXT),
                 (small, songs_text(group.song_count), theme.LIST_TEXT if tinted else theme.LIST_DIM)]
        tall = [QFontMetrics(font).height() for font, _text, _colour in lines]
        top, width = option.rect.top() + (option.rect.height() - sum(tall)) / 2, option.rect.right() - left
        painter.save()
        for (font, text, colour), height in zip(lines, tall):
            painter.setFont(font)
            painter.setPen(QColor(colour))
            painter.drawText(QRectF(left, top, width, height), Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine,
                             QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(width)))
            top += height
        painter.restore()
