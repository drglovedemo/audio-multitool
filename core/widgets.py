"""Small shared UI helpers so every tab looks and behaves the same."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QModelIndex, QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent, QKeySequence, QShortcut, QWindow
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSlider, QApplication, QCheckBox, QComboBox, QFrame,
                               QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy,
                               QStyledItemDelegate, QTabBar, QTextEdit, QToolButton, QTreeView, QWidget)

from . import system, texts


def label(text: str = '', role: str | None = None, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty('role', role)
    widget.setWordWrap(wrap)
    widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


def heading(text: str) -> QLabel:
    return label(text, 'heading')          # sentence case: no all-caps labels (v.8.5.0)


def button(text: str, slot=None, role: str | None = None, tip: str = '', icon: str | None = None) -> QPushButton:
    """A button of one of the three kinds (role None = normal, 'primary' = the page's one main button, 'ghost' or
    'icon' = quiet). ``icon`` is a ``core.icons`` key drawn before the words in the kind's own colour."""
    widget = QPushButton(text)
    if role:
        widget.setProperty('role', role)
    if icon:
        set_icon(widget, icon)
    if slot:
        widget.clicked.connect(slot)
    if tip:
        widget.setToolTip(tip)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    tab_focus(widget)
    return widget


def theme_palette() -> dict:
    from . import theme
    return theme.PALETTE


ICON_GAP = 4         # px added between a button's icon and its words: with Qt's own 2 it is 6 (spacing scale 4/6/8)


def set_icon(widget, key: str, size: int = 16):
    """Put a Lucide icon (``core.icons``) on a button, in the colour its kind's words have; ``ICON_GAP`` px before the
    words, if it has any (``set_words`` for a button that gets or loses them later). Calling it again on the
    same button replaces the icon and its theme hook (v.8.6.1): before, each call added one more hook, so a button
    whose icon changes often (the update panel, per download step) redrew every icon it ever had at each theme switch."""
    from . import icons, theme
    def build():
        p = theme.PALETTE
        role = widget.property('role')
        colour = (p['on_primary'] if role == 'primary' else
                  theme.icon_colour(key, p['muted'] if role in ('ghost', 'icon') else p['key_ink']))
        gap = ICON_GAP if widget.text() else 0
        widget.setIcon(icons.icon(key, colour, size, gap=gap))
        widget.setIconSize(QSize(size + gap, size))
    first = getattr(widget, '_icon_build', None) is None
    widget._icon_build = build
    if first:
        theme.bind(widget, lambda: widget._icon_build())
    else:
        build()


def set_words(widget, words: str):
    """New words for a button that has an icon: with none, the icon stands alone, without the space before the words."""
    changed = bool(words) != bool(widget.text())
    widget.setText(words)
    if changed and getattr(widget, '_icon_build', None) is not None:
        widget._icon_build()


def tab_focus(widget: QWidget):
    """Make a button reachable with the Tab key but not by a mouse click, so the
    keyboard stays where it was (a list, a text box) after a click."""
    widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)


# ---------- what a screen reader is told ----------

def tell_reader(widget: QWidget, words: str, urgent: bool = False):
    """Have a screen reader say ``words``, without a sound. Never ``QAccessible.Event.Alert`` for this: with it Windows
    plays its error sound for every message, also "Saved 1 song"."""
    if QAccessible.isActive():
        event = QAccessibleAnnouncementEvent(widget, words)
        if urgent:
            event.setPoliteness(QAccessible.AnnouncementPoliteness.Assertive)
        QAccessible.updateAccessibility(event)


class PaintedSlider(QAbstractSlider):
    """The base of a bar that paints itself and has its own mouse and keys: to a screen reader it is a slider with a value, not just
    something with a name. ``show_value`` says where it stands; ``asked`` comes when the screen reader itself moves it."""
    asked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._showing = False
        self.valueChanged.connect(lambda value: None if self._showing else self.asked.emit(value))

    def show_value(self, value: float, least: float, most: float):
        self._showing = True
        try:
            self.setRange(round(least), round(most))
            self.setValue(round(value))
        finally:
            self._showing = False

    def wheelEvent(self, event):            # noqa: N802 (Qt's name)
        event.ignore()                      # (the page behind it scrolls, as with any other part of it)

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        event.ignore()                      # Qt's own keys for a slider would move only the value a screen reader hears


def opens_menu(widget: QAbstractButton, show):
    """A button that opens a menu does so as the mouse button goes down, like Windows' own (v.8.19.0; before, a quick click
    whose release came beside a small arrow was lost). A press while its menu is open closes the menu, and only that."""
    closed = [-1.0]

    def press():
        if time.monotonic() - closed[0] < 0.1:      # this very press closed it: Qt hands it on to the button
            return
        show()
        menu = QApplication.activePopupWidget()
        if menu is not None and hasattr(menu, 'aboutToHide'):
            menu.aboutToHide.connect(lambda: closed.__setitem__(0, time.monotonic()), Qt.ConnectionType.SingleShotConnection)
            widget.setDown(False)                   # the menu gets the release, not the button
    widget.setProperty('on_press', True)
    widget.pressed.connect(press)


def add_menu_heading(menu, text: str):
    """A small quiet line at the top of a menu that says what its entries are. It cannot be chosen."""
    from PySide6.QtWidgets import QWidgetAction
    line = QWidgetAction(menu)
    words = QLabel(text)
    words.setProperty('role', 'menuhead')
    line.setDefaultWidget(words)
    line.setText(text)                          # (for screen readers)
    line.setEnabled(False)
    menu.addAction(line)


def drop_menu(menu, button: QWidget, *, up: bool = False, right: bool = False, gap: int = 0):
    """Open ``menu`` out of ``button``: under it, or over it (``up``, or when there is no room below), never on it. ``right``:
    their right edges meet."""
    from PySide6.QtCore import QPoint
    size, corner = menu.sizeHint(), button.mapToGlobal(QPoint(0, 0))
    screen = button.screen().availableGeometry()
    under, over = corner.y() + button.height() + gap, corner.y() - size.height() - gap
    if up and over < screen.top():
        up = False
    elif not up and under + size.height() > screen.bottom() + 1 and over >= screen.top():
        up = True
    menu.popup(QPoint(corner.x() + (button.width() - size.width() if right else 0), over if up else under))


def shortcut_text(keys: str | QKeySequence) -> str:
    """How a shortcut is written on this computer: "Ctrl+O" on Windows, "⌘O" on a Mac."""
    return QKeySequence(keys).toString(QKeySequence.SequenceFormat.NativeText)


def add_shortcut(parent: QWidget, keys: str, slot, shown_on: QWidget | None = None, what: str = '') -> QShortcut:
    """A keyboard shortcut written as "Ctrl+…" (Qt makes Ctrl the Cmd key on a Mac). It only works while
    ``parent`` is visible, so each page can have its own. ``shown_on`` gets the shortcut in its tooltip.
    ``what`` (v.8.10.0) says what it does in the list of shortcuts (F1, app/keys_window.py); without it the name of
    ``shown_on`` does. One of the two is needed: a test fails for a shortcut without words."""
    shortcut = QShortcut(QKeySequence(keys), parent)
    shortcut.activated.connect(slot)
    if not what and shown_on is not None:
        what = shown_on.accessibleName() or shown_on.text().strip().replace('&&', '&')
    shortcut.setWhatsThis(what)
    if QKeySequence(keys)[0].keyboardModifiers() == Qt.KeyboardModifier.NoModifier:
        _key_guard()                        # a plain key (Space, Left…) must not take over a control that uses it
    if shown_on is not None:
        tip = shown_on.toolTip()
        text = texts.SHORTCUT.format(keys=shortcut_text(keys))
        shown_on.setToolTip(f'{tip}\n{text}' if tip else text)
    return shortcut


# ---------- plain-key shortcuts and the control that has the focus ----------

_ARROWS = (Qt.Key.Key_Left, Qt.Key.Key_Right)


def keeps_key(widget, key) -> bool:
    """True when the focused ``widget`` uses this plain key itself, so a window shortcut must leave it alone:
    Space presses a button or opens a drop-down; Left/Right move a slider or a tab bar, move the focus from one
    button to the next, or open and close a folder row of a tree.
    A button or drop-down only counts when the person got there with the keyboard (Tab): a button that has the
    focus from a mouse click or from the window opening does not keep the keys, so Space still plays and pauses."""
    keyboard = widget.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
    if key == Qt.Key.Key_Space:
        return keyboard and isinstance(widget, (QAbstractButton, QComboBox))
    if key in _ARROWS:
        if isinstance(widget, (QAbstractSlider, QTabBar)):
            return True
        if isinstance(widget, QAbstractButton):
            return keyboard
        if isinstance(widget, QTreeView):
            current = widget.currentIndex()
            return current.isValid() and widget.model().hasChildren(current)
    return False


class DoubleClickFilter:
    """Drops a mouse press or release that Windows/Qt delivers twice for one click (v.8.4.1). On some computers every
    click reached the window as two presses about 2 ms apart (and two releases), so a folder row opened and shut again
    at once. A real click always goes press, release, so a press while the button is still down, or a release while it
    is up, that follows the previous one within ``WINDOW`` seconds is an echo. Only that short time counts, so a
    release that was lost never blocks the next click."""

    WINDOW = 0.05

    def __init__(self):
        self._down: set = set()
        self._last: dict = {}                       # (press or release, button) -> when it was last let through

    def is_echo(self, pressed: bool, button, now: float) -> bool:
        key = (pressed, button)
        recent = now - self._last.get(key, -1.0) < self.WINDOW
        if pressed and button in self._down and recent:
            return True
        if not pressed and button not in self._down and recent:
            return True
        self._last[key] = now
        (self._down.add if pressed else self._down.discard)(button)
        return False


class _KeyGuard(QObject):
    """A filter that does three things.
    1. Qt offers a key to the window's shortcuts *before* the focused control sees it; here the control is asked first
       (``keeps_key``) by answering the "shortcut override" question for it.
    2. A mouse press ends "keyboard mode" (Qt sets ``WA_KeyboardFocusChange`` when Tab moves the focus, but never
       clears it when the mouse is used instead of moving the focus), so a button that is still focused from earlier
       does not keep Space once the person is back on the mouse.
    3. A click that reaches the window twice is let through once (``DoubleClickFilter``).
    v.8.6.1: it no longer watches the whole application (every paint, layout and mouse move of every widget went
    through Python: ~17,500 events while the window was built, ~170 ms on Windows). It watches only what it needs
    (``watch``): each window's own events (mouse presses and releases arrive there first) and the control that has
    the keyboard focus (Qt asks only that control about a shortcut key); it moves along as the focus moves."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clicks = DoubleClickFilter()
        self._last_press = None                     # (when, where, button) of the last press let through
        self._echo_seen = -100.0                    # when an echo was last dropped (this computer sends them)
        self._made = None
        self._held = None                           # (button, when) of the press that has no release yet
        self._focus = None                          # the focused control this filter is on

    def watch(self, app):
        """Start watching: every window there is now, the control that has the focus, and from now on each window
        and control that gets the focus (a window that opens gets it; a drop-down list's popup gives the focus to
        its list)."""
        app.focusChanged.connect(self._focus_moved)
        app.focusWindowChanged.connect(self._window_focused)
        self._focus_moved(None, QApplication.focusWidget())

    def _window_focused(self, _window):
        self._watch_windows()

    def _watch_windows(self):
        for widget in QApplication.topLevelWidgets():
            handle = widget.windowHandle()
            if handle is not None and not handle.property('_key_guard'):
                handle.setProperty('_key_guard', True)
                handle.installEventFilter(self)

    def _focus_moved(self, _old, new):
        old, self._focus = self._focus, None
        if old is not None and old is not new:
            try:
                old.removeEventFilter(self)
            except RuntimeError:                    # that control was deleted
                pass
        if new is not None:
            new.installEventFilter(self)            # installing twice is harmless: Qt keeps one
            self._focus = new
        self._watch_windows()

    @staticmethod
    def _window_of(handle: QWindow) -> QWidget | None:
        for widget in QApplication.topLevelWidgets():
            if widget.windowHandle() is handle:
                return widget
        return None

    @classmethod
    def _takes_double(cls, handle: QWindow, where) -> bool:
        """Is there a list or a text at this place of the window? Buttons, page buttons, sliders and the like take every
        press as a click of its own."""
        window = cls._window_of(handle)
        widget = window.childAt(where) if window is not None else None
        if isinstance(widget, QLabel):              # one whose words can be selected; not one that is a button
            return bool(widget.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse)
        return isinstance(widget, QLineEdit) or bool(widget is not None and widget.property('takes_double_click')) or (
            widget is not None and isinstance(widget.parentWidget(), (QAbstractItemView, QTextEdit, QPlainTextEdit)))

    def _clicks(self, window, event, kind) -> bool:
        """True when this mouse event must not go on as it is. The echo of a click is dropped (``DoubleClickFilter``).
        Qt cannot see that two clicks make a double-click when the echoes carry times from two different clocks, so on
        a computer where echoes were seen, a press near the last one within the system's double-click time is sent on
        as a double-click press instead (without this, double-clicking a song in the Player did nothing). Only where a
        double-click means something (``_takes_double``): Qt does not pass on the release after a double-click press made
        here, so every second quick click on a button was lost (v.8.14.0)."""
        now = time.monotonic()
        if kind == QEvent.Type.MouseButtonDblClick:
            self._last_press = None
            return False
        pressed = kind == QEvent.Type.MouseButtonPress
        if self.clicks.is_echo(pressed, event.button(), now):
            self._echo_seen = now
            return True
        if not pressed:
            return False
        where, last = event.globalPosition().toPoint(), self._last_press
        self._last_press = (now, where, event.button())
        if (last is not None and last[2] == event.button() and now - last[0] < QApplication.doubleClickInterval() / 1000
                and (where - last[1]).manhattanLength() <= QApplication.startDragDistance()
                and now - self._echo_seen < 10.0 and self._takes_double(window, event.position().toPoint())):
            self._last_press = None
            from PySide6.QtGui import QGuiApplication, QMouseEvent
            self._made = QMouseEvent(QEvent.Type.MouseButtonDblClick, event.position(), event.scenePosition(),
                                     event.globalPosition(), event.button(), event.buttons(), event.modifiers())
            QGuiApplication.sendEvent(window, self._made)
            return True
        return False

    NEAR, QUICK = 12, 0.35                          # px beside the button, seconds: still a click

    def _quick_click(self, handle: QWindow, event, kind):
        """A quick click whose release came a little beside the button, because the mouse was already moving on, counts
        (v.8.19.0). Pressing, moving away slowly and letting go still does nothing."""
        if event.button() != Qt.MouseButton.LeftButton:
            return
        window, where = self._window_of(handle), event.position().toPoint()
        held, self._held = self._held, None
        if window is None or QApplication.activePopupWidget() is not None:
            return
        if kind != QEvent.Type.MouseButtonRelease:
            widget = window.childAt(where)
            while widget is not None and not isinstance(widget, QAbstractButton):
                widget = None if widget.isWindow() else widget.parentWidget()
            if widget is not None and widget.isEnabled() and not widget.property('on_press'):
                self._held = (widget, time.monotonic())
        elif held is not None and time.monotonic() - held[1] < self.QUICK:
            try:
                area, place = held[0].rect(), held[0].mapFrom(window, where)
            except RuntimeError:                    # the button is gone
                return
            if not area.contains(place) and area.adjusted(-self.NEAR, -self.NEAR, self.NEAR, self.NEAR).contains(place):
                QTimer.singleShot(0, held[0], held[0].click)        # after Qt is done with the release

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
                    QEvent.Type.MouseButtonDblClick) and isinstance(obj, QWindow):
            if self._clicks(obj, event, kind):
                return True                         # an echo, or a press turned into a double-click
            self._quick_click(obj, event, kind)
        if kind == QEvent.Type.ShortcutOverride:
            if isinstance(obj, QWidget) and event.modifiers() == Qt.KeyboardModifier.NoModifier:
                # Qt asks the focused control, then its parents up to the window, until one takes the key.
                widget = obj
                while widget is not None:
                    if keeps_key(widget, event.key()):
                        event.accept()
                        return True
                    if widget.isWindow():
                        break
                    widget = widget.parentWidget()
        elif kind == QEvent.Type.MouseButtonPress:
            window = obj.window() if isinstance(obj, QWidget) else \
                self._window_of(obj) if isinstance(obj, QWindow) else None
            if window is not None and window.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange):
                window.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, False)
        return False


_guard: _KeyGuard | None = None


def _key_guard():
    global _guard
    app = QApplication.instance()
    if _guard is None and app is not None:
        _guard = _KeyGuard(app)
        _guard.watch(app)
    return _guard


def panel() -> QFrame:
    frame = QFrame()
    frame.setProperty('role', 'panel')
    return frame


def page(widget: QWidget):
    """Mark a tab's top-level widget so it gets the window background."""
    widget.setObjectName('Page')
    widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)


def expanding(widget: QWidget) -> QWidget:
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    return widget


def set_role(widget: QWidget, role: str | None):
    """Change a widget's style role at runtime and refresh its look."""
    widget.setProperty('role', role)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


# ---------- showing a file or folder in Explorer (Windows) or Finder (Mac) ----------
# These never create anything: a file or folder that was moved or deleted gets a plain message instead
# (before V4.1 a missing "song.mp3" was made as an empty folder of that name). A tool that wants one of the
# output's standard folders opened even before it holds anything asks the guard for it (``guard.folder``).

def _launch(args: list[str]):
    subprocess.Popen(args, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def _file_manager(path: Path, select: bool):
    """Explorer or Finder: ``select`` shows the file selected in its folder, otherwise the folder is opened."""
    if system.IS_MAC:
        _launch(['open', '-R', str(path)] if select else ['open', str(path)])
    elif system.IS_WINDOWS:
        if select:
            _launch(['explorer', '/select,', str(path)])
        else:
            os.startfile(str(path))


def missing_text(path: Path, folder: bool = False) -> str:
    """What to say about a file or folder that is not there any more, and whether its own folder still is."""
    what = (texts.MISSING_FOLDER if folder else texts.MISSING_FILE).format(name=path.name)
    text = texts.MISSING.format(what=what, manager=file_manager_name())
    if path.parent.is_dir():
        return f'{text}\n\n{texts.FOLDER_STILL_THERE.format(folder=path.parent)}'
    return f'{text}\n\n{texts.FOLDER_GONE_TOO.format(folder=path.parent)}'


def file_manager_name() -> str:
    """Explorer or Finder, in the language in use (``system.FILE_MANAGER`` is the English name)."""
    return texts.FINDER if system.IS_MAC else texts.EXPLORER


_kept: set = set()     # windows opened without a parent: Python would delete them as soon as the call returns


def keep_until_closed(window: QWidget) -> QWidget:
    """Keep a window that does not wait (``open``) alive until it is closed, also when it has no parent."""
    _kept.add(window)
    window.destroyed.connect(lambda *_: _kept.discard(window))
    if hasattr(window, 'finished'):
        window.finished.connect(lambda *_: _kept.discard(window))
    return window


def _say_missing(parent, path: Path, folder: bool) -> QMessageBox:
    """A plain message (it does not wait: the window keeps working), with "Open containing folder" only when that
    folder still exists."""
    box = QMessageBox(QMessageBox.Icon.Information, texts.NOT_FOUND_TITLE, missing_text(path, folder),
                      QMessageBox.StandardButton.Close, parent)
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                | Qt.TextInteractionFlag.TextSelectableByKeyboard)
    if path.parent.is_dir():
        containing = box.addButton(texts.OPEN_CONTAINING_FOLDER, QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(containing)

        def clicked(which):
            if which is containing:
                _file_manager(path.parent, select=False)
        box.buttonClicked.connect(clicked)
    keep_until_closed(box).open()
    return box


def open_folder(path, parent: QWidget | None = None) -> bool:
    """Open an existing folder in Explorer or Finder. A folder that is gone is not made again: a message says so.
    Returns True when the file manager was asked to open it."""
    path = Path(path)
    if path.is_dir():
        _file_manager(path, select=False)
        return True
    _say_missing(parent, path, folder=True)
    return False


def show_file(path, parent: QWidget | None = None) -> bool:
    """Show a file selected in Explorer or Finder (a folder is simply opened). A file that was moved or deleted is
    never made again: a message says so and offers to open the folder it was in, if that folder still exists.
    Returns True when the file manager was asked to show it."""
    path = Path(path)
    if path.is_file():
        _file_manager(path, select=True)
        return True
    if path.is_dir():
        _file_manager(path, select=False)
        return True
    _say_missing(parent, path, folder=False)
    return False


BOX_ICON = 28               # px: a question's sign
# Qt's four kinds of message box -> (icon, palette colour): core.style hands these out as the standard signs, so every
# QMessageBox of the app has them, whoever opens it (v.8.10.0; before, Qt's own glossy ones)
BOX_SIGNS = {'question': ('question', 'text'), 'information': ('info', 'text'), 'warning': ('warning', 'warning'),
             'critical': ('error', 'danger')}


def box_icon(box: QMessageBox, key: str, colour: str = 'text'):
    """Another Lucide icon on a message box than its kind's own (``BOX_SIGNS``)."""
    from . import icons
    pixmap = icons.line_icon(key, theme_palette()[colour], BOX_ICON)
    if pixmap is not None:
        box.setIconPixmap(pixmap)


def confirm(parent, title: str, text: str, default_no: bool = True, *, yes: str = '', no: str = '', never: str = '',
            on_never=None) -> bool:
    """A question answered with Yes or No, or with a key named after what it does (``yes='Change 2 files'``; then the
    other one says ``no``, or Cancel). ``never``: the words of a box to tick against being asked again; ``on_never()`` runs when
    it is ticked and the answer is yes."""
    if yes:
        box = QMessageBox(QMessageBox.Icon.Question, title, text, parent=parent)
        do = box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
        leave = (box.addButton(no, QMessageBox.ButtonRole.RejectRole) if no else
                 box.addButton(QMessageBox.StandardButton.Cancel))
        box.setDefaultButton(leave if default_no else do)
        box.setEscapeButton(leave)
        box.exec()
        return box.clickedButton() is do
    buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    default = QMessageBox.StandardButton.No if default_no else QMessageBox.StandardButton.Yes
    if never:
        box = QMessageBox(QMessageBox.Icon.Question, title, text, buttons, parent)
        box.setDefaultButton(default)
        tick = QCheckBox(never, box)            # (its own name: a box only setCheckBox knows is deleted at once, and crashes)
        box.setCheckBox(tick)
        agreed = box.exec() == QMessageBox.StandardButton.Yes
        if agreed and tick.isChecked():
            on_never()
        return agreed
    return QMessageBox.question(parent, title, text, buttons, default) == QMessageBox.StandardButton.Yes


def info(parent, title: str, text: str):
    QMessageBox.information(parent, title, text)


def error(parent, title: str, text: str):
    QMessageBox.warning(parent, title, text)


# ---------- newer helpers (tables, empty states, segmented switches, icons) ----------

HEADER_ROOM = 24     # px around a header's text: the section padding (8 + 8) and a little air


def header_width(header, column: int) -> int:
    """The width a table header section needs to show its whole text and the sort arrow."""
    text = header.model().headerData(column, Qt.Orientation.Horizontal) if header.model() else ''
    width = header.fontMetrics().horizontalAdvance(str(text or '')) + HEADER_ROOM
    # Qt's own measure knows the letters a skin gives headers (typewriter, bold); asked without the sort arrow, or every
    # column of a sortable list would keep 20 px free for it
    arrow = header.isSortIndicatorShown()
    header.setSortIndicatorShown(False)
    try:
        return max(width, header.sectionSizeHint(column))
    finally:
        header.setSortIndicatorShown(arrow)


class RowDelegate(QStyledItemDelegate):
    """Gives the rows of a tree the same height as the rows of a table, and draws a skin's row lines."""

    def __init__(self, parent=None, row_height: int = 30):
        super().__init__(parent)
        self.row_height = row_height

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        from . import theme
        return QSize(size.width(), max(size.height(), self.row_height - theme.skin().row_trim))

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        row_line(painter, option.rect)


CELL_PAD = 5         # px added on both sides of a list cell: with Qt's own 3 its words start 8 px in, like the header's
ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


class ListHeader(QHeaderView):
    """A list's header whose words stand over the column's cells (v.8.10.0): on the right above numbers that line up on
    the right. ``right``: those columns; one whose cells are right-aligned is also noticed once there are rows."""

    def __init__(self, view):
        super().__init__(Qt.Orientation.Horizontal, view)
        self.right: set[int] = set()
        self.lead: dict[int, int] = {}      # section -> px its words start further right (something stands before them)
        self._blank = False                 # drawing a section without its words

    def setModel(self, model):     # noqa: N802 (Qt's name)
        super().setModel(model)
        if model is not None:
            model.rowsInserted.connect(self._look)
            model.modelReset.connect(self._look)

    def _look(self, _parent=None, first: int = 0, _last=None):
        """Read the alignment of the first song's cells (a folder row is one title, so its first song counts)."""
        if first:
            return                      # more of the same rows
        model = self.model()
        parent = row = QModelIndex()
        while model.rowCount(row):
            parent, row = row, model.index(0, 0, row)
        found = {column for column in range(model.columnCount()) if row.isValid() and
                 int(model.index(0, column, parent).data(Qt.ItemDataRole.TextAlignmentRole) or 0)
                 & Qt.AlignmentFlag.AlignRight.value}
        if found - self.right:
            self.right |= found
            self.viewport().update()

    def initStyleOptionForIndex(self, option, section):     # noqa: N802 (Qt's name)
        super().initStyleOptionForIndex(option, section)
        if self._blank:
            option.text = ''
        if section in self.right:
            option.textAlignment = ALIGN_RIGHT
            option.sortIndicator = option.SortIndicator.None_       # drawn by paintSection: Qt's lies over the words

    def paintSection(self, painter, rect, section):     # noqa: N802 (Qt's name)
        painter.save()
        if lead := self.lead.get(section):
            self._blank = True
            super().paintSection(painter, rect, section)
            self._blank = False
            painter.setClipRect(rect.adjusted(lead + CELL_PAD, 0, 0, 0))    # (not the second one's own left edge)
            rect = rect.adjusted(lead, 0, 0, 0)
        super().paintSection(painter, rect, section)
        painter.restore()
        if section not in self.right or not self.isSortIndicatorShown() or self.sortIndicatorSection() != section:
            return
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor, QPolygonF
        up = 1 if self.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder else -1
        x, y = rect.left() + 6, rect.top() + rect.height() / 2
        painter.save()
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme_palette()['text']))
        painter.drawPolygon(QPolygonF([QPointF(x - 3.5, y + 2 * up), QPointF(x + 3.5, y + 2 * up), QPointF(x, y - 2 * up)]))
        painter.restore()


def row_line(painter, rect):
    """The thin line under a list row, in the skins that have one (Pocket synth)."""
    from PySide6.QtGui import QColor
    from . import theme
    if theme.skin().row_lines:
        painter.fillRect(rect.left(), rect.bottom(), rect.width(), 1, QColor(theme.PALETTE['line']))


PROGRESS_ROLE = Qt.ItemDataRole.UserRole + 20     # a cell's progress 0-100 for ProgressCellDelegate; None hides it


class ProgressCellDelegate(RowDelegate):
    """A cell that shows a thin progress bar beside its text while it has a ``PROGRESS_ROLE`` value (Convert's status:
    "Converting 40%" and its own bar, redesign step 6). The bar sits on the right; in a cell too narrow for both it
    runs along the bottom instead, so the text is never covered."""

    BAR = 110       # px: the bar's width when there is room

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        value = index.data(PROGRESS_ROLE)
        if value is None:
            return
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor
        from . import theme
        rect = option.rect
        text = option.fontMetrics.horizontalAdvance(str(index.data() or '')) + 24
        width = min(self.BAR, rect.width() // 3)
        if rect.width() - width - 10 >= text:
            bar = QRectF(rect.right() - 10 - width, rect.center().y() - 2, width, 4)
        else:
            bar = QRectF(rect.left() + 6, rect.bottom() - 4, max(0, rect.width() - 12), 3)
        painter.save()
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.BORDER))
        painter.drawRoundedRect(bar, theme.RADIUS_SMALL, theme.RADIUS_SMALL)
        done = max(0.0, min(100.0, float(value))) / 100
        if done:
            painter.setBrush(QColor(theme.PRIMARY))
            painter.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * done, bar.height()),
                                    theme.RADIUS_SMALL, theme.RADIUS_SMALL)
        painter.restore()


class TagDelegate(RowDelegate):
    """Shows a cell's text as a small square chip (BPM & Key's Camelot codes, redesign step 6). The text keeps the
    cell's own colour (dim when unsure); a cell without a value ("—" or empty) stays plain text."""

    PLAIN = ('', '—')

    def paint(self, painter, option, index):
        text = str(index.data() or '')
        if text in self.PLAIN:
            super().paint(painter, option, index)
            return
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPen
        from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem
        from . import theme
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ''                                          # the row's background and selection only
        widget = option.widget
        (widget.style() if widget else QApplication.style()).drawControl(
            QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        row_line(painter, option.rect)
        metrics = option.fontMetrics
        height = metrics.height() + 2
        # on whole-pixel positions plus a half, so the 1 px outline is one crisp line (not two half-strength ones)
        tag = QRectF(option.rect.left() + 8.5, round(option.rect.center().y() - height / 2) + 0.5,
                     metrics.horizontalAdvance(text) + 14, height)
        foreground = index.data(Qt.ItemDataRole.ForegroundRole)
        colour = foreground.color() if hasattr(foreground, 'color') else QColor(foreground or theme.LIST_TEXT)
        painter.save()
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.PALETTE['line_strong']), 1))
        painter.setBrush(QColor(theme.PALETTE['field']))
        painter.drawRoundedRect(tag, theme.RADIUS_SMALL, theme.RADIUS_SMALL)
        painter.setPen(colour)
        painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()


def style_table(view, row_height: int = 30):
    """Consistent table look: no grid or row numbers, headers over their cells (``ListHeader``), whole-row selection.
    Also used for tree lists (folders that open), which have no row numbers or grid to hide. Call it before setting up
    the columns: the list gets a new header here."""
    from PySide6.QtWidgets import QAbstractItemView, QTableView
    from . import theme
    if isinstance(view, QTableView):
        view.verticalHeader().setVisible(False)
        def rows():         # a skin may have lower rows (Tag desk); changed again when the skin changes
            height = row_height - theme.skin().row_trim
            view.verticalHeader().setMinimumSectionSize(height)
            view.verticalHeader().setDefaultSectionSize(height)
        theme.bind(view, rows)
        view.setItemDelegate(RowDelegate(view, row_height))
        view.setShowGrid(False)
        header = ListHeader(view)
        header.setSectionsClickable(True)
        view.setHorizontalHeader(header)
    else:
        view.setUniformRowHeights(True)
        view.setItemDelegate(RowDelegate(view, row_height))
        theme.bind(view, view.scheduleDelayedItemsLayout)       # a skin may have lower rows (Tag desk)
        header = ListHeader(view)
        header.setSectionsClickable(view.header().sectionsClickable())
        view.setHeader(header)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setHighlightSections(False)
    header.setMinimumHeight(32)
    view.setAlternatingRowColors(True)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setWordWrap(False)


class EmptyHint(QLabel):
    """A quiet message in the middle of an empty table; hides itself when rows appear."""

    def __init__(self, view, text: str):
        super().__init__(text, view.viewport())
        from PySide6.QtCore import QEvent
        self._resize_event = QEvent.Type.Resize
        self.view = view
        self.setProperty('role', 'empty')
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        model = view.model()
        for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset, model.layoutChanged):
            signal.connect(self.refresh)
        view.viewport().installEventFilter(self)
        self.refresh()

    def eventFilter(self, obj, event):
        if event.type() == self._resize_event:
            self.setGeometry(obj.rect().adjusted(40, 0, -40, 0))
        return False

    def refresh(self, *_):
        self.setGeometry(self.view.viewport().rect().adjusted(40, 0, -40, 0))
        self.setVisible(self.view.model().rowCount() == 0)


# ---------- new rows fade in (v.8.2.0) ----------

ROW_FADE_MS = 200       # new list rows fade in (v.8.2.0)
ROW_FADE_MAX = 60       # rows fading at once: more arriving together (a folder of hundreds) simply appear
ROW_FADE_QUIET = 2.0    # seconds after the app started in which new rows simply appear (never at start-up)
_STARTED = time.monotonic()


class _RowVeil(QWidget):
    """The see-through layer of ``RowFadeIn``: covers each new row with the list's own background colour, less and
    less. It lies over the whole list (above the cells' own widgets, such as Download's progress bars) and ignores the
    mouse."""

    def __init__(self, fade: RowFadeIn):
        super().__init__(fade.view.viewport())
        self.fade = fade
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event):                # noqa: N802 (Qt's name)
        from PySide6.QtGui import QColor, QPainter
        painter = QPainter(self)
        offset = self.pos()
        for band, cover in self.fade.bands():
            colour = QColor(theme_palette()['background'])
            colour.setAlphaF(cover)
            painter.fillRect(band.translated(-offset), colour)


class RowFadeIn(QObject):
    """New rows of a list fade in over 200 ms when files are added (v.8.2.0: Library, Convert, BPM & Key, Download).

    It works with any list and whatever its delegates and ``drawRow`` paint (Library's unsaved-row tint and edge,
    Convert's progress bars, the Camelot tags, Download's cell widgets): the rows are drawn as always, and a short-lived
    ``_RowVeil`` covers each new row with the list's background colour, from fully to not at all. That looks exactly
    like the row's opacity rising from 0 to 1 over the empty list. More rows arriving during a fade join it, and the
    rows already fading carry on from where they had got to.

    Only while the list is on screen, with motion on (``core.motion``) and not in the first seconds after start-up; at
    most ``ROW_FADE_MAX`` rows at a time (the rest appear at once, so hundreds of rows cost nothing). Once it ends
    nothing is left: the layer is deleted and the rows forgotten; only a quick check per added row remains."""

    def __init__(self, view):
        super().__init__(view)
        self.setObjectName('RowFadeIn')
        self.view = view
        self._rows: list = []         # (QPersistentModelIndex, how much of the row showed when this fade began)
        self._value = 0.0             # how far the fade has got (0-1, eased)
        self._veil: _RowVeil | None = None
        view.model().rowsInserted.connect(self._inserted)

    # ----- rows coming -----
    def _inserted(self, parent, first, last):
        if len(self._rows) >= ROW_FADE_MAX or not self.view.isVisible():
            return
        from . import motion
        if time.monotonic() - _STARTED < ROW_FADE_QUIET or not motion.enabled():
            return
        from PySide6.QtCore import QPersistentModelIndex
        under_way = motion.running(self, 'rows') is not None
        if under_way and self._value > 0:           # the rows already fading carry on from where they are
            self._rows = [(row, self.shown(start)) for row, start in self._rows if row.isValid()]
        model = self.view.model()
        last = min(last, first + ROW_FADE_MAX - len(self._rows) - 1)
        self._rows += [(QPersistentModelIndex(model.index(number, 0, parent)), 0.0)
                       for number in range(first, last + 1)]
        if not under_way or self._value > 0:        # (rows added before the first frame simply join that fade)
            self._start()

    def _start(self):
        from . import motion
        self._value = 0.0
        if self._veil is None:
            self._veil = _RowVeil(self)
            self._veil.setGeometry(self.view.viewport().rect())
            self._veil.show()
            self.view.viewport().installEventFilter(self)     # cells' widgets made during the fade go under it
        self._place()
        self._veil.update()
        motion.tween(self, 'rows', 0.0, 1.0, self._step, duration=ROW_FADE_MS, done=self._end)

    def _step(self, value):
        self._value = value
        if self._veil is None:
            return
        if self._place():
            self._veil.update()
            return
        from PySide6.QtGui import QRegion
        region = QRegion()
        offset = self._veil.pos()
        for band, _cover in self.bands(every=True):
            region += band.translated(-offset)
        self._veil.update(region)

    def _end(self):
        veil, self._veil = self._veil, None
        self._rows, self._value = [], 0.0
        self.view.viewport().removeEventFilter(self)
        if veil is not None:
            veil.hide()                             # the rows below are drawn once more, now fully
            veil.deleteLater()

    def eventFilter(self, viewport, event):     # noqa: N802 (Qt's name)
        if event.type() == QEvent.Type.ChildAdded and self._veil is not None and event.child() is not self._veil:
            self._veil.raise_()                     # a cell's widget (Download's progress bar) for a new row
        return False

    def _place(self) -> bool:
        """Keep the layer over the whole list and above the cells' own widgets (new ones come after it; scrolling
        moves it with them). True if it had to move or grow."""
        viewport = self.view.viewport()
        moved = self._veil.geometry() != viewport.rect()
        if moved:
            self._veil.setGeometry(viewport.rect())
        children = viewport.children()
        if children and children[-1] is not self._veil:
            self._veil.raise_()
        return moved

    # ----- what is drawn -----
    def shown(self, start: float) -> float:
        """How much of a row shows now (0-1), for a row that showed ``start`` when this fade began."""
        return start + (1.0 - start) * self._value

    def opacity(self, row: int, parent=None) -> float:
        """How much of this row shows now (1 for a row that is not fading)."""
        for persistent, start in self._rows:
            if persistent.isValid() and persistent.row() == row and \
                    (parent is None or persistent.parent() == parent):
                return self.shown(start)
        return 1.0

    def bands(self, every: bool = False):
        """(the row's band across the list, how much of it is still covered) for each fading row on screen."""
        for persistent, start in self._rows:
            cover = 1.0 - self.shown(start)
            if not persistent.isValid() or (cover <= 0 and not every):
                continue
            band = self._band(persistent)
            if band is not None:
                yield band, cover

    def _band(self, persistent):
        from PySide6.QtCore import QRect
        view = self.view
        header = view.header() if isinstance(view, QTreeView) else view.horizontalHeader()
        column = 0
        while column < header.count() - 1 and header.isSectionHidden(column):
            column += 1                             # a list whose first column is hidden
        rect = view.visualRect(view.model().index(persistent.row(), column, persistent.parent()))
        viewport = view.viewport().rect()
        if rect.height() <= 0 or not viewport.intersects(QRect(0, rect.top(), viewport.width(), rect.height())):
            return None                             # inside a closed folder, or scrolled out of sight
        return QRect(0, rect.top(), viewport.width(), rect.height())


def fade_new_rows(view) -> RowFadeIn:
    """Make the rows added to ``view`` fade in (``RowFadeIn``); once per list."""
    fade = view.findChild(QObject, 'RowFadeIn', Qt.FindChildOption.FindDirectChildrenOnly)
    return fade if isinstance(fade, RowFadeIn) else RowFadeIn(view)


def add_box_button(box, icon, name: str, tip: str, slot) -> QToolButton:
    """A small button inside a text box, on its right (v.8.4.0). Qt's own buttons inside a text box (``addAction``)
    draw themselves with no hover look; this one is round and fades its hover look like every button (owner's rule).
    Hidden at first; while it shows, the text stops short of it (show one at a time when a box has several)."""
    from PySide6.QtWidgets import QHBoxLayout
    button = _BoxButton(box)
    button.setProperty('fieldbutton', True)
    button.setIcon(icon)
    button.setIconSize(QSize(16, 16))
    button.setToolTip(tip)
    button.setAccessibleName(name)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # like Qt's own: the keyboard keeps typing in the box
    button.clicked.connect(lambda _=False: slot())
    inside = box.layout()
    if inside is None:
        inside = QHBoxLayout(box)
        inside.setContentsMargins(0, 0, 4, 0)
        inside.addStretch()
    inside.addWidget(button)
    button.setVisible(False)
    return button


class _BoxButton(QToolButton):
    """``add_box_button``'s button: while it shows, its text box's text stops short of it."""

    def setVisible(self, visible: bool):     # noqa: N802 (Qt's name)
        super().setVisible(visible)
        box = self.parentWidget()
        if box is not None:
            margins = box.textMargins()
            box.setTextMargins(margins.left(), margins.top(), self.sizeHint().width() + 4 if visible else 0,
                               margins.bottom())


class _Segment(QPushButton):
    """One part of a ``Segmented``. The chosen part's text is semi-bold (theme.QSS), which Qt does not count when it
    sizes the button: the room for the bolder text is added here, so a long word (Español (México)) is never cut."""

    def sizeHint(self):     # noqa: N802 (Qt's name)
        from PySide6.QtGui import QFont, QFontMetrics
        hint = super().sizeHint()
        bold = QFont(self.font())
        bold.setWeight(QFont.Weight.DemiBold)
        extra = QFontMetrics(bold).horizontalAdvance(self.text()) - self.fontMetrics().horizontalAdvance(self.text())
        return QSize(hint.width() + max(0, extra), hint.height())


class Segmented(QWidget):
    """Two or more joined toggle buttons, exactly one checked (like Audio | Video)."""

    def __init__(self, options: list[tuple[str, str]], value: str | None = None, parent=None):
        from PySide6.QtWidgets import QButtonGroup, QHBoxLayout
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        for number, (key, text) in enumerate(options):
            item = _Segment(text)
            item.setCheckable(True)
            item.setAutoExclusive(True)         # (the group sees to that; it makes them radio buttons to a screen reader)
            item.setProperty('role', 'segment')
            item.setProperty('place', 'first' if number == 0 else 'last' if number == len(options) - 1 else 'middle')
            item.setCursor(Qt.CursorShape.PointingHandCursor)
            tab_focus(item)
            self.group.addButton(item)
            self.buttons[key] = item
            layout.addWidget(item)
        self.set_value(value or options[0][0])

    def setAccessibleName(self, name: str):     # noqa: N802 (Qt's name)
        """What is chosen here. The keyboard is always on one of the parts, so each of them says it too."""
        super().setAccessibleName(name)
        for item in self.buttons.values():
            item.setAccessibleDescription(name)

    def value(self) -> str:
        return next(key for key, item in self.buttons.items() if item.isChecked())

    def set_value(self, key: str):
        self.buttons.get(key, next(iter(self.buttons.values()))).setChecked(True)

    def on_change(self, slot):
        self.group.buttonToggled.connect(lambda _button, checked: checked and slot(self.value()))


def glyph_icon(key: str, color: str, active: str | None = None, size: int = 18):
    """A sidebar icon (Lucide, ``core.icons``): ``color`` normally, ``active`` while its page is open."""
    from PySide6.QtGui import QIcon
    from . import icons
    icon = QIcon()
    normal, checked = icons.line_icon(key, color, size), icons.line_icon(key, active or color, size)
    if normal:
        icon.addPixmap(normal, QIcon.Mode.Normal, QIcon.State.Off)
        icon.addPixmap(checked, QIcon.Mode.Normal, QIcon.State.On)
    return icon


class CellProgress(QWidget):
    """A progress bar for table cells: vertically centred, with the same calls as QProgressBar."""

    def __init__(self, parent=None):
        from PySide6.QtWidgets import QHBoxLayout, QProgressBar
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 10, 0)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        layout.addWidget(self.bar)

    def setRange(self, low, high):
        self.bar.setRange(low, high)

    def setValue(self, value):
        self.bar.setValue(value)

    def value(self):
        return self.bar.value()

    def maximum(self):
        return self.bar.maximum()


# ---------- on/off switch (redesign step 1) ----------

class Switch(QAbstractButton):
    """An on/off switch for a setting that applies at once (a check box is for picking items, or when a Save button
    confirms). A painted track with a thumb that slides in 150 ms, ease-out (``core.motion``; it jumps with Reduce
    Motion, with the Animations setting off, and while hidden). Optional text to its right, which is also its name for
    screen readers. Space toggles it once it has the keyboard focus (Tab), which shows a ring around the track."""

    TRACK_W, TRACK_H = 34, 18       # px, as in the style tile
    THUMB = 12
    MARGIN = 4                      # room for the focus ring
    GAP = 9                         # between the track and the text

    def __init__(self, text: str = '', checked: bool = False, parent: QWidget | None = None, tip: str = ''):
        super().__init__(parent)
        self._position = 1.0 if checked else 0.0       # 0 = off (left), 1 = on (right); between while sliding
        self._hover = 0.0                               # 0 = resting colours, 1 = hover colours; between while fading
        self.setCheckable(True)
        self.setText(text)
        self.setChecked(checked)
        if text:
            self.setAccessibleName(text)
        if tip:
            self.setToolTip(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        tab_focus(self)
        self.toggled.connect(self._slide)                # a click or Space (Qt skips checkStateSet for those)

    def checkStateSet(self):
        """Qt calls this when ``setChecked`` changes the state, also while signals are blocked (a page showing a
        remembered setting, or the Limiter staying on until the owner says yes), so the thumb always follows."""
        super().checkStateSet()
        self._slide(self.isChecked())

    def sizeHint(self) -> QSize:
        width = self.MARGIN * 2 + self.TRACK_W
        if self.text():
            width += self.GAP + self.fontMetrics().horizontalAdvance(self.text())
        return QSize(width, max(self.TRACK_H + self.MARGIN * 2, self.fontMetrics().height()))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def thumb_position(self) -> float:
        return self._position

    def _slide(self, on: bool):
        from . import motion
        target = 1.0 if on else 0.0
        if not self.isVisible():
            motion.stop(self, 'thumb')
            self._move(target)
            return
        motion.tween(self, 'thumb', self._position, target, self._move, duration=motion.QUICK)

    def _move(self, value: float):
        self._position = value
        self.update()

    def hover_amount(self) -> float:
        return self._hover

    def enterEvent(self, event):     # noqa: N802 (Qt's name)
        super().enterEvent(event)
        self._fade_hover(1.0)

    def leaveEvent(self, event):     # noqa: N802 (Qt's name)
        super().leaveEvent(event)
        self._fade_hover(0.0)

    def _fade_hover(self, target: float):
        """The hover colours fade in and out over 100 ms like every button's (v.8.4.0); they jump without motion."""
        from . import motion

        def step(value):
            self._hover = value
            self.update()
        motion.tween(self, 'hover', self._hover, target, step, duration=motion.HOVER)

    def track_rect(self):
        from PySide6.QtCore import QRectF
        return QRectF(self.MARGIN, (self.height() - self.TRACK_H) / 2, self.TRACK_W, self.TRACK_H)

    def paintEvent(self, event):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter, QPen
        from . import theme
        p = theme.PALETTE
        amount = self._position
        if not self.isEnabled():
            track, edge, thumb, words = (p['background'], p['border'],
                                         p['border'] if amount < 0.5 else p['faint'], p['faint'])
        else:
            rest = theme.mix(p['line_strong'], p['text'], self._hover)     # darker while the mouse is on it
            on = theme.mix(p['primary'], p['primary_hover'], self._hover)
            track = theme.mix(p['field'], on, amount)
            edge = theme.mix(rest, on, amount)
            thumb = theme.mix(rest, p['on_primary'], amount)
            words = p['text']
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.track_rect()
        corner = theme.RADIUS_SWITCH        # square-ish like a hi-fi toggle, or a pill: the skin's
        painter.setPen(QPen(QColor(edge), 1))
        painter.setBrush(QColor(track))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), corner, corner)
        inset = (self.TRACK_H - self.THUMB) / 2
        travel = self.TRACK_W - 2 * inset - self.THUMB
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(thumb))
        painter.drawRoundedRect(QRectF(rect.left() + inset + travel * amount, rect.top() + inset, self.THUMB, self.THUMB),
                                max(0, corner - 1), max(0, corner - 1))
        if self.text():
            painter.setPen(QColor(words))
            left = int(rect.right()) + self.GAP
            painter.drawText(left, 0, self.width() - left, self.height(),
                             int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.text())
        painter.end()


class Turning:
    """In front of a button class with a ›: it points right, and turns 90° (down) while what it opens is open, over
    ``motion.NORMAL`` like a folder's arrow in the lists; turned round half-way, it goes on from there. It jumps with
    Reduce Motion or the Animations setting off. The class draws it in ``_draw``."""

    _open = False
    _angle = 0.0

    def is_open(self) -> bool:
        return self._open

    def angle(self) -> float:
        return self._angle

    def set_open(self, open_: bool):
        from . import motion
        self._open = bool(open_)
        target = 90.0 if self._open else 0.0
        if not self.isVisible():  # pyright: ignore[reportAttributeAccessIssue] (the button class behind this one has it)
            motion.stop(self, 'chevron')
            self._turn(target)
            return
        motion.tween(self, 'chevron', self._angle, target, self._turn, duration=motion.NORMAL)

    def _turn(self, angle: float):
        self._angle = angle
        self._draw()  # pyright: ignore[reportAttributeAccessIssue]


class MenuArrow(Turning, QToolButton):
    """A small › that turns down while its menu is open (the sidebar's, on the Player's button). ``colour()`` gives its
    colour each time it is drawn."""

    SIZE = 16                       # px, the arrow's square

    def __init__(self, colour, parent: QWidget | None = None):
        super().__init__(parent)  # pyright: ignore[reportCallIssue]
        self._colour = colour
        self.setProperty('navmenu', True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(self.SIZE, self.SIZE))
        tab_focus(self)
        self.retheme = self._draw       # a theme switch redraws it
        self._draw()

    def follow(self, menu):
        """Point down until ``menu``, which opens now, closes, however it does."""
        menu.aboutToHide.connect(lambda: self.set_open(False))
        self.set_open(True)

    def redraw(self, *_):
        self._draw()

    def _draw(self):
        self.setIcon(chevron_icon(self._angle, self._colour(), self.SIZE))


class FoldButton(Turning, QPushButton):
    """A quiet button that opens and closes a fold-out ("Adjust bands ›"): the › on its right turns 90° (pointing
    down) while open, over ``motion.NORMAL`` (it jumps with Reduce Motion or the Animations setting off). The owner
    calls ``set_open`` when the fold-out opens or closes; the text stays the same, screen readers hear the state from
    the accessible description."""

    SIZE = 14                       # px, the chevron's square

    def __init__(self, text: str, slot=None, tip: str = ''):
        super().__init__(text)  # pyright: ignore[reportCallIssue]
        self.setProperty('role', 'ghost')
        self.setAccessibleName(text)
        if slot:
            self.clicked.connect(slot)
        if tip:
            self.setToolTip(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)      # the icon (the ›) after the words
        self.setIconSize(QSize(self.SIZE, self.SIZE))
        tab_focus(self)
        self.retheme = self._draw       # a theme switch redraws the chevron
        self._draw()

    def set_open(self, open_: bool):
        super().set_open(open_)
        self.setAccessibleDescription(texts.OPEN if self._open else texts.CLOSED)

    def _draw(self):
        from . import theme
        self.setIcon(chevron_icon(self._angle, theme.PALETTE['muted'], self.SIZE))


def chevron_icon(angle: float, colour: str, size: int = 14):
    """A small › drawn with round ends, turned by ``angle`` degrees (90 points down): FoldButton's and MenuButton's.
    Disabled, it takes the faint text colour (like a disabled button's words)."""
    from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
    from . import theme

    def draw(shade: str) -> QPixmap:
        scale = 2
        pixmap = QPixmap(size * scale, size * scale)
        pixmap.setDevicePixelRatio(scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(size / 2, size / 2)
        painter.rotate(angle)
        pen = QPen(QColor(shade), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        path = QPainterPath()
        path.moveTo(-2, -4)
        path.lineTo(2, 0)
        path.lineTo(-2, 4)
        painter.drawPath(path)
        painter.end()
        return pixmap
    icon = QIcon(draw(colour))
    icon.addPixmap(draw(theme.PALETTE['faint']), QIcon.Mode.Disabled)
    return icon


class MenuButton(QPushButton):
    """A button that opens a small menu (``self.menu``): "Open folder ▾", the arrow beside Download. The ▾ is drawn
    after the words (alone when there are none). The menu opens under the button, or over it with ``up=True`` (rows at
    the bottom of a page), lined up with its left edge, or its right edge with ``align='right'``."""

    def __init__(self, text: str = '', role: str | None = None, tip: str = '', *, up: bool = False,
                 align: str = 'left', parent: QWidget | None = None):
        super().__init__(text, parent)
        from PySide6.QtWidgets import QMenu
        from . import theme
        if role:
            self.setProperty('role', role)
        if tip:
            self.setToolTip(tip)
        self.setAccessibleName(text or tip)
        self.setAccessibleDescription(texts.OPENS_MENU)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)      # the ▾ after the words
        theme.bind(self, lambda: self.setIcon(chevron_icon(
            90, theme.PALETTE['on_primary' if role == 'primary' else 'muted' if role in ('ghost', 'icon') else 'key_arrow'])))     # (quiet: on the page itself)
        self.setIconSize(QSize(14, 14))
        tab_focus(self)
        self.up, self.align = up, align
        self.menu = QMenu(self)
        self.menu.setToolTipsVisible(True)
        opens_menu(self, self.show_menu)

    def add_action(self, text: str, slot, tip: str = ''):
        from PySide6.QtGui import QAction
        action = QAction(text.replace('&', '&&'), self.menu)        # "&" marks a letter otherwise ("R&B/Soul")
        action.triggered.connect(slot)
        if tip:
            action.setToolTip(tip)
        self.menu.addAction(action)
        return action

    def show_menu(self):
        drop_menu(self.menu, self, up=self.up, right=self.align == 'right', gap=4)


class SplitButton(QWidget):
    """The page's main button with a small arrow on its right that opens a menu of other ways to do it ("Download" +
    "Download as album"). ``main`` is the button, ``arrow`` the MenuButton; both are main buttons joined into one."""

    def __init__(self, text: str, slot, arrow_tip: str):
        super().__init__()
        from PySide6.QtWidgets import QHBoxLayout
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.main = button(text, slot, 'primary')
        self.main.setProperty('split', 'main')
        self.arrow = MenuButton('', 'primary', arrow_tip, align='right')
        self.arrow.setProperty('split', 'arrow')
        layout.addWidget(self.main)
        layout.addWidget(self.arrow)


# ---------- settings rows (redesign step 4) ----------

def _set_property(widget: QWidget, name: str, value):
    """Change a style property and refresh the look (like ``set_role``). A frame's border can change with it (a row's
    thin line above), so it is also told its style changed, as Qt's own restyle does: only then does it take the
    border's width into its size (v.8.6.1; before, the second restyle each page got when moved into the window did
    that by chance, and a row whose place changed later sat 1 px off)."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        QApplication.sendEvent(widget, QEvent(QEvent.Type.StyleChange))


class SettingRow(QFrame):
    """One setting: its title, short notes in dim text under it, and its controls on the right. ``add_below`` puts a
    widget across the row's whole width under that line (a path box, release notes). ``sub=True``: a row inside a
    fold-out, indented. Rows sit in a ``SettingGroup``, which draws the thin lines between them."""

    def __init__(self, title: str, note: str | QLabel = '', *controls: QWidget, buddy: QWidget | None = None,
                 sub: bool = False):
        super().__init__()
        from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout
        self.setObjectName('SettingRow')
        self.setProperty('sub', sub)
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(32 if sub else 16, 10, 16, 10)
        self.outer.setSpacing(8)
        self.line = QHBoxLayout()
        self.line.setSpacing(8)
        self.texts = QVBoxLayout()
        self.texts.setSpacing(2)
        self.title = label(title, wrap=True)
        if buddy is not None:
            self.title.setBuddy(buddy)
        self.texts.addWidget(self.title)
        self.line.addLayout(self.texts, 1)
        self.outer.addLayout(self.line)
        self.note_labels: list[QLabel] = []
        if isinstance(note, QLabel) or note:
            self.add_note(note)
        for control in controls:
            self.add(control)
        if not title:
            self.title.setVisible(False)           # never shown: it has a parent already

    def add_note(self, note: str | QLabel) -> QLabel:
        """A line of dim text under the title (an existing label keeps its own role, e.g. 'ok' or 'error')."""
        if not isinstance(note, QLabel):
            note = label(note, 'dim', True)
        note.setWordWrap(True)
        self.texts.addWidget(note)
        self.note_labels.append(note)
        return note

    def add(self, control: QWidget) -> QWidget:
        """A control on the right, after the ones already there."""
        self.line.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        margins = self.outer.contentsMargins()          # a switch keeps room for its focus ring: its track still ends
        margins.setRight(16 - (Switch.MARGIN if isinstance(control, Switch) else 0))    # where the other controls do
        self.outer.setContentsMargins(margins)
        return control

    def add_below(self, widget: QWidget, at: int | None = None) -> QWidget:
        """A widget across the whole row under the title line (``at``: its place among the ones below)."""
        if at is None:
            self.outer.addWidget(widget)
        else:
            self.outer.insertWidget(1 + at, widget)
        return widget


class FoldRow(SettingRow):
    """A row that folds out more rows under it (Programs, Files created, Run tests). Click anywhere on it (or Tab to
    its › and press Space): ``body`` opens by height over ``motion.NORMAL`` and the › turns down; with Reduce Motion
    or the Animations setting off it jumps. Starts closed. Put rows in ``body_layout`` (``SettingRow(..., sub=True)``).
    ``opening``: just before the body shows, for a body that is only filled when someone looks."""
    opening = Signal()

    def __init__(self, title: str, note: str | QLabel = '', *controls: QWidget):
        super().__init__(title, note, *controls)
        from PySide6.QtWidgets import QVBoxLayout
        self.setProperty('fold', True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        for words in (self.title, *self.note_labels):
            words.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)   # a click folds, not selects
        self.chevron = FoldButton('', self.toggle)
        self.chevron.setAccessibleName(title)
        self.chevron.setAccessibleDescription(texts.CLOSED)
        self.add(self.chevron)
        self.body = QFrame()
        self.body.setObjectName('FoldBody')
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(0)
        self._open = False

    def add_note(self, note):
        note = super().add_note(note)
        if hasattr(self, 'chevron'):            # notes added later must not catch the click either
            note.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        return note

    def is_open(self) -> bool:
        return self._open

    def toggle(self):
        self.set_open(not self._open)

    def set_open(self, open_: bool):
        """Open or close the body; pressing again half-way turns round from where it got to."""
        from .unfold import unfold
        show = bool(open_)
        if show == self._open:
            return
        self._open = show
        self.chevron.set_open(show)
        if show:
            self.opening.emit()
        unfold(self, self.body, show)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.toggle()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mousePressEvent(self, event):
        event.accept()                          # so the release comes here


class SettingGroup(QWidget):
    """A short heading and one frame holding its rows, with a thin line between rows (not one box per setting).
    Call ``line_up()`` once the rows that don't apply on this computer are hidden."""

    def __init__(self, title: str):
        super().__init__()
        from PySide6.QtWidgets import QVBoxLayout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.heading = label(title, 'heading')
        layout.addWidget(self.heading)
        self.frame = QFrame()
        self.frame.setObjectName('SettingGroup')
        self.rows_layout = QVBoxLayout(self.frame)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(0)
        layout.addWidget(self.frame)
        self.rows: list[SettingRow] = []

    def add(self, row: SettingRow) -> SettingRow:
        self.rows_layout.addWidget(row)
        self.rows.append(row)
        if isinstance(row, FoldRow):
            self.rows_layout.addWidget(row.body)
            row.body.setVisible(False)          # closed at the start (it has a parent now)
        return row

    def line_up(self):
        """Lines between the rows shown, and rounded corners on the first and last (their hover shade)."""
        shown = [row for row in self.rows if not row.isHidden()]
        for index, row in enumerate(shown):
            first, last = index == 0, index == len(shown) - 1
            _set_property(row, 'place', 'only' if first and last else 'first' if first else 'last' if last else 'mid')
        for row in self.rows:
            if isinstance(row, FoldRow):
                inner = [child for child in row.body.findChildren(SettingRow) if child.parent() is row.body
                         and not child.isHidden()]
                for index, child in enumerate(inner):
                    _set_property(child, 'place', 'first' if index == 0 else 'mid')


# ---------- list pages, "Hi-fi silver" (v.8.5.0): status cells, file names, empty lists, the bottom strip ----------

STATUS_ROLE = Qt.ItemDataRole.UserRole + 21     # a status cell's kind for StatusDelegate (a key of STATUS_LOOKS)
STATUS_LOOKS = {                                # kind -> (icon, palette colour, semi-bold): never colour alone
    'unsaved': ('edit', 'warning', False), 'saved': ('check', 'teal', False), 'done': ('check', 'teal', False),
    'warning': ('error', 'warning', False), 'failed': ('warning', 'danger', True)}


def _cell_background(delegate, painter, option, index):
    """Draw a cell's background and selection only (its words are drawn by the caller)."""
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
    opt = QStyleOptionViewItem(option)
    delegate.initStyleOption(opt, index)
    opt.text = ''
    opt.icon = QIcon()
    widget = option.widget
    (widget.style() if widget else QApplication.style()).drawControl(
        QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
    row_line(painter, option.rect)


class StatusDelegate(ProgressCellDelegate):
    """A list's status cell, as in the style tile: an icon and its word in the kind's colour (``STATUS_ROLE``:
    Unsaved = pencil, Saved/Done = check, Failed = triangle), or, while ``PROGRESS_ROLE`` has a value, a progress bar
    across the cell with the cell's own words ("Converting 40%") readable inside it. Other cells are plain text."""

    BAR_HEIGHT = 18
    ICON = 14

    def paint(self, painter, option, index):
        from PySide6.QtCore import QPointF, QRectF
        from PySide6.QtGui import QColor, QFont, QFontMetrics, QPen
        from . import icons, theme
        p = theme.PALETTE
        progress = index.data(PROGRESS_ROLE)
        look = STATUS_LOOKS.get(index.data(STATUS_ROLE) or '')
        if progress is None and look is None:
            RowDelegate.paint(self, painter, option, index)
            return
        _cell_background(self, painter, option, index)
        text = str(index.data() or '')
        rect = option.rect.adjusted(8, 0, -8, 0)
        painter.save()
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        font = QFont(option.font)
        if progress is not None:
            bar = QRectF(rect.left() + 0.5, round(rect.center().y() - self.BAR_HEIGHT / 2) + 0.5,
                         max(0, rect.width() - 1), self.BAR_HEIGHT)
            painter.setPen(QPen(QColor(p['border']), 1))
            painter.setBrush(QColor(p['background']))
            painter.drawRoundedRect(bar, theme.RADIUS_SMALL, theme.RADIUS_SMALL)
            done = max(0.0, min(100.0, float(progress))) / 100
            if done:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(p['bar_fill']))
                painter.drawRoundedRect(QRectF(bar.x() + 1, bar.y() + 1, (bar.width() - 2) * done, bar.height() - 2),
                                        max(0, theme.RADIUS_SMALL - 1), max(0, theme.RADIUS_SMALL - 1))
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(QColor(p['text']))
            painter.drawText(bar, Qt.AlignmentFlag.AlignCenter,
                             QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(bar.width()) - 8))
        else:
            icon, colour_key, bold = look
            colour = QColor(p[colour_key])
            pixmap = icons.line_icon(icon, colour.name(), self.ICON)
            if pixmap is not None:
                painter.drawPixmap(QPointF(rect.left(), round(rect.center().y() - self.ICON / 2 + 0.5)), pixmap)
            font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Medium)
            painter.setFont(font)
            painter.setPen(colour)
            words = rect.adjusted(self.ICON + 5, 0, 0, 0)
            painter.drawText(words, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                             QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, words.width()))
        painter.restore()


def status_width(view, words) -> int:
    """How wide a ``StatusDelegate`` column must be to show the longest of ``words`` whole, with its icon."""
    from PySide6.QtGui import QFont, QFontMetrics
    view.ensurePolished()
    font = QFont(view.font())
    font.setWeight(QFont.Weight.DemiBold)               # the widest look (Failed)
    longest = max((QFontMetrics(font).horizontalAdvance(str(text)) for text in words), default=0)
    return 8 + StatusDelegate.ICON + 5 + longest + 8 + 1


class ElideMiddleDelegate(RowDelegate):
    """A column of file names: a name too long for its cell loses its middle ("Khruangbin & Leon B…2020].m4a"), so
    its start and its extension stay readable."""

    def initStyleOption(self, option, index):     # noqa: N802 (Qt's name)
        super().initStyleOption(option, index)
        option.textElideMode = Qt.TextElideMode.ElideMiddle


class EmptyState(EmptyHint):
    """``EmptyHint`` with a quiet line icon above its words (an empty list in the style tile)."""

    ICON, GAP = 24, 10

    def __init__(self, view, text: str, icon: str):
        self.icon_key = icon
        super().__init__(view, text)

    def resizeEvent(self, event):     # noqa: N802 (Qt's name)
        """The icon + words stand centred together; in a low list (Activity open) the words stand alone (v.8.10.0)."""
        super().resizeEvent(event)
        flags = int(self.alignment()) | int(Qt.TextFlag.TextWordWrap)
        words = self.fontMetrics().boundingRect(self.rect(), flags, self.text()).height()
        self.with_icon = self.height() >= self.ICON + self.GAP + words + 8
        self.setContentsMargins(0, self.ICON + self.GAP if self.with_icon else 0, 0, 0)

    def paintEvent(self, event):     # noqa: N802 (Qt's name)
        super().paintEvent(event)
        if not self.with_icon:
            return
        from PySide6.QtGui import QPainter
        from . import icons, theme
        rect = self.contentsRect()
        flags = int(self.alignment()) | int(Qt.TextFlag.TextWordWrap)
        words = self.fontMetrics().boundingRect(rect, flags, self.text())
        pixmap = icons.line_icon(self.icon_key, theme.PALETTE['muted'], self.ICON)
        if pixmap is not None:
            painter = QPainter(self)
            painter.drawPixmap(rect.center().x() - self.ICON // 2 + 1, words.top() - self.GAP - self.ICON, pixmap)
            painter.end()


def empty_layout(box):
    """Take everything out of a row or column; the widgets keep their parents until they get a new place. Not with ``takeAt``
    alone: Qt then goes on telling the old place when a widget's size changes, and its new place keeps the old size."""
    while box.count():
        widget = box.itemAt(0).widget()
        if widget is not None:
            box.removeWidget(widget)
        else:
            box.takeAt(0)


def set_stacked(widget: QWidget, on: bool):
    """A button in a column of buttons (v.8.16.0): its icon and words start at the left, in line with the others."""
    _set_property(widget, 'stacked', on)


def divider(vertical: bool = False, length: int = 18) -> QFrame:
    """A 1 px line: across a page (above an editor or the bottom strip), or upright between two toolbar groups."""
    line = QFrame()
    line.setProperty('role', 'divider')
    if vertical:
        line.setFixedSize(1, length)
    else:
        line.setFixedHeight(1)
    return line


def footer(margin: int = 28):
    """A list page's bottom strip, as in the style tile: a 1 px line across the page, then (in the returned layout,
    ``margin`` px from the sides and 12 px from the line) the page's row of buttons and its status line.
    Returns (strip, layout)."""
    from PySide6.QtWidgets import QVBoxLayout
    strip = QWidget()
    outer = QVBoxLayout(strip)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    outer.addWidget(divider())
    inner = QVBoxLayout()
    inner.setContentsMargins(margin, 12, margin, 12)
    inner.setSpacing(8)
    outer.addLayout(inner)
    return strip, inner
