"""Where one song goes into the next, and how: what a DJ decides by ear. No Qt.

For every pair, each good place to leave the one song (the end of a phrase) and to enter the other (the start of one) is tried with every preset and
length, and each try gets points for what would be heard: two voices at once, a line cut in half, a hole, a jump in energy, keys that clash, a song that
is bent far. The best one is taken. In a study of 103 listeners the places mattered more than how the sound was mixed (arXiv 2610.33434).

Only songs whose bars are known for certain (``Form.grid_sure``) are treated so; for others ``plan.make`` does what it always did: the end into the beginning.
"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .. import setorder
from .heard import BAR
from .knobs import BLEND, CUT, DROP, ECHO, FADE, FILTER, LAYERS, OPEN
from .heard import DROP_BASS, HIT, NEW_BASS
from .recipes import heard_at

PHRASE = 8                          # bars
LEAVE_FROM, ENTER_TO = 0.6, 0.3     # as shares of the song: it is never left before, the next one never entered after
LEAVE_BEST = 0.8                    # … and rather about here than right at the end
LEAST_S = 50.0                      # a song is heard for this long at least, if it is that long
WHOLE_BARS = 9                      # "whole songs": it is left within so many bars of its end
LENGTHS = {BLEND: (8, 16, 32), FILTER: (8, 16, 32), OPEN: (16, 32), LAYERS: (16, 32, 64), DROP: (8, 16, 32), ECHO: (4, 8), FADE: (8, 16), CUT: (0,)}
PITCHES = (0.12, 0.52, 0.88)        # of ``heard_at``: the bass, voices, the highs
OF_BANDS = [0, 1, 1, 1, 2]           # which of these each band of ``Form.levels`` follows
WEIGHT = np.array([0.5, 0.15, 0.15, 0.1, 0.1])        # … and how much of a song's loudness it is: in most of this music the bass is half of it
QUIET = -30.0                       # dB: below this a bar counts as silence

# Points against a try. Their proportions were set on the test songs (docs/tools.md): what is measured there is the sound, not these points
VOICES = 6.0                        # per bar in which both voices are fully heard
CUT_LINE = 3.0                      # the song's voice goes in the middle of a line …
CUT_INTO = 2.0                      # … or the next one comes in there
HOLE = 0.6                          # per dB the mix sinks below the quieter of both songs, from HOLE_FREE on
HOLE_FREE = 3.0
JUMP = 0.22                         # per dB between the song before the mix and the next one after it, from JUMP_FREE on
JUMP_FREE = 4.0
OFF_PHRASE = 5.0                    # a place that is only the start of half a phrase …
NO_MARK = 1.0                       # … or where nothing new begins
CLASH = 0.45                        # per beat in which both are fully heard, where the keys clash
BEND, BEND_FREE = 1.6, 0.03         # per percent the next song is bent beyond this, on the beat; what it sounds like at 3 % nobody minds
EARLY = 14.0                        # per share of the song away from LEAVE_BEST
SKIPPED = 6.0                       # per share of the next song that is skipped
TASTE = {LAYERS: 0.0, BLEND: 1.2, FILTER: 1.0, OPEN: 1.2, DROP: 3.2, ECHO: 6.0, CUT: 7.0, FADE: 9.0}     # Layers is the owner's favourite; the last ones only where nothing better works
PLAIN_DROP = 9.0                    # a drop into a part that was going on already: nothing new comes in with it
SHORT_COST = {4: 0.0, 8: 1.6, 16: 0.5, 32: 0.0, 64: 0.8, 0: 0.0}
AGAIN = 2.2                         # the same preset as before, and once more than that for each time in a row


@dataclass(frozen=True, slots=True)          # (slots: thousands of them are remembered)
class Try:
    kind: str
    beats: int
    leave: int                      # the bar of the song at which the mix is over (``ECHO``, ``CUT``: at which it stops)
    enter: int                      # the bar of the next one with which it begins
    points: float
    why: str = ''                   # the key of its reason (``texts.MIX_WHY``)
    one: Any = field(default=None, repr=False, compare=False)           # the two songs as they were heard (``chain.Sketch``): the bars are theirs,
    other: Any = field(default=None, repr=False, compare=False)         # and mean nothing in another recording


class Side:
    """One song, beat by beat."""

    def __init__(self, song):
        form = self.form = song.form
        self.song, self.beat = song, form.bar / BAR
        count = self.count = form.bars * BAR
        at = form.first + np.arange(count) * self.beat
        self.voice = song.voice_share(at, at + self.beat)
        levels = np.repeat(form.levels, BAR, axis=0)[:count]
        self.power = 10 ** (np.maximum(levels, QUIET) / 10)         # beats × bands
        self.marks = dict(form.marks)

    def time(self, bar: float) -> float:
        return self.form.first + bar * self.form.bar

    def bar(self, seconds: float) -> float:
        return (seconds - self.form.first) / self.form.bar

    def phrase_cost(self, bar: int) -> float:
        off = (bar - self.form.phrase) % PHRASE if self.form.phrase_sure else bar % 4 and 2
        return (0.0 if off == 0 else OFF_PHRASE if off == PHRASE // 2 else 2 * OFF_PHRASE) + NO_MARK * (1 - self.marks.get(bar, 0.0))

    def drop_cost(self, bar: int) -> float:
        """Landing a drop on this bar. Never where no bass hits on the "one" and goes on (the owner: "if there isn't bass in a drop there's no reason for it"), and best where it is new."""
        bass, hits = self.form.levels[:, 0], self.form.hits
        after = bass[bar:bar + 4]
        if hits is None or not 0 < bar <= self.form.bars - 4 or hits[bar] < HIT or min(after[0], float(np.median(after))) < DROP_BASS - 2:
            return math.inf
        before = bass[max(0, bar - 2):bar]
        new = max(min(1.0, max(0.0, float(after.mean() - before.mean())) / NEW_BASS), float(self.form.full[bar] and not self.form.full[max(0, bar - 2):bar].any()))
        return PLAIN_DROP * (1 - new)

    def places(self, low: float, high: float) -> list[int]:
        """Bars on which a phrase begins (half ones too), between two times."""
        first, last = math.ceil(self.bar(low) - 0.05), math.floor(self.bar(high) + 0.05)
        begin = self.form.phrase if self.form.phrase_sure else 0
        return [bar for bar in range(max(0, first), min(self.form.bars, last) + 1) if (bar - begin) % 4 == 0 or self.marks.get(bar, 0) > 0.6]

    def window(self, values: np.ndarray, begins: np.ndarray, beats: int) -> np.ndarray:
        """``values`` of so many beats from each of ``begins`` on (beats; beyond the song: 0)."""
        padded = np.concatenate([np.zeros((beats, *values.shape[1:])), values, np.zeros((beats + 1, *values.shape[1:]))])
        places = np.clip(begins[:, None] + np.arange(beats)[None, :] + beats, 0, len(padded) - 1)
        return padded[places]


@functools.lru_cache(maxsize=128)
def curves(kind: str, beats: int) -> tuple[np.ndarray, np.ndarray]:
    """How much is heard of the bass, the voices and the highs of (the song that goes, the one that comes) in each beat of a mix."""
    found = []
    for comes in (False, True):
        found.append(np.array([[heard_at(kind, comes, pitch, (beat + 0.5) / beats, beats, beats * 0.4) for pitch in PITCHES] for beat in range(beats)]))
    return tuple(np.sin(one * math.pi / 2) for one in found)     # equal power, as the mixer does it


def pace(one, other) -> float:
    """1, 2 or 0.5: at which of its speeds the next song (its ``Form``) is nearest to this one."""
    return min((1.0, 2.0, 0.5), key=lambda times: abs(math.log2(other.bpm * times / one.bpm)))


def tries(one, other, a, b, *, whole: bool = False, kinds=None, lengths: int = 0) -> list[Try]:
    """Every try with its points, the best first. ``kinds``: only these presets; ``lengths``: only so many beats."""
    change = setorder.change(a, b)
    times = pace(one.form, other.form)
    left, right = Side(one), Side(other)
    bend = abs(right.beat / times / left.beat - 1)              # beats of the next song are counted at half or double speed where that is nearer
    exits, entries = _places(left, right, whole)
    if not exits or not entries:
        return []
    x = np.array(exits)
    leave = np.array([_leave_cost(left, bar, whole) for bar in exits])
    into = np.array([_enter_cost(right, bar, whole) for bar in entries])
    found = []
    for kind in kinds or LENGTHS:
        on_beat = kind not in (ECHO, CUT)
        if on_beat and bend > (MOST_CHOSEN if kinds else MOST_BEND):
            continue
        for beats in _lengths(right, entries, kind, lengths, times, whole):
            if kind == DROP:
                drops = _drops(right, entries, beats, times, whole)
                if not drops:
                    continue
                y = np.array(drops)
                enter = np.array([_skipped(right, bar, whole) for bar in drops])
            else:
                y, enter = np.array(entries), into
            points = leave[:, None] + enter[None, :] + TASTE[kind] + SHORT_COST.get(beats, 0.0)
            heard = _what_is_heard(left, right, x, y, kind, beats, times, change)
            total = points + heard
            if kind in (CUT, ECHO) and not right.form.one_sure:     # straight into the middle of a song, a beat or two beside its "one": everybody hears that
                total = np.where((y == y.min())[None, :], total, np.inf)
            if on_beat:
                total = total + BEND * max(0.0, bend - BEND_FREE) * 100 + _landing(right, y, beats, times, kind)[None, :]
            if on_beat and not whole:
                total = np.where((x * BAR - beats)[:, None] < 0, np.inf, total)
            for e, n in _best_few(total):
                why = _why(left, right, kind, beats, exits[e], int(y[n]), times, bend, change)
                found.append(Try(kind, beats, exits[e], int(y[n]), float(total[e, n]), why, one, other))
    return sorted(found, key=lambda one: one.points)


def _lands(bar, beats: int, times: float):
    """The bar of the next song at which a mix is over that began with ``bar``."""
    return bar + round(beats / times / BAR)


def _lengths(right: Side, entries: list[int], kind: str, chosen: int, times: float, whole: bool) -> tuple:
    """How long it may be. A drop is made longer or shorter than somebody chose where it would land on nothing."""
    if not chosen or kind == CUT or kind == DROP and not _drops(right, entries, chosen, times, whole):
        return LENGTHS[kind]
    return (chosen,)


def _drops(right: Side, entries: list[int], beats: int, times: float, whole: bool) -> list[int]:
    """Where a drop begins in the next song: counted back from every bar on which its bass hits."""
    long = _lands(0, beats, times)
    begins = entries if whole else range(max(0, math.ceil(right.bar(right.song.begins) - 0.1)), max(entries) + 1)
    return [bar for bar in begins if long and right.drop_cost(bar + long) < math.inf]


def _why(left: Side, right: Side, kind: str, beats: int, leave: int, enter: int, times: float, bend: float, change) -> str:
    """What speaks for it most, in the order in which people would hear it."""
    if kind in (ECHO, CUT) and (bend > MOST_BEND or change.keys == setorder.FAR):
        return 'speed' if bend > MOST_BEND else 'keys'
    lands = _lands(enter, beats, times)
    full = right.form.full
    if 0 < lands < len(full) and full[lands] and not full[max(0, lands - 2):lands].all():
        return 'lands'
    begins = max(0, leave * BAR - beats)
    sung, next_sung = left.voice[begins:leave * BAR], right.voice[enter * BAR:lands * BAR]
    if len(sung) and len(next_sung) and max(left.voice.mean(), right.voice.mean()) > 0.3 and min(sung.mean(), next_sung.mean()) < 0.25:
        return 'voices'
    return 'part' if left.marks.get(leave, 0.0) > 0.3 else 'phrase'


MOST_BEND, MOST_CHOSEN = 0.08, 0.12         # the next song is bent this much at most, to be on the beat: by the app, and where somebody chose the preset


def best(found: list[Try], before: tuple = ()) -> Try | None:
    """The best of these. ``before``: the presets of the last mixes, because a trick that comes again and again is noticed."""
    return min(found, key=lambda one: one.points + AGAIN * _in_a_row(one.kind, before), default=None)


def _in_a_row(kind: str, before: tuple) -> int:
    count = 0
    for one in reversed(before):
        if one != kind:
            break
        count += 1
    return count * (count + 1) // 2


def _best_few(total: np.ndarray, few: int = 3):
    order = np.argsort(total, axis=None)[:few]
    return [divmod(int(place), total.shape[1]) for place in order if np.isfinite(total.flat[place])]


def _places(left: Side, right: Side, whole: bool) -> tuple[list[int], list[int]]:
    one, other = left.song, right.song
    length = one.full_to - one.begins
    if whole:
        exits = [bar for bar in left.places(one.full_to - WHOLE_BARS * left.form.bar, one.full_to)] or [max(1, math.floor(left.bar(one.full_to)))]
        first = max(0, math.ceil(right.bar(other.begins) - 0.1))
        return exits, [first]
    earliest = one.begins + max(min(LEAST_S, 0.8 * length), LEAVE_FROM * length)
    exits = left.places(earliest, one.full_to) or [max(1, math.floor(left.bar(one.full_to)))]
    entries = right.places(other.begins - 0.1, other.begins + ENTER_TO * (other.full_to - other.begins))
    return exits, entries or [max(0, math.ceil(right.bar(other.begins) - 0.1))]


def _leave_cost(side: Side, bar: int, whole: bool) -> float:
    song = side.song
    share = (side.time(bar) - song.begins) / max(1.0, song.full_to - song.begins)
    return side.phrase_cost(bar) + (0.0 if whole else EARLY * max(0.0, LEAVE_BEST - share) + 0.35 * EARLY * max(0.0, share - LEAVE_BEST))


def _enter_cost(side: Side, bar: int, whole: bool) -> float:
    song = side.song
    first = side.time(bar) - song.begins < side.form.bar
    return _skipped(side, bar, whole) + (NO_MARK if first else side.phrase_cost(bar)) + (0.0 if first else CUT_INTO * _in_a_line(side, bar))


def _skipped(side: Side, bar: int, whole: bool) -> float:
    song = side.song
    return 0.0 if whole else SKIPPED * max(0.0, side.time(bar) - song.begins) / max(1.0, song.full_to - song.begins)


def _in_a_line(side: Side, bar: float) -> float:
    """How much somebody is in the middle of a line at a bar: a voice on both sides of it, without a breath."""
    return side.song.mid_line(side.time(bar))


def _landing(side: Side, entries: np.ndarray, beats: int, times: float, kind: str) -> np.ndarray:
    """The end of a mix is where the next song stands alone: good where something new begins in it, best a full part."""
    found = []
    for bar in entries:
        lands = _lands(bar, beats, times)
        found.append(side.drop_cost(lands) if kind == DROP else side.phrase_cost(lands) * 0.5 if lands < side.form.bars else 10.0)
    return np.array(found)


def _what_is_heard(left: Side, right: Side, x, y, kind: str, beats: int, times: float, change) -> np.ndarray:
    """Points for the sound of each exit × entry."""
    after = 8
    if kind == CUT:
        leaves, enters = x * BAR, y * BAR
        line = np.array([_in_a_line(left, bar) for bar in x]) * CUT_LINE
        return line[:, None] + _jump(left, right, leaves, enters, times, after)
    goes, comes = curves(kind, beats)
    begins = x * BAR if kind == ECHO else x * BAR - beats
    steps = max(1, round(beats / times))
    voice_a, voice_b = left.window(left.voice, begins, beats), _paced(right.window(right.voice, y * BAR, steps), beats)
    if kind == ECHO:
        voice_a = np.zeros_like(voice_a)                        # one beat of it repeats: no more words
    both = np.einsum('el,nl->en', voice_a * goes[:, 1], voice_b * comes[:, 1]) / BAR
    points = VOICES * both
    if change.keys == setorder.FAR:
        points = points + CLASH * float((goes[:, 1] * comes[:, 1]).sum())
    power_a, power_b = left.window(left.power, begins, beats), _paced(right.window(right.power, y * BAR, steps), beats)
    a_heard, b_heard = ((power * curve[:, OF_BANDS][None] ** 2) @ WEIGHT for power, curve in ((power_a, goes), (power_b, comes)))
    together = 10 * np.log10(a_heard[:, None, :] + b_heard[None, :, :] + 1e-6)
    if beats >= 8:                                              # over two beats, so a breath between two kicks is no hole
        together = (together[:, :, ::2] + together[:, :, 1::2]) / 2
    before = _level(left, begins - after, after)
    then = _level(right, y * BAR + steps, after)
    lower = np.minimum(before[:, None], then[None, :])
    if kind != DROP:                                            # (its silence is what it is for)
        points = points + HOLE * np.maximum(0.0, lower[:, :, None] - together - HOLE_FREE).max(axis=2)
    stops = x if kind == ECHO else x - np.round(beats * (1 - _voice_leaves(kind)) / BAR)
    points = points + (CUT_LINE * np.array([_in_a_line(left, bar) for bar in stops]))[:, None]
    return points + JUMP * np.maximum(0.0, np.abs(before[:, None] - then[None, :]) - JUMP_FREE)


@functools.lru_cache(maxsize=32)
def _voice_leaves(kind: str) -> float:
    """The share of a mix after which the voice of the song that goes is no more in front."""
    goes, _comes = curves(kind, 32)
    below = np.flatnonzero(goes[:, 1] < 0.5)
    return float(below[0] / 32) if len(below) else 1.0


def _paced(values: np.ndarray, beats: int) -> np.ndarray:
    """Where the next song counts at half or double speed: its beats, one for each of the other's."""
    return values if values.shape[1] == beats else values[:, np.minimum((np.arange(beats) * values.shape[1] / beats).astype(int), values.shape[1] - 1)]


def _level(side: Side, begins: np.ndarray, beats: int) -> np.ndarray:
    sound = side.window(side.power @ WEIGHT, np.maximum(begins, 0), beats)
    return 10 * np.log10(sound.mean(axis=1) + 1e-6)


def _jump(left, right, leaves, enters, times, after) -> np.ndarray:
    before, then = _level(left, leaves - after, after), _level(right, enters, after)
    return JUMP * np.maximum(0.0, np.abs(before[:, None] - then[None, :]) - JUMP_FREE)
