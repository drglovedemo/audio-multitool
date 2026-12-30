"""Settings → Look → Button layout (v.8.16.0): a card with a picture for each layout, for all pages at once,
and folded under them one row per page (v.8.30.0). The pages themselves
follow at once (core/buttonlayout.py)."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSignalBlocker, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QComboBox, QLabel

from core import theme
from core.settings import ALL_LAYOUTS, BUTTON_LAYOUT, BUTTON_LAYOUTS, LAYOUT_CLASSIC
from core.widgets import FoldRow, SettingGroup, SettingRow

from . import texts
from .layoutcards import SMALL, LayoutCards, small_icon, small_picture


def everywhere(layout: str) -> dict[str, str]:
    """What each page gets when ``layout`` is chosen for all: Classic where it is not offered."""
    return {page: layout if layout in layouts else LAYOUT_CLASSIC for page, layouts in BUTTON_LAYOUTS.items()}


def note_of(page: str, layout: str) -> str:
    """What this layout does on this page."""
    return texts.LAYOUT_NOTES_OWN.get(f'{page}.{layout}') or texts.LAYOUT_NOTES[layout]


class LayoutRows(QObject):
    """Adds the row "Button layout" to ``group``: a card with a picture for each layout, which gives it to every page, and folded
    under them a row for each page of ``BUTTON_LAYOUTS`` with a small picture of the layout it has. In its drop-down every layout
    has its picture too; the note under each says what its choice does."""

    def __init__(self, group: SettingGroup, settings):
        super().__init__(group)
        self.settings = settings
        self.same: str | None = None                # the layout all pages have (None: different ones)
        self.boxes: dict[str, QComboBox] = {}
        self.rows: dict[str, SettingRow] = {}
        self.pictures: dict[str, QLabel] = {}
        self.all_row = group.add(FoldRow(texts.GROUP_LAYOUT, texts.LAYOUT_ALL_DIFFERENT))
        self.cards = LayoutCards()
        self.cards.setMaximumWidth(800)             # as wide as the skins' cards
        self.cards.setCursor(Qt.CursorShape.ArrowCursor)
        self.all_row.add_below(self.cards)
        self.cards.chosen.connect(self.choose_all)
        for page, layouts in BUTTON_LAYOUTS.items():
            box = _Choice()
            for layout in layouts:
                box.addItem(texts.LAYOUT_CHOICES[layout], layout)
            box.setAccessibleName(f'{texts.GROUP_LAYOUT}: {texts.LAYOUT_PAGES[page]}')
            self.boxes[page] = box
            self.pictures[page] = picture = QLabel()
            picture.setFixedSize(SMALL)
            self.rows[page] = SettingRow(texts.LAYOUT_PAGES[page].replace('&', '&&'),           # (a single & marks a key)
                                         note_of(page, LAYOUT_CLASSIC), picture, box, buddy=box, sub=True)
            self.all_row.body_layout.addWidget(self.rows[page])
        self.show_saved()
        theme.bind(self.cards, self._draw)
        for page, box in self.boxes.items():
            box.currentIndexChanged.connect(lambda _index, page=page: self._chosen(page))
        settings.on_change(self._changed)

    def _chosen(self, page: str):
        self.settings.update_section(BUTTON_LAYOUT, **{page: self.boxes[page].currentData()})

    def choose_all(self, layout: str):
        """Every page gets this layout."""
        self.settings.update_section(BUTTON_LAYOUT, **everywhere(layout))

    def _changed(self, key: str):
        if key == BUTTON_LAYOUT:
            try:
                self.show_saved()
            except RuntimeError:                    # the window is gone
                pass

    def _draw(self):
        """The small pictures, in the colours of the skin in use."""
        ratio = self.cards.devicePixelRatioF()
        for page, box in self.boxes.items():
            for number in range(box.count()):
                box.setItemIcon(number, small_icon(box.itemData(number), page, ratio))
        self._show_pictures()

    def _show_pictures(self):
        ratio = self.cards.devicePixelRatioF()
        for page, picture in self.pictures.items():
            picture.setPixmap(small_picture(self.boxes[page].currentData(), page, ratio))

    def show_saved(self):
        saved = self.settings.section(BUTTON_LAYOUT)
        for page, box in self.boxes.items():
            with QSignalBlocker(box):                   # showing what is saved is not choosing it
                box.setCurrentIndex(max(0, box.findData(saved.get(page))))      # Classic is every page's first
            self.rows[page].note_labels[0].setText(note_of(page, box.currentData()))
        used = {page: box.currentData() for page, box in self.boxes.items()}
        self.same = same = next((layout for layout in ALL_LAYOUTS if everywhere(layout) == used), None)
        self.cards.show_layout(same)
        self._show_pictures()
        note = texts.LAYOUT_ALL_SAME if same else texts.LAYOUT_ALL_DIFFERENT
        without = [texts.LAYOUT_PAGES[page] for page, layouts in BUTTON_LAYOUTS.items() if same and same not in layouts]
        if without:
            note = texts.LAYOUT_ALL_WITHOUT.format(pages=', '.join(without))
        self.all_row.note_labels[0].setText(note)


class _Choice(QComboBox):
    """A drop-down whose pictures show in its open list only: the row has a picture of the chosen one beside it."""

    def __init__(self):
        super().__init__()
        self.setIconSize(QSize(0, 0))               # the box itself is as high as every other

    def showPopup(self):                            # noqa: N802 (Qt's name)
        self.view().setIconSize(SMALL)
        super().showPopup()

    def initStyleOption(self, option):              # noqa: N802
        super().initStyleOption(option)
        option.currentIcon = QIcon()
