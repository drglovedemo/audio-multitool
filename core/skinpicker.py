"""The skin picker: a card per skin with a small drawing of the app in that skin's own colours, corners and fonts, its
name and a few words. Used by the setup window's look step and by Settings → Look → Skin. Choosing one saves it
(``skin``) and changes the whole app at once; there is no restart. Skins: ``core/skins``.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QWidget

from . import fonts, skins, texts, theme
from .picturecard import COLUMNS, GAP, PictureCard

SETTING = 'skin'
SHRINK = 0.45               # the pictures' corners against the real ones
TOOLS = ('downloader', 'library', 'converter', 'analyzer', 'player')    # the sidebar's icons, for their colours
OPEN = 1                    # the open page in the pictures


def paint_app(painter: QPainter, box: QRectF, skin: skins.Skin, mode: str) -> None:
    """A small app window in ``skin``: sidebar, title, two keys, a list with a chosen row, the main key, the strip."""
    p = skin.palette(mode)
    icons = skin.icon_colours(mode)
    unit = box.width() / 160
    corner = skin.radius * SHRINK * unit

    def block(x, y, w, h, colour, radius=0.0, edge=None):
        painter.setPen(QPen(QColor(edge), 1) if edge else Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        rect = QRectF(box.left() + x * unit, box.top() + y * unit, w * unit, h * unit)
        painter.drawRoundedRect(rect, min(radius, rect.height() / 2), min(radius, rect.height() / 2))

    painter.save()
    outline = QPainterPath()
    outline.addRoundedRect(box, theme.RADIUS_SMALL + 1, theme.RADIUS_SMALL + 1)
    painter.setClipPath(outline)
    painter.fillRect(box, QColor(p['background']))
    block(0, 0, 42, 100, p['nav_ground'])
    if skin.decorate is not None:
        painter.save()
        skin.decorate(painter, QRectF(box.left() + 42 * unit, box.top(), box.width() - 42 * unit, box.height()), p, mode)
        painter.restore()
    for number, tool in enumerate(TOOLS):
        top = 14 + number * 11
        is_open = number == OPEN
        if is_open:
            block(3, top - 2.5, 36, 9, p['nav_active'], corner, p['border'])
        block(6.5, top, 4, 4, icons.get(tool, p['nav_ink'] if is_open else p['nav_quiet']), skin.radius * 0.3 * unit)
        block(14, top + 1, (15, 19, 13, 16, 11)[number], 2, p['nav_ink'] if is_open else p['nav_text'], unit)
    block(48, 11, 34, 3.5, p['text'], unit)
    for left in (48, 72):
        block(left, 19, 21, 7.5, p['key_face'], corner, p['border'])
        block(left + 5, 22, 11, 1.8, p['key_ink'], unit)
    panel = skin.radius_panel * SHRINK * unit
    block(48, 31, 106, 41, p['list_ground'], panel, p['border'])
    for row in range(5):
        top = 33.5 + row * 7.6
        if row == 2:
            block(48.6, top - 1.4, 104.8, 7.2, p['selection'])
        elif row % 2:
            block(48.6, top - 1.4, 104.8, 7.2, p['stripe'])
        block(52, top + 1.2, (30, 24, 34, 20, 28)[row], 2, p['playing'] if row == 1 else p['list_text'], unit)
        block(96, top + 1.2, (18, 22, 16, 20, 14)[row], 2, p['list_dim'], unit)
        block(140, top + 1.2, 9, 2, p['list_dim'], unit)
    block(119, 77, 35, 8.5, p['primary'], corner)
    block(126, 80.4, 21, 1.8, p['on_primary'], unit)
    block(42, 91, 118, 9, p['vfd_glass'])
    block(47, 94.5, 30, 2, p['vfd_text'], unit)
    block(140, 94.5, 14, 2, p['vfd_dim'], unit)
    painter.restore()
    painter.setPen(QPen(QColor(theme.PALETTE['line_strong']), 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(outline)


class SkinCard(PictureCard):
    """One skin: the app in its own colours, and its name in its own letters."""

    def __init__(self, skin: skins.Skin, parent=None):
        super().__init__(texts.SKIN_NAMES[skin.key], texts.SKIN_NOTES[skin.key], parent)
        self.skin = skin

    def _name_font(self) -> QFont:
        name = QFont(self.skin.name_font or self.skin.ui)
        grid = self.skin.text_step * theme.FONT_SCALE       # pixel letters are only sharp in their own size
        name.setPointSizeF(grid or theme.app_font().pointSizeF())
        return name

    def paint_picture(self, painter: QPainter, box: QRectF):
        paint_app(painter, box, self.skin, theme.current())


class SkinPicker(QWidget):
    """The cards, four across. Tab reaches the chosen one, the arrow keys choose the next."""

    changed = Signal()          # another skin is on the app now

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.group = QButtonGroup(self)
        self.cards: dict[str, SkinCard] = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(GAP)
        for number, skin in enumerate(skins.available()):
            card = SkinCard(skin)
            self.group.addButton(card)
            self.cards[skin.key] = card
            grid.addWidget(card, number // COLUMNS, number % COLUMNS)
        for column in range(COLUMNS):
            grid.setColumnStretch(column, 1)
        self.group.buttonClicked.connect(lambda card: self.choose(card.skin.key))
        theme.bind(self, self.show_current)

    def showEvent(self, event):     # noqa: N802
        for card in self.cards.values():        # each name in its own letters; read only once the cards are looked at
            fonts.load_files(card.skin.font_files)
        super().showEvent(event)

    def show_current(self):
        """Mark the skin in use (also after it was changed somewhere else)."""
        card = self.cards.get(theme.skin().key)
        if card is not None:
            card.setChecked(True)
        for card in self.cards.values():
            card.updateGeometry()
            card.update()

    def choose(self, key: str):
        """Save the skin and put it on the whole app now."""
        if key == theme.skin().key:
            return
        self.settings.set(SETTING, key)
        theme.apply(self.settings.get('appearance') or 'system', skin=key)
        self.changed.emit()
