"""The small arrow behind the page's heading (v.8.43.0): a menu about what is open there, as the DJ set whose name the heading shows. A page offers it
with ``heading_menu(menu)``, which fills the menu, and only while one of its smaller pages (``underpages.py``) is shown. Nothing here knows a tool."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QLabel

from core.widgets import MenuButton

from . import texts

GAP, SIZE = 4, 30           # px behind the words, and the arrow's square to press


class HeadingMenu(QObject):
    def __init__(self, heading: QLabel, tabs):
        super().__init__(heading)
        self.heading, self.tabs, self.page = heading, tabs, None
        self.arrow = MenuButton('', 'icon', texts.HEADING_MENU, parent=heading)
        self.arrow.setFixedSize(SIZE, SIZE)
        self.arrow.menu.aboutToShow.connect(self._fill)
        self.arrow.hide()
        heading.installEventFilter(self)

    def look(self):
        """The heading has other words, or another page is open."""
        index = self.tabs.currentIndex()
        page = self.tabs.widget(index) if self.tabs.under.get(index) else None
        self.page = page if hasattr(page, 'heading_menu') else None
        self.arrow.setVisible(self.page is not None)
        self.place()

    def place(self):
        self.arrow.move(self.heading.sizeHint().width() + GAP, (self.heading.height() - SIZE) // 2 + 1)

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        if event.type() in (QEvent.Type.Resize, QEvent.Type.FontChange, QEvent.Type.StyleChange):
            QTimer.singleShot(0, self, self.place)
        return False

    def _fill(self):
        self.arrow.menu.clear()
        self.page.heading_menu(self.arrow.menu)
