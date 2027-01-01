"""How long a transition is (v.8.45.0): five lengths on a line. The handle stands where the app chose until somebody moves it; a double click gives it back."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QSizePolicy, QToolTip

from core import theme
from core.widgets import PaintedSlider

from .. import texts
from ..setrows import heavy, small
from .knobs import LENGTHS
from .wave import time_text

HEIGHT = 47                     # px: the words, the line, the numbers
LINE_AT, SIDE = 25, 7           # px: where the line is, and what it leaves beside it


class MixLength(PaintedSlider):
    chosen = Signal(int)            # beats; 0: the app chooses
    moving = Signal(int)            # while the handle is dragged

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(texts.MIX_LENGTH)
        self.setToolTip(texts.MIX_LENGTH_TIP)
        self.beats, self.auto, self.most, self.beat_s = 32, True, LENGTHS[-1], 0.5
        self._drag = self._moved = self._dragged = False
        self._soon = QTimer(self)               # a click counts once it cannot become a double click any more: that is one step of Undo, not two
        self._soon.setSingleShot(True)
        self._soon.timeout.connect(self._let_go)
        self.asked.connect(self._asked_for)

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        return QSize(220, HEIGHT)

    def show_length(self, beats: int, auto: bool, most: int, beat_s: float):
        """``beats``: what it is now; ``most``: there is no room for more."""
        self.most, self.beat_s = most, beat_s
        if not self._drag and not self._soon.isActive():         # (what is being chosen right now stays)
            self.beats, self.auto = beats, auto
        self.setAccessibleDescription(self.words())
        self.show_value(self.beats, LENGTHS[0], LENGTHS[-1])
        self.update()

    def _asked_for(self, beats: int):
        """A screen reader moves it: to the length next to that, no longer than there is room for."""
        if self.isEnabled():
            self._take(min((each for each in LENGTHS if each <= self.most), key=lambda each: abs(each - beats), default=LENGTHS[0]))
            self._let_go()
        self.show_value(self.beats, LENGTHS[0], LENGTHS[-1])

    def words(self) -> str:
        if not self.beats or not self.isEnabled():
            return '—'
        return (texts.MIX_BEATS_AUTO if self.auto else texts.MIX_BEATS).format(beats=self.beats, time=time_text(self.beats * self.beat_s + 0.5))

    def _x(self, beats: int) -> float:
        near = min(range(len(LENGTHS)), key=lambda n: abs(LENGTHS[n] - beats))
        return SIDE + (self.width() - 2 * SIDE) * near / (len(LENGTHS) - 1)

    def _at(self, x: float) -> int:
        """The length there, no longer than there is room for."""
        wanted = min(LENGTHS, key=lambda beats: abs(self._x(beats) - x))
        if wanted > self.most and self._drag:
            QToolTip.showText(self.mapToGlobal(self.rect().center()), texts.MIX_ROOM, self)
        return min(wanted, max((beats for beats in LENGTHS if beats <= self.most), default=LENGTHS[0]))

    def _take(self, beats: int):
        if beats != self.beats or self.auto:
            self.beats, self.auto, self._moved = beats, False, True
            self.update()
            self.moving.emit(beats)

    def _let_go(self):
        self._drag = False
        if self._moved:
            self._moved = False
            self.chosen.emit(self.beats)

    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton:
            self._soon.stop()
            self._drag, self._dragged = True, False
            self._take(self._at(event.position().x()))

    def mouseMoveEvent(self, event):        # noqa: N802 (Qt's name)
        if self._drag and self._at(event.position().x()) != self.beats:
            self._dragged = True
            self._take(self._at(event.position().x()))

    def mouseReleaseEvent(self, _event):    # noqa: N802 (Qt's name)
        self._drag = False
        if self._dragged:
            self._let_go()
        elif self._moved:
            self._soon.start(QApplication.doubleClickInterval())

    def mouseDoubleClickEvent(self, _event):        # noqa: N802 (Qt's name)
        self._soon.stop()
        self._drag = self._moved = False
        self.chosen.emit(0)

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        by = {Qt.Key.Key_Left: -1, Qt.Key.Key_Down: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: 1}.get(event.key())
        if event.key() in (Qt.Key.Key_Home, Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.chosen.emit(0)
        elif by is not None:
            here = min(range(len(LENGTHS)), key=lambda n: abs(LENGTHS[n] - self.beats))
            beats = LENGTHS[max(0, min(len(LENGTHS) - 1, here + by))]
            if beats <= self.most:
                self._take(beats)
                self._let_go()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter, palette, on = QPainter(self), theme.PALETTE, self.isEnabled()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        ink = QColor(palette['text' if on else 'faint'])
        painter.setPen(ink)
        painter.setFont(heavy(self.font()))
        painter.drawText(QRectF(0, 0, self.width(), 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, texts.MIX_LENGTH)
        painter.setFont(small(self.font()))
        painter.setPen(QColor(palette['muted' if on else 'faint']))
        painter.drawText(QRectF(0, 0, self.width(), 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, self.words())
        left, right, room = self._x(LENGTHS[0]), self._x(LENGTHS[-1]), self._x(min(LENGTHS[-1], self.most))
        here = self._x(self.beats) if self.beats else left

        def line(begin: float, end: float, colour: str, width: float = 3):
            painter.setPen(QPen(QColor(palette[colour]), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(begin, LINE_AT), QPointF(end, LINE_AT))
        line(left, right, 'line')
        line(left, room, 'line_strong')
        if on and self.beats:
            line(left, here, 'primary')
            painter.setPen(QPen(QColor(palette['primary']), 2))
            painter.setBrush(QColor(palette['panel' if self.auto else 'primary']))         # hollow while the app chooses
            painter.drawRoundedRect(QRectF(here - 5, LINE_AT - 7, 10, 14), 4, 4)
        painter.setFont(small(self.font()))
        for beats in LENGTHS:
            painter.setPen(QColor(palette['text' if on and beats == self.beats else 'muted' if on and beats <= self.most else 'faint']))
            wide = 24
            x = min(max(self._x(beats) - wide / 2, -6), self.width() - wide + 6)
            painter.drawText(QRectF(x, LINE_AT + 8, wide, 14), Qt.AlignmentFlag.AlignCenter, str(beats))
