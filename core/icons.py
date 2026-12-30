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

# Icons made of open lines: filling them would draw odd shapes (Tag desk fills its coloured icons, core/skins/tagger.py)
OPEN_SHAPES = {'converter', 'send', 'clear', 'sort', 'reorder', 'number', 'undo', 'redo', 'revert', 'refresh', 'activity',
               'close', 'remove',
               'plus', 'shuffle', 'repeat', 'repeat_one', 'chevron_down', 'chevron_right', 'chevron_up', 'list_view',
               'big_view', 'equalizer', 'sliders', 'check', 'more', 'analyzer', 'install', 'downloader', 'external',
               'locate', 'play_next', 'taller', 'cover_back', 'back', 'roughly', 'list_music'}
STROKE = 1.75           # one stroke width for every icon (Lucide draws 2 on a 24 grid; 1.75 suits 16-18 px)


def svg(key: str, colour: str, stroke: float = STROKE, fill: float = 0.0) -> bytes | None:
    """The whole SVG of an icon in one colour (None if there is no such icon)."""
    inside = LUCIDE.get(key)
    if inside is None:
        return None
    paint = f'fill="{QColor(colour).name()}" fill-opacity="{fill}"' if fill and key not in OPEN_SHAPES else 'fill="none"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" {paint} stroke="{QColor(colour).name()}" '
            f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{inside}</svg>').encode()


@lru_cache(maxsize=512)
def _render(key: str, colour: str, size: int, ratio: int, stroke: float, fill: float, gap: int) -> QPixmap | None:
    data = svg(key, colour, stroke, fill)
    if data is None:
        return None
    from PySide6.QtSvg import QSvgRenderer          # only when the first icon is drawn
    pixmap = QPixmap((size + gap) * ratio, size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(data)).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def line_icon(key: str, colour: str, size: int = 18, gap: int = 0) -> QPixmap | None:
    """The icon for ``key`` in one colour, sharp on high-resolution screens (None if there is no such icon). ``gap``:
    empty px added on its right."""
    from . import theme
    skin, colour = theme.skin(), QColor(colour).name()
    fill = skin.icon_fill if colour == theme.icon_colour(key, '') else 0.0      # only icons with a colour of their own
    return _render(key, colour, size, 2, skin.stroke, fill, gap)


def icon(key: str, colour: str, size: int = 16, disabled: str | None = None, checked: str | None = None,
         gap: int = 0) -> QIcon:
    """A QIcon for a button: ``colour`` normally, ``disabled`` (default: the palette's disabled text) when the button
    is disabled, ``checked`` when a checkable button is on. ``gap``: empty px between the icon and the button's words (Qt
    itself leaves only 2); the button's icon size is then ``size + gap`` by ``size``."""
    from . import theme
    result = QIcon()
    normal = line_icon(key, colour, size, gap)
    if normal is None:
        return result
    result.addPixmap(normal, QIcon.Mode.Normal, QIcon.State.Off)
    result.addPixmap(line_icon(key, disabled or theme.PALETTE['faint'], size, gap), QIcon.Mode.Disabled)
    result.addPixmap(line_icon(key, checked or colour, size, gap), QIcon.Mode.Normal, QIcon.State.On)
    return result
