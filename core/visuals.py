"""How the visualizer looks (v.8.37.0): what was chosen in Settings, and drawing it. Shared by the Player's page
(``tools/player/visualizer.py``, the real sound) and the preview in Settings (``app/visualizer_settings.py``).

Stored in the section ``player`` of settings.json: ``visualizer`` (on or off, as before), ``visualizer_shape``, ``visualizer_colour``,
``visualizer_size``, ``visualizer_speed``, ``visualizer_low`` (v.8.39.0), ``visualizer_colours`` (two "#rrggbb": the one colour is the first). Anything unknown is the usual
choice, and the usual look is exactly that of v.8.35.0.
"""
from __future__ import annotations

from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import theme

BARS, WAVE, DOTS = SHAPES = ('bars', 'wave', 'dots')
SKIN, COVER, ONE, TWO = COLOURS = ('skin', 'cover', 'one', 'two')
THIN, NORMAL, THICK = SIZES = ('thin', 'normal', 'thick')
CALM, _USUAL, LIVELY = SPEEDS = ('calm', 'normal', 'lively')
OWN_COLOURS = ('#ff4d8d', '#35d0ff')            # until others are picked

MEASURES = {                                    # px from one to the next, and how wide each is
    BARS: {THIN: (6, 2), NORMAL: (10, 4), THICK: (16, 9)},
    DOTS: {THIN: (7, 3), NORMAL: (10, 5), THICK: (16, 9)},
    WAVE: {THIN: (10, 0), NORMAL: (18, 0), THICK: (30, 0)}}     # (how fine the wave is)
MOVES = {CALM: (0.28, 0.08, 0.06), NORMAL: (0.65, 0.20, 0.10), LIVELY: (0.90, 0.40, 0.18)}   # share of the way: up, down, down when paused
LINE = 2                        # px: the still line
TALLEST, SHORTEST = 0.92, 0.12  # of the height: the first bar's most, the last one's
LOW, LOWEST, RISE = 0.5, 0.5, 0.3   # low beside the cover: the most anywhere, how much of it the first has, and where it is reached
# how opaque the first is, how much of that goes until the last, how it goes, and what is always left
QUIET, STRONG, GRADIENT = (0.55, 1.1, 0.05), (0.85, 0.8, 0.08), (0.50, 1.0, 0.45)


class Look(NamedTuple):
    shape: str = BARS
    colour: str = SKIN
    size: str = NORMAL
    speed: str = NORMAL
    own: tuple[str, str] = OWN_COLOURS
    low: bool = False           # no higher beside the cover than further out

    @property
    def step(self) -> int:
        return MEASURES[self.shape][self.size][0]

    @property
    def wide(self) -> int:
        return MEASURES[self.shape][self.size][1]


def look_of(section: dict) -> Look:
    def one(key, choices, usual):
        value = section.get(key)
        return value if isinstance(value, str) and value in choices else usual
    own = section.get('visualizer_colours')
    if not (isinstance(own, (list, tuple)) and len(own) == 2 and all(isinstance(c, str) and QColor(c).isValid() for c in own)):
        own = OWN_COLOURS
    return Look(one('visualizer_shape', SHAPES, BARS), one('visualizer_colour', COLOURS, SKIN), one('visualizer_size', SIZES, NORMAL),
                one('visualizer_speed', SPEEDS, NORMAL), (own[0], own[1]), section.get('visualizer_low') is True)


class Paint(NamedTuple):
    """Three colours from the cover outwards, and how they fade."""
    stops: tuple
    fade: tuple = QUIET

    def towards(self, other: Paint, part: float) -> Paint:
        """On the way to another one (0-1)."""
        def between(a, b):
            return tuple(x + (y - x) * part for x, y in zip(a, b))
        return Paint(tuple(between(a, b) for a, b in zip(self.stops, other.stops)), between(self.fade, other.fade))

    def at(self, place: float) -> QColor:
        place = min(max(place, 0.0), 1.0) * 2
        first = min(int(place), 1)
        a, b, part = self.stops[first], self.stops[first + 1], place - first
        colour = QColor.fromRgbF(*(x + (y - x) * part for x, y in zip(a, b)))
        most, bend, least = self.fade
        colour.setAlphaF(most * (1 - place / 2) ** bend + least)
        return colour


def paint_for(look: Look, cover=()) -> Paint:
    """``cover``: the playing song's colours (``covercolours.of_cover``); without any the skin's colour is used."""
    if look.colour == ONE:
        return Paint(_three([_rgb(look.own[0])]), STRONG)
    if look.colour == TWO:
        return Paint(_three([_rgb(colour) for colour in look.own]), GRADIENT)
    if look.colour == COVER and cover:
        return Paint(_three(list(cover)), GRADIENT)
    return Paint(_three([_rgb(theme.PALETTE['playing'])]), QUIET)


def _rgb(colour: str) -> tuple:
    return tuple(QColor(colour).getRgbF()[:3])


def _three(colours: list) -> tuple:
    if len(colours) == 1:
        colours = colours * 3
    elif len(colours) == 2:
        colours = [colours[0], tuple((a + b) / 2 for a, b in zip(*colours)), colours[1]]
    return tuple(tuple(colour) for colour in colours[:3])


def resampled(levels, count: int) -> list[float]:
    """The same sound for another number of bars."""
    if len(levels) in (0, count) or count < 2:
        return list(levels)
    found, last = [], len(levels) - 1
    for number in range(count):
        place = number / (count - 1) * last
        first = min(int(place), max(0, last - 1))
        found.append(float(levels[first] + (levels[min(last, first + 1)] - levels[first]) * (place - first)))
    return found


class Side(QWidget):
    """The visualizer on one side of the cover. ``towards``: -1 it spreads to the left, 1 to the right."""

    def __init__(self, parent, towards: int, look: Look = Look()):
        super().__init__(parent)
        self.towards, self.look = towards, look
        self.paint = paint_for(look)
        self.levels = ()
        self.away = False                       # on its way with the cover (coverflight.py): not drawn here
        self._other: QSizeF | None = None       # the size it is drawn in there
        self._made: tuple = (None, None)        # what the colours were worked out for, and they
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hide()

    @property
    def count(self) -> int:
        return int(self._size().width()) // self.look.step

    def _size(self) -> QSizeF:
        return self._other if self._other is not None else QSizeF(self.size())

    def show_levels(self, levels):
        self.levels = levels
        self.update()

    def set_look(self, look: Look, paint: Paint):
        self.look, self.paint = look, paint
        self.update()

    def colours(self) -> list[QColor]:
        key = self.paint, self.count
        if self._made[0] != key:
            self._made = key, [self.paint.at(number / self.count) for number in range(self.count)]
        return self._made[1]

    def heights(self) -> list[float]:
        """px, from the cover outwards: lower towards the edge, never less than the still line."""
        tall, count = self._size().height(), self.count
        levels = self.levels if self._other is None else resampled(self.levels, count)
        return [max(LINE, (float(levels[number]) if number < len(levels) else 0.0) * tall * self._most(number / count))
                for number in range(count)]

    def _most(self, place: float) -> float:
        """How high it may get here (0: beside the cover, 1: the edge), of the whole height."""
        most = SHORTEST + (TALLEST - SHORTEST) * (1 - place) ** 0.9
        if self.look.low:
            most = min(most, LOW) * (LOWEST + (1 - LOWEST) * min(1.0, place / RISE))
        return most

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        if not self.away:
            self._draw(QPainter(self))

    def paint_at(self, painter: QPainter, place: QRectF):
        """The same picture elsewhere and in another size."""
        painter.save()
        painter.translate(place.topLeft())
        self._other = place.size()
        self._draw(painter)
        self._other = None
        painter.restore()

    def _draw(self, painter: QPainter):
        if self.count < 2:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        {BARS: self._bars, WAVE: self._wave, DOTS: self._dots}[self.look.shape](painter, self.heights())

    def _left(self, number: int) -> float:
        step, wide = self.look.step, self.look.wide
        return number * step if self.towards > 0 else self._size().width() - number * step - wide

    def _bars(self, painter, heights):
        middle, wide = self._size().height() / 2, self.look.wide
        for number, (colour, height) in enumerate(zip(self.colours(), heights)):
            painter.setBrush(colour)
            round_ = min(wide, height) / 2
            painter.drawRoundedRect(QRectF(self._left(number), middle - height / 2, wide, height), round_, round_)

    def _dots(self, painter, heights):
        middle, wide = self._size().height() / 2, self.look.wide
        apart = self.look.step                      # as far up and down as sideways
        for number, (colour, height) in enumerate(zip(self.colours(), heights)):
            x, more = self._left(number) + wide / 2, int(height / 2 / apart + 0.35)
            painter.setPen(QPen(colour, wide, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPoints([QPointF(x, middle + row * apart) for row in range(-more, more + 1)])

    def _wave(self, painter, heights):
        """One smooth shape: the middles between two places are joined, each place bends the line towards itself."""
        count, middle = len(heights), self._size().height() / 2
        smooth = [(heights[max(0, n - 1)] + 2 * heights[n] + heights[min(count - 1, n + 1)]) / 8 for n in range(count)]
        start = 0.0 if self.towards > 0 else float(self._size().width())
        across = [start + self.towards * number * self.look.step for number in range(count)]
        end = start + self.towards * self._size().width()
        path = QPainterPath(QPointF(start, middle - smooth[0]))
        self._edge(path, across, smooth, middle, -1)
        path.quadTo(across[-1], middle - smooth[-1], end, middle)
        back = QPainterPath(QPointF(start, middle + smooth[0]))
        self._edge(back, across, smooth, middle, 1)
        back.quadTo(across[-1], middle + smooth[-1], end, middle)
        path.connectPath(back.toReversed())
        path.closeSubpath()
        gradient = QLinearGradient(start, 0, end, 0)
        for part in range(11):
            gradient.setColorAt(part / 10, self.paint.at(part / 10))
        painter.setBrush(gradient)
        painter.drawPath(path)

    @staticmethod
    def _edge(path, across, smooth, middle, side):
        for number in range(1, len(across) - 1):
            x, y = across[number], middle + side * smooth[number]
            path.quadTo(x, y, (x + across[number + 1]) / 2, middle + side * (smooth[number] + smooth[number + 1]) / 2)
