"""The narrow side menu (v.8.25.0): the button beside the app's name, or Ctrl+Shift+B, leaves only the icons, and brings the names
back. The icons stay in their places; each one's tooltip says its name meanwhile. It is saved, so the app opens as it was left.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QSize
from PySide6.QtWidgets import QHBoxLayout, QWidget

from core import motion, settings, theme
from core.widgets import add_shortcut, button, glyph_icon, shortcut_text

from . import texts, titlebar

KEYS = 'Ctrl+Shift+B'
MARGIN = 12                                     # px beside the buttons
NARROW = 64                                     # px: the icons stay exactly where they are
NARROW_MAC, MARGIN_MAC = 80, 20                 # room for the three coloured window buttons above it
SIZE = 28                                       # px: the button


class SideMenu(QObject):
    """Changes ``window``'s sidebar. ``brand``: the row with the app's name, ``names``: what is in it besides the button."""

    def __init__(self, window, brand: QWidget, row: QHBoxLayout, names: list[QWidget]):
        super().__init__(window)
        self.window, self.row, self.names = window, row, names
        self.narrow = window.settings.get(settings.SIDE_MENU_NARROW) is True
        self.button = button('', self.toggle, 'icon')
        self.button.setFixedSize(SIZE, SIZE)
        self.button.setIconSize(QSize(18, 18))
        theme.bind(self.button, lambda: self.button.setIcon(
            glyph_icon('side_menu', theme.PALETTE['nav_quiet'], theme.PALETTE['nav_quiet'])))
        row.addWidget(self.button)
        brand.setFixedHeight(SIZE)              # the same with and without the name, so nothing below it moves
        add_shortcut(window, KEYS, self.toggle, what=texts.SIDE_MENU).setAutoRepeat(False)

    def toggle(self):
        self.narrow = not self.narrow
        self.window.settings.set(settings.SIDE_MENU_NARROW, self.narrow)
        with motion.blend(self.window.centralWidget()):     # the whole window goes over into its new form at once
            self.show()

    def show(self):
        """Put the sidebar in its present form (also after a page or the Player's panel was added to it)."""
        window, narrow = self.window, self.narrow
        text = texts.SIDE_MENU_WIDER if narrow else texts.SIDE_MENU_NARROWER
        self.button.setAccessibleName(text)
        self.button.setToolTip(f'{text} ({shortcut_text(KEYS)})')
        for widget in self.names:
            widget.setVisible(not narrow)
        margins = window.sidebar.layout().contentsMargins()
        side = MARGIN_MAC if narrow and titlebar.IS_MAC else MARGIN
        window.sidebar.layout().setContentsMargins(side, margins.top(), side, margins.bottom())
        self.row.setContentsMargins(0, 0, (self.width() - 2 * side - SIZE) // 2 if narrow else 0, 0)      # in the middle
        window.tabs.set_narrow(narrow)
        set_narrow = getattr(window.player_panel, 'set_narrow', None)
        if set_narrow is not None:
            set_narrow(narrow)
        window._fit_sidebar()

    def width(self) -> int:
        return NARROW_MAC if titlebar.IS_MAC else NARROW
