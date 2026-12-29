"""Settings → Button layout (v.8.16.0): a drop-down per page. The page itself follows at once (core/buttonlayout.py)."""
from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QComboBox

from core.settings import BUTTON_LAYOUT, BUTTON_LAYOUTS, LAYOUT_CLASSIC
from core.widgets import SettingGroup, SettingRow

from . import texts


class LayoutRows(QObject):
    """Fills ``group`` with a row per page of ``BUTTON_LAYOUTS``; the note under a page says what its choice does."""

    def __init__(self, group: SettingGroup, settings):
        super().__init__(group)
        self.settings = settings
        self.boxes: dict[str, QComboBox] = {}
        self.rows: dict[str, SettingRow] = {}
        for page, layouts in BUTTON_LAYOUTS.items():
            box = QComboBox()
            for layout in layouts:
                box.addItem(texts.LAYOUT_CHOICES[layout], layout)
            box.setAccessibleName(f'{texts.GROUP_LAYOUT}: {texts.LAYOUT_PAGES[page]}')
            self.boxes[page] = box
            self.rows[page] = group.add(SettingRow(texts.LAYOUT_PAGES[page], texts.LAYOUT_NOTES[LAYOUT_CLASSIC], box,
                                                   buddy=box))
        self.show_saved()
        for page, box in self.boxes.items():
            box.currentIndexChanged.connect(lambda _index, page=page: self._chosen(page))
        settings.on_change(self._changed)

    def _chosen(self, page: str):
        self.settings.update_section(BUTTON_LAYOUT, **{page: self.boxes[page].currentData()})

    def _changed(self, key: str):
        if key == BUTTON_LAYOUT:
            try:
                self.show_saved()
            except RuntimeError:                    # the window is gone
                pass

    def show_saved(self):
        saved = self.settings.section(BUTTON_LAYOUT)
        for page, box in self.boxes.items():
            box.setCurrentIndex(max(0, box.findData(saved.get(page))))      # Classic is every page's first
            self.rows[page].note_labels[0].setText(texts.LAYOUT_NOTES[box.currentData()])
