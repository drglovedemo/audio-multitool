"""Sidebar icons drawn in code (simple line icons), for computers without the Windows icon font."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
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


def _player(p: QPainter):
    p.drawPath(_lines([(8, 5), (19, 12), (8, 19), (8, 5)]))


# Transport icons for the Player page. Solid shapes are filled in the icon's colour.
def _fill(p: QPainter):
    p.setBrush(p.pen().color())


def _play(p: QPainter):
    _fill(p)
    p.drawPath(_lines([(8, 5), (19, 12), (8, 19), (8, 5)]))


def _pause(p: QPainter):
    _fill(p)
    p.drawRect(QRectF(6.5, 5, 3.6, 14))
    p.drawRect(QRectF(13.9, 5, 3.6, 14))


def _previous(p: QPainter):
    _fill(p)
    p.drawLine(QPointF(6, 5.5), QPointF(6, 18.5))
    p.drawPath(_lines([(19, 5.5), (9, 12), (19, 18.5), (19, 5.5)]))


def _next(p: QPainter):
    _fill(p)
    p.drawLine(QPointF(18, 5.5), QPointF(18, 18.5))
    p.drawPath(_lines([(5, 5.5), (15, 12), (5, 18.5), (5, 5.5)]))


def _shuffle(p: QPainter):
    p.drawPath(_lines([(3.5, 7), (8, 7), (15, 17), (19.5, 17)], [(3.5, 17), (8, 17), (10.2, 14)],
                      [(12.8, 10), (15, 7), (19.5, 7)], [(17, 4.5), (19.8, 7), (17, 9.5)],
                      [(17, 14.5), (19.8, 17), (17, 19.5)]))


def _repeat_path(p: QPainter):
    p.drawPath(_lines([(5, 11), (5, 8.5), (7, 7), (18, 7)], [(15.5, 4.5), (18.5, 7), (15.5, 9.5)],
                      [(19, 13), (19, 15.5), (17, 17), (6, 17)], [(8.5, 14.5), (5.5, 17), (8.5, 19.5)]))


def _repeat(p: QPainter):
    _repeat_path(p)


def _repeat_one(p: QPainter):
    _repeat_path(p)
    p.drawLine(QPointF(11.2, 10.8), QPointF(12.4, 10.2))
    p.drawLine(QPointF(12.4, 10.2), QPointF(12.4, 14))


def _speaker(p: QPainter):
    _fill(p)
    p.drawPath(_lines([(4, 9.5), (8, 9.5), (13, 5.5), (13, 18.5), (8, 14.5), (4, 14.5), (4, 9.5)]))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(11, 8, 8, 8), -50 * 16, 100 * 16)


def _folder(p: QPainter):
    p.drawPath(_lines([(3.5, 7), (3.5, 18.5), (20.5, 18.5), (20.5, 9), (11, 9), (9.5, 6), (3.5, 6), (3.5, 7)]))


def _chevron_down(p: QPainter):
    p.drawPath(_lines([(6, 9.5), (12, 15.5), (18, 9.5)]))


def _undo(p: QPainter):
    """A curved arrow back to the left: "put back what was there"."""
    path = QPainterPath()
    path.moveTo(8, 9)
    path.lineTo(15, 9)
    path.cubicTo(21, 9, 21, 19, 15, 19)
    path.lineTo(9, 19)
    p.drawPath(path)
    p.drawPath(_lines([(11, 5), (7, 9), (11, 13)]))


def _open_window(p: QPainter):
    """A box with an arrow out of its corner: "open the full window" (the mini player, V7.55)."""
    p.drawPath(_lines([(11, 6), (5, 6), (5, 19), (18, 19), (18, 13)]))
    p.drawPath(_lines([(11, 13), (19.5, 4.5)]))
    p.drawPath(_lines([(14, 4.5), (19.5, 4.5), (19.5, 10)]))


def _close(p: QPainter):
    """An ×: closes the mini player, which has no title bar (V7.65)."""
    p.drawPath(_lines([(6.5, 6.5), (17.5, 17.5)], [(17.5, 6.5), (6.5, 17.5)]))


def _minimize(p: QPainter):
    """The window's minimize button (v.8.3.0): a short line."""
    p.drawPath(_lines([(6.5, 12), (17.5, 12)]))


def _maximize(p: QPainter):
    p.drawRoundedRect(QRectF(6.5, 6.5, 11, 11), 1.5, 1.5)


def _restore(p: QPainter):
    """Two windows, one behind the other: back to the size before maximizing."""
    p.drawRoundedRect(QRectF(6.5, 9, 8.5, 8.5), 1.5, 1.5)
    p.drawPath(_lines([(9, 6.5), (17.5, 6.5), (17.5, 15)]))


DRAW = {'downloader': _downloader, 'library': _library, 'converter': _converter,
        'analyzer': _analyzer, 'settings': _settings, 'player': _player,
        'play': _play, 'pause': _pause, 'previous': _previous, 'next': _next,
        'shuffle': _shuffle, 'repeat': _repeat, 'repeat_one': _repeat_one, 'speaker': _speaker,
        'folder': _folder, 'chevron_down': _chevron_down, 'undo': _undo, 'open_window': _open_window,
        'close': _close, 'minimize': _minimize, 'maximize': _maximize, 'restore': _restore}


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
