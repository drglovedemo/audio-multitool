"""Sidebar icons drawn in code (simple line icons), for computers without the Windows icon font."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap


def _lines(*segments):
    path = QPainterPath()
    for points in segments:
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
    return path


def _downloader(p: QPainter):
    p.drawPath(_lines([(12, 4), (12, 15)], [(7, 10.5), (12, 15), (17, 10.5)], [(4.5, 16), (4.5, 20), (19.5, 20), (19.5, 16)]))


def _library(p: QPainter):
    p.drawPath(_lines([(10, 6), (20, 6)], [(10, 12), (20, 12)], [(10, 18), (20, 18)]))
    for y in (6, 12, 18):
        p.drawEllipse(QPointF(4.8, y), 0.6, 0.6)


def _converter(p: QPainter):
    p.drawPath(_lines([(4, 8), (19, 8)], [(15, 4), (19.5, 8), (15, 12)],
                      [(20, 16), (5, 16)], [(9, 12), (4.5, 16), (9, 20)]))


def _analyzer(p: QPainter):
    for x, half in ((4, 3), (8, 7), (12, 4.5), (16, 8), (20, 3.5)):
        p.drawLine(QPointF(x, 12 - half), QPointF(x, 12 + half))


def _settings(p: QPainter):
    for y, x in ((6, 9), (12, 15.5), (18, 8)):
        p.drawLine(QPointF(4, y), QPointF(20, y))
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)     # cut the line round the knob
        p.setBrush(Qt.GlobalColor.black)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(x, y), 3.4, 3.4)
        p.restore()
        p.drawEllipse(QPointF(x, y), 2.4, 2.4)


DRAW = {'downloader': _downloader, 'library': _library, 'converter': _converter,
        'analyzer': _analyzer, 'settings': _settings}


def line_icon(key: str, colour: str, size: int = 18) -> QPixmap | None:
    """The icon for ``key`` in one colour, sharp on high-resolution screens (None if there is no such icon)."""
    draw = DRAW.get(key)
    if draw is None:
        return None
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 24.0, size / 24.0)
    pen = QPen(QColor(colour), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    draw(painter)
    painter.end()
    return pixmap
