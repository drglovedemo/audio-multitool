"""The shape of the song that plays: how loud it is from beginning to end, how far it is, and where the next song will come in. A click or a drag
goes there; the arrow keys go 5 seconds."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy

from core import theme
from core.timetip import TimeTip
from core.widgets import PaintedSlider

from .. import texts

HEIGHT = 40                     # px
BAR, STEP = 2.4, 4              # px: a bar, and from one to the next
SKIP_S = 5.0


def time_text(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f'{seconds // 60}:{seconds % 60:02}'


class Wave(PaintedSlider):
    sought = Signal(float)

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.tip = TimeTip(self, lambda x: time_text(self._time(x)) if self.length else '')
        self.setAccessibleName(texts.DECK_PLACE)
        self.asked.connect(lambda seconds: self.sought.emit(float(seconds)))
        self.heard = None               # heard.Heard
        self.at, self.length = 0.0, 0.0
        self.mix: tuple[float, float] | None = None     # from … to: where both songs are heard
        self._drag: float | None = None
        self._bars: tuple | None = None

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        return QSize(200, HEIGHT)

    def show_song(self, heard, length: float, mix):
        """``heard``: None while it is listened to; ``mix``: its ``plan.Mix``, None when nothing is planned."""
        self.heard, self.length = heard, heard.seconds if heard is not None else length
        self.mix = (mix.out_at, mix.out_at + max(mix.seconds, 1.0)) if mix is not None else None
        self.setEnabled(self.length > 0)
        self.tip.renew()
        self.update()

    def go_to(self, at: float):
        before, self.at = self._x(self.at), at
        if int(before) != int(self._x(at)):
            self.update()
        words = f'{time_text(at)} / {time_text(self.length)}'
        if self.accessibleDescription() != words:
            self.setAccessibleDescription(words)
            self.show_value(int(at), 0, int(self.length))

    def _x(self, at: float) -> float:
        return at / self.length * self.width() if self.length else 0.0

    def _time(self, x: float) -> float:
        return max(0.0, min(1.0, x / max(1, self.width()))) * self.length

    def bars(self):
        """0 … 1 for each bar."""
        import numpy as np              # (there with the first song)
        count = max(1, self.width() // STEP)
        if self._bars is None or self._bars[0] != count or self._bars[1] is not self.heard:
            levels = self.heard.levels if self.heard is not None else np.zeros(1)
            edges = np.linspace(0, len(levels), count + 1).astype(int)
            loud = np.array([levels[a:max(b, a + 1)].mean() if a < len(levels) else 0.0 for a, b in zip(edges, edges[1:])])
            top = float(np.percentile(loud, 98)) or 1.0
            self._bars = count, self.heard, np.clip(loud / top, 0, 1) ** 1.6
        return self._bars[2]

    # ----- the mouse and the keys -----
    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton and self.length:
            self._drag = self._time(event.position().x())
            self.update()

    def mouseMoveEvent(self, event):        # noqa: N802 (Qt's name)
        if self._drag is not None and self.length:
            self._drag = self._time(event.position().x())
            self.update()

    def mouseReleaseEvent(self, _event):    # noqa: N802 (Qt's name)
        if self._drag is not None:
            at, self._drag = self._drag, None
            self.sought.emit(at)

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        by = {Qt.Key.Key_Left: -SKIP_S, Qt.Key.Key_Right: SKIP_S, Qt.Key.Key_PageDown: 6 * SKIP_S, Qt.Key.Key_PageUp: -6 * SKIP_S,
              Qt.Key.Key_Home: -self.length}.get(event.key())
        if by is None or not self.length:
            event.ignore()
            return
        self.sought.emit(max(0.0, min(self.length, self.at + by)))

    # ----- painting -----
    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter, palette = QPainter(self), theme.PALETTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        middle, here = self.height() / 2, self._x(self._drag if self._drag is not None else self.at)
        painter.setPen(Qt.PenStyle.NoPen)
        if self.mix is not None and self.length:
            left, right = self._x(self.mix[0]), min(self.width(), self._x(self.mix[1]))
            tint = QColor(palette['text'])
            tint.setAlphaF(0.13)
            painter.fillRect(QRectF(left, 0, right - left, self.height()), tint)
        played, coming = QColor(palette['playing']), QColor(palette['line_strong'])
        for number, loud in enumerate(self.bars()):
            tall = max(2.0, loud * (self.height() - 4))
            x = number * STEP
            painter.setBrush(played if x + BAR / 2 < here else coming)
            painter.drawRoundedRect(QRectF(x, middle - tall / 2, BAR, tall), 1, 1)
        if self.mix is not None and self.length:
            painter.setPen(QPen(QColor(palette['text']), 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(self._x(self.mix[0]) + 0.5, 0), QPointF(self._x(self.mix[0]) + 0.5, self.height()))
        if self.length:
            painter.fillRect(QRectF(min(self.width() - 2, max(0, round(here) - 1)), 0, 2, self.height()), QColor(palette['text']))
