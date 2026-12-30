"""Settings → Look → Button layout (v.8.16.0): one drop-down for all pages at once, and folded under it one per page (v.8.29.0). The pages themselves
follow at once (core/buttonlayout.py)."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSignalBlocker
from PySide6.QtWidgets import QComboBox

from core.settings import ALL_LAYOUTS, BUTTON_LAYOUT, BUTTON_LAYOUTS, LAYOUT_CLASSIC
from core.widgets import FoldRow, SettingGroup, SettingRow

from . import texts


class _Box(QComboBox):
    def wheelEvent(self, event):        # noqa: N802 (Qt's name)
        event.ignore()                  # scrolling through Settings must not change a page, let alone all of them


def everywhere(layout: str) -> dict[str, str]:
    """What each page gets when ``layout`` is chosen for all: Classic where it is not offered."""
    return {page: layout if layout in layouts else LAYOUT_CLASSIC for page, layouts in BUTTON_LAYOUTS.items()}


def note_of(page: str, layout: str) -> str:
    """What this layout does on this page."""
    return texts.LAYOUT_NOTES_OWN.get(f'{page}.{layout}') or texts.LAYOUT_NOTES[layout]


class LayoutRows(QObject):
    """Adds the row "Button layout" to ``group``, with a row under it for each page of ``BUTTON_LAYOUTS``; the note under each says what its
    choice does. The first one is empty ("Different") while the pages differ."""

    def __init__(self, group: SettingGroup, settings):
        super().__init__(group)
        self.settings = settings
        self.boxes: dict[str, QComboBox] = {}
        self.rows: dict[str, SettingRow] = {}
        self.all_box = _Box()
        for layout in ALL_LAYOUTS:
            self.all_box.addItem(texts.LAYOUT_CHOICES[layout], layout)
        self.all_box.setPlaceholderText(texts.LAYOUT_DIFFERENT)
        self.all_box.setAccessibleName(f'{texts.GROUP_LAYOUT}: {texts.LAYOUT_ALL}')
        self.all_box.setToolTip(texts.LAYOUT_ALL)
        self.all_row = group.add(FoldRow(texts.GROUP_LAYOUT, texts.LAYOUT_ALL_DIFFERENT, self.all_box))
        for page, layouts in BUTTON_LAYOUTS.items():
            box = _Box()
            for layout in layouts:
                box.addItem(texts.LAYOUT_CHOICES[layout], layout)
            box.setAccessibleName(f'{texts.GROUP_LAYOUT}: {texts.LAYOUT_PAGES[page]}')
            self.boxes[page] = box
            self.rows[page] = SettingRow(texts.LAYOUT_PAGES[page].replace('&', '&&'),           # (a single & marks a key)
                                         note_of(page, LAYOUT_CLASSIC), box, buddy=box, sub=True)
            self.all_row.body_layout.addWidget(self.rows[page])
        self.show_saved()
        for page, box in self.boxes.items():
            box.currentIndexChanged.connect(lambda _index, page=page: self._chosen(page))
        self.all_box.currentIndexChanged.connect(self._all_chosen)
        settings.on_change(self._changed)

    def _chosen(self, page: str):
        self.settings.update_section(BUTTON_LAYOUT, **{page: self.boxes[page].currentData()})

    def _all_chosen(self, index: int):
        if index >= 0:
            self.settings.update_section(BUTTON_LAYOUT, **everywhere(self.all_box.currentData()))

    def _changed(self, key: str):
        if key == BUTTON_LAYOUT:
            try:
                self.show_saved()
            except RuntimeError:                    # the window is gone
                pass

    def show_saved(self):
        saved = self.settings.section(BUTTON_LAYOUT)
        for page, box in self.boxes.items():
            with QSignalBlocker(box):                   # showing what is saved is not choosing it
                box.setCurrentIndex(max(0, box.findData(saved.get(page))))      # Classic is every page's first
            self.rows[page].note_labels[0].setText(note_of(page, box.currentData()))
        used = {page: box.currentData() for page, box in self.boxes.items()}
        same = next((layout for layout in ALL_LAYOUTS if everywhere(layout) == used), None)
        with QSignalBlocker(self.all_box):
            self.all_box.setCurrentIndex(self.all_box.findData(same) if same else -1)
        note = texts.LAYOUT_ALL_SAME if same else texts.LAYOUT_ALL_DIFFERENT
        without = [texts.LAYOUT_PAGES[page] for page, layouts in BUTTON_LAYOUTS.items() if same and same not in layouts]
        if without:
            note = texts.LAYOUT_ALL_WITHOUT.format(pages=', '.join(without))
        self.all_row.note_labels[0].setText(note)
