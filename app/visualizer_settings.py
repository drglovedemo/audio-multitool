"""Settings → Player → the visualizer (v.8.37.0): off or its shape, its color, size and movement, with a preview that moves as the
real one does (``core/visuals.py`` draws both). The preview's sound and cover are made up; it runs only while it can be seen."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractButton, QColorDialog, QComboBox, QSizePolicy, QSpinBox, QWidget

from core import covercolours, motion, theme, visuals
from core.widgets import SettingRow, Switch, keep_until_closed, label, tab_focus

from . import texts

OFF = 'off'
FRAME_MS = 33                   # as on the Player's page
HEIGHT, PAD, GAP = 96, 12, 14   # px: the preview, round its cover, and between cover and bars
NUMBER = 64                     # px: a number box of the color window
SWATCH = 28                     # px: a color to click


def sample_cover(side: int = 200) -> QImage:
    """A cover with several strong colors: a sunset over hills."""
    image = QImage(side, side, QImage.Format.Format_RGB32)
    sky = QLinearGradient(0, 0, 0, side)
    for place, colour in ((0, '#1b1464'), (0.45, '#c2298a'), (0.7, '#ff7a3c'), (1, '#ffc04d')):
        sky.setColorAt(place, QColor(colour))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillRect(image.rect(), sky)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#ffe08a'))
    painter.drawEllipse(QPointF(side * 0.5, side * 0.54), side * 0.19, side * 0.19)
    for number, (colour, top) in enumerate((('#0f8f8c', 0.66), ('#0b5563', 0.78), ('#07202e', 0.89))):
        hill = QPainterPath(QPointF(0, side))
        for x in range(0, side + 1, 5):
            hill.lineTo(x, side * (top + 0.044 * math.sin(x / side * 7 + number * 2)))
        hill.lineTo(side, side)
        painter.setBrush(QColor(colour))
        painter.drawPath(hill)
    painter.end()
    return image


def made_up(count: int, now: float) -> list[float]:
    """How loud each band is in the preview's music at this moment (seconds): a beat in the bass, a melody above it."""
    beat = math.exp(-5 * (now * 1.9 % 1.0))
    found = []
    for number in range(count):
        place = number / max(1, count - 1)
        bass = beat * math.exp(-place * 5)
        tune = 0.5 + 0.5 * math.sin(place * 21 + now * 2.3) * math.sin(place * 9 - now * 3.7)
        found.append(min(1.0, 0.18 + 0.8 * bass + 0.85 * tune * (0.65 + 0.35 * math.sin(now * 5.1 + place * 40))))
    return found


class Preview(QWidget):
    def __init__(self, look: visuals.Look):
        super().__init__()
        self.setFixedHeight(HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(texts.VISUALIZER_PREVIEW)
        self.cover = sample_cover()
        self.look = look
        self.sides = [visuals.Side(self, -1, look), visuals.Side(self, 1, look)]
        for side in self.sides:
            side.show()
        self._levels: list[float] = []
        self._now = 0.7
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self.step)
        theme.bind(self, lambda: self.set_look(self.look))

    def set_look(self, look: visuals.Look):
        self.look = look
        colours = covercolours.of_cover(self.cover, QColor(theme.PALETTE['background'])) if look.colour == visuals.COVER else ()
        for side in self.sides:
            side.set_look(look, visuals.paint_for(look, colours))
        self._still()
        self.update()

    def _still(self):
        """A moment of music at once: also what is seen when nothing may move."""
        self._levels = made_up(self.sides[0].count, self._now)
        self._show()

    def _show(self):
        for side in self.sides:
            side.show_levels(self._levels)

    def step(self):
        if not motion.enabled():
            self.timer.stop()
            return
        self._now += FRAME_MS / 1000
        wanted = made_up(self.sides[0].count, self._now)
        rise, fall, _sink = visuals.MOVES[self.look.speed]
        before = self._levels if len(self._levels) == len(wanted) else [0.0] * len(wanted)
        self._levels = [old + (new - old) * (rise if new > old else fall) for old, new in zip(before, wanted)]
        self._show()

    def showEvent(self, event):             # noqa: N802
        super().showEvent(event)
        if motion.enabled():
            self.timer.start()

    def hideEvent(self, event):             # noqa: N802
        super().hideEvent(event)
        self.timer.stop()

    def cover_place(self) -> QRect:
        side = self.height() - 2 * PAD
        return QRect((self.width() - side) // 2, PAD, side, side)

    def resizeEvent(self, event):           # noqa: N802
        super().resizeEvent(event)
        at = self.cover_place()
        wide = min(at.left() - GAP - PAD, 320)
        self.sides[0].setGeometry(at.left() - GAP - wide, at.top(), max(0, wide), at.height())
        self.sides[1].setGeometry(at.right() + 1 + GAP, at.top(), max(0, wide), at.height())
        self._still()

    def paintEvent(self, _event):           # noqa: N802
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        painter.setPen(QPen(QColor(theme.PALETTE['line']), 1))
        painter.setBrush(QColor(theme.PALETTE['background']))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS, theme.RADIUS)
        painter.drawImage(self.cover_place(), self.cover)


class Swatch(QAbstractButton):
    """A color; a click picks another one."""

    def __init__(self, name: str):
        super().__init__()
        self.colour = QColor('#000000')
        self._hover = 0.0
        self.setFixedSize(SWATCH, SWATCH)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(name)
        self.setToolTip(name)
        tab_focus(self)
        theme.bind(self, self.update)

    def enterEvent(self, event):            # noqa: N802
        self._fade(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):            # noqa: N802
        self._fade(0.0)
        super().leaveEvent(event)

    def _fade(self, target: float):
        def step(value):
            self._hover = value
            self.update()
        motion.tween(self, 'hover', self._hover, target, step, duration=motion.HOVER)

    def show_colour(self, colour: str):
        self.colour = QColor(colour)
        self.update()

    def paintEvent(self, _event):           # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.4)
        painter.setPen(QPen(QColor(theme.mix(theme.PALETTE['control_border'], theme.PALETTE['text'], self._hover)), 1))
        painter.setBrush(self.colour)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS, theme.RADIUS)


class VisualizerSettings:
    """The five rows (``rows``), written to the section ``player`` at once."""

    def __init__(self, settings):
        self.settings = settings
        self.shape = self._box(texts.VISUALIZER, texts.VISUALIZER_CHOICES)
        self.colour = self._box(texts.VISUALIZER_COLOUR, texts.VISUALIZER_COLOURS)
        self.size = self._box(texts.VISUALIZER_SIZE, texts.VISUALIZER_SIZES)
        self.speed = self._box(texts.VISUALIZER_SPEED, texts.VISUALIZER_SPEEDS)
        self.low = Switch()
        self.low.setAccessibleName(texts.VISUALIZER_LOW)
        self.swatches = [Swatch(name) for name in texts.VISUALIZER_PICK]
        self.preview = Preview(self.look())
        self.dialog = None
        self.row = SettingRow(texts.VISUALIZER, '', self.shape, buddy=self.shape)
        self.needs = self.row.add_note(label(texts.VISUALIZER_NOTE, 'dim', True))
        self.row.add_below(self.preview)
        self.rows = [self.row, SettingRow(texts.VISUALIZER_COLOUR, '', *self.swatches, self.colour, buddy=self.colour, sub=True),
                     SettingRow(texts.VISUALIZER_SIZE, '', self.size, buddy=self.size, sub=True),
                     SettingRow(texts.VISUALIZER_SPEED, '', self.speed, buddy=self.speed, sub=True),
                     SettingRow(texts.VISUALIZER_LOW, '', self.low, buddy=self.low, sub=True)]
        self.show()
        self.shape.currentIndexChanged.connect(self._shape_chosen)
        for box, key in ((self.colour, 'colour'), (self.size, 'size'), (self.speed, 'speed')):
            box.currentIndexChanged.connect(lambda _index, box=box, key=key: self._save(**{f'visualizer_{key}': box.currentData()}))
        self.low.toggled.connect(lambda on: self._save(visualizer_low=on))
        for number, swatch in enumerate(self.swatches):
            swatch.clicked.connect(lambda _checked=False, number=number: self.pick(number))
        settings.on_change(self._changed)

    @staticmethod
    def _box(name: str, choices: dict) -> QComboBox:
        box = QComboBox()
        for key, words in choices.items():
            box.addItem(words, key)
        box.setAccessibleName(name)
        return box

    def on(self) -> bool:
        return self.settings.section('player').get('visualizer') is not False

    def set_on(self, on: bool):
        """The setup's switch: the shape chosen before stays."""
        self._save(visualizer=on)

    def look(self) -> visuals.Look:
        return visuals.look_of(self.settings.section('player'))

    def _save(self, **values):
        self.settings.update_section('player', **values)

    def _shape_chosen(self):
        shape = self.shape.currentData()
        self._save(**({'visualizer': False} if shape == OFF else {'visualizer': True, 'visualizer_shape': shape}))

    def _changed(self, key: str):
        if key in ('player', motion.SETTING):
            try:
                self.show()
            except RuntimeError:            # the window is gone
                pass

    def show(self):
        """What is chosen now, in every part."""
        on, look = self.on(), self.look()
        for box, value in ((self.shape, look.shape if on else OFF), (self.colour, look.colour), (self.size, look.size),
                           (self.speed, look.speed)):
            before = box.blockSignals(True)
            box.setCurrentIndex(box.findData(value))
            box.blockSignals(before)
            if box is not self.shape:
                box.setEnabled(on)
        before = self.low.blockSignals(True)
        self.low.setChecked(look.low)
        self.low.blockSignals(before)
        self.low.setEnabled(on)
        for number, swatch in enumerate(self.swatches):
            swatch.show_colour(look.own[number])
            swatch.setEnabled(on)
            swatch.setVisible(look.colour == visuals.TWO or look.colour == visuals.ONE and number == 0)
        self.needs.setVisible(on and not motion.enabled())
        self.preview.setVisible(on)
        if look != self.preview.look:
            self.preview.set_look(look)

    def pick(self, number: int):
        """The color window; the preview (and the Player) follow while one looks for a color, Cancel puts it back."""
        before = self.look().own
        dialog = self.dialog = QColorDialog(QColor(before[number]), self.row.window())
        dialog.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
        dialog.setWindowTitle(texts.VISUALIZER_PICK[number])
        for box in dialog.findChildren(QSpinBox):       # Qt leaves no room for the app's own frame round a number
            box.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            box.setMinimumWidth(NUMBER)

        def use(colour: QColor):
            own = list(self.look().own)
            own[number] = colour.name()
            self._save(visualizer_colours=own)
        dialog.currentColorChanged.connect(use)
        dialog.rejected.connect(lambda: self._save(visualizer_colours=list(before)))
        keep_until_closed(dialog)
        dialog.open()
