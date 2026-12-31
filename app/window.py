"""Main window: sidebar navigation, one page per tool, and a slim bottom bar with an Activity drawer."""
from __future__ import annotations

import importlib.util
import inspect
import sys
import threading
import traceback
from contextlib import nullcontext
from functools import partial
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QAccessible, QCursor, QFont, QFontMetrics, QGuiApplication
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMainWindow, QMenu,
                               QPlainTextEdit, QPushButton, QSplitter, QStackedWidget, QVBoxLayout, QWidget)

import core
from core import applog, language, links, media, motion, playlist, proc, programs, safety, settings, startlog, style, system, theme, unfold
from core.bus import Bus
from core.errors import MultitoolError, TooSlow
from core.jobs import JobManager
from core.theme import app_icon
from core.toolkit import Context
from core import texts as core_texts
from core.widgets import MenuArrow, add_menu_heading, add_shortcut, drop_menu, glyph_icon, label, opens_menu, page, tab_focus

from . import dialogbar, focus, keys_window, launch, lostsongs, placement, registry, texts, titlebar, tray
from .activity import ACTIVITY_KEYS, ActivityDrawer, BottomBar, LogView, MessagePopup
from .parts import ProblemBlock, ask as confirm, tell_error as error_box
from .settings_page import SettingsPage
from .sidemenu import SideMenu
from .headingmenu import HeadingMenu
from .underpages import UnderPages
from .setup import sources as setup_sources, texts as setup_texts
from .update import texts as update_texts


DEFAULT_SIZE = (1440, 900)
HANDLE = 8                      # px, the strip above Activity that can be dragged
SIDEBAR_WIDTH = 210             # px; a skin with wide letters may take more (Skin.sidebar_grows)
MINIMUM_SIZE = (960, 600)       # fits a 1366×768 screen with the taskbar and title bar
STAYS_MS = 1500                 # after a "no" to closing for a move: does a page save first, or does the app stay?
SETUP_AFTER_SHOW_MS = 250       # after a hidden start, when the language step opens once the window is shown (v.8.4.0)
CLOSE_WAIT_S = 15               # closing waits this long at most for the cancelled jobs to end, and
SWAP_WAIT_S = 45                # this long while a song is being replaced (an update's helper waits 60 s for the app to close)
SETTLED_MS = 700                # after the window is first shown: it has its real place on the screen (app/placement.py)
BUILD_AFTER_SONG_MS = 3000      # a start with songs builds the other pages after the first sound, or after this long


def default_size() -> tuple[int, int]:
    """1440×900, or less on a smaller screen: never larger than the screen space left for windows
    (minus room for the title bar and frame), never smaller than MINIMUM_SIZE."""
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return DEFAULT_SIZE
    free = screen.availableGeometry()
    return (max(MINIMUM_SIZE[0], min(DEFAULT_SIZE[0], free.width() - 16)),
            max(MINIMUM_SIZE[1], min(DEFAULT_SIZE[1], free.height() - 40)))


style.dress_dialog = dialogbar.dress       # every window that opens from the app gets the app's own title bar


class LogSink(QObject):
    """Thread-safe log: any thread may call write(); lines go to the log file and are shown on the GUI thread."""
    line = Signal(str)

    def write(self, text: str):
        applog.write(str(text))         # the file first: it also hears what comes after the window is gone
        self.show(text)

    def show(self, text: str):
        """Only the Log tab: a job's lines (``Job.log`` writes them into the file itself)."""
        self.line.emit(str(text))


class ToolError(QWidget):
    """Shown in place of a tool that failed to load. Other tools keep working. v.8.5.0: the error block with the
    technical details under it (monospace, selectable)."""

    def __init__(self, name: str, details: str, parent=None):
        super().__init__(parent)
        page(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 8, 28, 24)
        layout.setSpacing(16)
        layout.addWidget(ProblemBlock(texts.TOOL_LOAD_FAILED.format(name=name)))
        layout.addWidget(label(core_texts.DETAILS, 'heading'))
        text = QPlainTextEdit(details)
        text.setObjectName('Details')
        text.setAccessibleName(core_texts.DETAILS)
        text.setReadOnly(True)
        text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(text, 1)


class VersionFit(QObject):
    """The version on the Settings button never touches the button's name (v.8.4.0: "Configuración" is longer than
    "Settings", and a Mac's font is wider). With room it sits as before; short of room it moves closer to the button's
    edge; still short, it hides there and the button's tooltip adds it (it is also in the window title and in
    Settings → General → Updates). Measured with the open page's semi-bold, the button's border, padding and icon (theme.QSS)."""
    MARGINS = (12, 6, 3)            # px from the button's right edge: as before, then closer
    GAP = 6                         # px at least between the name and the version
    TEXT_START = 3 + 9 + 4          # the button's left border and padding, and the gap after its icon

    def __init__(self, button: QPushButton, version: QLabel, box: QHBoxLayout):
        super().__init__(button)
        self.button, self.version, self.box = button, version, box
        button.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.fit()
        return False

    def fit(self):
        font = QFont(self.button.font())
        font.setWeight(QFont.Weight.DemiBold)
        name_end = (self.TEXT_START + self.button.iconSize().width()
                    + QFontMetrics(font).horizontalAdvance(self.button.text()))
        width = self.version.sizeHint().width()
        margin = next((m for m in self.MARGINS if name_end + self.GAP <= self.button.width() - m - width), None)
        self.version.setVisible(margin is not None)
        self.box.setContentsMargins(0, 0, margin if margin is not None else self.MARGINS[0], 0)
        # the button's own tooltip (its shortcut) stays; only the version's line comes and goes
        lines = [line for line in self.button.toolTip().split('\n') if line and line != self.version.text()]
        self.button.setToolTip('\n'.join(lines + ([] if margin is not None else [self.version.text()])))


class Navigator(QObject):
    """Sidebar buttons + stacked pages. Offers the few QTabWidget-style calls the rest of the app uses."""
    changed = Signal(int)
    heading = Signal(str)                       # the open page has another heading now
    again = Signal(int)                         # the page that is already open was asked for once more (v.8.29.0)

    def __init__(self, stack: QStackedWidget, top: QVBoxLayout, bottom: QVBoxLayout):
        super().__init__()
        self.stack = stack
        self.top = top
        self.bottom = bottom
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[QPushButton] = []
        self.titles: list[str] = []
        self.narrow = False                     # only the icons show (app/sidemenu.py)
        self.menu_buttons: dict[int, MenuArrow] = {}
        self._menus: dict[int, object] = {}
        self.marker: QFrame | None = None       # the open page's tint and amber edge, behind the buttons
        self.marker_before: QFrame | None = None        # where it was, fading out, when the way is too far to slide
        self.blend_with: list[QWidget] = []     # change together with the page (the page title)
        self.under: dict[int, tuple[QPushButton, str] | None] = {}     # page -> (button, title) of the smaller page it shows (app/underpages.py)
        self.followers: list = []               # told when only the icons show, or the names again
        self.before_open = None                 # called with a page's index before it shows (builds a waiting page)

    def addTab(self, widget: QWidget, title: str, icon: str | None = None, bottom: bool = False,
               menu=None, menu_label: str = '') -> int:
        """``menu``: optional function giving the entries of a small ▾ menu at the right of the button,
        as (text, tooltip, what to do) tuples (nothing to do = greyed out). It is called each time the
        menu opens, so the list is always current. Choosing an entry opens the page first."""
        index = self.stack.addWidget(widget)
        item = QPushButton(self._shown_name(title))
        item.setProperty('nav', True)
        item.setCheckable(True)
        item.setCursor(Qt.CursorShape.PointingHandCursor)
        item.setAccessibleName(title)           # the shown text starts with spaces (they make room for the icon)
        tab_focus(item)
        if icon:
            theme.bind(item, lambda: item.setIcon(glyph_icon(icon, theme.icon_colour(icon, theme.PALETTE['nav_quiet']),
                                                             theme.icon_colour(icon, theme.PALETTE['nav_ink']))))
        # on the press, like a browser's tabs (v.8.14.0): a quick click whose release came beside the button was lost
        item.pressed.connect(lambda i=index: self.setCurrentIndex(i))
        item.installEventFilter(self)           # the marker follows its button when the sidebar moves things
        self.group.addButton(item)
        (self.bottom if bottom else self.top).addWidget(item)
        self.buttons.append(item)
        self.titles.append(title)
        if menu is not None:
            self._add_menu_button(item, index, title, menu, menu_label)
        if index == 0:
            item.setChecked(True)
        return index

    @staticmethod
    def _shown_name(title: str) -> str:
        return '  ' + title.replace('&', '&&')

    def set_narrow(self, narrow: bool):
        """Only the icons, or icons and names. Without its name a button says it in its tooltip's first line."""
        self.narrow = narrow
        for item, title in zip(self.buttons, self.titles):
            item.setText('' if narrow else self._shown_name(title))
            lines = [line for line in item.toolTip().split('\n') if line and line != title]
            item.setToolTip('\n'.join([title, *lines] if narrow else lines))
        for arrow in self.menu_buttons.values():
            arrow.setVisible(not narrow)
        for follow in self.followers:
            follow(narrow)

    def names_width(self) -> int:
        """The button width the longest page name needs in the open page's bolder letters."""
        font = theme.app_font()                 # the buttons' size is the body's (theme.QSS)
        font.setWeight(QFont.Weight.DemiBold)
        metrics = QFontMetrics(font)
        return max(VersionFit.TEXT_START + item.iconSize().width() + metrics.horizontalAdvance(self._shown_name(title)) + 2
                   for item, title in zip(self.buttons, self.titles))

    def _add_menu_button(self, item: QPushButton, index: int, title: str, menu, menu_label: str):
        inside = QHBoxLayout(item)
        inside.setContentsMargins(0, 0, 6, 0)
        # on the open page's own colour, a skin may need another one
        arrow = MenuArrow(lambda: theme.PALETTE['nav_arrow' if item.isChecked() else 'nav_quiet'], item)
        item.toggled.connect(arrow.redraw)
        arrow.setToolTip(menu_label or texts.NAV_MORE)
        arrow.setAccessibleName(texts.NAV_MORE_NAME.format(title=title, what=(menu_label or texts.NAV_MORE).lower()))
        opens_menu(arrow, lambda: self.show_menu(index))
        inside.addStretch()
        inside.addWidget(arrow)
        arrow.setVisible(not self.narrow)
        self.menu_buttons[index] = arrow
        self._menus[index] = menu
        item.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)       # a right-click too: narrow, there is no arrow
        item.customContextMenuRequested.connect(lambda _point: self.show_menu(index))

    def menu_entries(self, index: int) -> list[tuple]:
        return list(self._menus[index]())

    def show_menu(self, index: int):
        arrow = self.menu_buttons[index]
        popup = QMenu(arrow)
        popup.setToolTipsVisible(True)
        popup.aboutToHide.connect(popup.deleteLater)
        entries = self.menu_entries(index)
        if entries:                             # a small line that says what these are (v.8.30.0)
            add_menu_heading(popup, arrow.toolTip())
        for text, tip, action in entries:
            entry = popup.addAction(text.replace('&', '&&'))
            entry.setToolTip(tip)
            if action is None:
                entry.setEnabled(False)
            else:
                entry.triggered.connect(lambda _=False, do=action: self._open_menu_entry(index, do))
        if popup.isEmpty():
            popup.deleteLater()
            return
        below = self.buttons[index] if self.narrow else arrow
        arrow.follow(popup)
        drop_menu(popup, below)

    def _open_menu_entry(self, index, action):
        self.setCurrentIndex(index)
        action()

    def count(self) -> int:
        return self.stack.count()

    def widget(self, index: int) -> QWidget:
        return self.stack.widget(index)

    def tabText(self, index: int) -> str:
        return self.titles[index]

    def shown_title(self, index: int) -> str:
        """The heading over the page: that of the smaller page it shows, if it shows one."""
        under = self.under.get(index)
        return under[1] if under else self.titles[index]

    def marked(self, index: int | None = None) -> QPushButton | None:
        """The button of what is open: the page's, or that of the smaller page it shows while that can be seen."""
        index = self.currentIndex() if index is None else index
        if not 0 <= index < len(self.buttons):
            return None
        under = self.under.get(index)
        return under[0] if under and under[0].isVisibleTo(under[0].parentWidget()) else self.buttons[index]

    def mark(self, slide: bool = False):
        """A page shows another of its smaller pages, or they were folded away."""
        button = self.marked()
        if button is not None:
            button.setChecked(True)
            self.place_marker(slide=slide and self.stack.isVisible())
            self.heading.emit(self.shown_title(self.currentIndex()))

    def setTabToolTip(self, index: int, text: str):
        self.buttons[index].setToolTip(f'{self.titles[index]}\n{text}' if self.narrow else text)

    def currentIndex(self) -> int:
        return self.stack.currentIndex()

    def currentWidget(self) -> QWidget:
        return self.stack.currentWidget()

    def setCurrentIndex(self, index: int):
        if 0 <= index < self.count():
            if self.before_open is not None:
                self.before_open(index)
            switched = index != self.stack.currentIndex()
            moves = switched and self.stack.isVisible()     # nothing moves while the window is being built
            # the old page goes over straight into the new one (v.8.13.1)
            with motion.blend(self.stack, also=self.blend_with) if moves else nullcontext():
                self.stack.setCurrentIndex(index)
                self.marked(index).setChecked(True)
                self.clear_stale_hover()
                self.changed.emit(index)
            self.place_marker(slide=moves)
            if not switched:
                self.again.emit(index)

    def clear_stale_hover(self):
        """A button the mouse is no longer on must not keep its grey hover look (v.8.5.2): when the page changes fast,
        Windows can drop the "mouse left" message, so Qt still thinks the mouse is on that button. Each button the cursor
        is really not over gets the missed leave event now, which also stops its fade."""
        cursor = QCursor.pos()
        for button in self.group.buttons():        # (the smaller pages' too)
            if button.underMouse() and not button.rect().contains(button.mapFromGlobal(cursor)):
                button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
                QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
                button.update()

    # ----- the open page's marker (redesign step 6): slides to the page chosen in 200 ms, or fades over (v.8.27.0) -----
    def place_marker(self, slide: bool = False):
        button = self.marked()
        side = button.parentWidget() if button is not None else None
        if side is None:
            return
        if self.marker is None or self.marker.parentWidget() is not side:
            self.marker = NavMarker(side)
        marker = self.marker
        marker.setVisible(button.isVisibleTo(side))
        marker.lower()                              # under the buttons: the checked one stays see-through

        def target() -> QRect:
            return QRect(button.mapTo(side, QPoint(0, 0)), button.size())
        start = marker.geometry()
        if self.marker_before is not None:          # a fade that was still on its way: it is over
            self.marker_before.setVisible(False)
            marker.setGraphicsEffect(None)
        if not slide or not marker.isVisible() or start.isEmpty():
            motion.stop(marker, 'slide')
            marker.setGeometry(target())
            return
        if self._empty_between(start, target()):
            self._fade_marker(start, target())
            return

        def step(value):
            end = target()
            top = round(start.y() + (end.y() - start.y()) * value)
            height = round(start.height() + (end.height() - start.height()) * value)
            marker.setGeometry(end.x(), top, end.width(), height)
        motion.tween(marker, 'slide', 0.0, 1.0, step, duration=motion.NORMAL)

    def _empty_between(self, start: QRect, end: QRect) -> bool:
        """Is there an empty stretch on the way (between the tools and Settings)? Sliding through it looks like a jump."""
        side, low, high = self.marker.parentWidget(), min(start.top(), end.top()), max(start.top(), end.top())
        tops = sorted({low, high, *(top for button in self.buttons if button.isVisibleTo(side)
                                    and low < (top := button.mapTo(side, QPoint(0, 0)).y()) < high)})
        return any(below - above > 2 * end.height() for above, below in zip(tops, tops[1:]))

    def _fade_marker(self, start: QRect, end: QRect):
        """The marker goes out where it was while it comes up in its new place."""
        marker, side = self.marker, self.marker.parentWidget()
        if self.marker_before is None or self.marker_before.parentWidget() is not side:
            self.marker_before = NavMarker(side)
        before = self.marker_before
        before.setGeometry(start)
        marker.setGeometry(end)
        fades = []
        for widget in (before, marker):
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
            fades.append(effect)
        fades[0].setOpacity(1.0)
        fades[1].setOpacity(0.0)
        before.setVisible(True)
        before.lower()

        def step(value: float):
            fades[0].setOpacity(1.0 - value)
            fades[1].setOpacity(value)

        def done():
            before.setVisible(False)
            marker.setGraphicsEffect(None)
            self.place_marker()                     # (the sidebar may have moved its buttons meanwhile)
        motion.tween(marker, 'slide', 0.0, 1.0, step, duration=motion.NORMAL, done=done)

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide) and \
                obj is self.marked() and \
                (self.marker is None or motion.running(self.marker, 'slide') is None):
            self.place_marker()
        return False

    def setCurrentWidget(self, widget: QWidget):
        self.setCurrentIndex(self.stack.indexOf(widget))


class NavMarker(QFrame):
    """The open page's marker in the sidebar (v.8.5.0): a raised panel with an outline behind the button. (The small
    teal light on its right was removed in v.8.5.4: it clashed with the version number.)"""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName('NavMarker')
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


def guided_tours(window):
    """The guided tours (``app/tour``), or None in a copy of the app without that folder: then no button offers one."""
    if importlib.util.find_spec('app.tour') is None:
        return None
    from .tour.tours import Tours
    return Tours(window)


class MainWindow(QMainWindow):
    programs_checked = Signal(object)       # the start-up program check's answer: the missing programs (None: failed)
    programs_tried = Signal(object, object)     # programs that started: {name: version}; the ones that did not: [name]
    settings_not_saved = Signal(str)        # saving settings.json keeps failing (any thread): the reason
    songs_lost = Signal(object)             # lostsongs.find()'s answer, when there is anything to say
    _sound_started = Signal()               # startlog's first sound (any thread): build the waiting pages

    def __init__(self, lazy: bool = False, first: str | None = None):
        """``lazy`` (v.8.6.2, only ``app.main``): only the page shown first is built now (``first``, a tool id; else
        the page open last time, ``app/placement.py``, or the first in the sidebar); the others wait as empty pages until
        ``build_rest()`` builds them one per turn of the event loop, or until they are needed. Without it (tests,
        screenshots) every page is built at once."""
        super().__init__()
        self.setWindowTitle(f'Audio Multitool {core.shown_version()}')
        if not system.IS_MAC:           # (there it is the app's: core.theme.window_icon)
            theme.bind(self, lambda: self.setWindowIcon(app_icon()))   # in the skin's colours
        self.setMinimumSize(*MINIMUM_SIZE)
        self.resize(*default_size())
        self.setAcceptDrops(True)

        self.sink = LogSink()
        self.log_view = LogView()
        self.sink.line.connect(self.log_view.append_line)
        safety.set_log(self.sink.write)
        self.settings = settings.current()
        self.settings_not_saved.connect(self.tell_settings_not_saved)
        self.settings.save_failed = self._settings_failed
        self.bus = Bus()
        self.jobs = JobManager(log=self.sink.show)
        self.ctx = Context(settings=self.settings, jobs=self.jobs, bus=self.bus, log=self.sink.write,
                           guard=safety.current_guard)
        self.built_language = language.current()        # what its words are in until a restart
        self.ctx.tours = guided_tours(self)             # before the pages: they make their buttons for it
        self.tool_widgets: dict[str, QWidget] = {}     # the pages built so far
        self._specs: list = []                          # the tools that were found, in the sidebar's order
        self._waiting: dict[str, tuple] = {}            # tool id → (spec, empty page in its place)
        # Only the real start opens on the page of last time (not the tests and pictures); never Settings, which starts
        # every program to ask for its version when it is shown
        self._lazy, self._first = lazy, first or (placement.last_page(self.settings) if lazy else None)
        self._last_tool: str | None = None
        self.player_panel = None
        self._warmed_up = False             # warm_up() done (V6.05)
        self.listener = None                # app.main's single.Incoming: it stops listening before Restart now
        self._language_when_shown = False   # a hidden start: ask for the language once the window shows (v.8.4.0)
        self._lost_when_shown: list | None = None       # the same for songs that are not in their place (v.8.10.0)

        central = QWidget()
        page(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ----- sidebar -----
        self.sidebar = sidebar = QFrame()
        sidebar.setObjectName('Sidebar')
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(12, titlebar.SIDEBAR_TOP, 12, 14)
        side.setSpacing(4)
        brand_area = QWidget()                  # the app's name: also a spot to drag the window by (v.8.3.0)
        brand = QHBoxLayout(brand_area)
        brand.setContentsMargins(0, 0, 0, 0)
        logo = QLabel()
        theme.bind(logo, lambda: logo.setPixmap(app_icon().pixmap(26, 26)))
        brand.addWidget(logo)
        name = label('Audio Multitool', 'brand')
        brand.addWidget(name)
        brand.addStretch()
        self.side_menu = SideMenu(self, brand_area, brand, [logo, name])
        side.addWidget(brand_area)
        side.addSpacing(16)                     # (18 below the 26 px logo: the row is as high as its button)
        top_nav, bottom_nav = QVBoxLayout(), QVBoxLayout()
        top_nav.setSpacing(2)
        bottom_nav.setSpacing(2)
        side.addLayout(top_nav)
        side.addStretch()
        side.addLayout(bottom_nav)
        root.addWidget(sidebar)

        # ----- content -----
        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        self.title_bar = titlebar.TitleBar(self, self.close_from_title_bar)
        content.addWidget(self.title_bar)
        header = QHBoxLayout()
        header.setContentsMargins(28, titlebar.HEADER_TOP, 28, 4)
        self.page_title = label('', 'title')
        header.addWidget(self.page_title, 1)    # as wide as the page: it keeps its size when the words change
        content.addLayout(header)
        self.stack = QStackedWidget()
        self.stack.setObjectName('Pages')
        # The page and Activity share the height through a splitter: drag the line between them (UX-11).
        self.split = QSplitter(Qt.Orientation.Vertical)
        self.split.setHandleWidth(HANDLE)
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(self.stack)
        content.addWidget(self.split, 1)
        self.drawer = ActivityDrawer(self.jobs, self.log_view, open_settings=lambda: self.show_tool('settings'))
        self.drawer.setVisible(False)
        self._focus_before_drawer = None        # where the focus was when Activity opened (keyboard users only)
        add_shortcut(self.drawer, 'Escape', self.toggle_drawer, what=texts.CLOSE_ACTIVITY).setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.split.addWidget(self.drawer)
        self.split.setStretchFactor(0, 1)
        self._drawer_sized = False
        self._drawer_open = False
        self._drawer_height = ActivityDrawer.HEIGHT
        self.split.splitterMoved.connect(self._drawer_dragged)
        self.bottom_bar = BottomBar(self.jobs)
        self.bottom_bar.toggle.connect(self.toggle_drawer)
        self.bottom_bar.message_clicked.connect(self.show_message_in_activity)
        content.addWidget(self.bottom_bar)
        self._content = content
        root.addLayout(content, 1)
        self.setCentralWidget(central)
        titlebar.install(self, self.title_bar, (brand_area,))
        self.placement = placement.Placement(self, self.settings, MINIMUM_SIZE)
        self.placement.restore()
        # Settings → Look → Status bar (redesign step 4): while it is off, new messages pop up in the corner instead.
        self.popup = MessagePopup(central)
        self.popup.activity.connect(self.open_drawer)
        self.bottom_bar.announced.connect(self._pop_up_message)
        self._popped_note = ''

        self.tabs = Navigator(self.stack, top_nav, bottom_nav)
        self.tabs.blend_with = [self.page_title]
        self.tabs.changed.connect(lambda i: self.page_title.setText(self.tabs.shown_title(i)))
        self.tabs.heading.connect(self.page_title.setText)
        self.heading_menu = HeadingMenu(self.page_title, self.tabs)
        for changed in (self.tabs.changed, self.tabs.heading):
            changed.connect(lambda _what: self.heading_menu.look())
        self.under_pages = UnderPages(self.tabs, self.settings)
        self.tabs.changed.connect(self._note_tool)
        startlog.note('window frame')
        self.tabs.before_open = self._build_at
        self.tabs.again.connect(self._page_again)
        self.load_tools()
        startlog.note('tools loaded')
        # Settings waits too in a lazy start (v.8.13.4): nobody sees it yet, and it is the biggest page (``settings_page``)
        self._settings_page: SettingsPage | None = None
        self._settings_empty = QWidget(self.stack)
        page(self._settings_empty)
        self._updates_wanted = False            # start_updates() came before the page
        settings_index = self.tabs.addTab(self._settings_empty, texts.SETTINGS, 'settings', bottom=True)
        settings_button = self.tabs.buttons[settings_index]
        version = label(core.shown_version(), 'version')
        version.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        def version_look(is_open):              # on the open page's own colour, a skin may need another one
            version.setProperty('open', is_open)
            version.style().unpolish(version)
            version.style().polish(version)
        settings_button.toggled.connect(version_look)
        version_box = QHBoxLayout(settings_button)
        version_box.setContentsMargins(0, 0, 12, 0)
        version_box.addStretch()
        version_box.addWidget(version)
        self.version_fit = VersionFit(settings_button, version, version_box)
        self.side_menu.show()
        theme.bind(self.sidebar, self._fit_sidebar)
        first = self.tool_widgets.get(self._first) if self._first else None
        self.tabs.setCurrentIndex(self.stack.indexOf(first) if first is not None else 0)
        self._add_shortcuts()
        self.bus.show_tool.connect(self.show_tool)
        if 'player' in self.tool_widgets:
            self._connect_player()
        self._sound_started.connect(lambda: QTimer.singleShot(0, self.build_rest))
        self.bus.receiver = self.route_files
        self.bus.offers = self.takes_files
        self.bus.play.connect(self.route_play)
        self.bus.play_set.connect(self.route_set)
        self.bus.hush.connect(lambda: self._to_player('hush'))
        # The programs are looked for on a thread (v.8.6.1): on the window's thread the search waited for the songs'
        # tag reading started with the app and froze the window for 100-300 ms. The settings note follows "Ready".
        self._programs_missing: list | None = None      # the start-up check's answer, once it came
        self._setup_when_checked = False                # offer_setup_when_checked() came before the answer
        self.programs_checked.connect(self._programs_known)
        QTimer.singleShot(200, self.check_programs_in_background)
        self.programs_tried.connect(self._programs_started)
        self.ctx.update_program = lambda *args, **more: self.settings_page.installs.update(*args, **more)
        self.update_question = None
        self.move_strip = None                  # a line about the app's own place (app/moving/panel.py)
        self._setup_goes_on = None              # setup was open when the app moved: it goes on in this copy (``moving.note.Note``)
        self.restart_strip = None               # the same question for an update made ready in the background
        self.bottom_bar.note_clicked.connect(self.show_updates)
        QTimer.singleShot(1500, self.sweep_temp_folders)
        self.songs_lost.connect(self.tell_lost_songs)
        # Tray icon (V7.05): while "Close button keeps the app running in the tray" is on, or after a hidden start.
        self.tray = None
        self._started_hidden = False
        self._quitting = False
        self._again = None                      # what was being done when a page asked to save first: see close_again
        self.ctx.settings.on_change(lambda key: self.update_tray() if key == tray.SETTING else None)
        self.update_tray()
        self.ctx.settings.on_change(lambda key: self.apply_status_bar() if key == settings.STATUS_BAR else None)
        self.apply_status_bar()
        if not lazy:
            self._build_settings()
        # Without this Qt gives the opening focus to the first button it finds (Activity), whose keyboard ring would
        # show before anyone touched the keyboard. The first Tab press then starts from the top of the window.
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    # ----- tools -----
    def load_tools(self):
        for loaded in registry.discover():
            if loaded.spec is None:
                self.tabs.addTab(ToolError(loaded.name, loaded.error, self.stack), loaded.name, 'warning')
                self.sink.write(f'Tool {loaded.name} failed to load:\n{loaded.error}')
                continue
            spec = loaded.spec
            self._specs.append(spec)
            name = texts.TOOL_NAMES.get(spec.id, spec.title)     # in the language in use (v.8.4.0)
            if self._lazy and self._waiting_allowed(spec.id):
                empty = QWidget(self.stack)                 # its page (and its code) comes later (v.8.6.2)
                page(empty)
                self._waiting[spec.id] = (spec, empty)
                index = self.tabs.addTab(empty, name, spec.id)
                if spec.under:
                    self.under_pages.add(index, spec)
            else:
                widget = self._make_tool(spec)
                index = self.tabs.addTab(widget, name, spec.id)
                if spec.under:
                    self.under_pages.add(index, spec)
                self._add_menu(index, widget)
            if spec.description:
                self.tabs.setTabToolTip(index, spec.description)

    def _fit_sidebar(self):
        """The usual width; as wide as the longest page name in a skin with wide letters (Tracker 87 in Spanish); only the icons
        while the side menu is narrow."""
        if self.side_menu.narrow:
            self.sidebar.setFixedWidth(self.side_menu.width())
            return
        margins = self.sidebar.layout().contentsMargins()
        needed = self.tabs.names_width() + margins.left() + margins.right() if theme.skin().sidebar_grows else 0
        self.sidebar.setFixedWidth(max(SIDEBAR_WIDTH, needed))

    def _waiting_allowed(self, tool_id: str) -> bool:
        """In a lazy start, every page waits but the one shown first (``first``, else the first tool found)."""
        if self._first:
            return tool_id != self._first
        return bool(self.tool_widgets or self._waiting)

    def _tool_error(self, spec, details: str) -> QWidget:
        self.sink.write(f'Tool {spec.title} failed to start:\n{details}')
        widget = ToolError(spec.title, details, self.stack)
        widget.setProperty('tool_id', spec.id)
        self.tool_widgets[spec.id] = widget
        return widget

    def _make_tool(self, spec) -> QWidget:
        """Load a tool's code and build its page; a tool that fails shows the error page in its place."""
        try:
            widget = self._build_page(registry.widget_class(spec))
        except Exception:
            return self._tool_error(spec, traceback.format_exc())
        widget.setProperty('tool_id', spec.id)
        self.tool_widgets[spec.id] = widget
        startlog.note(f'{spec.title} page')
        return widget

    def _add_menu(self, index: int, widget: QWidget):
        self.under_pages.listen(index, widget)
        menu = self._sidebar_menu_of(widget)
        if menu is not None:
            self.tabs._add_menu_button(self.tabs.buttons[index], index, self.tabs.titles[index], menu,
                                       getattr(widget, 'sidebar_menu_label', ''))

    def tool_widget(self, tool_id: str) -> QWidget | None:
        """A tool's page, built now if it was still waiting (v.8.6.2). None for a tool that is not there."""
        if tool_id in self._waiting:
            self._build_waiting(tool_id)
        return self.tool_widgets.get(tool_id)

    def tool_specs(self) -> list:
        """What every tool says about itself (``ToolSpec``), in the sidebar's order."""
        return list(self._specs)

    def tool_page(self, tool_id: str) -> QWidget | None:
        """A tool's page, but None when it failed to load and only its error shows."""
        widget = self.tool_widget(tool_id)
        return None if isinstance(widget, ToolError) else widget

    def _build_at(self, index: int):
        """The Navigator is about to show page ``index``: build it first if it is still waiting."""
        if self._settings_page is None and self.stack.indexOf(self._settings_empty) == index:
            self._build_settings()
            return
        for tool_id, (_spec, empty) in list(self._waiting.items()):
            if self.stack.indexOf(empty) == index:
                self._build_waiting(tool_id)
                return

    def _build_waiting(self, tool_id: str):
        """Put the real page where its empty one waited: same place in the stack, same sidebar button."""
        spec, empty = self._waiting.pop(tool_id)
        index = self.stack.indexOf(empty)
        widget = self._make_tool(spec)
        self._put_in_place(empty, widget)
        self._add_menu(index, widget)
        if tool_id == 'player':
            self._connect_player()
        ready = getattr(widget, 'warm_up', None)
        if self._warmed_up and ready is not None:
            try:
                ready()
            except Exception:
                self.sink.write(f'{tool_id} could not get ready early:\n{traceback.format_exc()}')

    def _put_in_place(self, empty: QWidget, widget: QWidget):
        """The real page takes the place of its empty one in the stack."""
        current = self.stack.currentWidget() is empty
        self.stack.insertWidget(self.stack.indexOf(empty), widget)
        if current:
            self.stack.setCurrentWidget(widget)
        self.stack.removeWidget(empty)
        empty.deleteLater()

    @property
    def settings_page(self) -> SettingsPage:
        """The Settings page, with the program installs and the self-update it holds; built now if it was still
        waiting (v.8.13.4)."""
        if self._settings_page is None:
            self._build_settings()
        return self._settings_page

    def _build_settings(self):
        """Build the Settings page in its place and connect what it holds to the window."""
        self._settings_page = made = self._build_page(SettingsPage)
        startlog.note('Settings page')
        self._put_in_place(self._settings_empty, made)
        made.installs.changed.connect(self.check_programs)
        made.restart_wanted.connect(self.restart_app)
        made.shortcuts_wanted.connect(self.show_shortcuts)
        # Self-update (V7.45): its note in the bottom bar, the restart question, and closing for the restart.
        made.updates.note_changed.connect(self.show_update_note)
        made.updates.ready.connect(self.ask_restart_for_update)
        made.updates.ready_quietly.connect(self.show_restart_strip)
        made.updates.restart_wanted.connect(self.restart_for_update)
        # The app moves itself to Programs (app/moving, v.8.42.0)
        made.mover.close_wanted.connect(self.restart_for_move, Qt.ConnectionType.QueuedConnection)
        made.mover.said.connect(self.bottom_bar.show_message)
        made.mover.tell.connect(self._tell_of_move)
        made.mover.failed.connect(self._move_failed)
        self.show_update_note()
        if self._updates_wanted:
            self._updates_wanted = False
            made.updates.startup()
            made.mover.startup()

    def start_updates(self):
        """Self-update's start-up work (``app.main``): confirm a just-finished update, then the quiet check. Done as soon
        as the Settings page, which holds it, is there: it is built right after the tools' pages."""
        from .moving import mover
        self._setup_goes_on = mover.setup_waits()       # asked before the move is settled, which takes the note away
        if self._settings_page is None:
            self._updates_wanted = True
        else:
            self._settings_page.updates.startup()
            self._settings_page.mover.startup()

    def build_rest(self, after_sound: bool = False):
        """Build the waiting pages, one per turn of the event loop, so the window never stops responding for long
        (v.8.6.2; ``app.main`` calls it once the window is shown). ``after_sound``: the app was opened with songs, so
        this waits for the first sound (or BUILD_AFTER_SONG_MS) and building never competes with starting playback."""
        if after_sound:
            startlog.when_finished(self._sound_started.emit)
            QTimer.singleShot(BUILD_AFTER_SONG_MS, self.build_rest)
            return
        if self._waiting:
            # the Player first: its panel joins the sidebar, so it should not pop in last
            self._build_waiting('player' if 'player' in self._waiting else next(iter(self._waiting)))
            QTimer.singleShot(0, self.build_rest)
        elif self._settings_page is None:
            self._build_settings()

    def build_all(self):
        """Build every waiting page now (tests and tools that need them all)."""
        while self._waiting:
            self._build_waiting(next(iter(self._waiting)))
        if self._settings_page is None:
            self._build_settings()

    def _sidebar_menu_of(self, widget):
        """A tool page may offer ``sidebar_menu()`` (see Navigator.addTab): the ▾ menu next to its button.
        A page whose menu fails shows an empty menu and the problem goes to the log."""
        offered = getattr(widget, 'sidebar_menu', None)
        if offered is None:
            return None

        def entries():
            try:
                return offered()
            except Exception:
                self.sink.write(traceback.format_exc())
                return []
        return entries

    def _note_tool(self, index: int):
        """Remember the tool page shown, for the next start."""
        self._last_tool = self.stack.widget(index).property('tool_id') or self._last_tool

    def _add_shortcuts(self):
        """Ctrl+1 … Ctrl+5: the tools in sidebar order; Ctrl+6: Settings; Ctrl+J: Activity (Cmd on a Mac);
        F1: the list of all shortcuts."""
        settings_index = self.tabs.count() - 1
        pairs = [(f'Ctrl+{n + 1}', n) for n in range(min(5, settings_index))] + [(f'Ctrl+{settings_index + 1}', settings_index)]
        for keys, index in pairs:
            add_shortcut(self, keys, lambda i=index: self.tabs.setCurrentIndex(i),
                         shown_on=self.tabs.buttons[index])
        add_shortcut(self, ACTIVITY_KEYS, self.toggle_drawer, shown_on=self.bottom_bar.button,
                     what=texts.ACTIVITY)
        if titlebar.IS_WINDOWS:
            add_shortcut(self, 'F11', self.title_bar.toggle_fullscreen, what=texts.FULLSCREEN).setAutoRepeat(False)
        add_shortcut(self, keys_window.KEY, self.show_shortcuts, what=texts.SHORTCUTS).setAutoRepeat(False)
        self.popup.button.setToolTip(self.bottom_bar.button.toolTip())

    def show_shortcuts(self):
        """F1, or Settings → General (v.8.10.0): every keyboard shortcut, page by page."""
        keys_window.show(self)

    # ----- status bar or pop-up messages (redesign step 4) -----
    def status_bar_on(self) -> bool:
        return self.ctx.settings.get(settings.STATUS_BAR) is not False

    def apply_status_bar(self):
        """Show or hide the bottom bar (Settings → Look → Status bar); with it shown, no pop-up is needed."""
        on = self.status_bar_on()
        self.bottom_bar.setVisible(on)
        if on:
            self.popup.close_now()

    def _pop_up_message(self, text: str, role: str):
        if not self.status_bar_on():
            self.popup.show_message(text, role)

    def _drawer_dragged(self, *_):
        """The line above Activity was dragged: that height is kept for the next start too (``placement``)."""
        self.placement.activity = self.split.sizes()[1]

    def open_drawer(self):
        """The pop-up's Activity button: opens Activity (it never closes it)."""
        if not self._drawer_open:
            self.toggle_drawer()

    def show_message_in_activity(self, job=None):
        """The bottom bar's words were clicked (v.8.10.0): open Activity, on the job they are about if there is one."""
        self.open_drawer()
        item = self.drawer.panel.items.get(job)
        if item is not None:
            self.drawer.tabs.setCurrentWidget(self.drawer.panel)
            self.drawer.tree.setCurrentItem(item)
            self.drawer.tree.scrollToItem(item)

    def _build_page(self, cls):
        """A page built straight inside the page stack when it takes a ``parent`` (v.8.6.1). A page built on its own
        and then moved into the stack had its whole look worked out twice (Qt restyles every control it holds when
        it gets a parent): ~20-30 ms per page on Windows. A page that fails halfway is taken out again, so only the
        error page shows."""
        if 'parent' not in inspect.signature(cls.__init__).parameters:
            return cls(self.ctx)
        only = Qt.FindChildOption.FindDirectChildrenOnly
        before = self.stack.findChildren(QWidget, '', only)
        try:
            return cls(self.ctx, parent=self.stack)
        except Exception:
            for child in self.stack.findChildren(QWidget, '', only):
                if not any(child is old for old in before):
                    child.hide()            # never shown, and gone at the next turn of the event loop
                    child.deleteLater()
            raise

    def show_tool(self, tool_id: str):
        """Switch to a tool's page, or to Settings (``'settings'``, used by the Open Settings fix buttons)."""
        widget = self.settings_page if tool_id == 'settings' else self.tool_widget(tool_id)
        if widget is not None:
            self.tabs.setCurrentWidget(widget)

    def takes_files(self, target: str) -> bool:
        """Whether files can be sent to this tool: it loaded, or its page is still to be built."""
        return target in self._waiting or hasattr(self.tool_widgets.get(target), 'accept_files')

    def route_files(self, target: str, paths: list) -> str | None:
        """Hand files to a tool (the Bus's ``receiver``). Returns None when it took them, else the plain reason
        (a busy tool says so; nothing is queued for later)."""
        widget = self.tool_widget(target)
        handler = getattr(widget, 'accept_files', None)
        if handler is None:
            self.sink.write(f'No tool “{target}” to receive {len(paths)} item(s).')
            return texts.FILES_NO_TOOL
        try:
            return handler(paths) or None
        except Exception:
            self.sink.write(traceback.format_exc())
            return texts.FILES_NOT_ADDED

    def _connect_player(self):
        """A Player that loaded can offer a sidebar panel and a floating mini player."""
        player = self.tool_widgets.get('player')
        build = getattr(player, 'sidebar_panel', None)
        if build is not None:
            try:
                panel = build()
                self.tabs.bottom.insertWidget(0, panel)
                self.tabs.changed.connect(lambda _i: panel.set_on_player_page(self.tabs.currentWidget() is player))
                panel.set_on_player_page(self.tabs.currentWidget() is player)
                self.player_panel = panel
                self.side_menu.show()
            except Exception:
                self.sink.write(f'Player sidebar panel failed to load:\n{traceback.format_exc()}')
        wanted = getattr(player, 'full_window_wanted', None)    # the mini player's "full window" button (V7.55)
        if wanted is not None:
            wanted.connect(self.show_player_window)

    def show_player_window(self):
        """Bring the window forward on the Player's page (the mini player's "full window" button)."""
        self.bring_forward()
        self.show_tool('player')
        # Seen on Windows (V7.55): coming back from the mini player, Qt handed the focus to a button as if Tab had been
        # pressed, so its keyboard ring showed. Start from the window itself, as at start-up.
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def mini_player_entry(self):
        """(text, what to do) for the tray menu's mini player entry, or None when the Player did not load."""
        player = self.tool_widget('player')
        toggle = getattr(player, 'toggle_mini_player', None)
        return None if toggle is None else (getattr(player, 'mini_player_text', ''), toggle)

    def route_play(self, paths: list, now: bool):
        """A tool's Play / Add to queue button: hand the songs to the Player (the page is not switched)."""
        self._to_player('play_files', paths, now)

    def route_set(self, paths: list):
        """BPM & Key's "Play the set": the songs play in exactly this order."""
        self._to_player('play_set', paths)

    def _to_player(self, call: str, *given):
        handler = getattr(self.tool_widget('player'), call, None)
        if handler is None:
            self.bottom_bar.show_message(texts.PLAYER_UNAVAILABLE_SONG, error=True)
            return
        try:
            handler(*given)
        except Exception:
            self.sink.write(traceback.format_exc())

    def open_paths(self, paths: list, more: bool = False):
        """Files the computer asked the app to open (Explorer/Finder "Open with", a double-click once the app is the
        default, or ``run.pyw file …``), already in order. Audio files and playlists go to the Player, which comes to the
        front: the first one plays at once and the others queue after it. Anything else (a video, a folder) goes to Library & Tags,
        as before V5.1. ``more`` (V5.3): the rest of the same selection, arriving late; it joins the queue without
        interrupting."""
        audio = [p for p in paths if Path(p).suffix.lower() in media.AUDIO_EXTENSIONS | playlist.SUFFIXES
                 and Path(p).is_file()]
        other = [p for p in paths if p not in audio]
        names = ', '.join(Path(p).name for p in paths[:5]) + (' …' if len(paths) > 5 else '')
        self.sink.write(f'Asked to open {len(paths)} item(s): {names}')
        print(f'Asked to open {len(paths)} item(s): {names}', flush=True)    # also in the Mac launcher's log file
        player = self.tool_widget('player') if audio else None
        if audio and hasattr(player, 'open_files'):
            player.open_files(audio, more)
            self.show_tool('player')
        elif audio:
            self.bottom_bar.show_message(texts.PLAYER_UNAVAILABLE_SONGS, error=True)
        if other:
            refusal = self.bus.send('library', other, show=not audio)
            if refusal:
                self.bottom_bar.show_message(refusal, error=True)
        if focus.enabled(self.ctx.settings):        # Settings → "Bring the window forward when I open songs" (v.8.7.1)
            self.bring_forward()

    def queue_paths(self, paths: list):
        """Right-click → Add to Audio Multitool queue (v.8.7.0): files and folders (read inside, recursively) join the
        end of the Player's queue, in order. Nothing that plays is interrupted and the window is not brought forward."""
        player = self.tool_widget('player')
        self.sink.write(f'Asked to queue {len(paths)} item(s)')
        if hasattr(player, 'queue_files'):
            player.queue_files(paths)
        else:
            self.bottom_bar.show_message(texts.PLAYER_UNAVAILABLE_SONGS, error=True)

    def send_paths(self, page: str, paths: list):
        """Right-click → a page (v.8.42.0): the files and folders go to it, and it comes to the front, as when songs are opened. "Play" on a folder
        comes here too (on files it is the same as opening them)."""
        self.sink.write(f'Asked to send {len(paths)} item(s) to {page}')
        if page == 'play':
            self._to_player('play_files', paths, True)
            self.show_tool('player')
        else:
            refusal = self.bus.send(page, paths)
            if refusal:                             # a busy page says so
                self.show_tool(page)
                self.bottom_bar.show_message(refusal, error=True)
        if focus.enabled(self.ctx.settings):
            self.bring_forward()

    # ----- tray (V7.05) -----
    def update_tray(self):
        """Show the tray icon while it is wanted and the desktop has a tray; remove it otherwise."""
        wanted = (bool(self.ctx.settings.get(tray.SETTING)) or self._started_hidden) and tray.available()
        if wanted and self.tray is None:
            self.tray = tray.Tray(self)
        elif not wanted and self.tray is not None:
            self.tray.remove()
            self.tray = None

    def start_hidden(self) -> bool:
        """Start in the tray without showing the window (started at sign-in). False where there is no tray."""
        self._started_hidden = True
        self.update_tray()
        return self.tray is not None

    def hides_on_close(self, spontaneous: bool) -> bool:
        """Apply Close to tray to a title bar close or Alt+F4. Quit still closes the app."""
        return (spontaneous and not self._quitting and self.tray is not None
                and bool(self.ctx.settings.get(tray.SETTING)))

    def close_from_title_bar(self):
        if self.hides_on_close(spontaneous=True):
            self.hide()
        else:
            self.close()

    def close_again(self):
        """A page saved its edits after the close question: go on with what was asked, e.g. a restart, not just closing."""
        (self._again or self.quit_app)()

    def quit_app(self, again=None) -> bool:
        """Quit for real (the tray's Quit): the usual close checks still run, e.g. the question about running jobs.
        False: the owner chose to stay (a window hidden in the tray is never visible, so only this answer tells)."""
        self._quitting = True
        self._again = again
        try:
            unsaved = [getattr(widget, 'has_unsaved', None) for widget in self.tool_widgets.values()]
            if self.jobs.active() or any(check() for check in unsaved if check is not None):
                self.bring_forward()            # the question must be seen
            return self.close()
        finally:
            self._quitting = False

    def bring_forward(self):
        """Show the window in front (another start of the app, or files opened from Explorer/Finder)."""
        if not self.isVisible():
            self.show()
        if not focus.raise_window(self):            # Windows restores and raises it with its own calls; elsewhere Qt does
            if self.isMinimized():
                self.showNormal()
            self.show()
        self.raise_()
        self.activateWindow()

    def toggle_drawer(self):
        """Open or close Activity. Opening moves the keyboard focus into it; closing gives the focus back to
        where it was (the Activity button if that control is gone), so keyboard users never lose their place.
        Since V5.2 it slides open and closed (``core.motion``); pressing again half-way turns round from there."""
        opening = not self._drawer_open
        self._drawer_open = opening
        keyboard = self.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange) or QAccessible.isActive()
        if opening and keyboard:                # with the mouse, the focus stays where it is
            self._focus_before_drawer = QApplication.focusWidget() or self.bottom_bar.button
        sliding = motion.running(self, 'drawer') is not None
        now = self.split.sizes()[1] if self.drawer.isVisible() else 0
        total = sum(self.split.sizes())
        if opening:
            if not self._drawer_sized:          # first opening: as tall as it was dragged last time, else 240 px, or
                                                # less on a small window
                self._drawer_sized = True
                room = total - self.stack.currentWidget().minimumSizeHint().height()     # what the page can spare
                wanted = self.placement.activity or min(ActivityDrawer.HEIGHT, total * 2 // 5)
                self._drawer_height = max(ActivityDrawer.MIN_HEIGHT, min(wanted, room))
            target = self._drawer_height
            self.drawer.setVisible(True)
        else:
            if not sliding:
                self._drawer_height = now        # a height the person dragged is kept for next time
            target = 0
        self.bottom_bar.set_open(opening)
        self.drawer.setMinimumHeight(1)          # free while it slides; MIN_HEIGHT again at the end

        def place(height):
            total_now, height = sum(self.split.sizes()), max(1, round(height))
            self.split.setHandleWidth(max(4, min(HANDLE, height)))      # (Qt itself makes a thinner one 2 px or more taller)
            self.split.setSizes([total_now - height, height])
            motion.settle(self.drawer)

        def done():
            unfold.release(self.drawer)
            self.drawer.setMinimumHeight(ActivityDrawer.MIN_HEIGHT)
            if opening:
                place(target)
            else:
                self.drawer.setVisible(False)
        if not sliding and motion.enabled():
            place(now)                           # (it came up at some height of the splitter's own)
            unfold.hold(self.drawer, target if opening else now)        # uncovered as it is, not squeezed
        motion.tween(self, 'drawer', now, target, place, duration=motion.LONG, done=done)
        if opening:
            if keyboard:
                self.drawer.focus_content()
            return
        before, self._focus_before_drawer = self._focus_before_drawer, None
        if before is not None:
            usable = before.isVisible() and before.isEnabled()
            (before if usable else self.bottom_bar.button).setFocus(Qt.FocusReason.TabFocusReason)

    # ----- drag and drop (files, folders or web links) -----
    def dragEnterEvent(self, event):
        """Files and links. Text without a link is refused at once (the mouse shows it), not taken and forgotten."""
        if event.mimeData().hasUrls() or links.find(event.mimeData().text()).urls:
            event.acceptProposedAction()

    def dropEvent(self, event):
        data = event.mimeData()
        local, web = [], []
        for url in data.urls():
            (local if url.isLocalFile() else web).append(url.toLocalFile() if url.isLocalFile() else url.toString())
        if not data.hasUrls() and data.hasText():
            web = links.find(data.text()).urls
        current = self.tabs.currentWidget()
        refusals = []
        if web:
            refusals.append(self.bus.send('downloader', web))
        if local:
            handler = getattr(current, 'accept_files', None)
            refusals.append(handler(local) if handler else self.bus.send('library', local))
        refused = [text for text in refusals if text]
        if refused:                             # a busy page says so, instead of the drop seeming to work
            self.bottom_bar.show_message(' '.join(refused), error=True)
        event.acceptProposedAction()

    # ----- misc -----
    def check_programs(self):
        """Say in the bottom bar whether every needed program is found (fast: nothing is started). Also after each
        install that starts or ends (V7.3). At start-up ``check_programs_in_background`` does the same off this thread."""
        self._show_programs(programs.missing())

    def check_programs_in_background(self):
        """The start-up check (v.8.6.1): look for the programs on a thread and hand only the answer to the window
        (``programs_checked`` → ``_programs_known``), which then says Ready or Missing, then any settings problem, then
        opens the setup window if ``offer_setup_when_checked`` asked for it."""
        def work():
            try:
                programs.put_back_unfinished(applog.write)  # before looking: an update cut off left it aside
                missing = programs.missing()
            except Exception:                       # never lose the answer: the window then checks itself
                missing = None
            try:
                self.programs_checked.emit(missing)
            except RuntimeError:                    # the window was closed meanwhile
                pass
        threading.Thread(target=work, name='check-programs', daemon=True).start()

    def _programs_known(self, missing):
        if missing is None:
            missing = programs.missing()
        first = self._programs_missing is None
        self._programs_missing = list(missing)
        self._show_programs(missing)
        if first:
            self.report_settings_problem()          # after "Ready", so it stays in the bar
        if self._setup_when_checked:
            self._setup_when_checked = False
            self.offer_setup(missing)

    def try_programs(self):
        """A little after a real start (``app.main``; v.8.10.0): start every program whose file changed since it last
        worked, in the background, so one that is there but does not start is noticed before it is needed. Normally none
        has changed and nothing is started. One that is only slow to answer is asked again at the next start."""
        def work():
            worked, broken = {}, []
            for name in programs.NEEDED:
                if programs.find(name) is None or programs.seen_version(name) is not None:
                    continue
                try:
                    worked[name] = proc.version(name)
                except TooSlow:
                    pass
                except MultitoolError as error:
                    broken.append(name)
                    applog.write(f'{name} does not start: {error}')
            try:
                self.programs_tried.emit(worked, broken)
            except RuntimeError:                    # the window was closed meanwhile
                pass
        threading.Thread(target=work, name='try-programs', daemon=True).start()

    def _programs_started(self, worked: dict, broken: list):
        for name, version in worked.items():
            programs.note_version(name, version)
        installs = self.settings_page.installs
        broken = [name for name in broken if not installs.running(setup_sources.unit_of(name))]
        if not broken:
            return
        installs.set_broken(installs.broken | set(broken))
        self.check_programs()
        # the same window as for a missing program, not while the app sits in the tray
        if self.isVisible() and any(installs.offer(name) for name in broken):
            self.settings_page.open_setup(language_step=False)

    def _show_programs(self, missing):
        if missing:
            self.bottom_bar.show_message(setup_texts.BAR_MISSING.format(count=len(missing), names=', '.join(missing)), error=True)
        elif self._settings_page is not None and (      # (nothing is known to be broken before that page is there)
                broken := [name for name in programs.NEEDED if name in self._settings_page.installs.broken]):
            self.bottom_bar.show_message(setup_texts.BAR_BROKEN.format(count=len(broken), names=', '.join(broken)), error=True)
        else:
            self.bottom_bar.show_message(texts.READY, announce=False)

    def report_settings_problem(self):
        """Once after start-up: say plainly if settings.json was damaged or unreadable (core.settings.load), in the
        bottom bar (or the corner pop-up) and in the Activity log, which keeps it."""
        problem = self.settings.problem
        if not problem:
            return
        kind, kept, detail = problem
        if kind == 'damaged' and kept is not None:
            text = texts.SETTINGS_DAMAGED.format(name=kept.name)
        elif kind == 'damaged':
            text = texts.SETTINGS_DAMAGED_NOT_KEPT.format(name=self.settings.path.name)
        elif kind == 'values':
            text = texts.SETTINGS_WRONG_VALUES.format(names=detail)
            self.settings.save()                # the file is right again: said once, not at every start
        else:
            text = texts.SETTINGS_UNREADABLE
        self.settings.problem = None
        self.bottom_bar.show_message(text, error=True)
        self.sink.write(f'{text} ({detail})')

    def _settings_failed(self, error):          # on the settings' own thread
        try:
            self.settings_not_saved.emit(str(error))
        except RuntimeError:                    # the window was closed meanwhile
            pass

    def tell_settings_not_saved(self, reason: str):
        """Saving settings.json keeps failing (core.settings.save): said once, until a save works again."""
        self.bottom_bar.show_message(texts.SETTINGS_NOT_SAVED, error=True)
        self.sink.write(f'{texts.SETTINGS_NOT_SAVED} ({reason})')

    # ----- self-update (V7.45) -----
    def show_update_note(self):
        note = self.settings_page.updates.note
        self.bottom_bar.show_note(note, update_texts.NOTE_TIP)
        if note and note != self._popped_note and not self.status_bar_on():     # once, while the bar is off
            self.popup.show_message(f'{note}. {update_texts.NOTE_TIP}')
        self._popped_note = note

    def _page_again(self, _index: int):
        """Settings clicked while a section of it is open: back to its overview."""
        if self._settings_page is not None and self.stack.currentWidget() is self._settings_page and self._settings_page.isVisible():
            self._settings_page.overview.home()

    def show_updates(self):
        """Settings → General → Updates (the bottom bar's update note)."""
        self.bring_forward()
        self.show_tool('settings')
        self.settings_page.show_updates()

    def ask_restart_for_update(self):
        from .update.panel import ask_restart
        self.update_question = ask_restart(self, self.settings_page.updates)
        return self.update_question

    def show_restart_strip(self):
        from .update.panel import RestartStrip
        if self.restart_strip is None:
            self.restart_strip = RestartStrip(self.settings_page.updates)
            self.restart_strip.hide()
            self._content.insertWidget(self._content.indexOf(self.bottom_bar), self.restart_strip)
        self.restart_strip.ask()

    def restart_for_update(self):
        """Restart now: start the finishing step (it waits for this copy to close), then close as Quit does (the usual
        questions, e.g. about running jobs, still come). If the window stays open after all, the step is stopped."""
        updates = self.settings_page.updates
        try:
            helper = updates.finish()
        except MultitoolError as error:
            updates.finish_failed(str(error))
            self.show_updates()
            return False
        if not self.quit_app(again=self.restart_for_update):
            updates.abort_finish(helper)
            return False
        self._quit_application()
        return True

    def _tell_of_move(self, kind: str, what):
        from .moving import panel
        if kind == 'offer' and not self.isVisible():
            return                              # started in the tray: nobody would see it, and it is said only once
        if self.move_strip is None:
            self.move_strip = panel.Strip()
            self._content.insertWidget(self._content.indexOf(self.bottom_bar), self.move_strip)
        panel.show(self.move_strip, self.settings_page.mover, kind, what)

    def _move_failed(self, why: str):
        """Said here too: the line that was pressed is gone, and the row in Settings is not in sight."""
        if why:
            from .moving import texts as moving_texts
            self.bottom_bar.show_message(moving_texts.STAYS.format(reason=why), error=True)

    def restart_for_move(self):
        """A tested copy of the app waits beside its place (``app.moving``): close as Quit does, put it there and start it. This copy only ends once
        that one says that it runs; else it comes back."""
        mover, before = self.settings_page.mover, set(self.jobs.active())
        if mover.ready is None:                 # it was given up meanwhile
            return False
        if not self.quit_app(again=self.restart_for_move):
            QTimer.singleShot(STAYS_MS, self, partial(self._did_not_move, before))
            return False
        if self.listener is not None:
            self.listener.stop_listening()
        if not mover.go():
            launch.start_new_copy()
        self._quit_application()
        return True

    def _did_not_move(self, before: set):
        """The window stayed open. While a page saves first (a job that was not there ``before``), it asks again when that is done (``close_again``)."""
        mover = self.settings_page.mover
        if mover.ready is None:
            return
        if set(self.jobs.active()) - before:
            QTimer.singleShot(STAYS_MS, self, partial(self._did_not_move, before))
        else:
            mover.stay()

    def _quit_application(self):
        QApplication.instance().quit()

    def offer_setup(self, missing: list | None = None):
        """Open the setup window when no language was chosen yet (v.8.4.0: it starts with the language step) or a needed
        program is missing (V7.3); ``missing``: the programs already known to be missing (None: look now). Nothing to
        ask = no window."""
        if language.saved(self.settings) is None:
            return self.settings_page.open_setup(language_step=True)
        if missing if missing is not None else programs.missing():
            return self.settings_page.open_setup(language_step=False)
        return None

    def offer_setup_when_checked(self):
        """``app.main`` calls this a moment after the window is shown (never for a start hidden in the tray, or in the
        tests). The language step needs no search; otherwise it waits for the start-up program check's answer instead
        of looking for the programs again on the window's thread (v.8.6.1). After a move setup goes on where it was."""
        if self._setup_goes_on is not None:
            said, self._setup_goes_on = self._setup_goes_on, None
            self.settings_page.open_setup(goes_on=said)
            return
        if language.saved(self.settings) is None or self._programs_missing is not None:
            self.offer_setup(self._programs_missing)
        else:
            self._setup_when_checked = True

    def ask_language_when_shown(self):
        """A start hidden in the tray (v.8.4.0) never waits for an answer: it uses the computer's language, and the
        setup window's language step opens once the window is first shown, if no language was chosen meanwhile."""
        self._language_when_shown = True

    def hideEvent(self, event):     # noqa: N802 (Qt's name)
        """The window closes or goes to the tray (minimizing comes from the system: ``spontaneous``)."""
        super().hideEvent(event)
        if not event.spontaneous():
            maximized = self.title_bar.was_maximized() if self.isFullScreen() else self.isMaximized()
            try:
                self.placement.save(self._last_tool, maximized)
            except OSError as problem:
                self.sink.write(f'The window\'s place could not be saved: {problem}')

    def showEvent(self, event):     # noqa: N802 (Qt's name)
        super().showEvent(event)
        QTimer.singleShot(SETTLED_MS, self, self.placement.settled)
        if self._language_when_shown:
            self._language_when_shown = False
            QTimer.singleShot(SETUP_AFTER_SHOW_MS, self._offer_language)
        if self._lost_when_shown:
            QTimer.singleShot(SETUP_AFTER_SHOW_MS, lambda: self.tell_lost_songs(self._lost_when_shown))

    def _offer_language(self):
        if language.saved(self.settings) is None and self.isVisible():
            return self.settings_page.open_setup(language_step=True)
        return None

    def start_with_tour(self, key: str):
        """``app.main``, in the copy that a tour asked for in a new language started: that tour now. What the start would have asked
        (a program is missing) waits until the tour is over."""
        tours = self.ctx.tours
        if tours is not None:
            tours.start(key)
        if tours is None or not tours.running:
            self.offer_setup_when_checked()
            return

        def over():
            tours.over.disconnect(over)
            if self.isVisible():
                self.offer_setup_when_checked()
        tours.over.connect(over)

    def restart_app(self, *, tour: str = ''):
        """Restart now (a new language, v.8.4.0): close as Quit does (the usual questions still come, e.g. about running
        jobs), then stop taking files from new copies, start a new copy and end this one. If the window stays open
        after all, nothing happens. ``tour``: the guided tour the new copy starts with; only that one start knows of it."""
        if not self.quit_app(again=partial(self.restart_app, tour=tour) if tour else self.restart_app):
            return False
        if self.listener is not None:
            self.listener.stop_listening()          # else the new copy would hand its start back to this one
        try:
            launch.start_new_copy(*([launch.TOUR + tour] if tour else []))
        except OSError as problem:
            error_box(None, 'Audio Multitool', texts.RESTART_FAILED.format(reason=problem))
        self._quit_application()
        return True

    def sweep_temp_folders(self):
        """Delete temp folders a crash or force-quit left in the output folder, then look for a song it left without a
        file in its place (``lostsongs``), in the background (the event loop runs this only once the window is up, so
        start-up stays fast)."""
        guard, sink = safety.current_guard(), self.sink

        def write(text):
            try:
                sink.write(text)
            except RuntimeError:         # the window was closed meanwhile
                pass

        def work():
            try:
                removed = guard.sweep_workspaces()
            except Exception:
                write('Clean-up of old temporary folders failed:\n' + traceback.format_exc())
                removed = []
            if removed:
                write(f'Removed {len(removed)} temporary folder(s) left behind by an earlier crash or '
                      'force-quit: ' + ', '.join(str(path.relative_to(guard.root)) for path in removed))
            try:
                lost = lostsongs.find(guard)
            except Exception:
                write('Looking for songs left without a file in their place failed:\n' + traceback.format_exc())
                return
            if lost:
                try:
                    self.songs_lost.emit(lost)
                except RuntimeError:     # the window was closed meanwhile
                    pass

        threading.Thread(target=work, name='sweep-temp-folders', daemon=True).start()

    def tell_lost_songs(self, lost: list | None):
        """Say which songs are not in their place and where both versions are; hidden in the tray, once it is shown."""
        if not self.isVisible():
            self._lost_when_shown = lost
            return None
        self._lost_when_shown = None
        if not lost:
            return None
        self.sink.write(f'{lostsongs.summary(lost)}\n{lostsongs.details(lost)}')
        return lostsongs.show(self, lost)

    def warm_up(self):
        """Let each tool get ready for its first use once the window is up (V6.05): a tool may have ``warm_up()``
        (the Player starts its sound engine). Only ``app.main`` calls this, never the tests. A tool that fails here is
        only logged: it gets ready on first use instead, and says so then if it really cannot. Only the first call
        does anything."""
        if self._warmed_up:
            return
        self._warmed_up = True
        for tool_id, widget in self.tool_widgets.items():
            ready = getattr(widget, 'warm_up', None)
            if ready is None:
                continue
            try:
                ready()
            except Exception:
                self.sink.write(f'{tool_id} could not get ready early:\n{traceback.format_exc()}')

    def hot_key(self, number: int) -> bool:
        """A key Windows gives this window from anywhere (v.8.10.0): the tool that asked for it gets it."""
        return any(widget.hot_key(number) for widget in self.tool_widgets.values() if hasattr(widget, 'hot_key'))

    def nativeEvent(self, kind, message):     # noqa: N802 (Qt's name)
        return titlebar.native_event(self, kind, message)

    def finish_work(self) -> bool:
        """Closing for good (v.8.10.0): cancel the jobs and wait until they have ended, so a song that is just being
        replaced ("Save to original") is never left between its old and its new version. Not for ever: a job that hangs
        is given up after ``CLOSE_WAIT_S`` (``SWAP_WAIT_S`` while a song is being replaced). False: something still
        runs. Another start of the app opens a copy of its own meanwhile instead of waiting for this one."""
        if self.listener is not None:
            self.listener.stop_listening()
        ended = self.jobs.stop(CLOSE_WAIT_S, SWAP_WAIT_S, safety.swap_running)
        if not self.settings.flush():
            self.sink.write('The last changes to the settings could not be saved.')
        return ended

    def _anyway(self, step, *, otherwise=None):
        """One step of closing. A step that fails is logged and the rest still happens: else the app would stay open with
        its window hidden (v.8.10.0)."""
        try:
            return step()
        except Exception:
            self.sink.write('A step of closing the app failed:\n' + traceback.format_exc())
            return otherwise

    def closeEvent(self, event):
        if self.hides_on_close(event.spontaneous()):
            event.ignore()
            self.hide()
            return
        if not self._quitting:
            self._again = None
        for widget in self.tool_widgets.values():
            check = getattr(widget, 'can_close', None)
            if check and not self._anyway(check, otherwise=True):
                event.ignore()
                return
        active = [job for job in self.jobs.active() if job.ask_before_close]
        if active and not confirm(self, 'Audio Multitool',
                                  texts.CLOSE_QUESTION.format(count=len(active))):
            event.ignore()
            return
        self.hide()                             # gone for the owner at once; what follows may take a moment
        for widget in self.tool_widgets.values():       # e.g. the Player stops its sound and ffmpeg
            stop = getattr(widget, 'shutdown', None)
            if stop:
                self._anyway(stop)
        tray_icon, self.tray = self.tray, None
        if tray_icon is not None:
            self._anyway(tray_icon.remove)
        self._anyway(self.finish_work)
        event.accept()
        if tray_icon is not None:               # with a tray the app does not end by itself when its window closes
            QApplication.instance().quit()


def install_excepthook(window: MainWindow):
    """Unexpected errors in the window, and in plain background threads (v.8.10.0), are logged instead of closing the app
    or getting lost."""
    def hook(kind, value, tb):
        window.sink.write(''.join(traceback.format_exception(kind, value, tb)))
        window.bottom_bar.show_message(texts.UNEXPECTED_ERROR.format(error=value), error=True)
    sys.excepthook = hook

    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        details = ''.join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        try:
            window.sink.write(f'Unexpected error in the background ({args.thread.name if args.thread else "?"}):\n{details}')
        except RuntimeError:                    # the window is gone; the log file has it
            pass
    threading.excepthook = thread_hook
