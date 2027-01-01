"""How a whole song is built: its bars from the first to the last, which of them begin a phrase of eight, and where it is calm or full. So a
mix can leave and enter a song where something ends or begins. No Qt.

1. ONE GRID for the whole song. Everything that starts is compared with a bar of 16 steps; a wrong length smears that pattern over a song, so
   the right one stands out to a thousandth of a BPM. Then every eight bars are held against the rest: do their drums still come on time?
2. THE ONE. Several things that know nothing of each other vote for one of the 16 steps: kick and snare, the bass, where the harmony changes,
   where parts begin, and the song's first sound. If only the step two beats away comes near the winner, the beats are right and the snare is on 2 and
   4 (``grid_sure``); if nothing does, the bar lines are right as well (``one_sure``).
3. THE PHRASE. Which bar of every eight do new things begin on: sounds coming or going, a new pattern, and the bar after a fill or a gap?
   Both halves of a song have to say the same, or it is not ``phrase_sure`` (nor without a sure one).

"Not sure" costs nothing (the mix is made as without all this), a wrong "sure" ruins a mix: the limits are set for that.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from .. import dsp
from .heard import BAR, BASS_UNDER, HARMONICS, LEVEL_S, ONSET_LATE, QUIET, Beat, on_beats

STEPS = 16                          # of a bar
PHRASE = 8                          # bars
LEAST_BARS = 16                     # a shorter song has no form to speak of

# --- the grid
NEAR = 0.012                        # the BPM that was found may be wrong by this share
FROM, TO = 60.0, 185.0              # BPM: looked for in between when it is wrong altogether
WINDOW = 8                          # bars held against the rest of the song
HEARD, ALIKE = 0.07, 0.6            # a window says something if its onsets keep to a bar this well (see heard.CLEAR), in the song's own pattern
LATE_S = 0.012                      # s: so far may a window be off; measured on songs made with a click: 0.003
MOVED, MOVED_ALIKE = 0.2, 0.7       # bars that are alike only when moved by some beats, and by so much more: a piece was cut out there
HARMONY_MOVED, HARMONY_ALIKE = 0.5, 0.85    # the same, told by where the harmony changes in both halves
LOOK_S = 0.06                       # s: looked for so far around the grid
MOST_HEARD, LEAST_GAP = 0.6, 4      # this share of the windows must say something, and never so many in a row nothing
VOTES = {'parts': 1.0, 'kick': 0.5, 'snare': 0.5, 'harmony': 0.6, 'beat': 0.7, 'begin': 0.4, 'bass': 0.3}
BEAT_CLEAR, ONE_CLEAR = 0.3, 0.5     # votes the winner is ahead by: of the steps on other beats, and of every other step

# --- what plays
SIZE, HOP = 2048, 512
EDGES = (0, 150, 400, 1500, 4000, 1e9)      # Hz: the bands of ``levels``
DEEP = 35.0                         # dB below a band's loud moments nothing is heard any more

# --- phrases and parts
PHRASE_CLEAR = 1.3                  # the best bar of eight against the next best
ON_LINE, BEGINS = 0.06, 0.15         # a song's first sound this near a bar line (in bars) has this share of all votes
DRUMS_ON, BASS_ON = 0.4, -9.0       # a full bar has drums, and bass that is at most so many dB below its usual level
SHORT = 2                           # bars: a shorter change of calm and full is a fill, no part
MARK_FROM = 0.15                    # weaker news is no mark
HIT_BASS = -4.0                     # dB beside the bass of a usual bar: less in a bar's first beat is no bass hit


@dataclass(frozen=True, eq=False)
class Form:
    """Bar n (from 0) begins at ``first + n * bar`` seconds."""
    bar: float                      # s
    first: float                    # s: the first "one" of the grid, 0 or later
    bars: int
    grid_sure: bool                 # the beats can be trusted all through the song, and the bar lines are right or exactly two beats off
    phrase: int                     # 0..7: the first bar that begins a phrase of 8
    phrase_sure: bool
    levels: np.ndarray              # (bars, 5) dB beside the usual level of each band (EDGES)
    drums: np.ndarray               # (bars,) 0..1: do kick and snare play
    full: np.ndarray                # (bars,) bool
    parts: tuple                    # ((first bar, last bar + 1, 'intro' | 'calm' | 'full' | 'outro'), …)
    marks: tuple                    # ((bar, 0..1), …): where something new begins, the clearest first
    one_sure: bool = False          # the bar lines themselves are right
    hits: np.ndarray | None = None  # (bars,) 0..2: how hard the bass hits on the "one" (1: as its hard beats do; 0: it does not, or there is no bass)

    @property
    def bpm(self) -> float:
        """The exact speed. Far from the BPM that was given when that one was wrong."""
        return 60.0 * BAR / self.bar

    def at(self, bar: float) -> float:
        """Where a bar begins (s)."""
        return self.first + bar * self.bar

    def to_dict(self) -> dict:
        """Plain numbers, for a cache."""
        return {'bar': self.bar, 'first': self.first, 'bars': self.bars, 'grid_sure': self.grid_sure, 'one_sure': self.one_sure,
                'phrase': self.phrase, 'phrase_sure': self.phrase_sure, 'levels': [[round(float(level), 1) for level in row] for row in self.levels],
                'drums': [round(float(value), 2) for value in self.drums], 'full': [int(value) for value in self.full],
                'parts': [list(part) for part in self.parts], 'marks': [list(mark) for mark in self.marks],
                'hits': [round(float(value), 2) for value in self.hits] if self.hits is not None else None}

    @classmethod
    def from_dict(cls, data: dict) -> Form:
        return cls(float(data['bar']), float(data['first']), int(data['bars']), bool(data['grid_sure']), int(data['phrase']),
                   bool(data['phrase_sure']), np.array(data['levels'], float).reshape(-1, len(EDGES) - 1), np.array(data['drums'], float),
                   np.array(data['full'], bool), tuple((int(a), int(b), str(kind)) for a, b, kind in data['parts']),
                   tuple((int(bar), float(strength)) for bar, strength in data['marks']), bool(data['one_sure']),
                   np.array(data['hits'], float) if data['hits'] is not None else None)


def read(samples: np.ndarray, bpm: float | None) -> Form | None:
    """The form of a whole song (mono at dsp.RATE), about 0.6 s for three minutes. ``bpm``: what BPM & Key found. None without a BPM,
    without onsets, or for a song of less than LEAST_BARS bars."""
    if not bpm or len(samples) < LEAST_BARS * BAR * 60.0 / TO * dsp.RATE:
        return None
    samples = np.asarray(samples, np.float32)
    curves = dsp.onset_curves(samples)
    if not curves.any():
        return None
    bar = 60.0 * BAR / _speed(curves, bpm)
    if len(samples) / dsp.RATE < (LEAST_BARS + 1) * bar:
        return None
    bar, pattern, steady, moved = _grid(curves, bar)
    beat = Beat(bar / BAR, 0.0, pattern, 1.0).first * bar
    step = bar / STEPS
    start = beat % step
    power, notes = _per_step(samples, start, step)
    begins = _begins(samples)
    one, beat_clear, one_clear = _one(power, notes, pattern, start / bar, round((beat - start) / step), (begins - start) / step)
    power, notes = power[one:], notes[one:]
    first, bars = start + one * step, len(power) // STEPS
    levels, drums = _levels(power, bars), _drums(curves, first, bar, bars)
    full = _smooth((drums >= DRUMS_ON) & (levels[:, 0] >= BASS_ON))
    news = _news(power, notes, bars)
    phrase, phrase_clear = _phrase(news, (begins - first) / bar)
    one_sure = steady and one_clear and not moved
    grid_sure = steady and beat_clear and moved in (0, 2)
    return Form(bar, first, bars, grid_sure, phrase, one_sure and phrase_clear, levels, drums, full, _parts(full), _marks(news), one_sure, _hits(power, curves, first, bar, bars))


# ---------------------------------------------------------------- the grid

def _times(count: int) -> np.ndarray:
    return (np.arange(count) * dsp.ONSET_HOP + dsp.ONSET_SIZE / 2 + ONSET_LATE) / dsp.RATE


def _speed(curves: np.ndarray, bpm: float) -> float:
    """The exact BPM near ``bpm``, or a wholly different one that explains the song far better (see ``dsp.explained``)."""
    speeds, found = dsp.explained(curves, min(FROM, bpm * (1 - NEAR)), max(TO, bpm * (1 + NEAR)))
    near = np.where(np.abs(np.log(speeds / bpm)) < NEAR, found, -1.0)
    close, best = int(near.argmax()), int(found.argmax())
    octaves = math.log2(speeds[best] / speeds[close])
    if found[best] <= dsp.TRUE_BETTER * found[close] or abs(octaves - round(octaves)) < NEAR:
        return float(speeds[close])
    other = float(speeds[best])
    return dsp._octave(curves, other, None)[0] if other >= 100.0 else other


def _grid(curves: np.ndarray, bar: float) -> tuple[float, np.ndarray, bool, int]:
    """(the bar's exact length, its pattern counted from 0 s, whether the beat holds from the first bar to the last, by how many beats the bars
    are moved from somewhere on)."""
    times = _times(curves.shape[1])
    size = max(1, int(WINDOW * bar * dsp.FPS))
    starts = range(0, max(1, len(times) - size // 2), size)
    numbers = np.arange(1, HARMONICS + 1)

    def look(bar):
        turns = np.exp(-2j * np.pi * np.outer(times / bar, numbers))
        patterns = np.array([curves[:, at:at + size] @ turns[at:at + size] for at in starts])
        return patterns, [_compared(pattern, patterns.sum(axis=0) - pattern, bar, numbers) for pattern in patterns]

    patterns, compared = look(bar)
    clear = []
    for at, pattern in zip(starts, patterns):
        part = curves[:, at:at + size]
        clear.append(float((np.abs(pattern) ** 2).sum()) * 2 / part.shape[1] / (float(np.square(part).sum()) + 1e-9) - 2 * HARMONICS / part.shape[1])
    middles = np.array([times[at:at + size].mean() for at in starts])
    says = np.array([share >= HEARD and alike >= ALIKE for share, (_, alike) in zip(clear, compared)])
    if says.sum() >= 3:                 # the last fraction of a millisecond per bar
        slope = float(np.polyfit(middles[says], np.array([late for late, _ in compared])[says], 1)[0])
        if abs(slope) < NEAR / 10:
            bar *= 1 + slope
            patterns, compared = look(bar)
    late = np.array([late for late, _ in compared])
    late -= np.median(late[says]) if says.any() else 0.0
    steady = bool(says.mean() >= MOST_HEARD and _longest(~says) < LEAST_GAP and np.abs(late[says]).max() <= LATE_S)
    return bar, patterns.sum(axis=0) / len(times), steady, _moved(patterns[np.array(clear) >= HEARD], numbers)


def _compared(pattern: np.ndarray, others: np.ndarray, bar: float, numbers: np.ndarray) -> tuple[float, float]:
    """(how late it is in s, how alike the two are 0..1)."""
    late = np.arange(-LOOK_S, LOOK_S + 1e-4, 0.001)
    fits = _fits(pattern, others, late / bar, numbers)
    best = int(fits.argmax())
    return float(late[best]), float(fits[best])


def _fits(pattern: np.ndarray, others: np.ndarray, shares: np.ndarray, numbers: np.ndarray) -> np.ndarray:
    """How alike (-1..1) two patterns are when the first is this share of a bar later."""
    size = math.sqrt(float((np.abs(pattern) ** 2).sum() * (np.abs(others) ** 2).sum())) + 1e-9
    return (np.exp(2j * np.pi * np.outer(shares, numbers)) @ (pattern * np.conj(others)).sum(axis=0)).real / size


def _moved(patterns: np.ndarray, numbers: np.ndarray) -> int:
    """By how many beats (0..3) the bars are moved from somewhere on, because a piece was cut out of the song: what follows is then
    alike what came before only when it is moved. (The window with the cut in it says nothing: also compared past it.)"""
    for at in range(2, len(patterns) - 1):
        for skip in (0, 1):
            before, after = patterns[at - 2:at].sum(axis=0), patterns[at + skip:at + skip + 2].sum(axis=0)
            fits = _fits(after, before, np.arange(BAR) / BAR, numbers)
            if fits[1:].max() >= max(MOVED_ALIKE, fits[0] + MOVED):
                return int(fits.argmax())
    return 0


def _longest(flags) -> int:
    """The longest run of True."""
    most = run = 0
    for flag in flags:
        run = run + 1 if flag else 0
        most = max(most, run)
    return most


# ---------------------------------------------------------------- what plays

def _begins(samples: np.ndarray) -> float:
    """s: the first sound."""
    step = int(LEVEL_S * dsp.RATE)
    sounding = np.nonzero(np.square(samples[:len(samples) // step * step]).reshape(-1, step).mean(axis=1) > QUIET ** 2)[0]
    return float(sounding[0] * LEVEL_S) if len(sounding) else 0.0


def _per_step(samples: np.ndarray, start: float, step: float) -> tuple[np.ndarray, np.ndarray]:
    """(power per step and band, the 12 notes per step), from ``start`` to the last step."""
    frames = sliding_window_view(samples, SIZE)[::HOP]
    window = np.hanning(SIZE).astype(np.float32)
    bands = dsp._band_matrix(SIZE, 24)[0].T
    hz = np.fft.rfftfreq(SIZE, 1 / dsp.RATE)
    tones = (hz > 110) & (hz < 2000)
    notes = np.zeros((len(hz), 12), np.float32)
    notes[np.nonzero(tones)[0], np.round(12 * np.log2(hz[tones] / 440)).astype(int) % 12] = 1.0
    found = []
    for at in range(0, len(frames), 512):
        sound = np.abs(np.fft.rfft(frames[at:at + 512] * window, axis=1)).astype(np.float32)
        found.append(np.hstack([np.square(sound) @ bands, sound @ notes]))
    summed = np.vstack([np.zeros((1, found[0].shape[1])), np.cumsum(np.vstack(found), axis=0, dtype=float)])
    count = int((len(samples) / dsp.RATE - start) / step + 0.5)         # (a last step that is only half there counts)
    edges = ((start + np.arange(count + 1) * step) * dsp.RATE - SIZE / 2) / HOP + 0.5         # in frames
    edges = np.clip(edges, 0, len(frames) - 1e-6)
    whole = edges.astype(int)
    reached = summed[whole] + (edges - whole)[:, None] * (summed[whole + 1] - summed[whole])
    steps = np.diff(reached, axis=0) / np.maximum(np.diff(edges), 1e-3)[:, None]
    return steps[:, :bands.shape[1]], steps[:, bands.shape[1]:]


def _heard_db(power: np.ndarray) -> np.ndarray:
    """dB per band, no deeper than DEEP below its loud moments."""
    db = 10 * np.log10(power + 1e-9)
    return np.maximum(db, np.percentile(db, 95, axis=0) - DEEP)


def _levels(power: np.ndarray, bars: int) -> np.ndarray:
    centres = dsp._band_matrix(SIZE, 24)[1]
    whole = power[:bars * STEPS].reshape(bars, STEPS, -1).mean(axis=1)
    db = 10 * np.log10(np.array([whole[:, (centres >= low) & (centres < high)].sum(axis=1) for low, high in zip(EDGES, EDGES[1:])]).T + 1e-9)
    return np.maximum(db - np.percentile(db, 70, axis=0), -60.0)


def _drums(curves: np.ndarray, first: float, bar: float, bars: int) -> np.ndarray:
    """0..1 per bar: how hard kick and snare hit, beside the bars where they do (a snare is heard in the middle and the high sounds at once)."""
    low, middle, high = np.maximum(curves, 0.0)
    of = np.floor((_times(curves.shape[1]) + 0.02 - first) / bar).astype(int)
    inside = (of >= 0) & (of < bars)
    each = []
    for curve in (low, np.maximum(np.sqrt(middle * high) - low / 2, 0.0)):
        hits = np.bincount(of[inside], np.square(curve[inside]), bars)
        each.append(np.sqrt(hits / (np.percentile(hits, 70) + 1e-9)))
    return np.clip(np.mean(each, axis=0), 0.0, 1.0)


# ---------------------------------------------------------------- the one

def _hits(power: np.ndarray, curves: np.ndarray, first: float, bar: float, bars: int) -> np.ndarray:
    """How hard the bass hits on the first beat of each bar: something low begins there, and bass is heard in that beat."""
    low = power[:bars * STEPS, dsp._band_matrix(SIZE, 24)[1] < BASS_UNDER].sum(axis=1).reshape(bars, STEPS)
    there = 10 * np.log10(low[:, :STEPS // BAR].mean(axis=1) / (np.percentile(low.mean(axis=1), 70) + 1e-9) + 1e-9) >= HIT_BASS
    return np.clip(on_beats(curves, _times(curves.shape[1]), first, bar / BAR, bars * BAR)[::BAR], 0.0, 2.0) * there


def _one(power, notes, pattern, start: float, beat: int, begins: float) -> tuple[int, bool, bool]:
    """(the step of the first bar line, whether its beat is clear, whether it is clear itself). ``start``: the first step, as a share of a bar;
    ``beat``: the step the first beat is on; ``begins``: the step the song's first sound is on."""
    turns = np.exp(2j * np.pi * np.outer(np.arange(1, HARMONICS + 1), start + np.arange(STEPS) / STEPS))
    kick, snare = (pattern[:2] @ turns).real
    snare = np.maximum(snare, 0.0) / (snare.max() + 1e-9)
    third, second, fourth = (np.roll(snare, -4 * beats) for beats in (2, 1, 3))
    first_sound = np.zeros(STEPS)
    first_sound[round(begins) % STEPS] = max(0.0, 1.0 - 2 * abs(begins - round(begins)))     # between two steps it is no part of the beat
    says = {'parts': _parts_begin(_heard_db(power)), 'kick': kick / (np.abs(kick).max() + 1e-9), 'harmony': _harmony(notes),
            'snare': np.maximum(third - (second + fourth) / 2, np.minimum(second, fourth)) - snare / 2,      # on 3 (half-time), or on 2 and 4
            'beat': np.arange(STEPS) % 4 == beat % 4, 'begin': first_sound, 'bass': _bass(power)}
    votes = sum(weight * says[name] for name, weight in VOTES.items())
    best = int(votes.argmax())
    ahead = votes[best] - np.delete(votes, best)
    ahead_of_others = votes[best] - np.delete(votes, [best, (best + STEPS // 2) % STEPS])
    moved = _harmony_moved(notes)
    return best, bool(ahead_of_others.min() >= BEAT_CLEAR and moved in (0, 2)), bool(ahead.min() >= ONE_CLEAR and not moved)


def _bass(power: np.ndarray) -> np.ndarray:
    """0..1 per step of a bar: how much the bass rises there. Beats 1 and 3 often look alike in the drums; kick and 808 together, after a
    silence, are on 1."""
    low = _heard_db(power[:len(power) // STEPS * STEPS, dsp._band_matrix(SIZE, 24)[1] < BASS_UNDER].sum(axis=1, keepdims=True))[:, 0]
    rises = np.maximum(np.diff(low, prepend=low[0]), 0.0).reshape(-1, STEPS).mean(axis=0)
    return rises / (rises.max() + 1e-9)


def _steps_up(db: np.ndarray) -> np.ndarray:
    """How much each band changes at every step: what the next bar has more than two bars before, beside the same of the last bar. Bars are only
    compared at the same place, so that a pattern of drums is no change. (The first three bars: only the next bar beside the last.)"""
    count, two = len(db), 2 * STEPS

    def turn(values):
        summed = np.vstack([np.zeros((1, db.shape[1])), np.cumsum(values, axis=0)])
        at = np.arange(count)
        return (summed[np.minimum(at + STEPS, count)] - 2 * summed[at] + summed[np.maximum(at - STEPS, 0)]) / STEPS

    change = turn(np.vstack([np.zeros((two, db.shape[1])), db[two:] - db[:-two]]))
    change[:two + STEPS] = turn(db)[:two + STEPS]
    change[:STEPS] = change[count - STEPS:] = 0
    return change


def _parts_begin(db: np.ndarray) -> np.ndarray:
    """0..1 per step of a bar: how much of what is new begins there."""
    change = _steps_up(db)
    votes = np.zeros(STEPS)
    for news in (np.abs(change).mean(axis=1), np.maximum(change, 0.0).mean(axis=1)):         # what comes in counts twice
        usual = float(np.median(news[news > 0])) if news.any() else 0.0
        around = sliding_window_view(np.pad(news, STEPS), 2 * STEPS + 1).max(axis=1)
        for at in np.nonzero((news >= around) & (news > 1.5 * usual))[0]:
            votes[at % STEPS] += news[at] - usual
    votes += np.roll(votes, 1) + np.roll(votes, -1) / 4             # a sound's power is seen a little before it: rather one step early than late
    return votes / (votes.max() + 1e-9)


def _harmony(notes: np.ndarray) -> np.ndarray:
    """-1..1 per step of a bar: how much the notes of the two beats before it differ from those of the two after."""
    values = np.sqrt(notes)
    summed = np.vstack([np.zeros((1, 12)), np.cumsum(values - values.mean(axis=0), axis=0)])
    at = np.arange(STEPS // 2, len(notes) - STEPS // 2)
    before, after = (_unit(summed[at + a] - summed[at + b]) for a, b in ((0, -STEPS // 2), (STEPS // 2, 0)))
    change = 1 - (before * after).sum(axis=1)
    each = np.array([change[at % STEPS == step].mean() for step in range(STEPS)])
    return 2 * (each - each.mean()) / max(0.15, float(np.ptp(each)))


def _harmony_moved(notes: np.ndarray) -> int:
    """By how many beats (0..3) the harmony changes elsewhere in the second half than in the first: a piece was cut out, and the drums did not tell
    (_moved)."""
    half = len(notes) // 2 // STEPS * STEPS
    first, second = _harmony(notes[:half]), _harmony(notes[half:])
    fits = [float(np.dot(first, np.roll(second, beats * 4))) for beats in range(BAR)]
    size = float(np.linalg.norm(first) * np.linalg.norm(second)) + 1e-9
    best = int(np.argmax(fits))
    return best if fits[best] / size >= max(HARMONY_ALIKE, fits[0] / size + HARMONY_MOVED) else 0


def _unit(rows: np.ndarray) -> np.ndarray:
    return rows / (np.linalg.norm(rows, axis=1, keepdims=True) + 1e-9)


# ---------------------------------------------------------------- phrases and parts

def _news(power: np.ndarray, notes: np.ndarray, bars: int) -> np.ndarray:
    """0.. per bar: how much begins there that was not there before."""
    db = _heard_db(power)[:bars * STEPS]
    bar_db = db.reshape(bars, STEPS, -1)
    level = bar_db.mean(axis=1)
    news = np.zeros((3, bars))
    change = np.abs(_steps_up(db)).mean(axis=1)[::STEPS]
    change[:3] = 0                                  # (there it also sees the pattern of the drums)
    tones = np.sqrt(notes[:bars * STEPS]).reshape(bars, STEPS, 12).mean(axis=1)
    shape = np.hstack([_unit((bar_db - level[:, None]).reshape(bars, -1)), _unit(tones)])
    alike = shape @ shape.T / 2
    np.fill_diagonal(alike, np.nan)                 # (a bar is always like itself)
    for bar in range(2, bars - 1):
        before, after = slice(max(0, bar - 4), bar), slice(bar, bar + 4)
        few = math.sqrt(min(bar, bars - bar, 4) / 4)            # at the ends there is less to go by
        news[0, bar] = few * np.abs(level[after].mean(axis=0) - level[before].mean(axis=0)).mean()
        news[1, bar] = few * (np.nanmean(alike[before, before]) + np.nanmean(alike[after, after]) - 2 * alike[before, after].mean())
        news[2, bar] = change[bar]
    return (news / (news.std(axis=1, keepdims=True) + 1e-9)).sum(axis=0)


def _phrase(news: np.ndarray, begins: float) -> tuple[int, bool]:
    """(the first bar of a phrase of eight, whether that is clear). ``begins``: the bar of the song's first sound; on a bar line it is a hint."""
    peaks = np.where(news >= sliding_window_view(np.pad(news, 2), 5).max(axis=1), np.maximum(news - np.median(news), 0.0), 0.0)
    half = len(news) // 2

    def fold(values, start=0):
        return np.bincount((np.arange(len(values)) + start) % PHRASE, values, PHRASE)

    votes = fold(peaks)
    if abs(begins - round(begins)) < ON_LINE:
        votes[round(begins) % PHRASE] += BEGINS * votes.sum()
    best = int(votes.argmax())
    halves = fold(peaks[:half]), fold(peaks[half:], half)
    clear = votes[best] >= PHRASE_CLEAR * np.delete(votes, best).max() and all(half.argmax() == best for half in halves)
    return best, bool(clear)


def _smooth(full: np.ndarray) -> np.ndarray:
    """Without the runs of SHORT bars or fewer inside the song."""
    full = full.copy()
    edges = [0, *(np.nonzero(np.diff(full))[0] + 1), len(full)]
    for start, stop in zip(edges[1:-2], edges[2:-1]):
        if stop - start <= SHORT:
            full[start:stop] = full[start - 1]
    return full


def _parts(full: np.ndarray) -> tuple:
    edges = [0, *(int(edge) + 1 for edge in np.nonzero(np.diff(full))[0]), len(full)]
    kinds = ['full' if full[start] else 'calm' for start in edges[:-1]]
    if len(kinds) > 1:
        kinds[0] = 'intro' if kinds[0] == 'calm' else 'full'
        kinds[-1] = 'outro' if kinds[-1] == 'calm' else 'full'
    return tuple(zip(edges[:-1], edges[1:], kinds))


def _marks(news: np.ndarray) -> tuple:
    peaks = news >= sliding_window_view(np.pad(news, 2), 5).max(axis=1)
    strength = np.clip((news - np.median(news)) / (np.ptp(news) + 1e-9), 0.0, 1.0)
    bars = [int(bar) for bar in np.argsort(-strength, kind='stable') if peaks[bar] and strength[bar] >= MARK_FROM]
    return tuple((bar, round(float(strength[bar]), 2)) for bar in bars)
