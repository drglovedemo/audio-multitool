"""A DJ set: its songs in order, what was changed by hand, and Undo. No window code here (``setview.py`` shows it), and
nothing is written: the songs, their tags and the remembered analysis stay as they are.

Songs without a BPM or key cannot be put in order; they wait beside the set (``aside``) until somebody puts them in by hand.
"""
from __future__ import annotations

import itertools
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from . import logic, setorder
from .live.knobs import How

MOST_UNDOS = 50
NOT_CHOSEN = '', '', 0
FASTER_BELOW = 100          # an unsure BPM with no second guess: below this the double is offered, else the half
_numbers = itertools.count(1)


@dataclass(frozen=True)
class SetSong:
    """One song of a set. Never changed, only replaced (``id`` stays), so Undo can keep whole sets."""
    path: Path
    found: logic.Result             # as the BPM & Key page shows it (its BPM range)
    title: str = ''
    artist: str = ''
    seconds: float | None = None
    times: float = 1                # 2 or 0.5: somebody said it is twice or half as fast. Only in this set
    decided: bool = False           # its unsure BPM was looked at
    pinned: bool = False            # "Order again" leaves it at its place
    missing: bool = False           # its file was not there when it was last looked for
    into: tuple[str, str, int] = NOT_CHOSEN     # (how it goes into the next song: a preset, the path of that song, how many beats)
    why: str = ''                   # not analyzed yet ('not_done') or not readable ('failed')
    id: int = 0

    @property
    def result(self) -> logic.Result:
        if self.times == 1 or self.found.bpm is None:
            return self.found
        return replace(self.found, bpm=self.found.bpm * self.times)

    @property
    def energy(self) -> float | None:
        return self.found.energy

    @property
    def name(self) -> str:
        return self.title or self.path.stem

    @property
    def can_be_placed(self) -> bool:
        return logic.can_mix(self.found)

    @property
    def unsure_bpm(self) -> bool:
        return self.found.bpm is not None and not self.found.bpm_sure

    @property
    def unsure_key(self) -> bool:
        return bool(self.found.key) and not self.found.key_sure

    @property
    def to_decide(self) -> bool:
        return self.unsure_bpm and not self.decided

    def speeds(self) -> tuple[float, float]:
        """The BPM found and its half or double, the slower first: the choice for an unsure one."""
        bpm, other = self.found.bpm, self.found.bpm_alternative
        if other is None or not any(abs(other - bpm * times) < 0.05 * bpm for times in (0.5, 2)):
            other = bpm * (2 if bpm < FASTER_BELOW else 0.5)
        return (bpm, bpm * 2) if other > bpm else (bpm / 2, bpm)


def song(path, found: logic.Result, **more) -> SetSong:
    return SetSong(Path(path), found, id=next(_numbers), **more)


@dataclass(frozen=True)
class Better:
    """A song that fits better at a place than the one that stands there."""
    song: SetSong
    number: int | None              # its place in the set now (they change places); None: it is not in the set
    before: setorder.Change | None  # from the song before into it …
    after: setorder.Change | None   # … and from it into the next one
    gain: float


class SetList:
    def __init__(self):
        self.songs: tuple[SetSong, ...] = ()
        self.aside: tuple[SetSong, ...] = ()
        self.name = ''                  # as it was named or saved; '' for a new one
        self.whole = False              # songs are played to their end; else they are left where a DJ would (v.9.1.0)
        self._undos: list[tuple[str, tuple, tuple, str, bool]] = []       # (what was done, the set before it, its name, whole)

    # ----- reading -----
    def __len__(self) -> int:
        return len(self.songs)

    def everything(self) -> tuple[SetSong, ...]:
        return self.songs + self.aside

    def get(self, number: int) -> SetSong | None:
        """The song with this ``id``."""
        return next((one for one in self.everything() if one.id == number), None)

    def find(self, path) -> SetSong | None:
        return next((one for one in self.everything() if one.path == path), None)

    def place(self, number: int) -> int | None:
        return next((n for n, one in enumerate(self.songs) if one.id == number), None)

    def changes(self) -> list[setorder.Change]:
        return setorder.changes([one.result for one in self.songs])

    def to_decide(self) -> list[SetSong]:
        return [one for one in self.songs if one.to_decide]

    def seconds(self) -> float:
        return sum(one.seconds or 0 for one in self.songs)

    # ----- changing it: each is one step of Undo -----
    def _become(self, what: str, songs: Iterable[SetSong], aside: Iterable[SetSong] | None = None, name: str | None = None, whole: bool | None = None) -> bool:
        songs, aside, name = tuple(songs), self.aside if aside is None else tuple(aside), self.name if name is None else name
        whole = self.whole if whole is None else whole
        if (songs, aside, name, whole) == (self.songs, self.aside, self.name, self.whole):
            return False
        self._undos.append((what, self.songs, self.aside, self.name, self.whole))
        del self._undos[:-MOST_UNDOS]
        self.songs, self.aside, self.name, self.whole = songs, aside, name, whole
        return True

    @property
    def last_change(self) -> str:
        """What Undo takes back ('' for nothing): 'new', 'order', 'move', 'pin', 'out', 'swap', 'speed', 'add', 'clear', 'name'
        'mix' or 'whole'."""
        return self._undos[-1][0] if self._undos else ''

    def undo(self) -> str:
        if not self._undos:
            return ''
        what, self.songs, self.aside, self.name, self.whole = self._undos.pop()
        return what

    def start(self, songs: Iterable[SetSong], order: list[int] | None = None):
        """A new set of these songs (the one before comes back with Undo). ``order``: from ``propose``, worked out in the
        background; else it is worked out now."""
        songs = list(songs)
        placed = [one for one in songs if one.can_be_placed]
        order = propose(placed) if order is None else order
        name = '' if self.everything() else self.name       # (one that was emptied, or named first, keeps its name)
        self._become('new', [placed[n] for n in order], [one for one in songs if not one.can_be_placed], name, False if self.songs else None)

    def put(self, songs: Iterable[SetSong], aside: Iterable[SetSong] = (), name: str = '', whole: bool = False):
        """A set exactly as it was saved, also with songs that somebody placed without a BPM or key."""
        self._become('new', songs, aside, name, whole)

    def begin_new(self):
        """An empty one without a name."""
        self._become('new', (), (), '', False)

    def settle(self, order: list[int]):
        """A new set finds its final order: part of making it, so no step of its own."""
        self.songs = tuple(self.songs[n] for n in order)

    def play_whole(self, whole: bool) -> bool:
        return self._become('whole', self.songs, whole=whole)

    def clear(self):
        """Every song out; it is still this set."""
        self._become('clear', (), ())

    def rename(self, name: str) -> bool:
        return self._become('name', self.songs, None, name.strip())

    def order(self, order: list[int]) -> bool:
        """The set in another order (``propose(self.songs)``)."""
        return self._become('order', [self.songs[n] for n in order])

    def move(self, numbers: Iterable[int], to: int) -> bool:
        """Put songs (their ids) together before place ``to`` (counted before the move); songs that wait beside the set
        join it there."""
        chosen = set(numbers)
        moving = [one for one in self.everything() if one.id in chosen]
        to = max(0, min(to, len(self.songs)))
        before = [one for one in self.songs[:to] if one.id not in chosen]
        after = [one for one in self.songs[to:] if one.id not in chosen]
        return self._become('move', before + moving + after, [one for one in self.aside if one.id not in chosen])

    def step(self, numbers: Iterable[int], by: int) -> bool:
        """One place up (-1) or down (1), from the keyboard. A song that waits beside the set joins its end."""
        chosen = set(numbers)
        places = [n for n, one in enumerate(self.songs) if one.id in chosen]
        if not places:
            return self.move(chosen, len(self.songs))
        to = places[0] - 1 if by < 0 else places[-1] + 2
        if to < 0 or to > len(self.songs):
            return False
        return self.move([self.songs[n].id for n in places], to)

    def take_out(self, numbers: Iterable[int]) -> bool:
        chosen = set(numbers)
        return self._become('out', [one for one in self.songs if one.id not in chosen],
                            [one for one in self.aside if one.id not in chosen])

    def _replace(self, what: str, numbers: Iterable[int], **values) -> bool:
        chosen = set(numbers)

        def new(songs):
            return [replace(one, **values) if one.id in chosen else one for one in songs]
        return self._become(what, new(self.songs), new(self.aside))

    def pin(self, numbers: Iterable[int], on: bool) -> bool:
        waiting = {one.id for one in self.aside}
        return self._replace('pin', set(numbers) - waiting, pinned=on)

    def count_as(self, number: int, bpm: float) -> bool:
        """This song's speed, chosen by hand: the BPM found, its half or its double."""
        one = self.get(number)
        if one is None or one.found.bpm is None:
            return False
        times = min((0.5, 1, 2), key=lambda times: abs(one.found.bpm * times - bpm))
        return self._replace('speed', [number], times=times, decided=True)

    def how(self, one: SetSong, other: SetSong) -> How:
        """How ``one`` goes into ``other``. What was chosen counts only for these two."""
        return How(one.into[0], one.into[2]) if one.into[1] == str(other.path) else How()

    def set_how(self, number: int, how: How) -> bool:
        """How this song goes into the one after it."""
        how = How(*how)
        place = self.place(number)
        if place is None or place + 1 >= len(self.songs) or self.how(*self.songs[place:place + 2]) == how:
            return False
        return self._replace('mix', [number], into=(how.kind, str(self.songs[place + 1].path), how.beats) if how != How() else NOT_CHOSEN)

    def swap(self, number: int, other: SetSong) -> bool:
        """``other`` takes this song's place. In the set already: the two change places; else this one goes out."""
        here, there = self.place(number), self.place(other.id)
        if here is None or here == there:
            return False
        songs = list(self.songs)
        if there is not None:
            songs[here], songs[there] = songs[there], songs[here]
        else:
            songs[here] = other
        return self._become('swap', songs, [one for one in self.aside if one.id != other.id])

    def add(self, songs: Iterable[SetSong]) -> bool:
        """More songs, each where it fits best; those that cannot be placed wait beside the set."""
        now, waiting = list(self.songs), list(self.aside)
        for one in songs:
            if not one.can_be_placed:
                waiting.append(one)
                continue
            now.insert(_best_gap(now, one), one)
        return self._become('add', now, waiting)

    # ----- what is not a step of Undo: facts about the files -----
    def know(self, facts: dict[int, dict]):
        """What was found out about songs (their id: {field: value}): titles, files that are gone. Undo keeps it."""
        def new(songs):
            return tuple(replace(one, **facts[one.id]) if one.id in facts else one for one in songs)
        self.songs, self.aside = new(self.songs), new(self.aside)
        self._undos = [(what, new(songs), new(aside), *rest) for what, songs, aside, *rest in self._undos]

    def new_results(self, results: dict[Path, logic.Result]) -> bool:
        """Songs were analyzed again, or somebody put them right. A speed chosen in this set stays, unless the new one was chosen as well."""
        facts = {}
        for one in self.everything():
            found = results.get(one.path)
            if found is None or found == one.found or not one.can_be_placed or not logic.can_mix(found):
                continue
            times = 1
            if one.decided and not found.bpm_chosen:
                times = min((0.5, 1, 2), key=lambda times: abs(found.bpm * times - one.result.bpm))
            facts[one.id] = {'found': found, 'times': times}
        if facts:
            self.know(facts)
        return bool(facts)

    # ----- a better song for a place -----
    def better_for(self, number: int, others: Iterable[SetSong] = ()) -> list[Better]:
        """Songs that make the whole set better at this song's place, best first: from the set (they change places; a
        pinned one stays where it is) and from ``others``, which are not in it."""
        here = self.place(number)
        if here is None:
            return []
        results = [one.result for one in self.songs]
        inside = {one.path for one in self.songs}
        found = []
        for there, one in enumerate(self.songs):
            if there != here and not one.pinned and one.can_be_placed:
                found.append((one, there))
        found += [(one, None) for one in others if one.can_be_placed and one.path not in inside]
        better = []
        for one, there in found:
            touched = {here - 1, here} | ({there - 1, there} if there is not None else set())
            after = list(results)
            after[here] = one.result
            if there is not None:
                after[there] = results[here]
            gain = _cost(results, touched) - _cost(after, touched)
            if gain > 1e-6:
                better.append(Better(one, there, setorder.change(after[here - 1], after[here]) if here else None,
                                     setorder.change(after[here], after[here + 1]) if here + 1 < len(after) else None, gain))
        better.sort(key=lambda one: -one.gain)
        # where some fit without a hard change, the others are no help
        easy = [one for one in better if setorder.HARD not in {change.fit for change in (one.before, one.after) if change}]
        return easy or better


def propose(songs, shape: str = setorder.SLOW_TO_FAST, mixes: dict | None = None) -> list[int]:
    """The best order for these songs of a set (slow for a long one: in the background). Pinned ones stay. ``shape``: one of
    ``setorder.SHAPES``; ``mixes``: as ``setorder.propose`` takes them."""
    return setorder.propose([one.result for one in songs], [n for n, one in enumerate(songs) if one.pinned], shape,
                            [one.artist for one in songs], mixes)


def _cost(results, places) -> float:
    """What the changes at these places cost (place n: from song n into the next)."""
    return sum(setorder.cost(results[n], results[n + 1]) for n in places if 0 <= n < len(results) - 1)


def _best_gap(songs: list[SetSong], one: SetSong) -> int:
    results, new = [other.result for other in songs], one.result

    def worse(gap: int) -> float:
        before, after = results[gap - 1] if gap else None, results[gap] if gap < len(results) else None
        return ((setorder.cost(before, new) if before else 0) + (setorder.cost(new, after) if after else 0)
                - (setorder.cost(before, after) if before and after else 0))
    return min(range(len(songs) + 1), key=lambda gap: (worse(gap), gap)) if songs else 0
