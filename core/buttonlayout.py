"""Button layouts of the list pages (v.8.16.0): the same buttons in one of four places, chosen per page in Settings.

- Classic: Add, Remove… over the list; what to do with the results, and the main button, under it.
- Top bar: everything in one bar over the list.
- Side column: a column beside the page, group under group, the main button at its bottom right. Classic shows while
  the window has no room for it.
- Minimal: only Add and the main button; the rest are lines of a "…" menu, and of the list's right-click menu.

A page makes its buttons, says which group each belongs to (``Groups``) and leaves placing them to ``ButtonLayout``.
Buttons are moved, never made twice, so what a page does with one (switch it off, hide it, give it other words) counts
in every layout. Buttons that only show when they are needed (Cancel) stand beside the main button in all of them.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (QAbstractButton, QBoxLayout, QComboBox, QFrame, QHBoxLayout, QMenu, QPushButton, QSizePolicy, QVBoxLayout,
                               QWidget)

from . import texts
from .flow import FlowRow
from .narrow import SCROLL_BAR, OneLine
from .settings import BUTTON_LAYOUT, BUTTON_LAYOUTS, LAYOUT_CLASSIC, LAYOUT_MINIMAL, LAYOUT_SIDE, LAYOUT_TOP
from .tour import Spot
from .widgets import MenuButton, SplitButton, divider, empty_layout, set_icon, set_stacked, set_words

PAGE_ROOM = 720             # px the page keeps beside the side column, about what it has in the smallest window; with less,
                            # Classic shows
COLUMN_MARGINS = (16, 8, 16, 12)
COLUMN_GAP = 6
STATUS_ROOM = 520           # px a status beside the lower buttons (``one_line``) gets before they keep their words


@dataclass
class Groups:
    """A page's buttons by what they are for, each group in its order."""
    add: list[QPushButton]                  # the first one is Minimal's "Add"
    edit: list[QPushButton]                 # change the list: Remove, Clear
    results: list[QPushButton]              # do something with what is there: Play, Open folder…
    own: list[QWidget]                      # the page's own quiet tools, also a drop-down with its name (``choices``)
    finish: list[QPushButton]               # the last one is the main button
    needed: list[QPushButton] = field(default_factory=list)     # those of ``finish`` that only show when needed (Cancel last)
    short: dict[QPushButton, str] = field(default_factory=dict)     # shorter words for a narrow Top bar
    plain: list[QPushButton] = field(default_factory=list)      # those of ``results`` whose icon says enough: in a
                                            # narrow Top bar they give up their words first
    choices: dict[QWidget, QComboBox] = field(default_factory=dict)     # those of ``own`` that hold a drop-down
    menus: dict[QPushButton, Callable[[], QMenu]] = field(default_factory=dict)    # buttons that open a menu made anew each
                                            # time: a submenu in Minimal (a ``MenuButton`` needs no entry)
    aside: list[QAbstractButton] = field(default_factory=list)  # beside the status in every layout, lines of the menu in Minimal
    narrow_top: list[list[QPushButton]] = field(default_factory=list)      # Classic, for a page with many buttons: what
    narrow_foot: list[list[QPushButton]] = field(default_factory=list)     # gives way in each row, first to last (``short``)
    fixed: list[QWidget] = field(default_factory=list)          # stand first in the row over the list in every layout: what
                                            # to make, not what to do (Download's format). Such a page has no Add button (its
                                            # links box is that), and in Classic its main button is in that row too
    help: list[QPushButton] = field(default_factory=list)       # quiet, before ``own``: explains the page. It gives up its words
                                            # first, and in a low Side column it stands over the list, so it never costs the column
    longest: str = ''                       # the main button's longest words: room is kept for them, so nothing jumps
                                            # when other songs are selected

    @property
    def main(self) -> QPushButton:
        return self.finish[-1]

    @property
    def main_words(self) -> QPushButton:
        """The part of the main button that has the words (a ``SplitButton`` has an arrow beside it)."""
        return self.main.main if isinstance(self.main, SplitButton) else self.main

    def all(self) -> list[QWidget]:
        return [*self.add, *self.edit, *self.results, *self.help, *self.own, *self.finish]


def put_away(widget: QWidget) -> bool:
    """Did the page itself hide this widget? (``isHidden`` also says yes for one that was only just moved.)"""
    return (widget.testAttribute(Qt.WidgetAttribute.WA_WState_ExplicitShowHide)
            and widget.testAttribute(Qt.WidgetAttribute.WA_WState_Hidden))


class ButtonLayout(QObject):
    """Places the buttons of ``page``. ``top`` is the empty row over the list, ``foot`` the one in ``foot_box`` (the
    bottom strip's layout) with ``status`` under it; ``across`` holds the page and gets the side column at its end.
    ``margins``: what the page leaves free left and right of ``top``; ``scrolls``: ``top`` is in a scroll area, whose bar may
    take some of it. ``one_line``: the status stands beside the lower buttons in every layout, as in Minimal. ``status_row``: the row in ``foot_box`` with the status and ``Groups.aside`` (else ``status`` itself)."""

    def __init__(self, page: QWidget, settings, key: str, groups: Groups, *, across: QHBoxLayout, top: FlowRow,
                 foot: FlowRow, foot_box: QVBoxLayout, status: QWidget, margins: int, scrolls: bool = False,
                 status_row: QHBoxLayout | None = None, one_line: bool = False):
        super().__init__(page)
        self.page, self.settings, self.key, self.groups = page, settings, key, groups
        self.top, self.foot, self.foot_box, self.status, self.margins = top, foot, foot_box, status, margins
        self.shown: str | None = None           # the layout in use (Classic too while Side column has no room)
        self._help_beside = False               # Side column: ``Groups.help`` is in the column (else over the list)
        self.scrolls, self.status_row, self.one_line = scrolls, status_row, one_line
        self.narrow: list[OneLine] = []         # words give way to icons before a row wraps
        self._short: dict[QPushButton, str] = {}        # ... or to shorter words first
        self._lines: list[QFrame] = []          # the thin lines between groups
        self._status_width = status.sizePolicy().horizontalPolicy()
        self.drawer = QWidget(page)             # Minimal keeps the buttons of the "…" menu here, out of sight
        self.drawer.setVisible(False)
        self.more = MenuButton('', None, texts.MORE_BUTTONS, parent=self.drawer)
        set_icon(self.more, 'more')
        self.more.menu.aboutToShow.connect(self._fill_more)
        self.column = QWidget(page)
        self.column.setVisible(False)
        beside = QHBoxLayout(self.column)
        beside.setContentsMargins(0, 0, 0, 0)
        beside.setSpacing(0)
        line = divider()
        line.setFixedSize(1, 16777215)
        line.setMinimumHeight(0)
        beside.addWidget(line)
        self._stack = QVBoxLayout()
        self._stack.setContentsMargins(*COLUMN_MARGINS)
        self._stack.setSpacing(COLUMN_GAP)
        beside.addLayout(self._stack)
        across.addWidget(self.column)
        page.installEventFilter(self)
        settings.on_change(self._setting_changed)
        self.arrange()
        self._order_tabs()

    # ----- which layout -----
    def wanted(self) -> str:
        """The layout chosen in Settings (Classic for one this page does not have)."""
        saved = self.settings.section(BUTTON_LAYOUT).get(self.key)
        return saved if saved in BUTTON_LAYOUTS[self.key] else LAYOUT_CLASSIC

    def _setting_changed(self, key: str):
        if key == BUTTON_LAYOUT:
            try:
                self.arrange()
            except RuntimeError:                # the window is gone
                pass

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            if self.wanted() == LAYOUT_SIDE:
                self.arrange()
        elif event.type() in (QEvent.Type.StyleChange, QEvent.Type.FontChange) and self.wanted() == LAYOUT_SIDE:
            QTimer.singleShot(0, self, self.arrange)        # other letters: measured once every button has them
        return False

    def _has_room(self, with_help: bool = False) -> bool:
        """Room for the side column? Counted with every button, also those hidden now: the page must not jump when
        Cancel appears."""
        counted = [button for button in self.groups.all() if with_help or button not in self.groups.help]
        hints = [button.sizeHint() for button in counted]
        left, above, right, below = COLUMN_MARGINS
        groups = len(self._column_groups(with_help))
        width = self._stack_width() + left + right + 1
        height = (sum(hint.height() for hint in hints) + above + below + (groups - 1)
                  + COLUMN_GAP * (len(hints) + groups - 2))
        return self.page.width() - width >= PAGE_ROOM and self.page.height() >= height

    def _spare(self) -> int:
        """How much wider the main button gets with its longest words: asked of the button itself. Widths of words alone are not
        enough: they round otherwise on a Mac (v.8.16.1), and a button with a short word ("Add") is wider than it needs."""
        main, longest = self.groups.main_words, self.groups.longest
        words = main.text()
        if not longest or words == longest:
            return 0
        now = main.sizeHint().width()
        main.setText(longest)
        most = main.sizeHint().width()
        main.setText(words)
        return max(0, most - now)

    def _stack_width(self) -> int:
        """The side column's width without its margins: the widest button, the main one with its longest words."""
        g = self.groups
        return max(max(b.sizeHint().width() for b in g.all() if b not in g.help), g.main.sizeHint().width() + self._spare())

    # ----- placing -----
    def arrange(self):
        """Put every button where the chosen layout wants it. Does nothing when they stand there already."""
        layout = self.wanted()
        if layout == LAYOUT_SIDE and not self._has_room():
            layout = LAYOUT_CLASSIC
        g = self.groups
        beside = layout == LAYOUT_SIDE and bool(g.help) and self._has_room(with_help=True) and all(
            button.sizeHint().width() <= self._stack_width() for button in g.help)
        if (layout, beside) == (self.shown, self._help_beside):
            return
        self._empty()
        self.shown, self._help_beside = layout, beside
        if layout == LAYOUT_CLASSIC and g.fixed:
            self.top.fill(g.fixed, g.finish)
            self.foot.fill(g.results, g.edit)
        elif layout == LAYOUT_CLASSIC:
            self.top.fill(self._with_lines([g.add, g.edit]), [*g.help, *g.own])
            self.foot.fill(g.results, g.finish)
            for row, steps, margins in ((self.top, [*([g.help] if g.help else []), *g.narrow_top], self._top_margins()),
                                         (self.foot, g.narrow_foot, self.margins + (STATUS_ROOM if self.one_line else 0))):
                if steps:
                    steps = [{button: g.short.get(button, '') for button in step} for step in steps]
                    self.narrow.append(OneLine(row, self.page, margins, steps))
        elif layout == LAYOUT_TOP:
            if g.fixed:                         # in a narrow window what to make is the first line, what to do the second
                left, right = g.fixed, [*self._with_lines([g.results, [*g.edit, *g.own]]), *g.finish]
            else:
                left, right = self._with_lines([g.add, g.edit, g.results]), [*g.help, *g.own, *g.finish]
            self.top.fill(left, right, together=g.needed[-1:])
            folder = {button: '' for button in g.add[1:]}
            quiet = [button for button in (*g.help, *g.edit, *g.own) if button not in g.choices]
            self._short = dict(g.short)
            alone = [button for button in g.results if not isinstance(button, MenuButton)]     # (its icon is only the ▾)
            steps = [dict.fromkeys(quiet, ''), dict.fromkeys(g.plain, ''), self._short, dict.fromkeys(alone, ''), folder]
            self.narrow.append(OneLine(self.top, self.page, self._top_margins(), [step for step in steps if step]))
        elif layout == LAYOUT_SIDE:
            self.top.fill(g.fixed, [] if beside else g.help)
            self._fill_column()
        else:
            beside_main = [*g.needed, g.main]
            self.top.fill(g.fixed or [g.add[0], self.more], [])
            self.foot.fill([], [self.more, *beside_main] if g.fixed else beside_main)
            for button in g.all():
                if button not in g.add[:1] and button not in beside_main:
                    button.setParent(self.drawer)
        # Minimal: the status and the main button share one line
        minimal = layout == LAYOUT_MINIMAL
        beside_status = minimal or self.one_line
        self.foot_box.setDirection(QBoxLayout.Direction.RightToLeft if beside_status else QBoxLayout.Direction.TopToBottom)
        for button in g.aside:
            if minimal:
                button.setParent(self.drawer)
            elif self.status_row.indexOf(button) < 0:
                self.status_row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        self.foot_box.setStretchFactor(self.status if self.status_row is None else self.status_row, 1 if beside_status else 0)
        policy = self.status.sizePolicy()       # as it is now: a label only says "higher when narrower" once it has words
        # Minimal: a long status wraps in the room left, the buttons keep theirs
        policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored if beside_status else self._status_width)
        self.status.setSizePolicy(policy)
        self.column.setVisible(layout == LAYOUT_SIDE)
        for widget in (*g.fixed, *g.all(), *g.aside, *self._lines, self.more):
            if not put_away(widget):            # moving a widget hides it: show it now, not one frame later
                widget.setVisible(True)
        self.fit()                              # only now: hidden buttons count as no width

    def arrange_again(self):
        """The main button got other longest words: the side column's width follows them."""
        if self.shown == LAYOUT_SIDE:
            self._empty()
            self.shown = None
        self.arrange()

    def _empty(self):
        """Take every button out of its place; they keep their parents until they get a new one."""
        for line in self.narrow:
            line.close()
        self.narrow = []
        self.top.fill([], [])
        self.foot.fill([], [])
        empty_layout(self._stack)
        for line in self._lines:
            line.setVisible(False)
            line.deleteLater()
        self._lines = []
        if self.shown == LAYOUT_SIDE:
            for button in self.groups.all():
                set_stacked(button, False)
        self.more.setParent(self.drawer)

    def _with_lines(self, groups: list[list[QPushButton]]) -> list[QWidget]:
        """The groups one after another with an upright line between them."""
        row: list[QWidget] = []
        for group in filter(None, groups):
            if row:
                self._lines.append(divider(vertical=True))
                row.append(self._lines[-1])
            row += group
        return row

    def _column_groups(self, with_help: bool = True) -> list[list[QPushButton]]:
        g = self.groups
        about = g.help if with_help else []
        groups = (g.results, g.edit, g.own, about, g.finish) if g.fixed else (g.add, g.edit, g.results, g.own, about, g.finish)
        return [group for group in groups if group]

    def _fill_column(self):
        groups = self._column_groups(self._help_beside)
        for number, group in enumerate(groups):
            if number == len(groups) - 1:
                self._stack.addStretch(1)       # the main button at the bottom, where it is in Classic
            elif number:
                self._lines.append(divider())
                self._stack.addWidget(self._lines[-1])
            for button in group:
                set_stacked(button, button is not self.groups.main)
                self._stack.addWidget(button)
        left, _above, right, _below = COLUMN_MARGINS
        self.column.setMinimumWidth(self._stack_width() + left + right + 1)     # the same for any selection

    def _order_tabs(self):
        """The Tab key goes through the buttons over the list, the page, then those under it: in every layout."""
        g, page = self.groups, self.page
        if g.fixed:                             # they were made in that order
            return
        own = {*g.all(), *g.aside, *g.choices.values(), self.more}
        body, widget = [], page.nextInFocusChain()
        while widget is not None and widget is not page:
            if (widget not in own and page.isAncestorOf(widget) and widget.window() is page.window()
                    and widget.focusPolicy() != Qt.FocusPolicy.NoFocus and widget.focusProxy() is None):
                body.append(widget)
            widget = widget.nextInFocusChain()
        order = [g.add[0], self.more, *g.add[1:], *g.edit, *g.help, *(g.choices.get(w, w) for w in g.own), *body, *g.results,
                 *g.finish, *g.aside]
        for before, after in zip(order, order[1:]):
            QWidget.setTabOrder(before, after)

    # ----- where a button is now (a guided tour points at it) -----
    def spots(self, *buttons: QWidget) -> list[Spot]:
        """Each button, or in Minimal the "…" that has it. Nothing for one the page has put away."""
        found = []
        for button in buttons:
            if put_away(button):
                continue
            if button.parent() is self.drawer:
                named = self.groups.choices.get(button, button)
                found.append(Spot(self.more, in_menu=named.accessibleName() or named.text().replace('&&', '&')))
            else:
                found.append(Spot(button))
        return found

    # ----- words -----
    def _top_margins(self) -> int:
        return self.margins + (SCROLL_BAR if self.scrolls else 0)

    def say(self, button: QPushButton, words: str, short: str | None = None, tip: str | None = None):
        """New words (shorter ones, another tooltip) for a button that may stand as an icon alone right now."""
        if short is not None:
            self.groups.short[button] = short
        line = next((line for line in self.narrow if button in line.words), None)
        if line is None:
            set_words(button, words)
            if tip is not None:
                button.setToolTip(tip)
        elif self.shown == LAYOUT_TOP:          # shorter words are a step of their own there, before the icon alone
            line.say(button, words, '', tip)
            if button in self._short:
                self._short[button] = self.groups.short[button]
        else:
            line.say(button, words, self.groups.short.get(button, ''), tip)

    def fit(self):
        """After buttons got other words, appeared or went: the rows look again what has room."""
        for line in self.narrow:
            if self.shown == LAYOUT_TOP or line.row is self.foot:      # the row with the main button
                line.row.spare = self._spare()
            line.fit()

    # ----- Minimal's menus -----
    def _fill_more(self):
        for old in self.more.menu.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly):
            old.deleteLater()
        self.more.menu.clear()
        self.add_lines(self.more.menu)

    def add_lines(self, menu: QMenu, without: tuple[QPushButton, ...] = ()):
        """Minimal: a line in ``menu`` for each button that is not on the page (nothing in the other layouts).
        ``without``: those the menu has already. A line does what its button does, and is off when the button is."""
        if self.shown != LAYOUT_MINIMAL:
            return
        *groups, finish = self._column_groups()
        for group in (*groups, [*finish, *self.groups.aside]):
            lines = [b for b in group if b.parent() is self.drawer and b not in without and not put_away(b)]
            if lines and not menu.isEmpty():
                menu.addSeparator()
            for button in lines:
                if button in self.groups.choices:
                    self._add_choice(menu, self.groups.choices[button])
                    continue
                if button in self.groups.menus or isinstance(button, MenuButton):
                    self._add_submenu(menu, button)
                    continue
                action = QAction(button.text().replace('&', '&&'), menu)
                action.setEnabled(button.isEnabled())
                action.setToolTip(button.toolTip())
                if button.isCheckable():
                    action.setCheckable(True)
                    action.setChecked(button.isChecked())
                action.triggered.connect(lambda _checked=False, b=button: b.click())
                menu.addAction(action)

    def _add_submenu(self, menu: QMenu, button: QPushButton):
        """A button that opens a menu: the same lines as a submenu."""
        lines = menu.addMenu(button.text().replace('&', '&&'))
        lines.setEnabled(button.isEnabled())
        lines.setToolTipsVisible(True)
        lines.menuAction().setToolTip(button.toolTip())
        if button in self.groups.menus:
            source = self.groups.menus[button]()
            source.setParent(lines, source.windowFlags())       # its lines live as long as this menu
        else:
            source = button.menu
        lines.addActions(source.actions())

    @staticmethod
    def _add_choice(menu: QMenu, box: QComboBox):
        """A drop-down as a submenu: its name, and a line per choice with a mark at the one in use."""
        choices = menu.addMenu(box.accessibleName().replace('&', '&&'))
        choices.setEnabled(box.isEnabled())
        choices.menuAction().setToolTip(box.toolTip())
        group = QActionGroup(choices)
        for index in range(box.count()):
            if not box.itemText(index):             # the line between two groups
                choices.addSeparator()
                continue
            action = QAction(box.itemText(index).replace('&', '&&'), group, checkable=True)
            action.setChecked(index == box.currentIndex())
            action.triggered.connect(lambda _checked=False, i=index: box.setCurrentIndex(i))
            choices.addAction(action)
