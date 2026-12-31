"""The EQ and the filter of the set's player: three bands that can be turned up a little or away completely, as on a DJ mixer, and one knob
that takes away the high sounds (to the left) or the low ones (to the right). No Qt.

The bands are cut with 4th-order Linkwitz-Riley filters, so together they are the whole song again. With every knob in its middle
nothing is touched: the sound passes as it is. A turn of a knob is spread over ``GLIDE``.
"""
from __future__ import annotations

import math

import numpy as np

from .knobs import DEAD, Knobs, decibels, filter_hz, gain  # noqa: F401  (also read from here)

LOW_TO, HIGH_FROM = 200.0, 2500.0   # Hz: where the bands meet
GLIDE = 0.03                        # s
FILTER_Q = 0.9
SMALL, TURNS = 64, 4.0               # frames per step while the filter is turned, and how fast it follows (knob per second)
SOFT = 0.12                         # … and the filter fades in until here


def _ready():
    """scipy's filters (1.0-1.4 s to load on Windows: the player asks for them in the background)."""
    from scipy.signal import butter, sosfilt
    return butter, sosfilt


def _cut(hz: float, kind: str, rate: int) -> np.ndarray:
    """One second-order filter ("Audio EQ Cookbook")."""
    w = 2 * math.pi * min(hz, rate * 0.45) / rate
    cos, alpha = math.cos(w), math.sin(w) / (2 * FILTER_Q)
    b = ((1 - cos) / 2, 1 - cos, (1 - cos) / 2) if kind == 'low' else ((1 + cos) / 2, -(1 + cos), (1 + cos) / 2)
    a0 = 1 + alpha
    return np.array([[b[0] / a0, b[1] / a0, b[2] / a0, 1.0, -2 * cos / a0, (1 - alpha) / a0]])


class Split:
    """Three bands of a stream (Linkwitz-Riley, 4th order): together they are the sound again, a little delayed."""

    def __init__(self, rate: int, low_to: float = LOW_TO, high_from: float = HIGH_FROM):
        butter, self._filter = _ready()

        def twice(hz, kind):
            one = butter(2, hz, kind, fs=rate, output='sos')
            return np.concatenate([one, one])
        upper = butter(2, high_from, 'lowpass', fs=rate, output='sos')
        late = np.concatenate([upper[:, :2:-1], upper[:, 3:]], axis=1)      # the delay of the upper cut, or the three would not add up
        self._sections = [np.concatenate([twice(low_to, 'lowpass'), late]), twice(low_to, 'highpass'),
                          twice(high_from, 'lowpass'), twice(high_from, 'highpass')]
        self._memory = [np.zeros((len(one), 2, 2)) for one in self._sections]

    def forget(self):
        for memory in self._memory:
            memory[:] = 0

    def _run(self, number: int, sound: np.ndarray) -> np.ndarray:
        out, self._memory[number] = self._filter(self._sections[number], sound, axis=0, zi=self._memory[number])
        return out

    def parts(self, sound: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(low, middle, high)"""
        low, rest = self._run(0, sound), self._run(1, sound)
        return low, self._run(2, rest), self._run(3, rest)


class Sweep:
    """The filter: one step of it at a time. ``turn`` is where the knob stands (-1 … 1)."""

    def __init__(self, rate: int, turn: float = 0.0):
        self.rate, self.turn = rate, turn
        self._filter = _ready()[1]
        self._memory = {'low': np.zeros((1, 2, 2)), 'high': np.zeros((1, 2, 2))}

    def step(self, piece: np.ndarray, after: float) -> np.ndarray:
        """``piece`` while the knob goes from where it is to ``after``."""
        before = self.turn
        if before * after < 0:                                              # through the middle: one step in it
            after = 0.0
        self.turn = after
        turn = after or before                                              # (the last step back to the middle is still a step of the filter)
        if turn == 0:
            return piece
        kind = 'low' if turn < 0 else 'high'
        out, self._memory[kind] = self._filter(_cut(filter_hz(turn), kind, self.rate), piece, axis=0, zi=self._memory[kind])
        if min(abs(before), abs(after)) < SOFT:                             # close to the middle it is blended in, so nothing jumps
            share = np.linspace(min(1.0, abs(before) / SOFT), min(1.0, abs(after) / SOFT), len(piece) + 1)[1:, None]
            out = piece * (1 - share) + out * share
        if after == 0:
            for memory in self._memory.values():
                memory[:] = 0
        return out


class Tone:
    """One stream's EQ and filter. ``knobs`` may be set at any time, from any thread."""

    def __init__(self, rate: int):
        self.rate, self.knobs = rate, Knobs()
        self._split, self._sweep = Split(rate), Sweep(rate)
        self._gains = np.ones(3)
        self._wet = 0.0                             # how much of the banded sound is heard: 0 while every knob is in its middle

    @property
    def idle(self) -> bool:
        return self.knobs == Knobs() and self._wet == 0 and self._sweep.turn == 0

    def process(self, sound: np.ndarray) -> np.ndarray:
        if self.idle or not len(sound):
            return sound
        return self._filtered(self._banded(sound))

    def _banded(self, sound: np.ndarray) -> np.ndarray:
        knobs = self.knobs
        wanted = np.array([gain(0.0 if abs(turn) < DEAD else turn) for turn in (knobs.low, knobs.mid, knobs.high)])
        on = bool((wanted != 1).any())
        if not on and self._wet == 0:
            return sound
        if self._wet == 0:                          # fresh: what was in the filters is long over
            self._split.forget()
        low, mid, high = self._split.parts(sound)
        step = len(sound) / (GLIDE * self.rate)
        target = self._gains + np.clip(wanted - self._gains, -2 * step, 2 * step)
        ramp = np.linspace(self._gains, target, len(sound) + 1)[1:]
        self._gains = target
        banded = low * ramp[:, :1] + mid * ramp[:, 1:2] + high * ramp[:, 2:]
        goal = 1.0 if on or (self._gains != 1).any() else 0.0
        wet = self._wet + float(np.clip(goal - self._wet, -step, step))
        if wet == self._wet == 1:
            return banded
        share = np.linspace(self._wet, wet, len(sound) + 1)[1:, None]
        self._wet = wet
        return sound * (1 - share) + banded * share

    def _filtered(self, sound: np.ndarray) -> np.ndarray:
        goal, sweep = 0.0 if abs(self.knobs.filter) < DEAD else self.knobs.filter, self._sweep
        if goal == sweep.turn == 0:
            return sound
        parts, size = [], SMALL if goal != sweep.turn else len(sound)       # while it is turned: in small steps
        for start in range(0, len(sound), size):
            piece = sound[start:start + size]
            most = TURNS * len(piece) / self.rate
            parts.append(sweep.step(piece, sweep.turn + float(np.clip(goal - sweep.turn, -most, most))))
        return np.concatenate(parts)
