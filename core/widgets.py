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


# ---------- on/off switch (redesign step 1) ----------

class Switch(QAbstractButton):
    """An on/off switch for a setting that applies at once (a check box is for picking items, or when a Save button
    confirms). A painted track with a thumb that slides in 150 ms, ease-out (``core.motion``; it jumps with Reduce
    Motion, with the Animations setting off, and while hidden). Optional text to its right, which is also its name for
    screen readers. Space toggles it once it has the keyboard focus (Tab), which shows a ring around the track."""

    TRACK_W, TRACK_H = 38, 20       # px, as in the mock-up
    THUMB = 12
    MARGIN = 4                      # room for the focus ring
    GAP = 9                         # between the track and the text

    def __init__(self, text: str = '', checked: bool = False, parent: QWidget | None = None, tip: str = ''):
        super().__init__(parent)
        self._position = 1.0 if checked else 0.0       # 0 = off (left), 1 = on (right); between while sliding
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

    def track_rect(self):
        from PySide6.QtCore import QRectF
        return QRectF(self.MARGIN, (self.height() - self.TRACK_H) / 2, self.TRACK_W, self.TRACK_H)

    def paintEvent(self, event):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter, QPen
        from . import theme
        p = theme.PALETTE
        amount = self._position
        hover = self.underMouse() and self.isEnabled()
        if not self.isEnabled():
            track, edge, thumb, words = (theme.mix(p['surface'], p['faint'], amount * 0.6), p['faint'],
                                         p['faint'] if amount < 0.5 else p['surface'], p['faint'])
        else:
            rest = p['text'] if hover else p['muted']
            track = theme.mix(p['raised'], p['primary_hover'] if hover else p['primary'], amount)
            edge = theme.mix(rest, p['primary_hover'] if hover else p['primary'], amount)
            thumb = theme.mix(rest, p['on_primary'], amount)
            words = p['text']
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.track_rect()
        if self.hasFocus():
            painter.setPen(QPen(QColor(p['text']), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ring = rect.adjusted(-3, -3, 3, 3)
            painter.drawRoundedRect(ring, ring.height() / 2, ring.height() / 2)
        painter.setPen(QPen(QColor(edge), 1))
        painter.setBrush(QColor(track))
        body = rect.adjusted(0.5, 0.5, -0.5, -0.5)
        painter.drawRoundedRect(body, body.height() / 2, body.height() / 2)
        inset = (self.TRACK_H - self.THUMB) / 2
        travel = self.TRACK_W - 2 * inset - self.THUMB
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(thumb))
        painter.drawEllipse(QRectF(rect.left() + inset + travel * amount, rect.top() + inset, self.THUMB, self.THUMB))
        if self.text():
            painter.setPen(QColor(words))
            left = int(rect.right()) + self.GAP
            painter.drawText(left, 0, self.width() - left, self.height(),
                             int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.text())
        painter.end()


class FoldButton(QPushButton):
    """A quiet button that opens and closes a fold-out ("Adjust bands ›"): the › on its right turns 90° (pointing
    down) while open, over ``motion.NORMAL`` (it jumps with Reduce Motion or the Animations setting off). The owner
    calls ``set_open`` when the fold-out opens or closes; the text stays the same, screen readers hear the state from
    the accessible description."""

    SIZE = 14                       # px, the chevron's square

    def __init__(self, text: str, slot=None, tip: str = ''):
        super().__init__(text)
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
        self._open = False
        self._angle = 0.0
        self._draw()

    def is_open(self) -> bool:
        return self._open

    def angle(self) -> float:
        return self._angle

    def set_open(self, open_: bool):
        from . import motion
        self._open = bool(open_)
        self.setAccessibleDescription('Open' if self._open else 'Closed')
        target = 90.0 if self._open else 0.0
        if not self.isVisible():
            motion.stop(self, 'chevron')
            self._turn(target)
            return
        motion.tween(self, 'chevron', self._angle, target, self._turn, duration=motion.NORMAL)

    def _turn(self, angle: float):
        self._angle = angle
        self._draw()

    def _draw(self):
        from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
        from . import theme
        size, scale = self.SIZE, 2
        pixmap = QPixmap(size * scale, size * scale)
        pixmap.setDevicePixelRatio(scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(size / 2, size / 2)
        painter.rotate(self._angle)
        pen = QPen(QColor(theme.PALETTE['muted']), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        path = QPainterPath()
        path.moveTo(-2, -4)
        path.lineTo(2, 0)
        path.lineTo(-2, 4)
        painter.drawPath(path)
        painter.end()
        self.setIcon(QIcon(pixmap))
