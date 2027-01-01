"""A round knob with its name and value under it, as on a DJ mixer. Dragging up or down turns it (Shift: finer), a double click puts it back in
its middle, the wheel and the arrow keys work too."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QDial, QSizePolicy

from core import theme

from .. import texts
from ..setrows import heavy, small

MOST = 100                      # each way
SIZE = 44                       # px across
SWEEP = 270.0                   # degrees from one end to the other
DRAG = 110                      # px of dragging from the middle to an end
CATCH = 5                       # this close to the middle it falls into it


class Knob(QDial):
    def __init__(self, name: str, words, tip: str = ''):
        """``words(turn)``: what stands under it for a turn of -1 … 1."""
        super().__init__()
        self.name, self.words = name, words
        self.setRange(-MOST, MOST)
        self.setValue(0)
        self.setSingleStep(5)
        self.setPageStep(25)
        self.setAccessibleName(name)
        self.setToolTip('\n'.join(filter(None, (tip, texts.DECK_KNOB_TIP))))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self._from: tuple[float, float] | None = None       # (mouse, turn) where the drag is
        self.valueChanged.connect(self._describe)
        self._describe()

    @property
    def turn(self) -> float:
        return self.value() / MOST

    def _describe(self, *_):
        self.setAccessibleDescription(self.words(self.turn))
        self.update()

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        line = self.fontMetrics().height()
        return QSize(max(SIZE, self.fontMetrics().horizontalAdvance(self.name)) + 4, SIZE + 3 + 2 * line)

    def minimumSizeHint(self) -> QSize:     # noqa: N802 (Qt's name)
        return self.sizeHint()

    # ----- turning it -----
    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton:
            self._from = event.position().y(), float(self.value())
            event.accept()

    def mouseMoveEvent(self, event):        # noqa: N802 (Qt's name)
        if self._from is None:
            return
        at, turn = self._from
        fine = 0.25 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1.0
        turn = max(-MOST, min(MOST, turn + (at - event.position().y()) / DRAG * MOST * fine))
        self._from = event.position().y(), turn
        self.setValue(0 if abs(turn) < CATCH else round(turn))

    def mouseReleaseEvent(self, _event):    # noqa: N802 (Qt's name)
        self._from = None

    def mouseDoubleClickEvent(self, _event):        # noqa: N802 (Qt's name)
        self._from = None
        self.setValue(0)

    def wheelEvent(self, event):            # noqa: N802 (Qt's name)
        self.setValue(self.value() + (self.singleStep() if event.angleDelta().y() > 0 else -self.singleStep()))
        event.accept()                      # (the page behind it does not scroll)

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        if event.key() in (Qt.Key.Key_Home, Qt.Key.Key_0, Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.setValue(0)
            return
        super().keyPressEvent(event)

    # ----- painting -----
    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter, palette = QPainter(self), theme.PALETTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        middle = QPointF(self.width() / 2, SIZE / 2)
        ring = QRectF(middle.x() - SIZE / 2 + 3, 3, SIZE - 6, SIZE - 6)
        on, ink = self.isEnabled(), QColor(palette['text' if self.isEnabled() else 'faint'])

        def arc(begin: float, end: float, colour: QColor, width: float):
            """``begin``, ``end``: turns of -1 … 1."""
            painter.setPen(QPen(colour, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, round((90 - begin * SWEEP / 2) * 16), round(-(end - begin) * SWEEP / 2 * 16))
        arc(-1, 1, QColor(palette['track']), 2.5)
        if on and self.value():
            arc(*sorted((0.0, self.turn)), QColor(palette['playing']), 3)  # pyright: ignore[reportCallIssue]
        face = ring.adjusted(5.5, 5.5, -5.5, -5.5)
        painter.setPen(QPen(QColor(palette['control_border']), 1))
        painter.setBrush(QColor(palette['key_face']))
        painter.drawEllipse(face)
        angle = math.radians(self.turn * SWEEP / 2 - 90)
        way = QPointF(math.cos(angle), math.sin(angle))
        painter.setPen(QPen(QColor(palette['key_ink']) if on else ink, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(middle + way * 4, middle + way * (face.width() / 2 - 3))
        line = self.fontMetrics().height()
        painter.setFont(heavy(self.font()))
        painter.setPen(ink)
        painter.drawText(QRectF(0, SIZE + 2, self.width(), line), Qt.AlignmentFlag.AlignCenter, self.name)
        painter.setFont(small(self.font()))
        painter.setPen(QColor(palette['muted']))
        painter.drawText(QRectF(0, SIZE + 2 + line, self.width(), line), Qt.AlignmentFlag.AlignCenter, self.words(self.turn))
