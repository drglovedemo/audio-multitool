"""The BPM and key in the songs' own tags (v.8.10.0): what is there already, and "Save to tags". No window code here.

Saving goes through ``core.tagsave`` as in Library & Tags: a tagged copy, the app's own file updated in place, or (only
when asked) the original itself. ``plan`` decides what each song gets and counts what is left alone; ``save_many`` writes
exactly that, and refuses a song whose file or tags changed since the plan was shown.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field, replace
from pathlib import Path

from core import parallel, safety, tags
from core.errors import Cancelled, MultitoolError, TagError, any_file_problem
from core.safety import OutputGuard
from core.tagsave import Saved, save_song

from . import logic, memory, texts

NAME, CAMELOT = 'name', 'camelot'
KEY_STYLES = {NAME: 'Am', CAMELOT: '8A'}        # how a key is written: the saved name and what the page shows


@dataclass(frozen=True)
class InTags:
    """The BPM and key a file's tags hold ('' = none), and the kind of tags (``core.tags.TagInfo.kind``); its title and artist, for a DJ set."""
    bpm: str = ''
    key: str = ''
    kind: str = ''
    title: str = ''
    artist: str = ''

    def __bool__(self):
        return bool(self.bpm or self.key)

    @property
    def tempo(self) -> float | None:
        return tags.bpm_number(self.bpm)


def read(path) -> InTags | None:
    """What the song's tags say; None for a kind of file the app writes no tags in (.mkv, .dsf…). Raises MultitoolError
    when they cannot be read."""
    if Path(path).suffix.lower() not in tags.SUPPORTED_EXTENSIONS:
        return None
    info = tags.read_tags(path)
    return InTags(info.fields['bpm'], info.fields['key'], info.kind, info.fields['title'], info.fields['artist'])


_NOTE_KEY = re.compile(r'([A-Ga-g])\s*([#♯b♭]?)\s*(M|m|(?i:maj(?:or)?|min(?:or)?))?')
_CODE_KEY = re.compile(r'0?([1-9]|1[0-2])\s*([ABab]|[dmDM])')
_SEMITONES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def parse_key(text: str) -> tuple[str, str]:
    """(key, Camelot code) of a key tag, whichever way a DJ program wrote it: "Am", "F# minor", "Dbm", "8A", "08A", or
    Open Key "1m". ('', '') when it is something else: it is then shown as it stands."""
    text = text.strip()
    if found := _CODE_KEY.fullmatch(text):
        number, letter = int(found[1]), found[2].upper()
        if letter in 'DM':                              # Open Key: 1d = C major = 8B, 1m = A minor = 8A
            number, letter = (number + 6) % 12 + 1, 'B' if letter == 'D' else 'A'
        code = f'{number}{letter}'
        tonic = next(t for t in range(12) if logic.camelot(t, letter == 'A') == code)
        return logic.key_name(tonic, letter == 'A'), code
    if found := _NOTE_KEY.fullmatch(text):
        tonic = (_SEMITONES[found[1].upper()] + {'#': 1, '♯': 1, 'b': -1, '♭': -1}.get(found[2], 0)) % 12
        minor = (found[3] or '') == 'm' or (found[3] or '').lower().startswith('min')
        return logic.key_name(tonic, minor), logic.camelot(tonic, minor)
    return '', ''


def playlist_lines(paths, cancel=None, on_song=lambda count: None) -> list[tuple]:
    """(path, artist, title, seconds) of each song, for ``core.playlist.save``. A song that cannot be read, or has no
    title, goes in under its file name."""
    lines = []
    for count, path in enumerate(paths, 1):
        if cancel is not None:
            cancel.check()
        artist, title, seconds = '', '', None
        try:
            if path.suffix.lower() in tags.SUPPORTED_EXTENSIONS:
                fields = tags.read_tags(path).fields
                artist, title = fields['artist'], fields['title']
            seconds = logic.song_length(path, cancel) or None
        except (MultitoolError, OSError) as error:
            if isinstance(error, Cancelled):
                raise
        lines.append((path, artist if title else '', title or path.stem, seconds))
        on_song(count)
    return lines


# ---------------------------------------------------------------- Save to tags: what each song gets

@dataclass
class Song:
    """A song with a result, looked at just before saving (``look``)."""
    path: Path
    found: logic.Result                 # as analyzed; remembered again for the saved file
    shown: logic.Result                 # in the BPM range of the page: what is written
    stamp: memory.Stamp | None          # the file as it was analyzed
    now: InTags = InTags()
    problem: str = ''                   # why it cannot be saved
    own: bool = False                   # a file the app made (a copy in Tagged, say), not one of the owner's


@dataclass
class Plan:
    changes: list[tuple[Song, dict[str, str]]] = field(default_factory=list)    # what is written into which song
    unsure: int = 0                     # songs with a BPM or key the analysis is unsure of
    differs: list[str] = field(default_factory=list)    # a line per song whose tags say something else now
    same: int = 0                       # songs whose tags say exactly this already
    rounded: bool = False               # an M4A gets a whole BPM instead of, say, 127.5
    problems: list[str] = field(default_factory=list)   # a line per song that cannot be saved


def look(song: Song) -> Song:
    """Read what the song's tags hold now, or why it cannot be saved (slow: in the background)."""
    try:
        now = read(song.path)
        if now is None:
            song.problem = texts.TAGS_NO_PLACE.format(kind=song.path.suffix.lower())
        elif song.stamp is None or memory.stamp(song.path) != song.stamp:
            song.problem = texts.TAGS_CHANGED
        else:
            song.now = now
    except (MultitoolError, OSError) as error:
        song.problem = str(_in_words(error))
    return song


def _in_words(error: Exception) -> MultitoolError:
    return error if isinstance(error, MultitoolError) else any_file_problem(error)


def key_text(result: logic.Result, style: str) -> str:
    """The key as DJ programs write it in a tag: "Am", "F#m", "Db", or its Camelot code "8A"."""
    note, _, mode = result.key.partition(' ')
    return result.camelot if style == CAMELOT else note + ('m' if mode == 'minor' else '')


def _same(name: str, old: str, new: str, kind: str) -> bool:
    if name == 'bpm' and kind == 'mp4':               # holds whole numbers only
        return bool(old) and tags.whole_bpm(old) == tags.whole_bpm(new)
    return old == new


def plan(songs: list[Song], style: str, *, unsure: bool = False, replace_old: bool = False) -> Plan:
    """What "Save to tags" writes. A BPM or key the analysis is unsure of is left out unless ``unsure``; one that would
    replace a different value in the tags is left out unless ``replace_old``."""
    result = Plan()
    for song in songs:
        if song.problem:
            result.problems.append(f'{song.path.name}: {song.problem}')
            continue
        wanted, differs, doubtful = {}, [], False
        for name, value, sure in (('bpm', song.shown.bpm_text(), song.shown.bpm_sure),
                                  ('key', key_text(song.shown, style), song.shown.key_sure)):
            old = getattr(song.now, name)
            if not value:
                continue
            doubtful = doubtful or not sure
            if (not sure and not unsure) or _same(name, old, value, song.now.kind):
                continue
            if old:
                differs.append(texts.TAGS_DIFFER[name].format(old=old, new=value))
            if not old or replace_old:
                wanted[name] = value
        result.unsure += doubtful
        if differs:
            result.differs.append(f'{", ".join(differs)}  ·  {song.path.name}')     # a long name comes last
        if wanted:
            result.changes.append((song, wanted))
            result.rounded = result.rounded or (song.now.kind == 'mp4' and '.' in wanted.get('bpm', ''))
        elif not differs and not (doubtful and not unsure):
            result.same += 1
    return result


# ---------------------------------------------------------------- saving

@dataclass
class Done:
    """A song that was saved: where, and its file's stamp right after (its result still holds for it)."""
    saved: Saved
    stamp: memory.Stamp | None


def save_one(song: Song, changes: dict[str, str], guard: OutputGuard, *, to_original: bool = False, cancel=None,
             log=lambda line: None, **more) -> Done:
    def check(before):          # after the file was copied, so a change during the copying is seen too
        if (memory.stamp(song.path) != song.stamp
                or (before.fields['bpm'], before.fields['key']) != (song.now.bpm, song.now.key)):
            raise TagError(texts.TAGS_CHANGED)

    saved = save_song(song.path, changes, guard, to_original=to_original, cancel=cancel, log=log, check=check, **more)
    return Done(saved, memory.stamp(saved.path))


def save_many(changes: list[tuple[Song, dict[str, str]]], guard: OutputGuard, *, to_original: bool = False, cancel=None,
              log=lambda line: None, on_result=lambda index, outcome, count: None, workers: int | None = None):
    """Save several songs at a time, then remember their results for the saved files (also after Cancel). ``on_result``
    gets each song's outcome as it ends (a Done, or the MultitoolError that stopped it) and how many ended so far."""
    order = parallel.NameOrder(safety.safe_filename(song.path.name) for song, _ in changes)
    lock, done, ended = threading.Lock(), [], []

    def finished(index, outcome):
        with lock:
            ended.append(index)
            if isinstance(outcome, Done):
                done.append((changes[index][0].found, outcome))
            on_result(index, outcome, len(ended))

    def one(index, change):
        song, values = change
        try:
            if cancel is not None:
                cancel.check()
            outcome = save_one(song, values, guard, to_original=to_original, cancel=cancel, log=log,
                               publish=lambda: order.turn(index))
        except (MultitoolError, OSError) as error:
            problem = _in_words(error)
            if not isinstance(problem, Cancelled):
                log(f'{song.path.name}: {problem}')
            finished(index, problem)
        else:
            finished(index, outcome)
        finally:
            order.finish(index)

    try:
        parallel.run_all(one, changes, workers=workers or parallel.file_workers(), cancel=cancel)
    finally:
        if done:
            _remember(done, log)


def _remember(done: list, log):
    """The files are new or changed, their sound is not: their results need no second analysis."""
    try:
        store = memory.Remembered()
        for found, outcome in done:
            store.add(replace(found, path=outcome.saved.path), outcome.stamp)
        store.save()
    except OSError as error:
        log(texts.NOT_REMEMBERED.format(reason=error))
