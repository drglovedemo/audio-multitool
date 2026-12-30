"""The app's one number box (v.8.5.4): a round "−" button, the number, a round "+" button.

Replaces Qt's tiny up/down arrows everywhere. ``Stepper`` works like a ``QSpinBox`` for the rest of the app
(``setRange``, ``setValue``, ``value``, ``valueChanged``, ``setSpecialValueText``, ``setSuffix``, ``setAccessibleName``,
``setToolTip``). The number itself is a plain spin box without arrows, so typing, the arrow keys, Page Up / Down and
(while somebody is in the box, v.8.30.0: ``core/style.py``) the mouse wheel work. Holding a button repeats. A button is greyed out at its limit. Looks come from
``core/theme.py`` (role "stepper"); nothing is coloured here.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QAbstractSpinBox, QHBoxLayout, QPushButton, QSpinBox, QWidget

from . import texts, theme

BUTTON = theme.STEPPER_BUTTON          # 28 px: a comfortable click target


class Stepper(QWidget):
    valueChanged = Signal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.box = QSpinBox()
        self.box.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.box.setMinimumWidth(52)
        self.less = self._button('remove', texts.STEP_LESS, -1)
        self.more = self._button('plus', texts.STEP_MORE, 1)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(self.less)
        row.addWidget(self.box)
        row.addWidget(self.more)
        self.setFocusProxy(self.box)
        self.box.valueChanged.connect(self._changed)
        self._update()

    def _button(self, icon_key: str, name: str, direction: int) -> QPushButton:
        from .widgets import set_icon
        widget = QPushButton()
        widget.setProperty('role', 'stepper')
        set_icon(widget, icon_key, 16)
        widget.setFixedSize(QSize(BUTTON, BUTTON))
        widget.setToolTip(name)
        widget.setAccessibleName(name)
        widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # the number takes the keyboard (arrow keys)
        widget.setCursor(Qt.CursorShape.PointingHandCursor)
        widget.setAutoRepeat(True)                           # hold to keep stepping
        widget.setAutoRepeatDelay(400)
        widget.setAutoRepeatInterval(70)
        widget.clicked.connect(lambda: self.box.stepBy(direction))
        return widget

    def _changed(self, value: int):
        self._update()
        self.valueChanged.emit(value)

    def _update(self):
        self.less.setEnabled(self.isEnabled() and self.box.value() > self.box.minimum())
        self.more.setEnabled(self.isEnabled() and self.box.value() < self.box.maximum())

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == event.Type.EnabledChange:
            self._update()

    # --- the same calls a QSpinBox has ---
    def setRange(self, low: int, high: int):
        self.box.setRange(low, high)
        self._update()

    def setValue(self, value: int):
        self.box.setValue(value)
        self._update()

    def value(self) -> int:
        return self.box.value()

    def minimum(self) -> int:
        return self.box.minimum()

    def maximum(self) -> int:
        return self.box.maximum()

    def setSpecialValueText(self, text: str):
        self.box.setSpecialValueText(text)
        self.box.setMinimumWidth(max(52, self.box.sizeHint().width()))

    def setSuffix(self, text: str):
        self.box.setSuffix(text)

    def setAccessibleName(self, name: str):
        super().setAccessibleName(name)
        self.box.setAccessibleName(name)

    def setToolTip(self, text: str):
        super().setToolTip(text)
        self.box.setToolTip(text)

    def stepBy(self, steps: int):
        self.box.stepBy(steps)

    def text(self) -> str:
        return self.box.text()
