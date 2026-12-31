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


class Tone:
    """One stream's EQ and filter. ``knobs`` may be set at any time, from any thread."""

    def __init__(self, rate: int):
        self.rate, self.knobs = rate, Knobs()
        butter, self._filter = _ready()

        def twice(hz, kind):
            one = butter(2, hz, kind, fs=rate, output='sos')
            return np.concatenate([one, one])
        upper = butter(2, HIGH_FROM, 'lowpass', fs=rate, output='sos')
        late = np.concatenate([upper[:, :2:-1], upper[:, 3:]], axis=1)      # the delay of the upper cut, or the three would not add up
        self._sections = [np.concatenate([twice(LOW_TO, 'lowpass'), late]), twice(LOW_TO, 'highpass'),
                          twice(HIGH_FROM, 'lowpass'), twice(HIGH_FROM, 'highpass')]
        self._memory = [np.zeros((len(one), 2, 2)) for one in self._sections]
        self._gains = np.ones(3)
        self._wet = 0.0                             # how much of the banded sound is heard: 0 while every knob is in its middle
        self._turn = 0.0                            # the filter's knob now
        self._cut_memory = {'low': np.zeros((1, 2, 2)), 'high': np.zeros((1, 2, 2))}

    @property
    def idle(self) -> bool:
        return self.knobs == Knobs() and self._wet == 0 and self._turn == 0

    def process(self, sound: np.ndarray) -> np.ndarray:
        if self.idle or not len(sound):
            return sound
        return self._sweep(self._bands(sound))

    def _run(self, number: int, sound: np.ndarray) -> np.ndarray:
        out, self._memory[number] = self._filter(self._sections[number], sound, axis=0, zi=self._memory[number])
        return out

    def _bands(self, sound: np.ndarray) -> np.ndarray:
        knobs = self.knobs
        wanted = np.array([gain(0.0 if abs(turn) < DEAD else turn) for turn in (knobs.low, knobs.mid, knobs.high)])
        on = bool((wanted != 1).any())
        if not on and self._wet == 0:
            return sound
        if self._wet == 0:                          # fresh: what was in the filters is long over
            for memory in self._memory:
                memory[:] = 0
        low, rest = self._run(0, sound), self._run(1, sound)
        mid, high = self._run(2, rest), self._run(3, rest)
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

    def _sweep(self, sound: np.ndarray) -> np.ndarray:
        goal = 0.0 if abs(self.knobs.filter) < DEAD else self.knobs.filter
        if goal == self._turn == 0:
            return sound
        parts, size = [], 64 if goal != self._turn else len(sound)          # while it is turned: in small steps
        for start in range(0, len(sound), size):
            if goal == self._turn == 0:
                parts.append(sound[start:])
                break
            piece = sound[start:start + size]
            before = self._turn
            self._turn = before + float(np.clip(goal - before, -4 * len(piece) / self.rate, 4 * len(piece) / self.rate))
            if before * self._turn < 0:                                     # through the middle: one step in it
                self._turn = 0.0
            turn = self._turn or before                                     # (the last step back to the middle is still a step of the filter)
            kind = 'low' if turn < 0 else 'high'
            out, self._cut_memory[kind] = self._filter(_cut(filter_hz(turn), kind, self.rate), piece, axis=0, zi=self._cut_memory[kind])
            if min(abs(before), abs(self._turn)) < SOFT:                    # close to the middle it is blended in, so nothing jumps
                share = np.linspace(min(1.0, abs(before) / SOFT), min(1.0, abs(self._turn) / SOFT), len(piece) + 1)[1:, None]
                out = piece * (1 - share) + out * share
            if self._turn == 0:
                for memory in self._cut_memory.values():
                    memory[:] = 0
            parts.append(out)
        return np.concatenate(parts)
