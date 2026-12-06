"""Small shared UI helpers so every tab looks and behaves the same."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QFrame, QLabel, QMessageBox, QPushButton, QSizePolicy, QStyledItemDelegate, QWidget)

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
    return widget


def shortcut_text(keys: str) -> str:
    """How a shortcut is written on this computer: "Ctrl+O" on Windows, "⌘O" on a Mac."""
    return QKeySequence(keys).toString(QKeySequence.SequenceFormat.NativeText)


def add_shortcut(parent: QWidget, keys: str, slot, shown_on: QWidget | None = None) -> QShortcut:
    """A keyboard shortcut written as "Ctrl+…" (Qt makes Ctrl the Cmd key on a Mac). It only works while
    ``parent`` is visible, so each page can have its own. ``shown_on`` gets the shortcut in its tooltip."""
    shortcut = QShortcut(QKeySequence(keys), parent)
    shortcut.activated.connect(slot)
    if shown_on is not None:
        tip = shown_on.toolTip()
        text = f'Shortcut: {shortcut_text(keys)}'
        shown_on.setToolTip(f'{tip}\n{text}' if tip else text)
    return shortcut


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


def show_in_explorer(path):
    """Open Explorer (Windows) or Finder (Mac) with the file selected, or the folder opened."""
    path = Path(path)
    if system.IS_MAC:
        if path.is_file():
            subprocess.Popen(['open', '-R', str(path)])
        else:
            path.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(['open', str(path)])
        return
    if not system.IS_WINDOWS:
        return
    if path.is_file():
        subprocess.Popen(['explorer', '/select,', str(path)])
    else:
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(str(path))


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
