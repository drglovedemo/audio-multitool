"""The presets of a transition (v.8.45.0): what happens to the bass, the middle, the highs, the filter and the loudness of the song that goes and of
the one that comes. Each is only data, points on curves over the mix (0: it begins, 1: it is over), so the sound (``mixer.py``) and the picture
(``heard_at``, drawn by ``mixpicture.py``) are made from the same thing. No Qt and no numpy.

In none are both basses heard together, and in none are both voices in front for longer than it takes to hand over (v.9.1.0: the owner heard rough places
in the bass swap and the fade, and liked the layers best, which gives one part away after the other). Steps stand at quarters of the mix, which are whole bars from 16 beats on.
"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass

from .knobs import AUTO, BLEND, CUT, DROP, ECHO, FADE, FILTER, LAYERS, OPEN, filter_hz

STEP_S = 0.5                        # how long the basses take to change over
BASS_HZ, HIGH_HZ = 180.0, 2500.0    # where the three bands of a song meet during a mix
ECHOES = 0.62                       # each repeat of a short echo (4 beats) is this loud beside the one before; a longer one fades more slowly
EASE = 0.12                         # the picture: what is seen of each song before and after the mix
LOWEST, HIGHEST = 35.0, 14000.0     # Hz: the picture's bottom and top

ONE, NOTHING = ((0.0, 1.0),), ((0.0, 0.0),)


@dataclass(frozen=True)
class Part:
    """What happens to one song. The bands and ``level``: 0 … 1 (equal power: 0.5 of both songs is as loud as one); ``filter``: -1 … 1 as the knob."""
    low: tuple = ONE
    mid: tuple = ONE
    high: tuple = ONE
    level: tuple = ONE
    filter: tuple = NOTHING

    @property
    def plain(self) -> bool:
        """Only its loudness changes."""
        return (self.low, self.mid, self.high, self.filter) == (ONE, ONE, ONE, NOTHING)


@dataclass(frozen=True)
class Recipe:
    goes: Part
    comes: Part
    echo: bool = False                  # the song that goes stops at once, and its last beat repeats
    sudden: bool = False                # the one that comes is there all at once at the end


def echo_at(number: int, beats: int) -> float:
    """How loud a repeat of the echo is (1: the first) beside the song. The last ones sink away, so it never stops while it is heard (v.9.1.2)."""
    return ECHOES ** (number * math.sqrt(4 / max(4, beats))) * (1 - ((number - 1) / max(1, beats)) ** 2) if number <= max(1, beats) else 0.0


def value(points, x: float) -> float:
    """The curve at ``x``."""
    before = points[0]
    for point in points:
        if x < point[0]:
            return before[1] + (point[1] - before[1]) * (x - before[0]) / (point[0] - before[0]) if point is not before else point[1]
        before = point
    return before[1]


@functools.lru_cache(maxsize=64)
def recipe(kind: str, beats: int = 32, seconds: float = 16.0) -> Recipe:
    """A preset for a mix of this length."""
    half = min(0.1, STEP_S / max(0.1, seconds) / 2)         # half a step, as a share of the mix

    def falls(at: float) -> tuple:
        return (at - half, 1.0), (at + half, 0.0)

    def rises(at: float) -> tuple:
        return (at - half, 0.0), (at + half, 1.0)
    # the voices change over with the bass, a little sooner or later; what is left of the one before leaves slowly, so nothing drops out
    out, coming = ((0.3, 1.0), (0.55, 0.3), (0.95, 0.0)), ((0.2, 0.0), (0.45, 0.3), (0.62, 1.0))
    hats_out, hats_in = ((0.3, 1.0), (0.75, 0.0)), ((0.0, 0.0), (0.25, 0.4), (0.5, 1.0))
    if kind in (BLEND, AUTO):
        return Recipe(Part(falls(0.5), out, hats_out), Part(rises(0.5), coming, hats_in))
    if kind == FILTER:
        return Recipe(Part(low=((0.25, 1.0), (0.5, 0.0)), filter=((0.0, 0.0), (0.92, 1.0)), level=((0.75, 1.0), (1.0, 0.0))),
                      Part(rises(0.5), ((0.3, 0.0), (0.65, 1.0)), ((0.1, 0.0), (0.55, 1.0))))
    if kind == OPEN:
        start = ((0.0, 0.0), (2 * half, 1.0))
        return Recipe(Part(((0.0, 1.0), (2 * half, 0.0)), ((0.35, 1.0), (0.65, 0.2), (0.9, 0.0)), hats_out), Part(level=start, filter=((0.0, -1.0), (0.3, -0.75), (0.75, -0.1), (0.8, 0.0))))
    if kind == LAYERS:
        return Recipe(Part(falls(0.75), ((0.5, 1.0), (0.75, 0.0)), ((0.25, 1.0), (0.5, 0.0))),
                      Part(rises(0.75), ((0.25, 0.0), (0.5, 1.0)), ((0.0, 0.0), (0.25, 1.0))))
    if kind == DROP:
        gap = 1 - 1 / max(4, beats)                         # the last beat is silent
        shut = ((gap - half / 4, 1.0), (gap, 0.0))
        return Recipe(Part(falls(0.5), ((0.5, 1.0), (gap, 0.5)), level=shut),
                      Part(NOTHING, NOTHING, ((0.5, 0.0), (gap - half, 0.7)), level=shut), sudden=True)
    if kind == ECHO:
        return Recipe(Part(low=NOTHING), Part(), echo=True)
    if kind == CUT:                                         # (a few thousandths of a second: see ``plan.CUT_S``)
        return Recipe(Part(level=((0.0, 1.0), (1.0, 0.0))), Part(level=((0.0, 0.0), (0.25, 1.0))))
    return Recipe(Part(falls(0.5), level=((0.0, 1.0), (1.0, 0.0))), Part(rises(0.5), level=((0.0, 0.0), (1.0, 1.0))))


def heard_at(kind: str, comes: bool, pitch: float, x: float, beats: int = 32, seconds: float = 16.0) -> float:
    """For the picture: how much (0 … 1) of a song is heard at a pitch (0: the lowest bass, 1: the highest sounds) and a moment of the mix; before 0 and
    after 1 only one song plays."""
    if x < 0 or x > 1:
        return float(comes == (x > 1))
    if kind == CUT:
        return float(comes == (x >= 0.5))
    made = recipe(kind, beats, seconds)
    part = made.comes if comes else made.goes
    hz = LOWEST * (HIGHEST / LOWEST) ** pitch
    band = part.low if hz < BASS_HZ else part.mid if hz < HIGH_HZ else part.high
    loud = value(band, x) * value(part.level, x)
    if made.echo and not comes:
        place = x * max(1, beats)
        return loud * echo_at(int(place) + 1, beats) / echo_at(1, beats) * (1.0 if place % 1 < 0.55 else 0.25)
    turn = value(part.filter, x)
    if turn:
        away = math.log2(hz / filter_hz(turn)) * (1 if turn < 0 else -1)        # octaves beyond the cut
        loud *= min(1.0, max(0.0, 1 - max(0.0, away) * 0.8)) if abs(turn) > 0.05 else 1.0
    return loud
