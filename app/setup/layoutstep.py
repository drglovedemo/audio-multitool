"""The setup's layout step (v.8.24.0): where the buttons stand, as small pictures. It changes the app
behind the window at once, through Settings' own control, so the two always agree."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from core.widgets import button, label

from ..layoutcards import LayoutCards
from . import texts


class LayoutStep(QWidget):
    def __init__(self, page, go_on):
        super().__init__()
        self.page = page                        # the Settings page, whose control does the work
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(label(texts.LAYOUT_TITLE, 'title'))
        column.addWidget(label(texts.LAYOUT_INTRO, 'dim', wrap=True))
        picker = LayoutCards()
        self.cards = picker.cards
        picker.show_layout(page.layout_rows.same)       # none is marked while the pages have different layouts (Run setup again)
        picker.chosen.connect(page.layout_rows.choose_all)
        column.addWidget(picker)
        column.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.continue_button = button(texts.BUTTON_CONTINUE, go_on, 'primary')
        buttons.addWidget(self.continue_button)
        column.addLayout(buttons)
