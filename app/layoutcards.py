"""Small pictures of the button layouts (v.8.24.0 in the setup, v.8.30.0 in Settings too): a page drawn in the colours of the skin
in use, with its list, its quiet buttons and its main button where the layout puts them. The Player and Download look different
enough from the other pages to have pictures of their own.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QWidget

from core import theme
from core.picturecard import COLUMNS, GAP, PictureCard
from core.settings import ALL_LAYOUTS, LAYOUT_BOTTOM, LAYOUT_CLASSIC, LAYOUT_MINIMAL, LAYOUT_SIDE, LAYOUT_TOP

from . import texts
from .setup import texts as setup_texts

# A page of 160 x 100, as (what, x, y, width, height):
#   list, key (a quiet button), main (the main button), box (where links go), cover, name (the song's), line (its position), play
LIST_PAGE = {
    LAYOUT_CLASSIC: (('key', 10, 9, 26, 9), ('key', 40, 9, 26, 9), ('key', 70, 9, 20, 9), ('list', 10, 24, 140, 52),
                     ('key', 10, 82, 26, 9), ('key', 40, 82, 26, 9), ('main', 114, 82, 36, 9)),
    LAYOUT_TOP: (('key', 10, 9, 24, 9), ('key', 37, 9, 24, 9), ('key', 64, 9, 16, 9), ('key', 83, 9, 24, 9), ('main', 114, 9, 36, 9),
                 ('list', 10, 24, 140, 66)),
    LAYOUT_SIDE: (('list', 10, 10, 98, 80), ('key', 116, 10, 34, 9), ('key', 116, 22, 34, 9), ('key', 116, 38, 34, 9),
                  ('key', 116, 50, 34, 9), ('main', 116, 81, 34, 9)),
    LAYOUT_MINIMAL: (('key', 10, 9, 26, 9), ('key', 40, 9, 11, 9), ('list', 10, 24, 140, 52), ('main', 114, 82, 36, 9))}
DOWNLOAD = {
    LAYOUT_CLASSIC: (('box', 10, 8, 140, 16), ('key', 10, 29, 24, 9), ('key', 37, 29, 36, 9), ('main', 114, 29, 36, 9),
                     ('list', 10, 43, 140, 34), ('key', 10, 83, 26, 9), ('key', 40, 83, 26, 9)),
    LAYOUT_TOP: (('box', 10, 8, 140, 16), ('key', 10, 29, 24, 9), ('key', 37, 29, 30, 9), ('key', 72, 29, 16, 9), ('key', 91, 29, 16, 9),
                 ('main', 114, 29, 36, 9), ('list', 10, 43, 140, 49)),
    LAYOUT_SIDE: (('box', 10, 8, 98, 16), ('key', 10, 29, 24, 9), ('key', 37, 29, 36, 9), ('list', 10, 43, 98, 49),
                  ('key', 116, 8, 34, 9), ('key', 116, 20, 34, 9), ('main', 116, 83, 34, 9)),
    LAYOUT_MINIMAL: (('box', 10, 8, 140, 16), ('key', 10, 29, 24, 9), ('key', 37, 29, 36, 9), ('list', 10, 43, 140, 34),
                     ('key', 99, 83, 11, 9), ('main', 114, 83, 36, 9))}
PLAYER = {
    LAYOUT_CLASSIC: (('key', 10, 6, 20, 7), ('key', 33, 6, 20, 7), ('cover', 68, 6, 24, 24), ('name', 62, 33, 36, 2.5), ('play', 76, 38, 8, 8),
                     ('line', 10, 50, 140, 1.5), ('key', 10, 55, 36, 6), ('list', 10, 65, 140, 29)),
    LAYOUT_TOP: (('key', 10, 6, 20, 7), ('key', 33, 6, 20, 7), ('key', 60, 6, 36, 7), ('cover', 72, 17, 16, 16), ('name', 62, 36, 36, 2.5),
                 ('play', 77, 41, 7, 7), ('line', 10, 51, 140, 1.5), ('list', 10, 56, 140, 38)),
    LAYOUT_BOTTOM: (('key', 10, 6, 20, 7), ('key', 33, 6, 20, 7), ('cover', 68, 6, 24, 24), ('list', 10, 34, 140, 38),
                    ('line', 10, 76, 140, 1.5), ('name', 62, 80, 36, 2.5), ('play', 76, 85, 8, 8), ('key', 10, 86, 30, 6)),
    LAYOUT_SIDE: (('cover', 10, 8, 38, 38), ('name', 14, 50, 30, 2.5), ('play', 25, 55, 8, 8), ('line', 10, 67, 38, 1.5),
                  ('key', 10, 73, 38, 6), ('key', 56, 8, 20, 7), ('key', 79, 8, 20, 7), ('list', 56, 20, 94, 74)),
    LAYOUT_MINIMAL: (('cover', 10, 8, 28, 28), ('name', 44, 10, 36, 2.5), ('play', 76, 24, 8, 8), ('key', 118, 8, 20, 7), ('key', 141, 8, 9, 7),
                     ('line', 10, 41, 140, 1.5), ('list', 10, 47, 140, 47))}
PICTURES = {'downloader': DOWNLOAD, 'player': PLAYER}         # the other pages: LIST_PAGE
SMALL = QSize(64, 40)               # px: beside a page's drop-down, and in its list


def paint_layout(painter: QPainter, box: QRectF, layout: str, page: str | None = None):
    """``page``: one of ``core.settings.BUTTON_LAYOUTS``; None: any page with a list."""
    p, unit = theme.PALETTE, box.width() / 160
    corner = min(theme.RADIUS_SMALL, 4 * unit)

    def block(x, y, width, height, colour, edge=None, radius=corner):
        painter.setPen(QPen(QColor(edge), 1) if edge else Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        painter.drawRoundedRect(QRectF(box.left() + x * unit, box.top() + y * unit, width * unit, height * unit), radius, radius)

    painter.setPen(QPen(QColor(p['line_strong']), 1))
    painter.setBrush(QColor(p['background']))
    painter.drawRoundedRect(box, theme.RADIUS_SMALL + 1, theme.RADIUS_SMALL + 1)
    thin = max(2, 1 / unit)                         # a line of words is never thinner than a pixel
    for what, x, y, width, height in PICTURES.get(page, LIST_PAGE)[layout]:
        if what == 'list':
            block(x, y, width, height, p['list_ground'], p['border'])
            for row in range(int((height - 6) // 9)):
                top = y + 6 + row * 9
                block(x + 6, top, width * (0.42, 0.34, 0.46, 0.3)[row % 4], thin, p['list_text'], radius=unit)
                block(x + width * 0.66, top, width * 0.2, thin, p['list_dim'], radius=unit)
        elif what == 'key':
            block(x, y, width, height, p['key_face'], p['line_strong'])
            block(x + width * 0.25, y + height / 2 - thin / 2, width * 0.5, thin, p['key_ink'], radius=unit)
        elif what == 'box':
            block(x, y, width, height, p['field'], p['line_strong'])
            block(x + 5, y + 4, width * 0.4, thin, p['faint'], radius=unit)
        elif what == 'cover':
            block(x, y, width, height, theme.mix(p['background'], p['text'], 0.35))
            side = height * 0.36
            block(x + (width - side) / 2, y + (height - side) / 2, side, side, p['background'], radius=side * unit / 2)
        elif what == 'play':
            block(x, y, width, height, p['primary'], radius=height * unit / 2)
        elif what == 'line':
            block(x, y, width, max(height, thin), p['line_strong'], radius=unit)
            block(x, y, width * 0.4, max(height, thin), p['text'], radius=unit)
        elif what == 'name':
            block(x, y, width, max(height, thin), p['text'], radius=unit)
        else:
            block(x, y, width, height, p['primary'])


def small_picture(layout: str, page: str, ratio: float) -> QPixmap:
    """A layout as an icon of ``SMALL``, for a screen of this pixel ratio."""
    pixmap = QPixmap(SMALL * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_layout(painter, QRectF(0.5, 0.5, SMALL.width() - 1, SMALL.height() - 1), layout, page)
    painter.end()
    return pixmap


def small_icon(layout: str, page: str, ratio: float) -> QIcon:
    icon, pixmap = QIcon(), small_picture(layout, page, ratio)
    for mode in (QIcon.Mode.Normal, QIcon.Mode.Selected, QIcon.Mode.Active):     # (Qt would tint the one under the mouse)
        icon.addPixmap(pixmap, mode)
    return icon


class LayoutCard(PictureCard):
    """One layout: its picture, its name and a few words."""

    def __init__(self, layout: str, parent=None):
        super().__init__(texts.LAYOUT_CHOICES[layout], setup_texts.LAYOUT_NOTES[layout], parent)
        self.layout_key = layout

    def paint_picture(self, painter: QPainter, box: QRectF):
        paint_layout(painter, box, self.layout_key)


class LayoutCards(QWidget):
    """The layouts every page can have, beside each other."""
    chosen = Signal(str)            # by the person

    def __init__(self):
        super().__init__()
        self.group = QButtonGroup(self)
        self.cards: dict[str, LayoutCard] = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(GAP)
        for number, layout in enumerate(ALL_LAYOUTS):
            card = self.cards[layout] = LayoutCard(layout)
            self.group.addButton(card)
            grid.addWidget(card, number // COLUMNS, number % COLUMNS)
            grid.setColumnStretch(number % COLUMNS, 1)
        self.group.buttonClicked.connect(lambda card: self.chosen.emit(card.layout_key))
        theme.bind(self, self._new_look)

    def show_layout(self, layout: str | None):
        """Mark this one (None: none, the pages have different layouts)."""
        self.group.setExclusive(False)
        for key, card in self.cards.items():
            card.setChecked(key == layout)
        self.group.setExclusive(True)

    def _new_look(self):
        for card in self.cards.values():        # the pictures are painted, and another font may need more height
            card.updateGeometry()
            card.update()
