"""The Player's song list: what a song shows, and the order songs play in. No Qt, no sound.

``load_track`` reads what the Player displays (tags through ``core.tags``, length through
``core.media``). ``Queue`` is the list of songs with the play-order rules: play next, remove,
move, shuffle and repeat. Songs are told apart by identity, so the same file can be in the list
twice.
"""
from __future__ import annotations

import math
import random
import re
import unicodedata
from dataclasses import dataclass
from functools import cached_property
from itertools import groupby
from pathlib import Path

from core import media, parallel, playlist, settings, tags
from core.errors import Cancelled, MultitoolError

from . import texts
from .eq_presets import BANDS, MAX_BANDS, MAX_FREQ, MAX_GAIN, MAX_OWN, MIN_BANDS, MIN_FREQ, check_name

REPEAT_OFF, REPEAT_ALL, REPEAT_ONE = 'off', 'all', 'one'
REPEAT_MODES = (REPEAT_OFF, REPEAT_ALL, REPEAT_ONE)


@dataclass(eq=False)
class PlayerTrack:
    path: Path
    title: str
    artist: str = ''
    album: str = ''
    length: float | None = None     # seconds; None when the file does not say
    has_cover: bool = False
    folder: Path | None = None      # the folder it was added through (the list shows that folder as one row)
    problem: str = ''               # why it could not be played ('': nothing known to be wrong)

    @cached_property
    def find_text(self) -> str:
        """What the Find box looks in: title, artist, album and file name, without accents or capitals."""
        return folded('\n'.join((self.title, self.artist, self.album, self.path.name)))


_ACCENTS = re.compile(r'[\u0300-\u036f]')     # what NFKD splits off a letter
# Letters that are not a plain letter plus an accent, and the apostrophes and dashes nobody types
_ALIKE = str.maketrans({'ø': 'o', 'ł': 'l', 'đ': 'd', 'ð': 'd', 'þ': 'th', 'æ': 'ae', 'œ': 'oe', 'ı': 'i',
                        '’': "'", '‘': "'", 'ʼ': "'", '“': '"', '”': '"', '–': '-', '—': '-'})


def folded(text: str) -> str:
    """The text for finding: "Beyoncé", "BEYONCE" and "beyonce" are the same."""
    if text.isascii():
        return text.lower()
    return _ACCENTS.sub('', unicodedata.normalize('NFKD', text)).casefold().translate(_ALIKE)


def load_track(path, cancel=None) -> PlayerTrack:
    """What the Player shows for one file. Files without readable tags (videos, odd formats) still
    play: the title is then the file name. Raises MediaError when ffprobe cannot read the file."""
    path = Path(path)
    try:
        info = tags.read_tags(path)
    except MultitoolError:
        info = None
    fields = info.fields if info else {}
    length = info.duration if info else None
    if not length:
        probed = media.probe(path, cancel=cancel)
        media.first_audio(probed)                # a file with no sound (a picture, a text file) is refused
        length = media.duration(probed)
    return PlayerTrack(path=path, title=fields.get('title') or path.stem, artist=fields.get('artist', ''),
                       album=fields.get('album', ''), length=length,
                       has_cover=bool(info and info.cover_count))


def time_text(seconds) -> str:
    """1:05, or 1:02:05 for an hour or more; empty when the length is not known."""
    if seconds is None or seconds < 0:
        return ''
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes}:{secs:02d}'


def minutes_text(seconds: float) -> str:
    """How long a list lasts, in words: "34 min", "1 h 12 min". Any music at all is at least a minute."""
    minutes = max(1, round(seconds / 60)) if seconds > 0 else 0
    hours, rest = divmod(minutes, 60)
    return texts.HOURS.format(hours=hours, minutes=rest) if hours else texts.MINUTES.format(minutes=minutes)


COVER_SIZE, COVER_LEAST = 140, 96       # px: the page's cover, as high as the song's row and the play buttons; the smallest
COVER_SIZES = {'cover_size': COVER_SIZE,        # two button layouts have a size of their own (v.8.17.0)
               'cover_size_top': COVER_LEAST, 'cover_size_side': 220}

DEFAULTS = {'volume': 80, 'shuffle': False, 'repeat': REPEAT_OFF, 'big_view': False, 'tall_list': False,       # volume in percent
            'mini_pos': None,               # where the mini player was: [x, y] (V7.55)
            'cover_place': settings.COVER_CENTRE,     # the page's cover: left, centre or right (v.8.15.0)
            'folder_rows': settings.ROWS_COMPACT,     # the list's rows (all of them since v.8.23.1): compact or roomy
            **COVER_SIZES}                  # px: the page's cover, dragged by its corner (v.8.14.0)


def options() -> dict:
    """The Player's remembered settings (volume, shuffle, repeat, big view, the mini player's place), always valid."""
    saved = settings.current().section('player', DEFAULTS)
    volume = saved['volume'] if isinstance(saved['volume'], (int, float)) else DEFAULTS['volume']
    return {'volume': int(max(0, min(100, volume))), 'shuffle': saved['shuffle'] is True,
            'repeat': saved['repeat'] if saved['repeat'] in REPEAT_MODES else REPEAT_OFF,
            'big_view': saved['big_view'] is True, 'tall_list': saved['tall_list'] is True,
            'mini_pos': _point(saved['mini_pos']),
            'cover_place': (saved['cover_place'] if saved['cover_place'] in settings.COVER_PLACES
                            else settings.COVER_CENTRE),
            'folder_rows': (saved['folder_rows'] if saved['folder_rows'] in settings.PLAYER_ROWS
                            else settings.ROWS_COMPACT),
            **{key: _cover_side(saved[key], usual) for key, usual in COVER_SIZES.items()}}


def _cover_side(value, usual: int) -> int:
    return max(COVER_LEAST, min(int(value), 4096)) if _number(value) else usual


def _point(value) -> list[int] | None:
    """A saved [x, y] if it is one (whole numbers in a sane range), else None."""
    if (isinstance(value, list) and len(value) == 2
            and all(isinstance(v, int) and not isinstance(v, bool) and abs(v) < 100_000 for v in value)):
        return list(value)
    return None


def save_options(**values):
    settings.current().update_section('player', **values)


def output_choice() -> tuple[bytes, str] | None:
    """The sound output the owner chose for the Player (v.8.8.0): (device id, name), or None to follow the system
    default. Stored as ``output`` = {'id': hex, 'name': …}; anything damaged means the default."""
    saved = settings.current().section('player', {'output': None})['output']
    if not isinstance(saved, dict) or not isinstance(saved.get('id'), str) or not isinstance(saved.get('name'), str):
        return None
    try:
        device_id = bytes.fromhex(saved['id'])
    except ValueError:
        return None
    return (device_id, saved['name'][:200]) if device_id and len(device_id) <= 1024 else None


def save_output_choice(device_id: bytes | None, name: str = '') -> None:
    save_options(output={'id': bytes(device_id).hex(), 'name': str(name)} if device_id else None)


EQ_DEFAULTS = {'eq_on': True, 'eq_gains': [0] * len(BANDS), 'eq_bands': None, 'eq_limiter': True}


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _gain(value) -> int:
    return int(max(-MAX_GAIN, min(MAX_GAIN, round(value))))


def _saved_bands(saved) -> tuple[list[int], list[int]] | None:
    """``eq_bands`` ([[Hz, dB], …], V5.0) if it is a usable list: 3 to 20 pairs, frequencies 20 Hz to 20 kHz and all
    different once made whole. Sorted low to high; gains made whole and kept within ±12 dB."""
    if not isinstance(saved, list) or not MIN_BANDS <= len(saved) <= MAX_BANDS:
        return None
    pairs = []
    for pair in saved:
        if not (isinstance(pair, list) and len(pair) == 2 and _number(pair[0]) and _number(pair[1])):
            return None
        freq = int(round(pair[0]))
        if not MIN_FREQ <= freq <= MAX_FREQ:
            return None
        pairs.append((freq, _gain(pair[1])))
    pairs.sort()
    freqs = [f for f, _ in pairs]
    if len(set(freqs)) != len(freqs):
        return None
    return freqs, [g for _, g in pairs]


def eq_options() -> dict:
    """The equalizer's remembered settings, always valid: ``{'on', 'gains', 'freqs', 'limiter'}``. The bands come from
    ``eq_bands`` (V5.0); settings from before have only ``eq_gains`` (ten values for the standard bands), which are
    read as those. Anything damaged falls back to the standard ten bands, flat (the preset shown is worked out from
    the gains)."""
    saved = settings.current().section('player', EQ_DEFAULTS)
    bands = _saved_bands(saved['eq_bands'])
    if bands is not None:
        freqs, gains = bands
    else:
        old = saved['eq_gains']
        good = isinstance(old, list) and len(old) == len(BANDS) and all(_number(g) for g in old)
        freqs, gains = list(BANDS), ([_gain(g) for g in old] if good else [0] * len(BANDS))
    return {'on': saved['eq_on'] is not False, 'gains': gains, 'freqs': freqs,
            'limiter': saved['eq_limiter'] is not False}


def save_eq(on: bool, gains, freqs=BANDS, limiter: bool = True) -> None:
    """Remember the equalizer. ``eq_gains`` is kept up to date as well while the bands are the standard ten, so an older
    version of the app reading the same settings still finds them."""
    pairs = [[int(f), int(g)] for f, g in zip(freqs, gains)]
    values = {'eq_on': bool(on), 'eq_bands': pairs, 'eq_limiter': bool(limiter)}
    if tuple(int(f) for f in freqs) == BANDS:
        values['eq_gains'] = [int(g) for g in gains]
    save_options(**values)


def custom_presets() -> list[dict]:
    """The owner's own equalizer presets (v.8.8.0), always valid: ``[{'name', 'freqs', 'gains'}]`` in the order saved.
    Stored in the Player settings as ``eq_custom``: ``[{'name': …, 'bands': [[Hz, dB], …]}]``. An entry that is damaged,
    has no usable name or bands, is named like a built-in preset or like an earlier entry, or is past the 50th is left
    out (the rest still load)."""
    saved = settings.current().section('player', {'eq_custom': []})['eq_custom']
    presets, seen = [], set()
    for entry in saved if isinstance(saved, list) else []:
        if len(presets) >= MAX_OWN:
            break
        if not isinstance(entry, dict) or not isinstance(entry.get('name'), str):
            continue
        try:
            name = check_name(entry['name'], shown=False)
        except ValueError:
            continue
        bands = _saved_bands(entry.get('bands'))
        if bands is None or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        presets.append({'name': name, 'freqs': bands[0], 'gains': bands[1]})
    return presets


def save_custom_presets(presets) -> None:
    """Remember the owner's own equalizer presets (see ``custom_presets``)."""
    save_options(eq_custom=[{'name': str(p['name']), 'bands': [[int(f), int(g)] for f, g in zip(p['freqs'], p['gains'])]}
                            for p in presets])


def load_many(paths, cancel=None) -> tuple[list[PlayerTrack], list[str]]:
    """Songs for files, folders (media files inside folders, recursively) and playlists, in the order given; a song
    found inside a folder remembers that folder (``folder``). Returns the songs and plain-language notes
    about what could not be added."""
    files, folders, notes = [], [], []      # ``folders``: the folder each file was found in, or None
    for is_list, group in groupby(paths, lambda path: playlist.is_playlist(path) and not Path(path).is_dir()):
        if is_list:
            for path in group:
                try:
                    listed = playlist.read(path, cancel)
                except Cancelled:
                    raise
                except MultitoolError as error:
                    notes.append(str(error))
                    continue
                files += listed.files       # (a song that is in the playlist twice plays twice)
                folders += [None] * len(listed.files)
                notes += listed.notes(Path(path).name)
        else:
            folder_of = {}
            found, missing = media.collect(group, folder_of=folder_of)
            files += found
            folders += [folder_of.get(path) for path in found]
            notes += missing
    outcomes = parallel.run_all(lambda _i, path: load_track(path, cancel), files,
                                workers=parallel.file_workers(), cancel=cancel)
    tracks = []
    for path, folder, outcome in zip(files, folders, outcomes):
        if isinstance(outcome, PlayerTrack):
            outcome.folder = folder
            tracks.append(outcome)
        elif isinstance(outcome, MultitoolError):
            notes.append(texts.NOTE_CANNOT_PLAY.format(name=path.name, reason=str(outcome).splitlines()[0][:120]))
    return tracks, notes


MAX_RECENT = 5


def recent_folders() -> list[Path]:
    """The folders last added in the Player, newest first (at most MAX_RECENT), always a clean list."""
    saved = settings.current().section('player', {'recent_folders': []})['recent_folders']
    if not isinstance(saved, list):
        return []
    folders = dict.fromkeys(Path(text) for text in saved if isinstance(text, str) and text)
    return list(folders)[:MAX_RECENT]


def remember_folders(folders) -> None:
    """Remember the folders in opening order, with the newest first in settings."""
    opened = list(dict.fromkeys(folders))
    if opened:
        recent = list(dict.fromkeys([*reversed(opened), *recent_folders()]))
        save_options(recent_folders=[str(folder) for folder in recent[:MAX_RECENT]])


def forget_folder(folder) -> None:
    save_options(recent_folders=[str(f) for f in recent_folders() if f != folder])


class Queue:
    """The Player's list of songs and which one is playing.

    The list order is what the page shows. With shuffle on, songs play in a separate random order
    in which every song comes once per round; the shown list does not move. That order never steps from a song to
    the one right after it in the list when another song can come instead (v.8.7.2: the owner heard Next "play the
    next song" too often to call it shuffled).
    """

    SHUFFLE_TRIES = 40      # random orders tried for one without list steps (each succeeds about 1 time in 3)
    PLACE_TRIES = 12        # random places tried for one added song

    def __init__(self, rng: random.Random | None = None):
        self._rng = rng or random.Random()
        self._tracks: list[PlayerTrack] = []
        self._shuffled: list[PlayerTrack] = []
        self._current: PlayerTrack | None = None
        self._gap: tuple[PlayerTrack | None, PlayerTrack | None] = (None, None)   # around a removed current song
        self.shuffle = False
        self.repeat = REPEAT_OFF
        self._round = None          # the next shuffled round once ``upcoming`` has looked into it (see there)
        self.finished = False       # the last song has ended and nothing was picked since (see ``resume``)

    # --- reading -------------------------------------------------------------------------------
    def __len__(self) -> int:
        return len(self._tracks)

    @property
    def tracks(self) -> tuple[PlayerTrack, ...]:
        return tuple(self._tracks)

    @property
    def current(self) -> PlayerTrack | None:
        return self._current

    @property
    def current_index(self) -> int | None:
        return self._index(self._current)

    def play_order(self) -> list[PlayerTrack]:
        return list(self._shuffled if self.shuffle else self._tracks)

    def total_length(self) -> float:
        """Seconds of the whole list (a song whose length is not known counts as nothing)."""
        return sum(t.length or 0 for t in self._tracks)

    def still_to_come(self) -> float | None:
        """Seconds of the songs after the current one until the music stops; None when nothing is current, the list is
        over, or repeat means it never stops."""
        if self._current is None or self.finished or self.repeat != REPEAT_OFF:
            return None
        order = self._shuffled if self.shuffle else self._tracks
        return sum(t.length or 0 for t in order[self._index(self._current, order) + 1:])

    def behind(self) -> list[PlayerTrack]:
        """The songs before the current one in the order of play: the music has gone past them."""
        if self._current is None:
            return []
        order = self._shuffled if self.shuffle else self._tracks
        return order[:self._index(self._current, order)]

    def _index(self, track, within=None) -> int | None:
        if track is None:
            return None
        for i, other in enumerate(self._tracks if within is None else within):
            if other is track:
                return i
        return None

    # --- changing the list ---------------------------------------------------------------------
    def add(self, tracks) -> None:
        """Add songs at the end of the list (with shuffle on: at random places still to come)."""
        tracks = list(tracks)
        self._tracks.extend(tracks)
        if self.shuffle:
            self._scatter(tracks)

    def put_first(self, tracks) -> None:
        """Put songs before all the others (the last list coming back a moment after new songs were added)."""
        tracks = list(tracks)
        self._tracks[:0] = tracks
        if self.shuffle:
            self._scatter(tracks)

    def play_next(self, tracks) -> None:
        """Insert songs right after the one playing (or at the start) in the list. The first of them plays next; with
        shuffle on the others join the songs still to come at random places (v.8.7.2; before, they came next in list
        order)."""
        tracks = list(tracks)
        here = self.current_index
        at = 0 if here is None else here + 1
        self._tracks[at:at] = tracks
        if self.shuffle and tracks:
            here = self._index(self._current, self._shuffled)
            at = 0 if here is None else here + 1
            self._shuffled.insert(at, tracks[0])
            self._scatter(tracks[1:], after=tracks[0])

    def bring_next(self, tracks) -> None:
        """Songs already in the list play right after the current one, in this order. With shuffle on only the shuffled
        order changes; the list stays as it is."""
        tracks = [t for t in tracks if t is not self._current]
        if not tracks:
            return
        chosen = {id(t) for t in tracks}
        order = self._shuffled if self.shuffle else self._tracks
        before, after = self._gap
        if self._current is not None:
            at = self._index(self._current, order) + 1
        elif after is not None:                 # the playing song was removed: Next goes on with this one
            at = self._index(after, order)
        else:
            at = self._index(before, order) + 1 if before is not None else 0
        order[:] = ([t for t in order[:at] if id(t) not in chosen] + tracks
                    + [t for t in order[at:] if id(t) not in chosen])
        if self._current is None:
            self._gap = (before, tracks[0])

    def reorder(self, tracks) -> None:
        """Give the list this order (the same songs). The shuffled order stays as it is."""
        tracks = list(tracks)
        if len(tracks) != len(self._tracks) or {id(t) for t in tracks} != {id(t) for t in self._tracks}:
            raise ValueError('reorder needs exactly the songs in the list')
        self._tracks = tracks

    def put_back(self, before, gone) -> None:
        """Undo a removal: ``gone`` come back, each after the song it followed in ``before`` (the list as it was) that is
        still there, so whatever changed since then stays."""
        gone_ids, here = {id(t) for t in gone}, {id(t) for t in self._tracks}
        after, mark = {}, None                  # the song in the list -> the ones that belong after it
        for track in before:
            if id(track) in here:
                mark = id(track)
            elif id(track) in gone_ids:
                after.setdefault(mark, []).append(track)
        back = [t for group in after.values() for t in group]
        tracks = after.get(None, [])
        for track in self._tracks:
            tracks.append(track)
            tracks += after.get(id(track), [])
        self._tracks = tracks
        if self.shuffle:
            self._scatter(back)

    def remove(self, indexes) -> bool:
        """Remove the songs at these list positions. Returns True if the playing song was one of them:
        nothing is current then, and next()/previous() continue from where it was."""
        doomed = {id(self._tracks[i]) for i in indexes if 0 <= i < len(self._tracks)}
        removed_current = id(self._current) in doomed
        if removed_current:
            order = self.play_order()
            here = self._index(self._current, order)
            before = [t for t in order[:here] if id(t) not in doomed]
            after = [t for t in order[here + 1:] if id(t) not in doomed]
            self._gap = (before[-1] if before else None, after[0] if after else None)
            self._current = None
        self._tracks = [t for t in self._tracks if id(t) not in doomed]
        self._shuffled = [t for t in self._shuffled if id(t) not in doomed]
        self._gap = tuple(None if id(t) in doomed else t for t in self._gap)
        return removed_current

    def move(self, indexes, to: int) -> list[int]:
        """Move the songs at these positions so they sit together before position ``to`` (counted
        before the move; ``len`` = the end). Returns their new positions. Play order is unchanged."""
        chosen = {i for i in indexes if 0 <= i < len(self._tracks)}
        rows = sorted(chosen)
        moving = [self._tracks[i] for i in rows]
        to = max(0, min(to, len(self._tracks))) - sum(1 for i in rows if i < to)
        rest = [t for i, t in enumerate(self._tracks) if i not in chosen]
        self._tracks = rest[:to] + moving + rest[to:]
        return list(range(to, to + len(moving)))

    def clear(self) -> None:
        self._tracks, self._shuffled, self._current, self._gap = [], [], None, (None, None)
        self.finished = False

    def add_to_group(self, group, new, key) -> None:
        """Songs that belong with ``group`` (songs opened together from Explorer that arrived in parts, V5.3): put them
        after the group's last song still in the list (or after the current song), then put the group's songs that are
        still to come back in ``key`` order. The current song, songs before it and every other song stay where they are,
        so nothing playing is interrupted."""
        new = list(new)
        if not new:
            return
        members = {id(t) for t in group}
        present = [i for i, t in enumerate(self._tracks) if id(t) in members]
        here = self.current_index
        at = max(present + ([here] if here is not None else [])) + 1 if present or here is not None else len(self._tracks)
        self._tracks[at:at] = new
        members |= {id(t) for t in new}
        here = self.current_index
        slots = [i for i, t in enumerate(self._tracks) if id(t) in members and (here is None or i > here)]
        ordered = sorted((self._tracks[i] for i in slots), key=key)
        for slot, track in zip(slots, ordered):
            self._tracks[slot] = track
        if self.shuffle:                        # after the list is in its final order (list neighbours are known)
            self._scatter(new)

    # --- modes ---------------------------------------------------------------------------------
    def set_shuffle(self, on: bool) -> None:
        """Shuffle on: a new random order with the playing song first. Off: the list order again."""
        self.shuffle = bool(on)
        if self.shuffle:
            self._shuffled = self._random_order(first=self._current)

    def set_repeat(self, mode: str) -> None:
        if mode not in REPEAT_MODES:
            raise ValueError(f'unknown repeat mode {mode!r}')
        self.repeat = mode

    def _random_order(self, first=None, avoid=None) -> list[PlayerTrack]:
        """A new random order (``first`` at its start). ``avoid``: the song that just played (a repeat-all round):
        it never comes first again. Of the orders tried, the first one without a list step is kept (else the one
        with the fewest)."""
        rest = [t for t in self._tracks if t is not first]
        position = self._positions()
        before = first if first is not None else avoid
        best, fewest = rest, None
        for _ in range(self.SHUFFLE_TRIES):
            self._rng.shuffle(rest)
            if avoid is not None and len(rest) > 1 and rest[0] is avoid:
                rest.append(rest.pop(0))        # never the same song twice in a row
            steps = sum(self._list_step(a, b, position) for a, b in zip([before] + rest, rest))
            if fewest is None or steps < fewest:
                best, fewest = list(rest), steps
            if not steps:
                break
        return ([first] if first is not None else []) + best

    def _positions(self) -> dict[int, int]:
        return {id(t): i for i, t in enumerate(self._tracks)}

    @staticmethod
    def _list_step(a, b, position) -> bool:
        """True when ``b`` is the song right after ``a`` in the list."""
        if a is None or b is None or id(a) not in position:
            return False
        return position.get(id(b)) == position[id(a)] + 1

    def _scatter(self, tracks, after=None):
        """Put new songs into the shuffled order at random places still to come (after the playing song, or after
        ``after``), each at a place where it neither follows nor is followed by its list neighbour when one of a few
        random tries finds such a place."""
        position = self._positions()
        mark = after if after is not None else self._current
        here = self._index(mark, self._shuffled)
        first = 0 if here is None else here + 1
        for track in tracks:
            for _ in range(self.PLACE_TRIES):
                at = self._rng.randint(first, len(self._shuffled))
                before = self._shuffled[at - 1] if at > 0 else None
                later = self._shuffled[at] if at < len(self._shuffled) else None
                if not (self._list_step(before, track, position) or self._list_step(track, later, position)):
                    break
            self._shuffled.insert(at, track)

    # --- moving through the list ---------------------------------------------------------------
    def select(self, index: int) -> PlayerTrack:
        """The user picked a song (double-click). With shuffle on, a new round starts from it."""
        track = self._tracks[index]
        self._current, self._gap, self.finished = track, (None, None), False
        if self.shuffle:
            self._shuffled = self._random_order(first=track)
        return track

    def next(self) -> int | None:
        """Go to the next song (the Next button). Returns its list position, or None at the end."""
        order = self.play_order()
        if not order:
            return self._set(None)
        if self._current is None:
            gap_next = self._gap[1]
            if gap_next is not None:
                return self._set(gap_next)
            if self._gap[0] is not None:          # the removed song was the last one
                return self._wrap()
            return self._set(order[0])
        here = self._index(self._current, order)
        if here + 1 < len(order):
            return self._set(order[here + 1])
        return self._wrap()

    def _wrap(self) -> int | None:
        """Past the last song: start again with repeat all; otherwise None (the playing song stays current)."""
        if self.repeat != REPEAT_ALL:
            return None
        return self._new_round()

    def _new_round(self) -> int:
        if self.shuffle:
            self._shuffled = self._next_round()
            self._round = None
        return self._set(self.play_order()[0])

    def _next_round(self) -> list[PlayerTrack]:
        """The shuffled order of the round after this one. Asked again with the same list and playing song, the same
        order comes back, so the song ``upcoming`` named really is the next one."""
        if self._round is None or self._round[0] is not self._current or self._round[1] != self._tracks:
            self._round = (self._current, list(self._tracks), self._random_order(avoid=self._current))
        return list(self._round[2])

    def upcoming(self) -> PlayerTrack | None:
        """The song ``song_ended`` would go to as things are now, without going there; None at the end."""
        if self._current is None or self.repeat == REPEAT_ONE:
            return self._current
        order = self._shuffled if self.shuffle else self._tracks
        here = self._index(self._current, order)
        if here + 1 < len(order):
            return order[here + 1]
        if self.repeat != REPEAT_ALL:
            return None
        return self._next_round()[0] if self.shuffle else order[0]

    def previous(self) -> int | None:
        """Go to the song before (the Previous button). Returns its list position, or None at the
        start (the playing song stays current; the page can start it again from the beginning)."""
        order = self.play_order()
        if not order:
            return self._set(None)
        if self._current is None and self._gap[0] is not None:
            return self._set(self._gap[0])
        here = self._index(self._current, order)
        if here:
            return self._set(order[here - 1])
        return self._set(order[-1]) if self.repeat == REPEAT_ALL else None

    def song_ended(self) -> int | None:
        """The playing song reached its end: what plays now (the same song with repeat one)."""
        if self.repeat == REPEAT_ONE and self._current is not None:
            return self.current_index
        index = self.next()
        self.finished = index is None
        return index

    def resume(self) -> int | None:
        """Play was pressed while nothing plays: the current song, but once the list has ended the first song added
        after it, or else the whole play order again. Returns its list position (None: the list is empty)."""
        if self._current is not None and not self.finished:
            return self.current_index
        index = self.next()
        return index if index is not None or not self._tracks else self._new_round()

    def _set(self, track) -> int | None:
        self._current, self._gap, self.finished = track, (None, None), False
        return self._index(track)
