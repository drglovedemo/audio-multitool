"""The picture of a transition (v.8.45.0): two bands, the song that goes over the one that comes, high sounds on top and the bass at the bottom of each; bright is
heard. Drawn from the same curves as the sound (``recipes.heard_at``). ``MixPicture`` is the big one, with the beats under it."""
from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import theme

from .. import texts
from ..setrows import small
from .recipes import EASE, heard_at

FAINT = 0.10                    # what is not heard is still seen a little
CELL, LINE = 6.0, 1.0           # px: a square of the big picture, with the line beside it
RULER = 17                      # px: the beats under it
NAMES = 74                      # px: the songs' names beside it
KEPT, KEPT_BIG, BIG = 80, 4, 200        # small pictures and big ones that stay in memory; px from which one is big
_kept: OrderedDict = OrderedDict()
_big: OrderedDict = OrderedDict()


def picture(kind: str, beats: int, seconds: float, size: QSize, columns: int, rows: int, goes: str, comes: str, ratio: float, gap: float = 3.0) -> QPixmap:
    """The two bands in ``size`` px, ``columns`` times twice ``rows`` squares; kept, so it is made once."""
    key = kind, beats, round(seconds, 1), size.width(), size.height(), columns, rows, goes, comes, ratio
    kept, most = (_big, KEPT_BIG) if size.width() > BIG else (_kept, KEPT)
    if key in kept:
        kept.move_to_end(key)
        return kept[key]
    pixmap = QPixmap(size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    wide, band = size.width() / columns, (size.height() - gap) / 2
    high = band / rows
    for song, colour in enumerate((goes, comes)):
        for row in range(rows):
            for column in range(columns):
                loud = heard_at(kind, bool(song), 1 - (row + 0.5) / rows, (column + 0.5) / columns * (1 + 2 * EASE) - EASE, beats, seconds)
                ink = QColor(colour)
                ink.setAlphaF(FAINT + (1 - FAINT) * min(1.0, loud))
                painter.fillRect(QRectF(column * wide, song * (band + gap) + row * high, wide - LINE, high - LINE), ink)
    painter.end()
    kept[key] = pixmap
    while len(kept) > most:
        kept.popitem(last=False)
    return pixmap


class MixPicture(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.kind, self.beats, self.seconds = 'blend', 32, 16.0
        self.names = ('', '')
        self.settled: QSize | None = None       # while the card changes its size: the size it will have (its picture is only stretched then)
        self.at: float | None = None            # how far the mix is (0 … 1) while it is heard

    def show_mix(self, kind: str, beats: int, seconds: float, names):
        self.kind, self.beats, self.seconds, self.names = kind, beats, seconds, names
        self.setAccessibleName(f'{texts.MIX_KINDS[kind]}: {names[0]}, {names[1]}')
        self.update()

    def go_to(self, at: float | None):
        if at != self.at:
            self.at = at
            self.update()

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        high = self.height() - RULER
        if high < 12 or self.width() < NAMES + 60:
            return
        painter, palette = QPainter(self), theme.PALETTE
        area = QRectF(NAMES, 0, self.width() - NAMES, high)
        size = area.size().toSize() if self.settled is None else QSize(self.settled.width() - NAMES, self.settled.height() - RULER)
        columns, rows = max(20, int(size.width() / CELL)), max(3, int(size.height() / 2 / 8))
        pixmap = picture(self.kind, self.beats, self.seconds, size, columns, rows, palette['muted'], palette['playing'], self.devicePixelRatioF(), 5.0)
        painter.drawPixmap(area, pixmap, QRectF(pixmap.rect()))
        font = small(self.font())
        painter.setFont(font)
        metrics = QFontMetrics(font)
        for number, name in enumerate(self.names):
            painter.setPen(QColor(palette['text' if number else 'muted']))
            painter.drawText(QRectF(0, number * high / 2, NAMES - 8, high / 2), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                             metrics.elidedText(name, Qt.TextElideMode.ElideRight, NAMES - 8))

        def across(share: float) -> float:
            return area.left() + area.width() * (share + EASE) / (1 + 2 * EASE)
        painter.setPen(QPen(QColor(palette['text']), 1, Qt.PenStyle.DashLine))
        for share in (0.0, 1.0):
            painter.drawLine(QPointF(round(across(share)) + 0.5, 0), QPointF(round(across(share)) + 0.5, high))
        painter.setPen(QColor(palette['muted']))
        for quarter in range(5) if self.beats >= 4 else ():
            painter.drawText(QRectF(across(quarter / 4) - 20, high + 2, 40, RULER - 2), Qt.AlignmentFlag.AlignCenter, str(self.beats * quarter // 4))
        if self.at is not None:
            x = across(self.at)
            painter.fillRect(QRectF(x - 1, 0, 2.5, high), QColor(palette['text']))
