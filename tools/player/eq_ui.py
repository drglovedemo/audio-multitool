"""The Player's equalizer panel: ten vertical sliders, a preset menu, On/Off and Reset. Qt only: no sound,
no numpy, no scipy (the page builds it when the window opens). The page sends ``changed`` on to the
sound engine.

Look (PLAYER direction in ARCHITECTURE.md section 11): a faint line at 0 dB runs across all ten sliders; the
track is filled in teal from that line to the handle, so a boost reads as a bar going up and a cut as a bar
going down. The dB value sits above each slider and the frequency below it. Off dims the sliders but they
stay usable. No new colours: everything comes from ``theme.PALETTE``.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QSizePolicy, QSlider, QStyle, QVBoxLayout, QWidget)

from core import theme
from core.widgets import Segmented, button, label, set_role

from .eq_presets import BANDS, CUSTOM, MAX_GAIN, PRESETS, preset_for

SLIDER_HEIGHT = 96                  # the height it likes; it shrinks to SLIDER_MIN on a small window
SLIDER_MIN = 56
BAND_MIN_WIDTH = 46
BANDS_MAX_WIDTH = 900               # the ten columns stop growing here, so a wide window does not stretch them
TRACK = 3                           # groove thickness, px
HANDLE = 6                          # handle radius, px
PAGE_STEP = 3                       # Page Up / Page Down, in dB


def frequency_text(freq: int, unit: bool = False) -> str:
    """31, 62 … 500, 1k … 16k (the short form under a slider); with ``unit``: 62 Hz, 1 kHz (names and tips)."""
    if freq >= 1000:
        return f'{freq // 1000} kHz' if unit else f'{freq // 1000}k'
    return f'{freq} Hz' if unit else str(freq)


def gain_text(db: int) -> str:
    """+3, 0, −3: the number above a slider."""
    return '0' if db == 0 else (f'+{db}' if db > 0 else f'−{-db}')


def gain_spoken(db: int) -> str:
    """plus 3 dB, minus 3 dB, 0 dB: what a screen reader says."""
    return '0 dB' if db == 0 else f'plus {db} dB' if db > 0 else f'minus {-db} dB'


class BandSlider(QSlider):
    """One vertical gain slider, painted by hand so the teal bar can start at 0 dB. Whole dB, ±12.
    Up / Down arrows move one dB, Page Up / Page Down three, Home / End go to −12 / +12."""

    def __init__(self):
        super().__init__(Qt.Orientation.Vertical)
        self.setRange(-int(MAX_GAIN), int(MAX_GAIN))
        self.setSingleStep(1)
        self.setPageStep(PAGE_STEP)
        self.setMinimumSize(BAND_MIN_WIDTH, SLIDER_MIN)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.dimmed = False                          # the equalizer is off: drawn quietly, still usable

    def sizeHint(self) -> QSize:
        return QSize(BAND_MIN_WIDTH, SLIDER_HEIGHT)

    def set_dimmed(self, dimmed: bool):
        self.dimmed = dimmed
        self.update()

    # ----- geometry -----
    def _top(self) -> float:
        return HANDLE + 2

    def _bottom(self) -> float:
        return self.height() - HANDLE - 2

    def _y(self, value: float) -> float:
        span = self.maximum() - self.minimum()
        return self._bottom() - (value - self.minimum()) / span * (self._bottom() - self._top())

    def _value_at(self, y: float) -> int:
        top, bottom = self._top(), self._bottom()
        position = int(max(0.0, min(bottom - top, y - top)))
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), position, int(bottom - top), True)

    # ----- mouse: a click jumps there, dragging follows -----
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().y()))
            event.accept()

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.setSliderPosition(self._value_at(event.position().y()))
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.isSliderDown():
            self.setSliderDown(False)
            event.accept()

    # ----- painting -----
    def paintEvent(self, _event):
        palette = theme.PALETTE
        quiet = self.dimmed
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, zero, at = self.width(), self._y(0), self._y(self.value())
        centre = width / 2

        painter.setPen(QPen(QColor(palette['border']), 1))
        painter.drawLine(QPointF(0, round(zero) + 0.5), QPointF(width, round(zero) + 0.5))      # the 0 dB line

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette['border' if quiet else 'faint']))
        painter.drawRoundedRect(QRectF(centre - TRACK / 2, self._top(), TRACK, self._bottom() - self._top()),
                                TRACK / 2, TRACK / 2)
        if at != zero:
            painter.setBrush(QColor(palette['faint' if quiet else 'primary']))
            painter.drawRoundedRect(QRectF(centre - TRACK / 2, min(zero, at), TRACK, abs(zero - at)), TRACK / 2, TRACK / 2)

        painter.setBrush(QColor(palette['muted' if quiet else 'text']))
        painter.drawEllipse(QPointF(centre, at), HANDLE, HANDLE)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(palette['primary']), 2))
            painter.drawEllipse(QPointF(centre, at), HANDLE + 3, HANDLE + 3)


class EqPanel(QWidget):
    """The equalizer controls. ``changed(gains, on)`` is emitted for every change made by the user (not for
    ``set_state``); ``gains`` is a list of ten whole dB values in ``BANDS`` order."""
    changed = Signal(object, bool)

    def __init__(self, gains=None, on: bool = True, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.toggle_button = button('Show equalizer', self.toggle_sliders, 'ghost',
                                    'Show or hide the ten sliders. The equalizer works either way.')
        self.toggle_button.setAccessibleName('Show equalizer')
        header.addWidget(self.toggle_button)
        self.on_off = Segmented([('off', 'EQ off'), ('on', 'EQ on')], 'on' if on else 'off')
        self.on_off.setAccessibleName('Equalizer on or off')
        self.on_off.on_change(self._on_off_changed)
        header.addWidget(self.on_off)
        self.preset_box = QComboBox()
        self.preset_box.setAccessibleName('Equalizer preset')
        self.preset_box.setToolTip('Ready-made slider settings. Moving a slider by hand changes this to Custom.')
        self.preset_box.setMinimumWidth(130)
        self.preset_box.addItems(list(PRESETS))
        self.preset_box.activated.connect(self._preset_chosen)
        header.addWidget(self.preset_box)
        self.reset_button = button('Reset', self.reset, 'ghost', 'Put every slider back to 0 dB.')
        header.addWidget(self.reset_button)
        header.addStretch()
        layout.addLayout(header)

        self.bands_widget = QWidget()
        self.bands_widget.setMaximumWidth(BANDS_MAX_WIDTH)
        columns = QHBoxLayout(self.bands_widget)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(0)
        self.sliders: list[BandSlider] = []
        self.value_labels = []
        for freq in BANDS:
            column = QVBoxLayout()
            column.setSpacing(2)
            value = label('0', 'dim')
            value.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            slider = BandSlider()
            slider.setProperty('band', freq)
            slider.valueChanged.connect(lambda _v, s=slider: self._slider_moved(s))
            name = label(frequency_text(freq), 'dim')
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            for widget in (value, slider, name):
                column.addWidget(widget)
            columns.addLayout(column, 1)
            self.sliders.append(slider)
            self.value_labels.append(value)
        layout.addWidget(self.bands_widget, 0, Qt.AlignmentFlag.AlignHCenter)
        self.bands_widget.setVisible(False)

        self.set_state(gains if gains is not None else PRESETS['Flat'], on)

    # ----- reading and writing the state -----
    def gains(self) -> list[int]:
        return [slider.value() for slider in self.sliders]

    def on(self) -> bool:
        return self.on_off.value() == 'on'

    def state(self) -> tuple[list[int], bool]:
        return self.gains(), self.on()

    def set_state(self, gains, on: bool):
        """Show these gains and on/off without telling anyone (the page uses it to load remembered settings)."""
        self._show_gains(gains)
        self.on_off.group.blockSignals(True)
        self.on_off.set_value('on' if on else 'off')
        self.on_off.group.blockSignals(False)
        self._dim(not on)

    def _show_gains(self, gains):
        for slider, gain in zip(self.sliders, gains):
            slider.blockSignals(True)
            slider.setValue(int(round(gain)))
            slider.blockSignals(False)
        for slider in self.sliders:
            self._refresh(slider)
        self._sync_preset()

    def _refresh(self, slider: BandSlider):
        freq, db = slider.property('band'), slider.value()
        index = self.sliders.index(slider)
        self.value_labels[index].setText(gain_text(db))
        set_role(self.value_labels[index], 'dim' if db == 0 else None)
        slider.setAccessibleName(f'{frequency_text(freq, True)}, {gain_spoken(db)}')
        slider.setToolTip(f'{frequency_text(freq, True)}: {gain_text(db)} dB')

    def _sync_preset(self):
        """The preset menu names the preset the sliders match, or says Custom."""
        name = preset_for(self.gains())
        custom = self.preset_box.findText(CUSTOM)
        if name == CUSTOM and custom < 0:
            self.preset_box.addItem(CUSTOM)
        elif name != CUSTOM and custom >= 0:
            self.preset_box.removeItem(custom)
        self.preset_box.setCurrentIndex(self.preset_box.findText(name))

    def _dim(self, dimmed: bool):
        for slider in self.sliders:
            slider.set_dimmed(dimmed)

    # ----- what the user does -----
    def toggle_sliders(self):
        show = not self.bands_widget.isVisibleTo(self)
        self.bands_widget.setVisible(show)
        text = 'Hide equalizer' if show else 'Show equalizer'
        self.toggle_button.setText(text)
        self.toggle_button.setAccessibleName(text)

    def _slider_moved(self, slider: BandSlider):
        self._refresh(slider)
        self._sync_preset()
        self.changed.emit(*self.state())

    def _preset_chosen(self, index: int):
        name = self.preset_box.itemText(index)
        if name in PRESETS:
            self._show_gains(PRESETS[name])
            self.changed.emit(*self.state())

    def reset(self):
        self._show_gains(PRESETS['Flat'])
        self.changed.emit(*self.state())

    def _on_off_changed(self, value: str):
        self._dim(value != 'on')
        self.changed.emit(*self.state())
