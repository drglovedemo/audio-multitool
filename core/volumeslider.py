"""A volume line that can be clicked anywhere (the Player's own before v.8.44.0)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider

HEIGHT = 28                         # px that take clicks, not just the thin line


class VolumeSlider(QSlider):
    """The volume line: a click anywhere on it sets the volume right there (a plain slider only steps toward the click),
    dragging follows the pointer, and the whole 28 px strip around the thin line takes clicks, not just the line."""

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setFixedHeight(HEIGHT)

    def _value_at(self, x: float) -> int:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle,
                                             self).width()
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x - handle / 2),
                                              max(1, self.width() - handle))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown():
            self.setSliderDown(False)
            event.accept()
        else:
            super().mouseReleaseEvent(event)
