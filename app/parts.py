"""Look-only parts of the app's own screens ("Hi-fi silver", v.8.5.0): a status line with its icon, the problem block,
the problem look of a settings row, and the window's questions with Lucide icons. They change how things look, never
what they do; colours come from ``core.theme.PALETTE``, icons from ``core.icons``.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from core import icons, theme

ICON = 14                   # px: a status line's icon
GAP = 6                     # px between the icon and the words
BOX_ICON = 28               # px: a question's icon
# role → (icon, palette colour): a meaning is never colour alone, the icon goes with the coloured words
ROLE_ICONS = {'ok': ('check', 'ok'), 'error': ('error', 'danger'), 'warning': ('warning', 'warning')}


class StatusLabel(QLabel):
    """Words that say how something stands, with a small icon before them chosen by their role ('ok' a check mark,
    'error' a circle with "!", 'warning' a triangle). ``idle`` = (role, icon key): that role shows that icon in the dim
    colour (e.g. ('dim', 'refresh') while checking); other roles show no icon. The text itself stays plain words, so
    screen readers and tests read it as before."""

    def __init__(self, text: str = '', role: str | None = 'dim', idle: tuple[str, str] | None = None):
        super().__init__(text)
        self._idle = idle
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setProperty('role', role)

    def setProperty(self, name, value):             # noqa: N802 (Qt's name): core.widgets.set_role comes here
        result = super().setProperty(name, value)
        if name == 'role':
            self.setContentsMargins(ICON + GAP if self.icon_key() else 0, 0, 0, 0)
            self.update()
        return result

    def icon_key(self) -> str | None:
        role = self.property('role')
        found = ROLE_ICONS.get(role)
        idle = getattr(self, '_idle', None)
        return found[0] if found else idle[1] if idle and idle[0] == role else None

    def paintEvent(self, event):                    # noqa: N802 (Qt's name)
        super().paintEvent(event)
        key = self.icon_key()
        if not key or not self.text():
            return
        found = ROLE_ICONS.get(self.property('role'))
        pixmap = icons.line_icon(key, theme.PALETTE[found[1] if found else 'muted'], ICON)
        if pixmap is None:
            return
        line = self.fontMetrics().height()
        painter = QPainter(self)
        painter.drawPixmap(QRectF(0, max(0, (line - ICON) / 2), ICON, ICON).toRect(), pixmap)
        painter.end()


class ProblemBlock(QFrame):
    """The error block of the style tile: a tinted panel with a red outline, a warning sign, the problem in words and,
    under them, what can be done about it (a fix button, details)."""

    def __init__(self, text: str, *below: QWidget):
        super().__init__()
        self.setObjectName('Problem')
        across = QHBoxLayout(self)
        across.setContentsMargins(12, 12, 12, 12)
        across.setSpacing(8)
        sign = QLabel()
        theme.bind(sign, lambda: sign.setPixmap(icons.line_icon('warning', theme.PALETTE['danger'], 16)))
        sign.setFixedSize(16, 18)
        across.addWidget(sign, 0, Qt.AlignmentFlag.AlignTop)
        column = QVBoxLayout()
        column.setSpacing(8)
        self.text = QLabel(text)
        self.text.setProperty('role', 'problem')
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        column.addWidget(self.text)
        for widget in below:
            column.addWidget(widget)
        across.addLayout(column, 1)


def set_problem(row: QWidget, problem: bool):
    """Give a settings row (or a setup row) the problem look: the error block's tint behind it."""
    if bool(row.property('problem')) != problem:
        row.setProperty('problem', problem)
        row.style().unpolish(row)
        row.style().polish(row)


def box_icon(box: QMessageBox, key: str, colour: str = 'text'):
    """A Lucide icon on a message box instead of the system's (one icon set in the whole app)."""
    pixmap = icons.line_icon(key, theme.PALETTE[colour], BOX_ICON)
    if pixmap is not None:
        box.setIconPixmap(pixmap)


def ask(parent, title: str, text: str, default_no: bool = True) -> bool:
    """Yes or No (as ``core.widgets.confirm``), with the warning sign in the palette's warning colour."""
    buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    box = QMessageBox(QMessageBox.Icon.NoIcon, title, text, buttons, parent)
    box.setDefaultButton(QMessageBox.StandardButton.No if default_no else QMessageBox.StandardButton.Yes)
    box_icon(box, 'warning', 'warning')
    return box.exec() == QMessageBox.StandardButton.Yes


def tell_error(parent, title: str, text: str):
    """A problem to read and close (as ``core.widgets.error``), with the error sign in the danger colour."""
    box = QMessageBox(QMessageBox.Icon.NoIcon, title, text, QMessageBox.StandardButton.Ok, parent)
    box_icon(box, 'error', 'danger')
    box.exec()
