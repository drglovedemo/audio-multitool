"""The key in the set's player that says how the next transition is made, with its small picture, and opens the card for it (``mixcard.py``)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy

from core import icons, theme

from .. import texts
from ..setrows import heavy, small
from .knobs import CUT, How
from .mixpicture import picture
from .wave import time_text

HEIGHT, FACE = 40, 76           # px: its height, and its picture's width


class MixKey(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip(texts.MIX_NAME)
        self.how, self.mix = How(), None

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        return QSize(200, HEIGHT)

    def show_mix(self, how: How, mix):
        """``mix``: ``plan.Mix``, None while it is not known yet."""
        self.how, self.mix = How(*how), mix
        self.setAccessibleName(f'{texts.MIX_NAME}: {self.words()[0]}, {self.words()[1]}')
        self.update()

    def words(self) -> tuple[str, str]:
        kind, mix = texts.MIX_KINDS[self.how.kind], self.mix
        if mix is None:
            return kind, '…'
        if not self.how.kind:
            kind = f'{kind}: {texts.MIX_KINDS[mix.kind]}'
        time = time_text(mix.seconds + 0.5)
        return kind, '—' if mix.kind == CUT else texts.MIX_BEATS.format(beats=mix.beats, time=time) if mix.beats else time

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter, palette, under = QPainter(self), theme.PALETTE, self.underMouse()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(palette['line_strong' if under else 'control_border']), 1))
        painter.setBrush(QColor(palette['panel_hover' if under else 'field']))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS_PANEL, theme.RADIUS_PANEL)
        mix = self.mix
        kind, beats, seconds = (mix.kind, mix.beats or 4, mix.seconds) if mix is not None else ('fade', 4, 4.0)
        painter.drawPixmap(QPointF(8, 7), picture(kind, beats, seconds, QSize(FACE, HEIGHT - 14), 15, 3, palette['muted'], palette['playing'], self.devicePixelRatioF()))
        left, room = FACE + 18, self.width() - FACE - 18 - 26
        for row, (words, font, ink) in enumerate(zip(self.words(), (heavy(self.font()), small(self.font())), ('text', 'muted'))):
            painter.setFont(font)
            painter.setPen(QColor(palette[ink]))
            painter.drawText(QRectF(left, 4 + row * 16, room, 17), Qt.AlignmentFlag.AlignVCenter, QFontMetrics(font).elidedText(words, Qt.TextElideMode.ElideRight, room))
        painter.drawPixmap(QPointF(self.width() - 23, HEIGHT / 2 - 7), icons.line_icon('chevron_right', palette['text'], 14))

    def enterEvent(self, event):            # noqa: N802 (Qt's name)
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):            # noqa: N802 (Qt's name)
        super().leaveEvent(event)
        self.update()
