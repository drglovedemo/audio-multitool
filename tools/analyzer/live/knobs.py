"""What the knobs of the set's player mean, and the kinds of a change: plain numbers and names, without numpy, so that the page can be built
without it. What is done with them: ``tone.py``, ``plan.py``."""
from __future__ import annotations

import math
from dataclasses import dataclass

AUTO, BLEND, FADE, CUT = '', 'blend', 'fade', 'cut'
KINDS = (AUTO, BLEND, FADE, CUT)

MOST = 6.0                          # dB: a knob turned up all the way …
OFF = -26.0                         # … and nearly down: at -1 the band is gone
FILTER_LOW, FILTER_HIGH = 90.0, 7000.0      # Hz: how far the filter goes, left and right
DEAD = 0.03                         # a knob this close to its middle is in it


@dataclass(frozen=True)
class Knobs:
    """Each -1 … 1, 0 in the middle."""
    low: float = 0.0
    mid: float = 0.0
    high: float = 0.0
    filter: float = 0.0


def gain(turn: float) -> float:
    """How much of a band a knob lets through."""
    if turn >= 0:
        return 10 ** (MOST * min(1.0, turn) / 20)
    share = max(-1.0, turn)
    return 0.0 if share <= -0.995 else 10 ** (OFF * -share / 20)


def decibels(turn: float) -> float | None:
    """The same in dB; None: gone."""
    value = gain(turn)
    return 20 * math.log10(value) if value else None


def filter_hz(turn: float) -> float:
    """Where the filter cuts: high sounds go above it (left), low ones below it (right)."""
    if turn < 0:
        return 18000.0 * (FILTER_LOW / 18000.0) ** min(1.0, -turn)
    return 20.0 * (FILTER_HIGH / 20.0) ** min(1.0, turn)
