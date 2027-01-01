"""What the set's player has to know of a song before it can mix it: where it really begins and ends, how loud it is, its shape (for the
picture of it), and its beat at both ends. No Qt.

The beat: a song's onsets (``dsp.onset_curves``: low, middle and high sounds) are described by the pattern of ONE BAR that repeats best, as
a Fourier series per band. That gives the beat's exact length, and says where in the bar any moment is. Kick
and snare say where its beats are (``Beat.first``), which was the surest way by far: laying two songs over each other and looking for the best fit
slips by half a beat in one pair of ten. That fit only chooses which of the four beats goes with which (``shift_between``).
"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from core import proc
from core.errors import MediaError

from .. import dsp, texts

LEVEL_S = 0.05                      # s: one step of a song's shape
END_S = 48.0                        # s kept of each end, to find the beat there
NEAR_S = 24.0                       # s: the same in the middle of a song ("Mix now")
QUIET = 10 ** (-42 / 20)            # below this a song has not begun, or has ended
FULL_WITHIN = 9.0                   # dB: a song is "still going" until it falls this far below its usual level for good
LOUD_WITHIN = 10.0                  # dB: what counts for how loud a song is (its breaks do not)
BAR = 4                             # beats
HARMONICS = 32                      # of the bar: 8 to a beat
SEARCH, STEPS = 0.008, 41           # the beat's length is looked for this far around what BPM & Key found
STEADY = 0.08                       # beats: so well both ends of a song agree, or it is not played to a click
COUNTED, COUNT_WITHIN = 0.3, 0.2     # what "one on one" is worth beside how alike two bars are, and how exact the count must be (beats)
CLEAR = 0.07                        # the pattern explains this share of the onsets at least, else there is no beat to go by (songs with a sure BPM: 0.11-0.35, without: 0.01-0.03)
ONSET_LATE = 558                    # samples: measured with clicks at known places (``test_heard``)
GATHER, AT_A_TIME = 48_000_000, 16_000_000     # bytes: room for four and a half minutes at first; what is listened to at once where only the ends are kept
WHOLE_S = 1200.0                    # s: a longer file is a mix or a podcast: its bars and voices would take gigabytes and half a minute
KICK_ON, SLIP = 0.5, 0.1            # kick against snare, and how much better the other half of the beat must be to be taken
KICK_SNARE = (1.0, 0.5, 0.0)        # low, middle, high: what says where the beats are …
BASS_UNDER = 150.0                  # Hz
BANDS = np.array([1.5, 1.2, 0.6])   # … and what counts when two bars are compared


@dataclass(frozen=True, eq=False)
class Beat:
    """The bar that repeats best in a piece of a song. ``bar`` is counted from ``at`` (song seconds)."""
    period: float                   # s from beat to beat
    at: float                       # s: where phase 0 of ``pattern`` is
    pattern: np.ndarray             # (3, HARMONICS) complex
    clear: float                    # 0..1: how much of the onsets it explains
    one: float | None = None        # the share of a bar at which the song's own bars begin, counted from its first sound

    @property
    def sure(self) -> bool:
        return self.clear >= CLEAR

    @functools.cached_property
    def first(self) -> float:
        """Where the beats are: the first one after ``at``, as a share of a bar (less than a quarter)."""
        together = np.array(KICK_SNARE) @ self.pattern
        places = np.arange(2048) / 2048 / BAR
        fits = sum((together[number - 1] * np.exp(2j * np.pi * number * places)).real for number in range(BAR, BAR * 4 + 1, BAR))
        found = float(places[int(fits.argmax())])
        # kicks between the beats can pull it half a beat away: the snare, on every second beat, knows better
        between = (found + 0.5 / BAR) % (1 / BAR)
        return between if self._drums_on(between) > self._drums_on(found) + SLIP * abs(self._drums_on(found)) else found

    def _drums_on(self, first: float) -> float:
        """How much kick and snare fall on the beats, if these start at ``first``."""
        turns = np.exp(2j * np.pi * np.arange(1, HARMONICS + 1)[:, None] * (first + np.arange(BAR) / BAR))
        kick, snare = (self.pattern[:2] @ turns).real
        return float(KICK_ON * kick.sum() + max(snare[0] + snare[2], snare[1] + snare[3]))


@dataclass(frozen=True)
class Piece:
    """A few bars of a song."""
    bass: float                     # dB beside all of it
    softer: float                   # dB softer than the song usually is


@dataclass(frozen=True, eq=False)
class Heard:
    path: Path
    seconds: float
    levels: np.ndarray              # RMS per LEVEL_S
    begins: float                   # s: the first sound …
    ends: float                     # … and the last
    full_to: float                  # s: until here it is at its usual level (before a fade-out or a quiet end)
    loud: float                     # dB: its usual level
    head: np.ndarray                # mono at dsp.RATE: the first END_S …
    tail: np.ndarray                # … and the last
    tail_at: float                  # s: where ``tail`` starts

    @functools.cached_property
    def _beats(self) -> dict:
        return {}

    def beat(self, bpm: float | None, end: bool) -> Beat | None:
        """The beat at its end (``end``) or its beginning; None without a BPM. Kept: it is asked for again and again."""
        if not bpm:
            return None
        key = round(bpm, 3), end
        if key not in self._beats:
            if end:
                upto = max(0, int((self.full_to - self.tail_at) * dsp.RATE))
                self._beats[key] = self._counted(find_beat(self.tail[:upto], bpm, self.tail_at), bpm)
            else:
                found = find_beat(self.head[int(self.begins * dsp.RATE):], bpm, self.begins)
                if found is not None:               # a song begins with a "one", if its first sound is on a beat at all
                    near = found.first + round(-found.first * BAR) / BAR
                    found = replace(found, one=near % 1.0) if abs(near) < COUNT_WITHIN / BAR else found
                self._beats[key] = found
        return self._beats[key]

    def _counted(self, beat: Beat | None, bpm: float) -> Beat | None:
        """The bars counted on from the song's beginning, where its speed stays so exact that this can be done."""
        start = self.beat(bpm, False) if beat is not None else None
        if start is None or start.one is None:
            return beat
        bar = BAR * beat.period
        first = start.at + start.one * BAR * start.period
        place = ((first - beat.at) / bar) % 1.0
        near = beat.first + round((place - beat.first) * BAR) / BAR
        return replace(beat, one=near % 1.0) if abs(place - near) < COUNT_WITHIN / BAR else beat


    def ending(self, seconds: float) -> Piece:
        """What its last ``seconds`` at its usual level are like."""
        upto = max(1, int((self.full_to - self.tail_at) * dsp.RATE))
        return self._piece(self.tail[max(0, upto - int(seconds * dsp.RATE)):upto])

    def opening(self, seconds: float) -> Piece:
        """The same of its first ones."""
        start = int(self.begins * dsp.RATE)
        return self._piece(self.head[start:start + int(seconds * dsp.RATE)])

    def _piece(self, sound: np.ndarray) -> Piece:
        if len(sound) < dsp.RATE:
            return Piece(-60.0, 0.0)
        power, hz = np.abs(np.fft.rfft(sound)) ** 2, np.fft.rfftfreq(len(sound), 1 / dsp.RATE)
        share = float(power[hz < BASS_UNDER].sum()) / (float(power.sum()) + 1e-12)
        return Piece(10 * math.log10(share + 1e-9), self.loud - 10 * math.log10(float(np.mean(np.square(sound))) + 1e-12))

    def beat_near(self, bpm: float | None, at: float, *, cancel=None) -> Beat | None:
        """The beat around a place in the middle. Where the beats of both ends are the same ones, they are counted on to it (surer than
        listening there); else it is read again there (a fifth of a second). None without one."""
        head, tail = self.beat(bpm, False), self.beat(bpm, True)
        if not bpm:
            return None
        if head is not None and tail is not None and head.sure and tail.sure:
            apart = ((tail.at + tail.first * BAR * tail.period - head.at - head.first * BAR * head.period) / head.period + 0.5) % 1.0 - 0.5
            if abs(apart) < STEADY:
                return head if at - head.at < tail.at - at else tail
        start = max(0.0, min(at - NEAR_S / 4, self.ends - NEAR_S))
        result = proc.run([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-loglevel', 'error', '-ss', f'{start:.3f}', '-t', str(NEAR_S),
                           '-i', str(self.path), '-map', '0:a:0', '-vn', '-ac', '1', '-ar', str(dsp.RATE), '-f', 'f32le', '-'],
                          cancel=cancel, check=False, text=False)
        return self._counted(find_beat(np.frombuffer(result.stdout[:len(result.stdout) // 4 * 4], '<f4'), bpm, start), bpm)


    def drop(self, at: float, beat: float) -> float:
        """Is there a drop at a place near its beginning? 0: no bass hits there, or none goes on; else up to 1: so much of the bass is new there."""
        bar, low, curve, times = BAR * beat, *self._bass
        if at + 2 * bar > self.begins + len(self.head) / dsp.RATE or not len(low):
            return 0.0
        seen = self._low_usual

        def db(begin, end):
            return 10 * math.log10(float(low[max(0, int(begin / LOW_S)):max(1, int(end / LOW_S))].mean() if int(end / LOW_S) > 0 else 0.0) / seen + 1e-6)
        count = int((times[-1] - at) / beat)
        hits = on_beats(curve[None], times, at, beat, count)
        if not len(hits) or hits[0] < HIT or db(at, at + beat) < DROP_BASS or min(db(at, at + bar), db(at + bar, at + 2 * bar)) < DROP_BASS - 2:
            return 0.0
        return max(0.1, min(1.0, (db(at, at + bar) - db(at - 2 * bar, at - LOW_S)) / NEW_BASS))

    @functools.cached_property
    def _bass(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(the power of its bass per LOW_S of the song's beginning, where something low begins, the times of that)"""
        curves, times = _curves(self.head, 0.0)
        return _low(self.head), curves[0], times

    @functools.cached_property
    def _low_usual(self) -> float:
        """The power of its bass where it has some."""
        both = np.concatenate([self._bass[0], _low(self.tail)])
        slow = np.convolve(both, np.ones(int(2 / LOW_S)) * LOW_S / 2, 'valid') if len(both) > 2 / LOW_S else both
        return float(np.percentile(slow, 70)) + 1e-9


LOW_S = 0.025                       # s
HIT, DROP_BASS, NEW_BASS = 0.4, -4.0, 9.0       # a drop: the bass hits at least so hard (see ``Form.hits``), is this loud beside the usual (dB), and is all new where it comes up by so much


def _low(sound: np.ndarray) -> np.ndarray:
    """The power of the bass for every LOW_S (0 at LOW_S · n: the piece around that moment)."""
    hop, size = round(LOW_S * dsp.RATE), 2048
    if len(sound) < size:
        return np.zeros(0)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(sound, (size // 2, 0)), size)[::hop]
    deep = int(BASS_UNDER * size / dsp.RATE) + 1
    return np.concatenate([np.square(np.abs(np.fft.rfft(frames[at:at + 256] * np.hanning(size), axis=1)[:, 1:deep])).sum(axis=1) for at in range(0, len(frames), 256)])


def on_beats(curves: np.ndarray, times: np.ndarray, first: float, beat: float, count: int) -> np.ndarray:
    """How hard something low begins on each of ``count`` beats, beside the hard ones of them."""
    low = np.maximum(curves[0], 0.0)
    begin, end = (np.searchsorted(times, first + np.arange(count) * beat + side) for side in (-BESIDE_S, BESIDE_S))
    found = np.array([low[one:other].max(initial=0.0) for one, other in zip(begin, end)])
    return found / (np.percentile(found, 90) + 1e-9) if len(found) else found


BESIDE_S = 0.05                     # s: a drum this far from a beat is on it


def _curves(samples: np.ndarray, at: float) -> tuple[np.ndarray, np.ndarray]:
    """(onsets per band, the time of each)."""
    curves = dsp.onset_curves(samples)
    return curves, at + (np.arange(curves.shape[1]) * dsp.ONSET_HOP + dsp.ONSET_SIZE / 2 + ONSET_LATE) / dsp.RATE


def find_beat(samples: np.ndarray, bpm: float, at: float = 0.0) -> Beat | None:
    """The beat of a piece of a song, near ``bpm``. None for a piece of less than two bars."""
    period = 60.0 / bpm
    if len(samples) < 2 * BAR * period * dsp.RATE + dsp.ONSET_SIZE:
        return None
    curves, times = _curves(np.asarray(samples, np.float32), at)
    total = float((curves ** 2).sum())
    if total <= 0:
        return None
    times = times - at
    best = None
    for share in np.linspace(-SEARCH, SEARCH, STEPS):
        bar = BAR * period * (1 + share)
        first = np.exp(-2j * np.pi * times / bar)
        turns = np.cumprod(np.broadcast_to(first, (HARMONICS, len(first))), axis=0)
        pattern = curves @ turns.T
        explained = float((np.abs(pattern) ** 2).sum()) * 2 / len(times) / total
        if best is None or explained > best[0]:
            best = explained, bar / BAR, pattern
    explained, exact, pattern = best
    chance = 2 * HARMONICS / len(times)     # noise explains this much by itself
    return Beat(exact, at, pattern / len(times), max(0.0, explained - chance))


def shift_between(one: Beat, other: Beat) -> tuple[float, float]:
    """(share of a bar, how alike -1..1): so far into ``one``'s bar ``other``'s begins, beat on beat, where the two are most alike."""
    weights = BANDS[:, None]
    first, second = one.pattern * weights, other.pattern * weights
    size = math.sqrt(float((np.abs(first) ** 2).sum() * (np.abs(second) ** 2).sum()))
    if size <= 0:
        return 0.0, 0.0
    both = (first * np.conj(second)).sum(axis=0) / size
    places = (one.first - other.first + np.arange(BAR) / BAR) % 1.0
    fits = np.array([float((both * np.exp(2j * np.pi * np.arange(1, HARMONICS + 1) * place)).real.sum()) for place in places])
    votes = fits.copy()
    if one.one is not None and other.one is not None:
        votes[int(np.argmin(np.abs((places - (one.one - other.one) + 0.5) % 1.0 - 0.5)))] += COUNTED
    best = int(np.argmax(votes))
    return float(places[best]), float(fits[best])


def _shape(levels: np.ndarray, seconds: float) -> tuple[float, float, float, float]:
    """(begins, ends, full_to, loud in dB) of a song from its levels."""
    sounding = np.nonzero(levels > QUIET)[0]
    if not len(sounding):
        return 0.0, seconds, seconds, -60.0
    begins, ends = float(sounding[0] * LEVEL_S), min(seconds, float(sounding[-1] + 1) * LEVEL_S)
    db = 20 * np.log10(np.maximum(levels, 1e-6))
    top = np.percentile(db, 95)
    loud = 10 * math.log10(float(np.mean(levels[db > top - LOUD_WITHIN] ** 2)))
    second = max(1, round(1 / LEVEL_S))
    smooth = np.sqrt(np.convolve(levels ** 2, np.ones(second) / second, mode='same'))
    going = np.nonzero(20 * np.log10(np.maximum(smooth, 1e-6)) > loud - FULL_WITHIN)[0]
    full_to = min(ends, float(going[-1] + 1) * LEVEL_S) if len(going) else ends
    return begins, ends, full_to, loud


class _Gathered:
    """The sound as it comes. It lies in one piece of memory (kept in its 600 small ones, four songs at once took four times as long as one after the other, and other
    threads stood still for half a second: Windows hands out such pieces one at a time). Only its shape and both ends are kept when it does not fit there."""

    def __init__(self, room: int):
        self._data, self._count, self._room = np.empty(min(room, GATHER), np.uint8), 0, room
        self._keep, self._step = int(END_S * dsp.RATE), int(LEVEL_S * dsp.RATE)
        self._levels, self._head, self._tail = [], [], np.zeros(0, np.float32)
        self.frames, self.whole = 0, True           # ``whole``: all of it is still there

    def add(self, piece: bytes):
        end = self._count + len(piece)
        if end > len(self._data) and len(self._data) < self._room:
            more = np.empty(min(self._room, max(end, 2 * len(self._data))), np.uint8)
            more[:self._count] = self._data[:self._count]
            self._data = more
        if end > len(self._data):
            self.whole = False
            self._take(self._count // (8 * self._step) * self._step)
            end = self._count + len(piece)
        self._data[self._count:end] = np.frombuffer(piece, np.uint8)
        self._count = end

    def _take(self, frames: int):
        """The first so many frames are listened to; what comes after them moves to the front."""
        stereo = self._data[:frames * 8].view('<f4').reshape(-1, 2)
        left, right = stereo[:, 0], stereo[:, 1]        # (each apart: ten times as fast as a mean over both)
        both, blocks = (left + right) / 2, frames // self._step * self._step
        if blocks:
            power = (left[:blocks] ** 2 + right[:blocks] ** 2) / 2
            self._levels.append(np.sqrt(np.add.reduceat(power, np.arange(0, blocks, self._step)) / self._step))
        if self.frames < self._keep:
            self._head.append(both[:self._keep - self.frames].copy())
        self._tail = both[-self._keep:].copy() if frames >= self._keep else np.concatenate([self._tail, both])[-self._keep:]
        self.frames += frames
        rest = self._data[frames * 8:self._count].copy()
        self._data[:len(rest)], self._count = rest, len(rest)

    def stereo(self) -> np.ndarray:
        """All of it, while it is ``whole``; before ``end``."""
        return self._data[:self._count // 8 * 8].view('<f4').reshape(-1, 2).copy()

    def end(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(levels, head, tail)"""
        self._take(self._count // 8)
        return (np.concatenate(part) if part else np.zeros(0, np.float32) for part in (self._levels, self._head, [self._tail]))


def listen(path, *, cancel=None, runner=None, whole: list | None = None) -> Heard:
    """Hear a whole song once (a quarter of a second for four minutes), keeping only its shape and both ends. MediaError when it cannot be
    read. ``runner``: what runs FFmpeg (tests); ``whole``: a list that gets all of its sound, stereo (not when it is longer than ``WHOLE_S``)."""
    path = Path(path)
    if runner is None and not path.is_file():
        raise MediaError(texts.NOT_FOUND.format(path=path))
    sound = _Gathered(int(WHOLE_S * dsp.RATE) * 8 if whole is not None else AT_A_TIME)
    said = []
    code = (runner or proc.stream_bytes)([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-loglevel', 'error', '-i', str(path), '-map', '0:a:0', '-vn',
                   '-ac', '2', '-ar', str(dsp.RATE), '-f', 'f32le', '-'], sound.add, on_stderr=said.append, cancel=cancel)
    if whole is not None and sound.whole and not code:
        whole.append(sound.stereo())
    shape, head, tail = sound.end()
    if code or not len(shape):
        raise MediaError(texts.CLIP_UNREADABLE.format(name=path.name))
    seconds = sound.frames / dsp.RATE
    return Heard(path, seconds, shape, *_shape(shape, seconds), head, tail, seconds - len(tail) / dsp.RATE)
