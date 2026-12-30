"""The setup's layout step (v.8.24.0): where the buttons stand, as four small pictures, and how high the rows of the Player's list
are. Both change the app behind the window at once, through Settings' own controls, so the two always agree."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from core import theme
from core.picturecard import COLUMNS, GAP, PictureCard
from core.settings import ALL_LAYOUTS, LAYOUT_CLASSIC, LAYOUT_MINIMAL, LAYOUT_SIDE, LAYOUT_TOP
from core.widgets import Segmented, SettingGroup, SettingRow, button, label

from .. import texts as app_texts
from . import texts

# What each picture shows, in a page of 160 x 100: the list, the quiet buttons and the main button (x, y, width, height).
LISTS = {LAYOUT_CLASSIC: (10, 24, 140, 52), LAYOUT_TOP: (10, 24, 140, 66), LAYOUT_SIDE: (10, 10, 98, 80),
         LAYOUT_MINIMAL: (10, 24, 140, 52)}
KEYS = {LAYOUT_CLASSIC: ((10, 9, 26, 9), (40, 9, 26, 9), (70, 9, 20, 9), (10, 82, 26, 9), (40, 82, 26, 9)),
        LAYOUT_TOP: ((10, 9, 24, 9), (37, 9, 24, 9), (64, 9, 16, 9), (83, 9, 24, 9)),
        LAYOUT_SIDE: ((116, 10, 34, 9), (116, 22, 34, 9), (116, 38, 34, 9), (116, 50, 34, 9)),
        LAYOUT_MINIMAL: ((10, 9, 26, 9), (40, 9, 11, 9))}
MAIN = {LAYOUT_CLASSIC: (114, 82, 36, 9), LAYOUT_TOP: (114, 9, 36, 9), LAYOUT_SIDE: (116, 81, 34, 9),
        LAYOUT_MINIMAL: (114, 82, 36, 9)}


class LayoutCard(PictureCard):
    """One layout, drawn in the colours of the skin in use."""

    def __init__(self, layout: str, parent=None):
        super().__init__(app_texts.LAYOUT_CHOICES[layout], texts.LAYOUT_NOTES[layout], parent)
        self.layout_key = layout

    def paint_picture(self, painter: QPainter, box: QRectF):
        p, unit = theme.PALETTE, box.width() / 160
        corner = min(theme.RADIUS_SMALL, 4 * unit)

        def block(place, colour, edge=None, radius=corner):
            x, y, width, height = place
            painter.setPen(QPen(QColor(edge), 1) if edge else Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colour))
            painter.drawRoundedRect(QRectF(box.left() + x * unit, box.top() + y * unit, width * unit, height * unit),
                                    radius, radius)

        painter.setPen(QPen(QColor(p['line_strong']), 1))
        painter.setBrush(QColor(p['background']))
        painter.drawRoundedRect(box, theme.RADIUS_SMALL + 1, theme.RADIUS_SMALL + 1)
        left, top, width, height = LISTS[self.layout_key]
        block((left, top, width, height), p['list_ground'], p['border'])
        for row in range(int((height - 6) // 9)):
            y = top + 6 + row * 9
            block((left + 6, y, width * (0.42, 0.34, 0.46, 0.3)[row % 4], 2), p['list_text'], radius=unit)
            block((left + width * 0.66, y, width * 0.2, 2), p['list_dim'], radius=unit)
        for place in KEYS[self.layout_key]:
            block(place, p['key_face'], p['line_strong'])
            x, y, wide, high = place
            block((x + wide * 0.25, y + high / 2 - 1, wide * 0.5, 2), p['key_ink'], radius=unit)
        block(MAIN[self.layout_key], p['primary'])


class LayoutStep(QWidget):
    def __init__(self, page, go_on):
        super().__init__()
        self.page = page                        # the Settings page, whose controls do the work
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.LAYOUT_TITLE, 'title'))
        column.addWidget(label(texts.LAYOUT_INTRO, 'dim', wrap=True))
        self.group = QButtonGroup(self)
        self.cards: dict[str, LayoutCard] = {}
        cards = QWidget()
        grid = QGridLayout(cards)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(GAP)
        for number, layout in enumerate(ALL_LAYOUTS):
            card = self.cards[layout] = LayoutCard(layout)
            self.group.addButton(card)
            grid.addWidget(card, number // COLUMNS, number % COLUMNS)
            grid.setColumnStretch(number, 1)
        chosen = self.cards.get(page.layout_rows.all_box.currentData())
        if chosen is not None:                  # none is marked while the pages have different layouts (Run setup again)
            chosen.setChecked(True)
        self.group.buttonClicked.connect(lambda card: self._choose(page.layout_rows.all_box, card.layout_key))
        column.addWidget(cards)
        player = SettingGroup('')
        player.heading.setVisible(False)
        self.rows = Segmented(list(app_texts.FOLDER_ROWS_CHOICES.items()), page.folder_rows.currentData())
        self.rows.setAccessibleName(app_texts.FOLDER_ROWS)
        self.rows.group.buttonClicked.connect(lambda _button: self._choose(page.folder_rows, self.rows.value()))
        player.add(SettingRow(app_texts.FOLDER_ROWS, app_texts.FOLDER_ROWS_NOTE, self.rows))
        column.addWidget(player)
        column.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.continue_button = button(texts.BUTTON_CONTINUE, go_on, 'primary')
        buttons.addWidget(self.continue_button)
        column.addLayout(buttons)
        theme.bind(self, self._new_look)

    def _new_look(self):
        for card in self.cards.values():        # the pictures are painted, and another font may need more height
            card.updateGeometry()
            card.update()

    @staticmethod
    def _choose(box, value: str):
        box.setCurrentIndex(box.findData(value))
