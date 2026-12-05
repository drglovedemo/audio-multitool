"""Small shared UI helpers so every tab looks and behaves the same."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QMessageBox, QPushButton, QSizePolicy, QWidget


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
    """Open Explorer with the file selected (or the folder opened)."""
    path = Path(path)
    if os.name != 'nt':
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
