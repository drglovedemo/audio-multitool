"""What the visualizer sees of the sound (v.8.35.0). No Qt.

``SoundTap`` is filled on the sound thread, which only hands over the pieces of sound it has made anyway (nothing is copied or worked
out there) and notes how much of it has been heard: sound is written to the output ahead of time. ``latest`` puts together the
last moment that was heard, on the window's thread, and ``Spectrum`` works out how loud each band is in it.
"""
from __future__ import annotations

import time
from collections import deque

WINDOW = 2048                   # frames looked at (43 ms at 48,000 a second)
KEPT = 0.6                      # s of sound kept: more than any output holds ahead
AHEAD_MOST = 0.05               # s: how far the place may be worked out past the sound thread's last word
LOW, HIGH = 45.0, 13000.0       # Hz: the first band's start and the last one's end
TILT, TILT_FROM = 3.2, 200.0    # dB an octave added from here on: music gets quieter towards the treble
FLOOR, SPAN = -46.0, 40.0       # dB: where a bar starts to rise, and how much further to its top
CURVE = 1.3
CHANNELS = 2


class SoundTap:
    def __init__(self, clock=time.perf_counter):
        self.clock = clock
        self._pieces: deque = deque()       # (frames up to its end, float32 stereo bytes)
        self._total = 0                     # frames handed over
        self._mark = None                   # (frames heard, when, frames a second)

    # ----- on the sound thread -----
    def push(self, data: bytes):
        self._total += len(data) // (4 * CHANNELS)
        self._pieces.append((self._total, data))

    def heard(self, ahead: int, rate: int):
        """``ahead``: frames handed over that are still to be heard."""
        self._mark = self._total - ahead, self.clock(), rate
        oldest = self._total - int(KEPT * rate)
        while self._pieces and self._pieces[0][0] < oldest:
            self._pieces.popleft()

    # ----- on the window's thread -----
    def latest(self, frames: int = WINDOW):
        """(the last ``frames`` heard, both channels in one, as an array; frames a second), or None before there is any sound."""
        mark = self._mark
        if mark is None:
            return None
        import numpy as np                  # (there already: the equalizer made these pieces with it)
        heard, when, rate = mark
        end = min(self._total, heard + int(min(max(0.0, self.clock() - when), AHEAD_MOST) * rate))
        found = np.zeros(frames, dtype=np.float32)
        try:
            pieces = list(self._pieces)
        except RuntimeError:                # the sound thread added one just then
            return None
        for last, data in reversed(pieces):
            sound = np.frombuffer(data, dtype='<f4').reshape(-1, CHANNELS)
            first = last - len(sound)
            if last <= end - frames:
                break
            a, b = max(first, end - frames), min(last, end)
            if a < b:
                found[a - end + frames:b - end + frames] = sound[a - first:b - first].mean(axis=1)
        return found, rate


class Spectrum:
    """How high each of ``bars`` bars stands (0-1), the lowest notes first."""

    def __init__(self, bars: int, rate: int, frames: int = WINDOW):
        import numpy as np
        self.bars, self.rate = bars, rate
        self._shape = np.hanning(frames).astype(np.float32)
        self._scale = frames / 4
        freqs = np.fft.rfftfreq(frames, 1 / rate)
        edges = np.geomspace(LOW, min(HIGH, rate * 0.45), bars + 1)
        middle = np.sqrt(edges[1:] * edges[:-1])
        first, last = np.searchsorted(freqs, edges[:-1]), np.searchsorted(freqs, edges[1:])
        self._wide = last > first                       # (a low band can be narrower than one step of the analysis)
        self._cuts = np.minimum(np.stack([first, np.maximum(last, first + 1)], axis=1).ravel(), len(freqs) - 1)
        self._freqs, self._middle = freqs, middle
        self._lift = TILT * np.clip(np.log2(middle / TILT_FROM), -1, None)

    def levels(self, sound, gain: float = 1.0):
        """``gain``: undoes the volume, so that quiet listening does not make small bars."""
        import numpy as np
        size = np.abs(np.fft.rfft(sound * self._shape)) * (gain / self._scale)
        db = 20 * np.log10(size + 1e-6)
        found = np.interp(self._middle, self._freqs, db)
        most = np.maximum.reduceat(db, self._cuts)[::2]
        found = np.where(self._wide, np.maximum(most, found), found) + self._lift
        return np.clip((found - FLOOR) / SPAN, 0, 1) ** CURVE
