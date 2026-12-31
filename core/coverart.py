"""Covers as pictures: decoding one, and drawing it small with round corners (the Player's own before v.8.44.0). Reading many of them:
``tools/player/covers.py``."""
from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap

from . import icons, theme

MARK = 14                       # px: the note on the quiet square
MARK_SHARE = 0.36               # of a big square


def decode_cover(data: bytes | None, limit: int) -> QImage:
    """The cover's bytes as a picture no bigger than ``limit`` on its longer side, in the format the screen draws
    without converting. Runs on the cover thread (v.8.6.1): decoding a 3000 px cover took 50-150 ms on the window's
    thread. ``QImageReader.read`` lets the sound thread run meanwhile (``QImage.fromData`` holds Python's lock all
    along, which would stall it just the same) and decodes a JPEG straight at the smaller size, about 3x faster.
    QImage may be made off the window's thread; QPixmap may not."""
    if not data:
        return QImage()
    buffer = QBuffer()
    buffer.setData(QByteArray(data))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    reader.setQuality(100)                  # the careful way of decoding at a smaller size
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > limit:
        reader.setScaledSize(size.scaled(limit, limit, Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        return QImage()
    if max(image.width(), image.height()) > limit:      # a format that did not say its size beforehand
        image = image.scaled(limit, limit, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    wanted = QImage.Format.Format_ARGB32_Premultiplied if image.hasAlphaChannel() else QImage.Format.Format_RGB32
    return image if image.format() == wanted else image.convertToFormat(wanted)


def radius_of(side: float) -> float:
    """The corners of a small cover of this size (the same roundness in the lower rows of some skins)."""
    return min(side * theme.LIST_COVER_RADIUS / theme.LIST_COVER, theme.LIST_COVER_ROUND)


def rounded(image: QImage, side: int, ratio: float) -> QImage:
    """The picture's middle as a square of ``side`` px with round corners, for a screen of this pixel ratio."""
    size = round(side * ratio)
    if image.isNull():
        return QImage()
    image = image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
    result = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), radius_of(side) * ratio, radius_of(side) * ratio)
    painter.translate((size - image.width()) / 2, (size - image.height()) / 2)
    painter.fillPath(path.translated((image.width() - size) / 2, (image.height() - size) / 2), image)
    painter.end()
    result.setDevicePixelRatio(ratio)
    return result


def draw(painter: QPainter, square: QRectF, picture: QPixmap | None, playing: bool = False) -> str:
    """One small cover, or the quiet square. ``playing``: room for the level marks (a cover is darkened, the quiet square
    has no note); the answer is the colour the marks are to have on it."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    radius, colour = radius_of(square.width()), theme.PALETTE['playing']
    if picture is not None:
        painter.drawPixmap(square, picture, QRectF(picture.rect()))
        if playing:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.COVER_VEIL))
            painter.drawRoundedRect(square, radius, radius)
            colour = theme.ON_COVER
    else:
        painter.setPen(QPen(QColor(theme.PALETTE['line']), 1))
        painter.setBrush(QColor(theme.PALETTE['surface']))
        painter.drawRoundedRect(square.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        note = max(MARK, round(square.width() * MARK_SHARE))
        mark = None if playing else icons.line_icon('music', theme.PALETTE['faint'], note)
        if mark is not None:
            painter.drawPixmap(QRectF(square.center().x() - note / 2, square.center().y() - note / 2, note, note), mark,
                               QRectF(mark.rect()))
    painter.restore()
    return colour
