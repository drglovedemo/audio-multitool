"""Playing a song faster or slower with its pitch unchanged, exact to the beat. No Qt.

FFmpeg's ``atempo`` drifts by up to 10 ms at one speed, and by 80 ms while the speed changes (measured with clicks); its ``rubberband``
does not, but is missing in many builds. Here the place in the song is counted, not guessed: the sound runs on as it is, and only when it
is ``LOOSE`` away from where it should be does it jump to a place nearby that sounds the same, blended over ``BLEND`` ("WSOLA"). At the
song's own speed nothing is touched.
"""
from __future__ import annotations

import numpy as np

LOOSE = 0.011                       # s: the sound may drift this far from its place
SEARCH, BACK = 0.013, 0.4           # s: a like-sounding place is looked for so far ahead of the drift, and this share of it behind
BLEND = 0.012                       # s: how long a jump takes, and how often the place is looked at
NEAR = 0.15                         # so much better the farthest place must sound to be taken instead of the exact one
COARSE = 4                          # the search looks at every fourth sample first
SAME = 1e-6


class Stretcher:
    """``feed`` it the song's samples in order, ``take`` them at the speed wanted now. ``tempo(at)`` gives the speed at a place of the
    song (seconds): 1.05 is five percent faster."""

    def __init__(self, rate: int, at: float, tempo=lambda at: 1.0):
        self.rate, self.tempo = rate, tempo
        self._start = at                            # song seconds of the first sample fed
        self._sound = np.zeros((0, 2), np.float32)
        self._first = 0                             # number of the first sample in ``_sound``
        self._here = 0                              # the next sample, if nothing jumps …
        self._place = 0.0                           # … and the one that should be
        self._made = np.zeros((0, 2), np.float32)   # at the right speed, not taken yet
        self._made_tempo = 1.0
        self.jumps = 0
        self.ended = False                          # nothing more will be fed
        self._step, self._search = max(8, int(BLEND * rate)), max(8, int(SEARCH * rate))
        self._in = np.linspace(0, 1, self._step, endpoint=False, dtype=np.float32)[:, None]

    @property
    def at(self) -> float:
        """The place in the song (seconds) of the next sample."""
        return self._start + (self._place - len(self._made) * self._made_tempo) / self.rate

    def feed(self, sound: np.ndarray):
        if len(sound):
            self._sound = np.concatenate([self._sound, sound]) if len(self._sound) else sound

    def wants(self, frames: int) -> int:
        """How many more samples of the song are needed to give ``frames``."""
        need = frames - len(self._made)
        if need <= 0:
            return 0
        steps = need // self._step + 1
        most = int((steps * self._step) * max(1.0, self.tempo(self._start + self._place / self.rate)) * 1.01) + 2 * self._step + 3 * self._search
        return max(0, most + self._here - self._first - len(self._sound))

    def take(self, frames: int) -> np.ndarray:
        """The next ``frames`` samples, or fewer when too little was fed."""
        parts, have = [self._made], len(self._made)
        while have < frames:
            piece = self._next()
            if not len(piece):
                break
            parts.append(piece)
            have += len(piece)
        made = np.concatenate(parts) if len(parts) > 1 else self._made
        self._made = made[frames:]
        gone = self._here - self._first - self._search - 1
        if gone > self.rate // 4:                   # what was played is not needed any more
            self._sound = self._sound[gone:]
            self._first += gone
        return made[:frames]

    def _next(self) -> np.ndarray:
        """One more step; nothing when the song's sound is not there yet, or over."""
        tempo, here = self.tempo(self._start + self._place / self.rate), self._here - self._first
        self._made_tempo = tempo
        if abs(tempo - 1) < SAME:                   # its own speed: untouched, and where it is is where it should be
            piece = self._sound[here:here + self._step]
            self._here += len(piece)
            self._place = float(self._here)
            return piece
        off = self._place - self._here
        there = here + round(off)
        full = len(self._sound) >= max(here, there + self._search) + 2 * self._step
        if not full and not self.ended:
            return self._sound[:0]
        ahead = 1 if tempo > 1 else -1
        if full and (off * ahead > LOOSE * self.rate or abs(off) > self._search + self._step // 4):
            jump = self._alike(here, there, ahead)
            piece = self._sound[jump:jump + self._step] * self._in + self._sound[here:here + self._step] * (1 - self._in)
            self._here += jump - here
            self.jumps += 1
        else:
            piece = self._sound[here:here + self._step]
        self._here += len(piece)
        self._place += len(piece) * tempo
        return piece

    def _alike(self, here: int, there: int, ahead: int) -> int:
        """The place around ``there`` that goes on most like the sound at ``here``; rather ``ahead`` of it, so the next jump is far off."""
        behind = int(self._search * BACK)
        pattern = self._sound[here:here + self._step].sum(axis=1)
        low = max(0, there - (behind if ahead > 0 else self._search))
        room = self._sound[low:there + (self._search if ahead > 0 else behind) + self._step].sum(axis=1)
        first = max(0, (_best(pattern[::COARSE], room[::COARSE], (there - low) / COARSE) - 1) * COARSE)
        return low + first + _best(pattern, room[first:first + 2 * COARSE + self._step])


def _best(pattern: np.ndarray, room: np.ndarray, middle: float | None = None) -> int:
    """Where in ``room`` it is most like ``pattern``; near ``middle`` rather than far from it."""
    if len(room) <= len(pattern):
        return 0
    fits = np.correlate(room, pattern, 'valid')
    power = np.cumsum(np.concatenate([[0.0], np.square(room, dtype=np.float64)]))
    fits = fits / np.sqrt(power[len(pattern):] - power[:-len(pattern)] + 1e-9)
    if middle:
        fits -= NEAR * np.abs(fits).max() * ((np.arange(len(fits)) - middle) / middle) ** 2
    return int(fits.argmax())
