"""Playing a song faster or slower with its pitch unchanged, exact to the beat. No Qt.

FFmpeg's ``atempo`` drifts by up to 10 ms at one speed, and by 80 ms while the speed changes (measured with clicks); its ``rubberband``
is missing in many builds. Here the place in the song is counted, not guessed: the sound runs on as it is, and before it is ``LOOSE``
away from where it should be it jumps to a place nearby that sounds the same.

Such jumps alone ("WSOLA", used until v.9.0.1) sound robotic: a bass of 45 Hz takes 22 ms for one swing, so no place within a few
milliseconds goes on where it was, and the bass stumbles at every jump. Stretching everything evenly in the spectrum (a "phase vocoder")
keeps the bass steady, but takes the edge off voices and drums. This is both: between two jumps the sound is the song's own, and at a jump
every tone (a peak in the spectrum, with all around it) is turned so far that it goes on without a break. The turns are then led back to
nothing little by little, or at once where something new begins, so voices and drums keep their shape. Both channels turn together. At the
song's own speed nothing is touched once the last turn is gone, at most two seconds after a change.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import fft

WINDOW = 4096 / 48000               # s: the piece of sound that is looked at …
OVER = 6                            # … and so many of them lie over each other at any moment
LOOSE = 0.0049                      # s: the sound may be this far from its place (half a swing of a deep voice: with less, no place goes on like the last one)
AIM = -0.33                         # steps ahead it aims, so that hits are as often early as late
EARLY, FITS = 0.5, 0.85             # from this share of it on it may jump, if the other place sounds so much the same (0..1)
FAR = 0.2                           # so much better a near place must sound to be taken instead of one that keeps the next jump far off
VOICE = 150, 300, 4000, 6000        # Hz: what the search listens to (rising between the first two, falling between the last two)
NEW = 1.48                           # a tone this much stronger (in power) than one step ago has begun anew: it is not turned
SUDDEN = 1.37                        # a band this much stronger than one step ago: a drum, no moment for an early jump
BANDS = 30, 150, 600, 2500, 10000   # Hz
BACK, HOME, MOST = 0.0033, 0.0067, 0.033    # turns go back by this share of a tone's swings (at the own speed the second), at most so far a step (radians)
DEEP = 120                          # Hz: a bass keeps its turn until the song is at its own speed: it is heard as steady only when left alone
SAME = 1e-6


class Stretcher:
    """``feed`` it the song's samples in order, ``take`` them at the speed wanted now. ``tempo(at)`` gives the speed at a place of the
    song (seconds): 1.05 is five percent faster."""

    def __init__(self, rate: int, at: float, tempo=lambda at: 1.0):
        self.rate, self.tempo = rate, tempo
        self._start = at                            # song seconds of the first sample fed
        self._size = 16 * fft.next_fast_len(round(WINDOW * rate / 16))
        self._step, self._half, self._loose = self._size // OVER, self._size // 2, LOOSE * rate
        self._sound = np.zeros((self._half + self._step, 2), np.float32)    # (a little silence before the song)
        self._first = -len(self._sound)             # number of the first sample in ``_sound``
        self._here = 0                              # the next sample, if nothing jumps …
        self._place = 0.0                           # … and the one that should be
        self._made = np.zeros((0, 2), np.float32)   # at the right speed, not taken yet
        self._made_tempo = 1.0
        self.jumps = 0
        self.ended = False                          # nothing more will be fed
        self._over: np.ndarray | None = None        # what the last windows still give; None: the song itself is passed on
        self._was = self._turn = None               # the spectrum of the last window, and how far each tone is turned (complex, length 1)
        self._calm = 0                              # windows since anything was turned
        self._prepare()

    def _prepare(self):
        size, step = self._size, self._step
        self._window = np.hanning(size + 1)[:-1].astype(np.float32)
        self._fade = self._window / (OVER * 3 / 8)          # window times fade, laid over each other, is 1
        both = self._window * self._fade
        self._tail = sum(np.concatenate([both[turn * step:], np.zeros(turn * step, np.float32)]) for turn in range(1, OVER))
        hertz = np.arange(self._half + 1) * self.rate / size
        swings = 2 * np.pi * hertz * step / self.rate       # radians from one step to the next
        self._home = np.minimum(MOST, swings * HOME)
        self._back = np.where(hertz < DEEP, 0, np.minimum(MOST, swings * BACK))
        self._voice = np.interp(hertz, VOICE, (0, 1, 1, 0))
        self._bands = [max(1, int(edge * size / self.rate)) for edge in BANDS]

    @property
    def at(self) -> float:
        """The place in the song (seconds) of the next sample."""
        return self._start + (self._place - len(self._made) * self._made_tempo) / self.rate

    def feed(self, sound: np.ndarray):
        if len(sound):
            self._sound = np.concatenate([self._sound, sound])

    def wants(self, frames: int) -> int:
        """How many more samples of the song are needed to give ``frames``."""
        need = frames - len(self._made)
        if need <= 0:
            return 0
        most = (need + self._step) * max(1.0, self.tempo(self._start + self._place / self.rate)) * 1.02 + self._size + self._step
        return max(0, int(self._place + most) - self._end)

    @property
    def _end(self) -> int:
        """The number of the sample that would be fed next."""
        return self._first + len(self._sound)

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
        gone = self._here - self._first - self._half - 2 * self._step
        if gone > self.rate // 4:                   # what was played is not needed any more
            self._sound = self._sound[gone:]
            self._first += gone
        return made[:frames]

    def _next(self) -> np.ndarray:
        """One more step; nothing when the song's sound is not there yet, or over."""
        self._made_tempo = tempo = self.tempo(self._start + self._place / self.rate)
        own = abs(tempo - 1) < SAME
        if own and self._over is None:              # its own speed: untouched, and where it is is where it should be
            piece = self._sound[self._here - self._first:][:self._step]
            self._here += len(piece)
            self._place = float(self._here)
            return piece
        left = max((self._end - self._place) / tempo, self._end - self._here)
        if left <= 0 or not self.ended and self._end < self._place + self._size + self._step:
            return self._sound[:0]
        if self._over is None:                      # from the song itself: as if all windows so far had been left as they were
            self._over = self._cut(self._here) * self._tail
            self._was, self._turn = self._look(self._here - self._step), np.ones(self._half + 1, np.complex64)
        sound = self._window_at(tempo, own)
        self._over += sound * self._fade
        piece = self._over[:, :self._step].T
        self._over = np.concatenate([self._over[:, self._step:], np.zeros((2, self._step), np.float32)], axis=1)
        self._here += self._step
        self._place = min(self._place + self._step * tempo, max(self._place, float(self._end)))
        if self._calm >= OVER and own:              # nothing is turned any more: the song itself again
            self._over, self._place = None, float(self._here)
        return piece[:math.ceil(left)]

    def _window_at(self, tempo: float, own: bool) -> np.ndarray:
        """The next window's sound (channels, samples), moved and turned as it has to be."""
        off = self._place + (self._half + AIM * self._step) * (tempo - 1) - self._here      # (the middle of the window is what counts)
        now, before = self._look(self._here), self._was
        jump = round(off) if own else self._jump(off, tempo, now)
        if jump:
            self._here += jump
            self.jumps += 1
            now, before = self._look(self._here), self._look(self._here - self._step)
        if jump or not (self._turn == 1).all():
            self._turn = self._turned(now, before, self._home if own else self._back)
            self._calm = 0
        else:
            self._calm += 1
        self._was = now
        return fft.irfft(now * self._turn, self._size, axis=1)

    def _cut(self, at: int) -> np.ndarray:
        """One window of the song from sample ``at`` on (channels, samples); silence after its end."""
        piece = self._sound[max(0, at - self._first):][:self._size].T
        return piece if piece.shape[1] == self._size else np.concatenate([piece, np.zeros((2, self._size - piece.shape[1]), np.float32)], axis=1)

    def _look(self, at: int) -> np.ndarray:
        return fft.rfft(self._cut(at) * self._window, axis=1)

    def _jump(self, off: float, tempo: float, now: np.ndarray) -> int:
        """How many samples to jump, 0 for none. Late in its room it must; before that only where it sounds the same."""
        loose, power = self._loose, _power(now)
        must = abs(off) > loose
        if not must and (abs(off) < EARLY * loose or self._sudden(power)):
            return 0
        loud = np.sqrt(power) * self._voice
        alike = fft.irfft(loud * np.conj(self._turn), self._size) * self._half / (loud.sum() + 1e-9)    # after a jump of so many samples (-1..1)
        jumps = np.arange(math.ceil(off - loose), math.floor(off + loose) + 1)
        jumps = jumps[np.abs(jumps) > EARLY * loose]
        if not len(jumps):
            return 0
        best = jumps[(alike[jumps] + FAR * math.copysign(1, tempo - 1) * (jumps - off) / loose).argmax()]
        return int(best) if must or alike[best] > FITS else 0

    def _sudden(self, power: np.ndarray) -> bool:
        new, old = (np.add.reduceat(values, self._bands)[:-1] for values in (power, _power(self._was)))
        return bool(((new > SUDDEN * old) & (new > 0.003 * new.max())).any())

    def _turned(self, now: np.ndarray, before: np.ndarray, back: np.ndarray) -> np.ndarray:
        """How far each tone of this window is turned, so it goes on from the last one. ``before``: what the song has one step before it."""
        power = _power(now)
        middle = power[2:-2]
        tones = np.flatnonzero((middle > power[1:-3]) & (middle >= power[3:-1]) & (middle > power[:-4]) & (middle >= power[4:])) + 2
        if not len(tones):
            return np.ones_like(self._turn)
        old = before[:, tones]
        turn = np.angle(self._turn[tones] * (self._was[:, tones] * np.conj(old)).sum(axis=0))
        turn = np.sign(turn) * np.maximum(0, np.abs(turn) - back[tones])
        turn[power[tones] > NEW * _power(old)] = 0
        wide = np.diff(np.concatenate([[0], (tones[1:] + tones[:-1] + 1) // 2, [len(power)]]))      # each reaches half way to the next
        return np.repeat(np.exp(1j * turn), wide).astype(np.complex64)


def _power(spectrum: np.ndarray) -> np.ndarray:
    """Both channels together."""
    return (np.square(spectrum.real) + np.square(spectrum.imag)).sum(axis=0)
