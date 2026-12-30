"""The setup's layout step (v.8.24.0): where the buttons stand, as four small pictures, and how high the rows of the Player's list
are. Both change the app behind the window at once, through Settings' own controls, so the two always agree."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from core.widgets import Segmented, SettingGroup, SettingRow, button, label

from .. import texts as app_texts
from ..layoutcards import LayoutCards
from . import texts


class LayoutStep(QWidget):
    def __init__(self, page, go_on):
        super().__init__()
        self.page = page                        # the Settings page, whose controls do the work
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
        player = SettingGroup('')
        player.heading.setVisible(False)
        self.rows = Segmented(list(app_texts.FOLDER_ROWS_CHOICES.items()), page.folder_rows.currentData())
        self.rows.setAccessibleName(app_texts.FOLDER_ROWS)
        self.rows.group.buttonClicked.connect(lambda _button: self._choose_rows(page, self.rows.value()))
        player.add(SettingRow(app_texts.FOLDER_ROWS, app_texts.FOLDER_ROWS_NOTE, self.rows))
        column.addWidget(player)
        column.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.continue_button = button(texts.BUTTON_CONTINUE, go_on, 'primary')
        buttons.addWidget(self.continue_button)
        column.addLayout(buttons)

    def _choose_rows(self, page, rows: str):
        self._choose(page.folder_rows, rows)
        page.choose_rows(rows)              # (the box says nothing when it had this one already)

    @staticmethod
    def _choose(box, value: str):
        box.setCurrentIndex(box.findData(value))
