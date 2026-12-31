"""The box with the orders of a DJ set (v.9.0.0): nine in three groups (by speed, by how songs mix, by energy), each with its outline drawn small."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QComboBox

from core import theme

from . import setorder, texts

OUTLINE = QSize(26, 14)         # px
MOST_SEEN = 14                  # lines of the list, without scrolling


class ShapeBox(QComboBox):
    def __init__(self):
        super().__init__()
        self.setAccessibleName(texts.SHAPE_NAME)
        self.setToolTip(texts.SHAPE_TIP)
        self.setIconSize(OUTLINE)
        self.setMaxVisibleItems(MOST_SEEN)
        for shapes in setorder.GROUPS.values():
            if self.count():
                self.insertSeparator(self.count())
            for shape in shapes:
                self.addItem(texts.SHAPES[shape], shape)
                self.setItemData(self.count() - 1, texts.SHAPE_TIPS[shape], Qt.ItemDataRole.ToolTipRole)
        theme.bind(self, self._draw)

    def _draw(self):
        for number in range(self.count()):
            if self.itemData(number):
                self.setItemIcon(number, outline(self.itemData(number), theme.PALETTE['text'], self.devicePixelRatioF()))


def outline(shape: str, colour: str, ratio: float = 1.0) -> QIcon:
    """The course of a set in this order; for those without one: songs side by side."""
    pixmap = QPixmap(OUTLINE * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(colour), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    wide, high, heights = OUTLINE.width() - 4, OUTLINE.height() - 4, setorder.curve(shape)
    if heights is not None:
        painter.drawPolyline(QPolygonF([QPointF(2 + wide * n / (len(heights) - 1), 2 + high * (1 - height)) for n, height in enumerate(heights)]))
    else:
        painter.setBrush(QColor(colour))
        for n in range(4):                          # links of a chain; for the artists every second one is another
            full = shape == setorder.SMOOTH or n % 2 == 0
            painter.setBrush(QColor(colour) if full else Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(4 + n * (wide - 4) / 3, OUTLINE.height() / 2), 1.9, 1.9)
    painter.end()
    return QIcon(pixmap)
