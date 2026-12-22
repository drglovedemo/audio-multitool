"""The Details window (UX-09 of the V3.85 UI audit): the whole of a message, readable without hovering or widening a
column, selectable with the mouse or the keyboard, with Copy details and, where it helps, one button that leads to the
fix (for example Open Settings). Every tool, Activity and Settings use it, so a problem always reads the same way.

It does not wait for an answer (``open``, not ``exec``): the window behind keeps working, and a Details window opened
from another popup (the album window) appears on top of that popup.
"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QMenu, QPlainTextEdit, QTableWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from . import texts
from .widgets import add_shortcut, button, keep_until_closed, label

KEYS = 'Ctrl+I'          # ⌘I on a Mac (as Finder's Get Info), Ctrl+I on Windows: Details of the row that has the focus
SELECTABLE = Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard

Action = tuple[str, Callable[[], None]]       # (button text, what it does), e.g. ('Open Settings', show_settings)


class DetailsDialog(QDialog):
    """``summary`` is one short line at the top; ``details`` the full text below it. ``action`` adds one button that
    closes this window and runs the fix."""

    def __init__(self, parent: QWidget | None, title: str, summary: str, details: str = '',
                 action: Action | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(560, 320)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        self.summary = label(summary, None, wrap=True)
        self.summary.setTextInteractionFlags(SELECTABLE)
        layout.addWidget(self.summary)
        self.body = QPlainTextEdit(details)
        self.body.setReadOnly(True)
        self.body.setTextInteractionFlags(SELECTABLE)
        self.body.setAccessibleName(texts.DETAILS)
        self.body.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.body.setVisible(bool(details))
        layout.addWidget(self.body, 1)

        row = QHBoxLayout()
        self.copy_button = button(texts.COPY_DETAILS, self.copy, None, texts.COPY_DETAILS_TIP)
        row.addWidget(self.copy_button)
        row.addStretch()
        self.action_button = None
        if action is not None:
            text, run = action
            self.action_button = button(text, lambda: (self.accept(), run()), 'primary')
            row.addWidget(self.action_button)
        close = button(texts.CLOSE, self.reject)
        close.setDefault(action is None)
        row.addWidget(close)
        layout.addLayout(row)
        (self.body if details else self.copy_button).setFocus(Qt.FocusReason.OtherFocusReason)

    def text(self) -> str:
        """Everything the window shows, as copied."""
        details = self.body.toPlainText()
        return f'{self.summary.text()}\n\n{details}'.strip() if details else self.summary.text()

    def copy(self):
        QGuiApplication.clipboard().setText(self.text())
        self.copy_button.setText(texts.COPIED)
        self.copy_button.setAccessibleName(texts.COPIED_NAME)


def show_details(parent: QWidget | None, title: str, summary: str, details: str = '',
                 action: Action | None = None) -> DetailsDialog:
    """Open a Details window (it closes itself and is then deleted) and return it."""
    dialog = DetailsDialog(parent, title, summary, details, action)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    keep_until_closed(dialog).open()
    return dialog


def add_details_key(view: QWidget, slot):
    """⌘I / Ctrl+I while ``view`` (a list) or something inside it has the focus: Details of its current row."""
    shortcut = add_shortcut(view, KEYS, slot, what=texts.DETAILS_KEY)
    shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
    return shortcut


def add_details_action(menu: QMenu, slot) -> QAction:
    """The "Details…" entry of a right-click menu, showing its key."""
    action = QAction(texts.DETAILS_MENU, menu)
    action.setShortcut(QKeySequence(KEYS))
    action.triggered.connect(slot)
    menu.addAction(action)
    return action


def job_text(job) -> tuple[str, str]:
    """A job's Details: the summary line (its title and how it ended) and the full text (its whole message, then
    what it wrote to the log, which already has sign-in data hidden by the tool that wrote it)."""
    summary = f'{job.title}: {texts.JOB_STATES.get(job.state, job.state)}'
    message = job.error or job.message
    parts = [message] if message and message != job.state else []
    lines = job.lines()
    if lines:
        parts.append(texts.JOB_LOG_HEADING + '\n' + '\n'.join(lines))
    return summary, '\n\n'.join(parts)


def _full(shown: str, tip: str) -> str:
    """A cell's whole text: the tooltip when it holds more than the cell shows (a cut-off error)."""
    return tip if tip and len(tip) > len(shown) else shown


def tree_item_text(item: QTreeWidgetItem, headers: list[str]) -> str:
    """A tree row as "Column: text" lines, empty cells left out, each cell in full."""
    lines = []
    for column, name in enumerate(headers):
        text = _full(item.text(column), item.toolTip(column)).strip()
        if text:
            lines.append(f'{name}:\n{text}' if '\n' in text else f'{name}: {text}')
    return '\n'.join(lines)


def table_row_text(table: QTableWidget, row: int) -> str:
    """A table row as "Column: text" lines (unnamed columns and empty cells left out), each cell in full."""
    lines = []
    for column in range(table.columnCount()):
        header = table.horizontalHeaderItem(column)
        cell = table.item(row, column)
        name = header.text() if header else ''
        if not name or cell is None:
            continue
        text = _full(cell.text(), cell.toolTip()).strip()
        if text:
            lines.append(f'{name}:\n{text}' if '\n' in text else f'{name}: {text}')
    return '\n'.join(lines)
