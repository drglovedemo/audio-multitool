"""Smaller pages under a page in the sidebar (v.8.42.0): "DJ sets" under BPM & Key. The › beside the page's name unfolds them, as it opens the menu on
the Player's button; whether they are unfolded is remembered. A tool names them in ``ToolSpec.under`` and shows them itself: its page has
``show_under(key)`` ('' for the page itself) and says with its signal ``under_shown(key)`` (and ``shown_under()``) which one is shown now; ``under_title()``, if it
has that, names what is open there (a DJ set's name). Nothing here knows a tool."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QHBoxLayout, QPushButton

from core import motion, settings, theme
from core.widgets import MenuArrow, glyph_icon, tab_focus

from . import texts

INDENT = 26                     # px a smaller page stands further right than the others


@dataclass
class _Under:
    index: int                  # the page it belongs to
    key: str
    title: str
    button: QPushButton
    row: QHBoxLayout


class UnderPages(QObject):
    def __init__(self, tabs, saved):
        super().__init__(tabs)
        self.tabs, self.settings = tabs, saved
        self.rows: list[_Under] = []
        self.arrows: dict[int, MenuArrow] = {}
        self.ids: dict[int, str] = {}
        self.for_now: set[int] = set()          # unfolded only while a tour shows its example there; not remembered
        tabs.followers.append(self.set_narrow)

    def add(self, index: int, spec):
        """The rows under page ``index``, which was just added, and its ›."""
        item, tabs = self.tabs.buttons[index], self.tabs
        self.ids[index] = spec.id
        place = tabs.top.indexOf(item) + 1
        for number, page in enumerate(spec.under):
            button = QPushButton('  ' + page.title.replace('&', '&&'))
            button.setProperty('nav', True)
            button.setProperty('under', True)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAccessibleName(page.title)
            button.setToolTip(page.description)
            tab_focus(button)
            theme.bind(button, lambda button=button, icon=page.icon: button.setIcon(
                glyph_icon(icon, theme.icon_colour(icon, theme.PALETTE['nav_quiet']), theme.icon_colour(icon, theme.PALETTE['nav_ink']), 16)))
            button.pressed.connect(lambda key=page.key: self.open(index, key))
            button.installEventFilter(tabs)         # the marker follows it
            tabs.group.addButton(button)
            row = QHBoxLayout()
            row.setContentsMargins(INDENT, 0, 0, 0)
            row.addWidget(button)
            tabs.top.insertLayout(place + number, row)
            self.rows.append(_Under(index, page.key, page.title, button, row))
        inside = QHBoxLayout(item)
        inside.setContentsMargins(0, 0, 6, 0)
        arrow = MenuArrow(lambda: theme.PALETTE['nav_arrow' if item.isChecked() else 'nav_quiet'], item)
        item.toggled.connect(arrow.redraw)
        arrow.clicked.connect(lambda: self.fold(index, not self.is_open(index)))
        inside.addStretch()
        inside.addWidget(arrow)
        self.arrows[index] = arrow
        item.pressed.connect(lambda: self._ask(index, ''))      # (the press opened the page itself already)
        self._show(index)

    def listen(self, index: int, page):
        """The page was built: it says from now on which one it shows."""
        if index in self.arrows and hasattr(page, 'under_shown'):
            page.under_shown.connect(lambda key: self.shown(index, key, own=page.shown_under() == key))

    # ----- folded or not -----
    def is_open(self, index: int) -> bool:
        return index in self.for_now or self.ids[index] in (self.settings.get(settings.SIDE_MENU_OPEN) or [])

    def fold(self, index: int, open_: bool):
        self.for_now.discard(index)
        now = [each for each in self.settings.get(settings.SIDE_MENU_OPEN) or [] if each != self.ids[index]]
        self.settings.set(settings.SIDE_MENU_OPEN, [*now, self.ids[index]] if open_ else now)
        self._show(index)

    def _show(self, index: int):
        """With only the icons shown there is no ›: then they are always there."""
        open_, narrow, arrow = self.is_open(index), self.tabs.narrow, self.arrows[index]
        arrow.setVisible(not narrow)
        if arrow.is_open() != open_:
            arrow.set_open(open_)
        words = (texts.NAV_FOLD if open_ else texts.NAV_UNFOLD).format(title=self.tabs.titles[index])
        arrow.setToolTip(words)
        arrow.setAccessibleName(words)
        for under in self.rows:
            if under.index == index:
                was = under.button.isVisibleTo(under.button.parentWidget())
                under.button.setVisible(open_ or narrow)
                if not was and (open_ or narrow) and under.button.isVisible():
                    motion.fade_in(under.button)
        self.tabs.mark()

    def set_narrow(self, narrow: bool):
        for under in self.rows:
            under.row.setContentsMargins(0 if narrow else INDENT, 0, 0, 0)
            under.button.setText('' if narrow else '  ' + under.title.replace('&', '&&'))
        for index in self.arrows:
            self._show(index)

    # ----- which one is shown -----
    def open(self, index: int, key: str):
        """Its button was pressed."""
        self.tabs.setCurrentIndex(index)
        self._ask(index, key)

    def _ask(self, index: int, key: str):
        page = self.tabs.widget(index)
        if hasattr(page, 'show_under'):
            page.show_under(key)

    def shown(self, index: int, key: str, own: bool = True):
        """``own``: False while a tour shows its example in the page's place."""
        under = next((each for each in self.rows if each.index == index and each.key == key), None)
        name = getattr(self.tabs.widget(index), 'under_title', lambda: '')() if own else ''
        self.tabs.under[index] = (under.button, name or under.title) if under is not None else None
        if under is not None and not self.is_open(index):       # it is seen where one is
            if own:
                self.fold(index, True)
            else:
                self.for_now.add(index)
                self._show(index)
        elif under is None and index in self.for_now:
            self.for_now.discard(index)
            self._show(index)
        self.tabs.mark(slide=True)
