"""The order of a DJ set: how well one song goes into the next, and the best order for all of them. No window code here.

What decides, in this order: as few hard changes as possible (keys that clash, a jump in tempo), then small steps in key and
tempo, then what the set does as a whole (its shape: slow to fast, energy in waves, …). Half and double speed count as the
same speed (87 and 174), as in ``logic.mixes``. The same songs always give the same order, whatever order they came in.
"""
from __future__ import annotations

import math
import random
import re
from collections import deque
from dataclasses import dataclass

from . import logic, texts

GOOD, POSSIBLE, HARD, UNKNOWN = 'good', 'possible', 'hard', 'unknown'

# How two keys stand to each other on the Camelot wheel
SAME, STEP, TWIN, LIFT, FAR = 'same', 'step', 'twin', 'lift', 'far'      # TWIN: 8A-8B; LIFT: two steps up (8A-10A)
FITTING = (SAME, STEP, TWIN)

GOOD_WITHIN = logic.MIX_WITHIN      # tempo: the same limit as "Show songs that mix with this" …
POSSIBLE_WITHIN = 0.10              # … and a stretch that can still be done by hand (the app's own choice: no standard)

# What a change costs. Only the proportions count: one hard change outweighs any number of small steps nearby.
KEY_COST = {SAME: 0.0, TWIN: 1.0, STEP: 1.0, LIFT: 2.0, FAR: 3.0}
FIT_COST = {GOOD: 0.0, POSSIBLE: 14.0, HARD: 60.0}
FAR_STEP_COST = 2.0         # per step on the wheel, when the keys clash
TEMPO_COST = 40.0           # per 100 % of tempo
TEMPO_JUMP = 0.5            # a jump beyond this is as bad as it gets
SPEED_COST = 3.0            # into half or double speed: it fits, but not back and forth all the time
OUT_OF_PLACE = 90.0         # a song away from "slow to fast", per doubling of the speed

# What the set does as a whole (its shape)
SLOW_TO_FAST, FAST_TO_SLOW = 'tempo', 'falling_tempo'
SMOOTH, KEYS, ARTISTS = 'smooth', 'keys', 'artists'         # only the changes count; round the wheel; no artist twice in a row
RISING, PEAK, WAVES, ENDS = 'rising', 'peak', 'waves', 'ends'       # energy: up; up to a peak, then down; up and down; high, calm, high
GROUPS = {'speed': (SLOW_TO_FAST, FAST_TO_SLOW), 'mix': (SMOOTH, KEYS, ARTISTS), 'energy': (RISING, PEAK, WAVES, ENDS)}     # for a menu
SHAPES = GROUPS['speed'] + GROUPS['mix'] + GROUPS['energy']
OUT_OF_SHAPE = 34.0         # a song away from the energy its place should have, over the set's whole range
PEAK_AT, PEAK_END = 0.75, 0.35      # where in the set the peak is, and how much energy is left at the end
WAVE_SONGS, WAVES_DRAWN = 6, 3      # songs in one wave, about; waves in the small drawing
WHEEL_COST = {'up': 0.0, TWIN: 3.0, SAME: 5.0, 'down': 8.0}         # KEYS, on top of cost(): what is not one step up
WHEEL_STEPS = 6             # in the small drawing
ARTIST_AGAIN = 3.0          # the same in every other order: only where it costs next to nothing
MIX_COST, MIX_MOST = 0.8, 25.0      # per point of a transition as it is heard, and the most points that count
SAME_ARTIST = 50.0          # ARTISTS, on top of cost(): nearly as bad as a hard change, worse than anything else

NEIGHBOURS = 14             # the search tries a song beside the ones it goes with best
LONGEST_PIECE = 3           # songs moved together
SHAKES, SHAKEN = 120, 3000  # the best order is shaken and searched again this often, a larger set less (songs x times)


@dataclass(frozen=True)
class Change:
    """Going from one song into the next."""
    fit: str                    # GOOD, POSSIBLE, HARD or UNKNOWN
    keys: str = ''              # SAME … FAR
    steps: int = 0              # on the wheel, -5 … 6 (up: +)
    bpm: float = 0.0            # how much faster (+) or slower (-) the next song is, counted at the nearer of its speeds
    tempo: float = 0.0          # the same as a part of the speed (0.02: 2 % faster)
    speed: int = 1              # 2: the next song counts twice as fast (87 after 174), -2: half as fast

    @property
    def tempo_fits(self) -> bool:
        return _within(self.tempo, GOOD_WITHIN)

    def reason(self, short: bool = False) -> str:
        """Why, in words: "same key, +2 BPM"; ``short``: "key +1, +2 BPM"."""
        if self.fit == UNKNOWN:
            return texts.CHANGE_UNKNOWN
        keys = (texts.CHANGE_KEYS_SHORT if short else texts.CHANGE_KEYS)[self.keys if self.keys != STEP else 'up' if self.steps > 0 else 'down']
        shown = round(self.bpm, 1)
        tempo = texts.CHANGE_SAME_BPM if abs(shown) < 0.05 else f'{"+" if shown > 0 else "−"}{logic.bpm_text(abs(shown))} BPM'
        if self.speed != 1:
            tempo += ' ' + (texts.CHANGE_DOUBLE if self.speed > 0 else texts.CHANGE_HALF)
        return f'{keys}, {tempo}'


def _within(tempo: float, limit: float) -> bool:
    """The faster is at most ``limit`` faster than the slower, whichever comes first (as ``logic.mixes`` counts)."""
    ratio = 1 + tempo
    return max(ratio, 1 / ratio) <= 1 + limit + 1e-9


def change(one, other) -> Change:
    """From Result ``one`` into Result ``other`` (as shown on the page)."""
    if not logic.can_mix(one) or not logic.can_mix(other):
        return Change(UNKNOWN)
    (number, letter), (next_number, next_letter) = logic.camelot_order(one.camelot), logic.camelot_order(other.camelot)
    steps = (next_number - number + 5) % 12 - 5
    if letter == next_letter:
        keys = SAME if steps == 0 else STEP if abs(steps) == 1 else LIFT if steps == 2 else FAR
    else:
        keys = TWIN if steps == 0 else FAR
    times = min((1, 2, 0.5), key=lambda times: abs(math.log2(other.bpm * times / one.bpm)))
    bpm = other.bpm * times - one.bpm
    tempo = bpm / one.bpm
    if keys in FITTING and _within(tempo, GOOD_WITHIN):
        fit = GOOD
    elif (keys == LIFT and _within(tempo, GOOD_WITHIN)) or (keys in FITTING and _within(tempo, POSSIBLE_WITHIN)):
        fit = POSSIBLE
    else:
        fit = HARD
    return Change(fit, keys, steps, bpm, tempo, {1: 1, 2: 2, 0.5: -2}[times])


def cost(one, other) -> float:
    """How bad it is to go from one song into the other: 0 is the same key at the same speed."""
    step = change(one, other)
    if step.fit == UNKNOWN:
        return 0.0
    total = FIT_COST[step.fit] + KEY_COST[step.keys] + TEMPO_COST * min(abs(step.tempo), TEMPO_JUMP)
    return (total + (FAR_STEP_COST * abs(step.steps) if step.keys == FAR else 0.0)
            + (SPEED_COST if step.speed != 1 else 0.0))


def _wheel_cost(one, other) -> float:
    """The same for KEYS: one step up the wheel is the cheapest."""
    step = change(one, other)
    return cost(one, other) + WHEEL_COST.get(('up' if step.steps > 0 else 'down') if step.keys == STEP else step.keys, 0.0)


def changes(songs) -> list[Change]:
    """Every change of a set, one fewer than its songs."""
    return [change(one, other) for one, other in zip(songs, songs[1:])]


def count(songs) -> dict[str, int]:
    """How many changes of each kind a set has."""
    found = dict.fromkeys((GOOD, POSSIBLE, HARD, UNKNOWN), 0)
    for step in changes(songs):
        found[step.fit] += 1
    return found


def suggest(before, after, songs) -> list[int]:
    """Which of ``songs`` (numbers) go best between two songs (None: nothing there), best first; those without a BPM or
    key are left out."""
    def worth(song):
        return (cost(before, song) if before else 0.0) + (cost(song, after) if after else 0.0)
    return sorted((n for n, song in enumerate(songs) if logic.can_mix(song)), key=lambda n: (worth(songs[n]), n))


def curve(shape: str, count: int = 24) -> list[float] | None:
    """The outline of a shape for a small drawing: ``count`` heights from 0 to 1. None where there is none to show (SMOOTH, ARTISTS)."""
    if shape in (SMOOTH, ARTISTS):
        return None
    return [_height(shape, n / max(1, count - 1), WAVES_DRAWN) for n in range(count)]


def _height(shape: str, at: float, waves: int) -> float:
    """How high (0 … 1) a shape is at this part of the set (0: its first song, 1: its last)."""
    if shape in (FAST_TO_SLOW, ENDS):
        return 1 - at if shape == FAST_TO_SLOW else abs(1 - 2 * at)
    if shape == PEAK:
        return at / PEAK_AT if at <= PEAK_AT else 1 - (at - PEAK_AT) / (1 - PEAK_AT) * (1 - PEAK_END)
    if shape == WAVES:
        return 1 - abs(1 - 2 * (at * waves % 1))
    if shape == KEYS:           # stairs
        return min(WHEEL_STEPS - 1, int(at * WHEEL_STEPS)) / (WHEEL_STEPS - 1)
    return at


_GUESTS = re.compile(r'[\s(\[]+(?:feat|ft|featuring|with)\b.*', re.IGNORECASE)
_BETWEEN = re.compile(r'\s*[&,;/+×]\s*|\s+(?:x|vs\.?|and|y)\s+', re.IGNORECASE)


def main_artists(artist: str | None) -> frozenset[str]:
    """Who a song is by, without its guests: "A & B feat. C" is a and b. Nobody for an empty one."""
    return frozenset(' '.join(name.split()).casefold() for name in _BETWEEN.split(_GUESTS.sub('', artist or '')) if name.strip())


def propose(songs, fixed=(), shape: str = SLOW_TO_FAST, artists=None, mixes: dict | None = None) -> list[int]:
    """The best order found for ``songs`` (Results as shown), as their numbers. Songs at the places ``fixed`` stay there,
    and so do songs without a BPM or key: only somebody who knows them can say where they go. ``shape``: one of SHAPES; those
    with energy fall back to SLOW_TO_FAST where fewer than two songs have one. ``artists``: of each song, for ARTISTS ('' or
    None: not known, so never the same as another). ``mixes``: {(from song, into song): how good their best transition is, the less the better} for the
    pairs somebody listened to (``live/choose.py``)."""
    stay = set(fixed) | {n for n, song in enumerate(songs) if not logic.can_mix(song)}
    free = [n for n in range(len(songs)) if n not in stay]
    if len(free) < 2:
        return list(range(len(songs)))
    return _Search(songs, stay, free, shape, artists, mixes).run()


class _Search:
    """Two tables say what an order costs: ``price`` for each change (from song, into song) and ``off`` for each song at each
    place. A shape is no more than these two. Begins by speed, then keeps every move that makes the set better: two songs
    swapped, or up to three in a row put elsewhere between two fixed songs. Then it shakes the best order and tries again, a
    set number of times."""

    def __init__(self, songs, stay: set[int], free: list[int], shape: str = SLOW_TO_FAST, artists=None, mixes=None):
        self.size = len(songs)
        self.stay = stay
        self.places = free                          # the places that can change
        self.price = self._prices(songs, _wheel_cost if shape == KEYS else cost)
        if artists:
            self._keep_apart([main_artists(artist) for artist in artists], SAME_ARTIST if shape == ARTISTS else ARTIST_AGAIN)
        if mixes:
            self._hear(mixes)
        energies = sorted(songs[n].energy for n in range(self.size) if logic.can_mix(songs[n]) and songs[n].energy is not None)
        if shape in GROUPS['mix']:
            self.off = [[0.0] * self.size for _ in songs]
        elif shape in GROUPS['energy'] and len(energies) > 1 and energies[-1] > energies[0]:
            self.off = self._out_of_shape(songs, energies, shape)
        else:
            self.off = self._out_of_place(songs, falling=shape == FAST_TO_SLOW)
        by_speed = sorted(free, key=lambda n: (songs[n].bpm, logic.camelot_order(songs[n].camelot),
                                               str(songs[n].path).casefold(), str(songs[n].path)), reverse=shape == FAST_TO_SLOW)
        self.order = list(range(self.size))
        for place, song in zip(free, by_speed):
            self.order[place] = song
        self.near = {song: sorted((other for other in by_speed if other != song), key=lambda other: min(
            self.price[song][other], self.price[other][song]))[:NEIGHBOURS] for song in by_speed}
        self.queue = by_speed
        # the stretches between fixed songs, first and last place: a move never pushes a fixed song along
        self.stretch = {}
        begin = 0
        for place in range(self.size + 1):
            if place == self.size or place in stay:
                self.stretch.update(dict.fromkeys(range(begin, place), (begin, place - 1)))
                begin = place + 1

    @staticmethod
    def _prices(songs, cost) -> list[list[float]]:
        """What every pair costs; songs with the same speed and key are worked out once."""
        kinds = {}
        kind = [kinds.setdefault((song.bpm, song.camelot), n) for n, song in enumerate(songs)]
        known = {(a, b): cost(songs[a], songs[b]) for a in kinds.values() for b in kinds.values()}
        return [[known[a, b] for b in kind] for a in kind]

    def _hear(self, mixes: dict):
        """What a change really sounds like, on top of what the numbers say. A pair nobody listened to counts as a poor one."""
        poor = max(mixes.values())
        for a, row in enumerate(self.price):
            for b in range(self.size):
                if a != b:
                    row[b] += MIX_COST * min(MIX_MOST, mixes.get((a, b), poor))

    def _keep_apart(self, artists, much: float):
        """Two songs by the same artist cost more side by side."""
        for row, one in zip(self.price, artists):
            for n, other in enumerate(artists):
                if one & other:
                    row[n] += much

    def _out_of_place(self, songs, falling: bool = False) -> list[list[float]]:
        """What each song costs at each place: its distance from the speed that "slow to fast" (``falling``: fast to slow)
        would have there. A song may count at half or double speed too, where the set has such speeds."""
        speeds = sorted(songs[n].bpm for n in range(self.size) if logic.can_mix(songs[n]))
        low, high = speeds[0], speeds[-1]
        wanted = [math.log2(speeds[round(place * (len(speeds) - 1) / max(1, self.size - 1))]) for place in range(self.size)]
        if falling:
            wanted.reverse()
        table = []
        for song in songs:
            if not logic.can_mix(song):
                table.append([0.0] * self.size)
                continue
            own = [math.log2(song.bpm * times) for times in (1, 2, 0.5)
                   if times == 1 or low <= song.bpm * times <= high]
            table.append([OUT_OF_PLACE * min(abs(speed - goal) for speed in own) for goal in wanted])
        return table

    def _out_of_shape(self, songs, energies: list[float], shape: str) -> list[list[float]]:
        """The same for a shape made of energy. A song whose energy is not known may stand anywhere."""
        waves = max(1, round((self.size - 1) / WAVE_SONGS))
        # how far up the set's energies each place should be
        wanted = [energies[round(_height(shape, place / max(1, self.size - 1), waves) * (len(energies) - 1))] for place in range(self.size)]
        span = energies[-1] - energies[0]
        return [[0.0] * self.size if song.energy is None or not logic.can_mix(song) else
                [OUT_OF_SHAPE * abs(song.energy - goal) / span for goal in wanted] for song in songs]

    def total(self, order) -> float:
        return (sum(self.price[a][b] for a, b in zip(order, order[1:]))
                + sum(self.off[song][place] for place, song in enumerate(order)))

    def run(self) -> list[int]:
        self._improve(self.queue)
        best, best_total = list(self.order), self.total(self.order)
        dice = random.Random(8)                     # the same shakes every time
        for _ in range(min(SHAKES, SHAKEN // len(self.places)) if len(self.places) > 3 else 0):
            moved = []
            for _swap in range(2):
                a, b = dice.sample(self.places, 2)
                self.order[a], self.order[b] = self.order[b], self.order[a]
                moved += [a, b]
            self._improve(self._around(moved))
            total = self.total(self.order)
            if total < best_total - 1e-9:
                best, best_total = list(self.order), total
            else:
                self.order = list(best)
        return best

    def _around(self, places) -> list[int]:
        """The songs at these places and beside them that can move."""
        return list(dict.fromkeys(self.order[p] for place in places for p in (place - 1, place, place + 1)
                                  if 0 <= p < self.size and p not in self.stay))

    def _improve(self, songs):
        """Try every one of ``songs`` in better places; after a move, the songs it touched are tried (again)."""
        waiting = deque(songs)
        listed = set(waiting)
        self._shifts()
        at = {song: place for place, song in enumerate(self.order)}
        while waiting:
            song = waiting.popleft()
            listed.discard(song)
            for other in self.near[song]:
                touched = self._bring(at, song, other)
                if touched:
                    self._shifts()
                    at = {song: place for place, song in enumerate(self.order)}
                    for one in self._around(touched):
                        if one not in listed:
                            listed.add(one)
                            waiting.append(one)

    def _shifts(self):
        """For each piece length: what it costs to move the songs up to a place that far to the left or right, added up."""
        self.left, self.right = {}, {}
        for length in range(1, LONGEST_PIECE + 1):
            left, right = [0.0], [0.0]
            for place, song in enumerate(self.order):
                row = self.off[song]
                left.append(left[-1] + (row[place - length] - row[place] if place >= length else 0.0))
                right.append(right[-1] + (row[place + length] - row[place] if place + length < self.size else 0.0))
            self.left[length], self.right[length] = left, right

    def _bring(self, at, song, other) -> tuple:
        """Put ``song`` beside ``other`` in the best way there is, if that makes the set better: the places where the
        order changed, () for none."""
        here, there = at[song], at[other]
        best, do = -1e-6, None
        for place in (there - 1, there + 1):        # swap it with the song that stands there now
            if 0 <= place < self.size and place != here and place not in self.stay:
                gain = self._swap_gain(here, place)
                if gain < best:
                    best, do = gain, ('swap', here, place)
        if self.stretch[here] == self.stretch.get(there):
            first, last = self.stretch[here]
            for length in range(1, LONGEST_PIECE + 1):
                for begin in {here, here - length + 1}:
                    end = begin + length            # the piece: places begin … end - 1
                    if begin < first or end - 1 > last or begin <= there < end:
                        continue
                    for gap in (there, there + 1):  # it goes in before the song that stands at ``gap`` now
                        if begin <= gap <= end:
                            continue
                        gain = self._move_gain(begin, end, gap)
                        if gain < best:
                            best, do = gain, ('move', begin, end, gap)
        if do is None:
            return ()
        order = self.order
        if do[0] == 'swap':
            order[do[1]], order[do[2]] = order[do[2]], order[do[1]]
            return do[1:]
        _, begin, end, gap = do
        piece = order[begin:end]
        del order[begin:end]
        to = gap - len(piece) if gap > begin else gap
        order[to:to] = piece
        return begin - 1 if gap > begin else end, to, to + len(piece) - 1

    def _link(self, a: int, b: int) -> float:
        """The change from place a into place b (0 beside the ends)."""
        return self.price[self.order[a]][self.order[b]] if 0 <= a and b < self.size else 0.0

    def _swap_gain(self, a: int, b: int) -> float:
        if a > b:
            a, b = b, a
        order, off = self.order, self.off
        links = {(p, p + 1) for place in (a, b) for p in (place - 1, place) if 0 <= p < self.size - 1}
        before = sum(self._link(*link) for link in links)
        one, two = order[a], order[b]
        order[a], order[b] = two, one
        after = sum(self._link(*link) for link in links)
        order[a], order[b] = one, two
        return after - before + off[two][a] + off[one][b] - off[one][a] - off[two][b]

    def _move_gain(self, begin: int, end: int, gap: int) -> float:
        order, size, length = self.order, self.size, end - begin
        gain = -self._link(begin - 1, begin) - self._link(end - 1, end) - self._link(gap - 1, gap)
        if begin > 0 and end < size:
            gain += self.price[order[begin - 1]][order[end]]
        if gap > 0:
            gain += self.price[order[gap - 1]][order[begin]]
        if gap < size:
            gain += self.price[order[end - 1]][order[gap]]
        if gap > begin:                             # the songs between move left by ``length``
            gain += self.left[length][gap] - self.left[length][end]
            to = gap - length
        else:
            gain += self.right[length][begin] - self.right[length][gap]
            to = gap
        for offset in range(length):
            row = self.off[order[begin + offset]]
            gain += row[to + offset] - row[begin + offset]
        return gain
