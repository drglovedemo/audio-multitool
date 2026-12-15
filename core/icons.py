"""Every icon of the app: Lucide line icons (``core/lucide.py``), drawn in one colour at one stroke width.

One icon set on Windows and macOS (v.8.5.0, "Hi-fi silver"): before, the sidebar used the Windows icon font and other
icons were drawn here by hand. ``line_icon(key, colour, size)`` is the only call the rest of the app needs; ``icon``
adds the dim look for disabled buttons.
"""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

from .lucide import LUCIDE

STROKE = 1.75           # one stroke width for every icon (Lucide draws 2 on a 24 grid; 1.75 suits 16-18 px)


def svg(key: str, colour: str) -> bytes | None:
    """The whole SVG of an icon in one colour (None if there is no such icon)."""
    inside = LUCIDE.get(key)
    if inside is None:
        return None
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{QColor(colour).name()}" '
            f'stroke-width="{STROKE}" stroke-linecap="round" stroke-linejoin="round">{inside}</svg>').encode()


@lru_cache(maxsize=512)
def _render(key: str, colour: str, size: int, ratio: int) -> QPixmap | None:
    data = svg(key, colour)
    if data is None:
        return None
    from PySide6.QtSvg import QSvgRenderer          # only when the first icon is drawn
    pixmap = QPixmap(size * ratio, size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(data)).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def line_icon(key: str, colour: str, size: int = 18) -> QPixmap | None:
    """The icon for ``key`` in one colour, sharp on high-resolution screens (None if there is no such icon)."""
    return _render(key, QColor(colour).name(), size, 2)


def icon(key: str, colour: str, size: int = 16, disabled: str | None = None, checked: str | None = None) -> QIcon:
    """A QIcon for a button: ``colour`` normally, ``disabled`` (default: the palette's disabled text) when the button
    is disabled, ``checked`` when a checkable button is on."""
    from . import theme
    result = QIcon()
    normal = line_icon(key, colour, size)
    if normal is None:
        return result
    result.addPixmap(normal, QIcon.Mode.Normal, QIcon.State.Off)
    result.addPixmap(line_icon(key, disabled or theme.PALETTE['faint'], size), QIcon.Mode.Disabled)
    result.addPixmap(line_icon(key, checked or colour, size), QIcon.Mode.Normal, QIcon.State.On)
    return result
