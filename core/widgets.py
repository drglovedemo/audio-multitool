"""Small shared UI helpers so every tab looks and behaves the same."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractButton, QAbstractSlider, QApplication, QComboBox, QFrame, QLabel, QMessageBox,
                               QPushButton, QSizePolicy, QStyledItemDelegate, QTabBar, QTreeView, QWidget)

from . import system


def label(text: str = '', role: str | None = None, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty('role', role)
    widget.setWordWrap(wrap)
    widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


def heading(text: str) -> QLabel:
    return label(text.upper(), 'heading')


def button(text: str, slot=None, role: str | None = None, tip: str = '') -> QPushButton:
    widget = QPushButton(text)
    if role:
        widget.setProperty('role', role)
    if slot:
        widget.clicked.connect(slot)
    if tip:
        widget.setToolTip(tip)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    tab_focus(widget)
    return widget


def tab_focus(widget: QWidget):
    """Make a button reachable with the Tab key but not by a mouse click, so its keyboard focus ring (see
    ``core.theme``) appears only for people using the keyboard, never as a leftover after a click."""
    widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)


def shortcut_text(keys: str) -> str:
    """How a shortcut is written on this computer: "Ctrl+O" on Windows, "⌘O" on a Mac."""
    return QKeySequence(keys).toString(QKeySequence.SequenceFormat.NativeText)


def add_shortcut(parent: QWidget, keys: str, slot, shown_on: QWidget | None = None) -> QShortcut:
    """A keyboard shortcut written as "Ctrl+…" (Qt makes Ctrl the Cmd key on a Mac). It only works while
    ``parent`` is visible, so each page can have its own. ``shown_on`` gets the shortcut in its tooltip."""
    shortcut = QShortcut(QKeySequence(keys), parent)
    shortcut.activated.connect(slot)
    if QKeySequence(keys)[0].keyboardModifiers() == Qt.KeyboardModifier.NoModifier:
        _key_guard()                        # a plain key (Space, Left…) must not take over a control that uses it
    if shown_on is not None:
        tip = shown_on.toolTip()
        text = f'Shortcut: {shortcut_text(keys)}'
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


class _KeyGuard(QObject):
    """One filter on the whole application (it costs about 0.3 microseconds per event) that does two things.
    1. Qt offers a key to the window's shortcuts *before* the focused control sees it; here the control is asked first
       (``keeps_key``) by answering the "shortcut override" question for it.
    2. A mouse press ends "keyboard mode" (Qt sets ``WA_KeyboardFocusChange`` when Tab moves the focus, but never
       clears it when the mouse is used instead of moving the focus), so a button that is still focused from earlier
       does not keep Space once the person is back on the mouse."""

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.ShortcutOverride:
            if (isinstance(obj, QWidget) and event.modifiers() == Qt.KeyboardModifier.NoModifier
                    and keeps_key(obj, event.key())):
                event.accept()
                return True
        elif kind == QEvent.Type.MouseButtonPress and isinstance(obj, QWidget):
            window = obj.window()
            if window.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange):
                window.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, False)
        return False


_guard: _KeyGuard | None = None


def _key_guard():
    global _guard
    app = QApplication.instance()
    if _guard is None and app is not None:
        _guard = _KeyGuard(app)
        app.installEventFilter(_guard)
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
    subprocess.Popen(args)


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
    what = f'The folder “{path.name}”' if folder else f'“{path.name}”'
    text = f'{what} was moved or deleted, so it cannot be shown in {system.FILE_MANAGER}.'
    if path.parent.is_dir():
        return f'{text}\n\nThe folder it was in is still there: {path.parent}'
    return f'{text}\n\nThe folder it was in is gone too: {path.parent}'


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
    box = QMessageBox(QMessageBox.Icon.Information, 'Not found', missing_text(path, folder),
                      QMessageBox.StandardButton.Close, parent)
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                | Qt.TextInteractionFlag.TextSelectableByKeyboard)
    if path.parent.is_dir():
        containing = box.addButton('Open containing folder', QMessageBox.ButtonRole.AcceptRole)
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


def confirm(parent, title: str, text: str, default_no: bool = True) -> bool:
    buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    default = QMessageBox.StandardButton.No if default_no else QMessageBox.StandardButton.Yes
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
    return header.fontMetrics().horizontalAdvance(str(text or '')) + HEADER_ROOM


class RowDelegate(QStyledItemDelegate):
    """Gives the rows of a tree the same height as the rows of a table."""

    def __init__(self, parent=None, row_height: int = 30):
        super().__init__(parent)
        self.row_height = row_height

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        return QSize(size.width(), max(size.height(), self.row_height))


def style_table(view, row_height: int = 30):
    """Consistent table look: no grid or row numbers, left-aligned headers, whole-row selection.
    Also used for tree lists (folders that open), which have no row numbers or grid to hide."""
    from PySide6.QtWidgets import QAbstractItemView, QTableView
    if isinstance(view, QTableView):
        view.verticalHeader().setVisible(False)
        view.verticalHeader().setDefaultSectionSize(row_height)
        view.verticalHeader().setMinimumSectionSize(row_height)
        view.setShowGrid(False)
        header = view.horizontalHeader()
    else:
        view.setUniformRowHeights(True)
        view.setItemDelegate(RowDelegate(view, row_height))
        header = view.header()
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
            item = QPushButton(text)
            item.setCheckable(True)
            item.setProperty('role', 'segment')
            item.setProperty('pos', 'first' if number == 0 else 'last' if number == len(options) - 1 else 'middle')
            item.setCursor(Qt.CursorShape.PointingHandCursor)
            tab_focus(item)
            self.group.addButton(item)
            self.buttons[key] = item
            layout.addWidget(item)
        self.set_value(value or options[0][0])

    def value(self) -> str:
        return next(key for key, item in self.buttons.items() if item.isChecked())

    def set_value(self, key: str):
        self.buttons.get(key, next(iter(self.buttons.values()))).setChecked(True)

    def on_change(self, slot):
        self.group.buttonToggled.connect(lambda _button, checked: checked and slot(self.value()))


def glyph_icon(key: str, color: str, active: str | None = None, size: int = 18):
    """A sidebar icon: from the Windows icon font if it is installed, else drawn in code (core.icons)."""
    from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
    from . import icons, theme
    family = theme.icon_font_family()
    icon = QIcon()
    if not family or key not in theme.ICONS:
        normal, checked = icons.line_icon(key, color, size), icons.line_icon(key, active or color, size)
        if normal:
            icon.addPixmap(normal, QIcon.Mode.Normal, QIcon.State.Off)
            icon.addPixmap(checked, QIcon.Mode.Normal, QIcon.State.On)
        return icon

    def draw(colour):
        pixmap = QPixmap(size * 2, size * 2)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        font = QFont(family)
        font.setPixelSize(size - 2)
        painter.setFont(font)
        painter.setPen(QColor(colour))
        painter.drawText(pixmap.rect().adjusted(0, 0, -size, -size), Qt.AlignmentFlag.AlignCenter, theme.ICONS[key])
        painter.end()
        return pixmap

    icon.addPixmap(draw(color), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(draw(active or color), QIcon.Mode.Normal, QIcon.State.On)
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
