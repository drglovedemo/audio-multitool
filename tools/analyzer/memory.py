"""Results of songs analyzed before, so the same songs need no second analysis. No window code here.

``bpm-key-results.json`` next to settings.json holds, per song (its full path), the file's size and change time and
the result. A song counts as known only while both are the same and the analysis is the same version. The file can be
deleted at any time: the songs are then analyzed again.

What somebody put right (v.8.42.0) is kept beside it in a file of its own, by the song's path, and counts more than any analysis.
"""
from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import fields, replace
from datetime import datetime
from pathlib import Path

from core import parallel, settings

from . import logic
from .logic import Result

ANALYSIS_VERSION = 3        # raise it whenever dsp.py or logic.py would give another result: old ones are forgotten
ENERGY_VERSION = 2          # raise it when only ``dsp.estimate_energy`` changes: old energies are found again, the rest stays
FASTEST = 181               # as ``dsp.FAST_TO`` (a test holds the two together; numpy is not loaded for this)
MAX_SONGS = 20_000          # the songs remembered longest ago go first
FILE_NAME = 'bpm-key-results.json'
CHOSEN_FILE = 'bpm-key-chosen.json'         # {song's path: {'bpm': 144.0, 'key': 'A minor'}}: what the person put right; no analysis changes it

_ENERGY_FROM = 'energy_version'             # stored beside an energy; without it the energy is from version 1
_FIELDS = {field.name: field.default for field in fields(Result) if field.name != 'path'}

Stamp = tuple[int, int]     # a file's size and change time


def file_path() -> Path:
    return settings.config_path().parent / FILE_NAME


def stamp(path) -> Stamp | None:
    """The file as it is now; None when it cannot be read (it is then never known)."""
    try:
        found = os.stat(path)
    except OSError:
        return None
    return found.st_size, found.st_mtime_ns


def _key(path) -> str:
    return os.path.normcase(os.path.abspath(path))


def _fits(value, default) -> bool:
    """Is a stored value of the kind this field of a Result holds?"""
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(value, bool) and isinstance(default, bool)
    if isinstance(default, str):
        return isinstance(value, str)
    return isinstance(value, (int, float)) or (value is None and default is None)


def to_stored(result: Result) -> dict:
    """A result as it is written to disk: only what is not as usual."""
    values = {name: value for name, default in _FIELDS.items() if (value := getattr(result, name)) != default}
    return values if result.energy is None else {**values, _ENERGY_FROM: ENERGY_VERSION}


def from_stored(path, values) -> Result | None:
    """The result ``to_stored`` wrote; None when it makes no sense. An energy from another version counts as not known."""
    if not isinstance(values, dict):
        return None
    values = dict(values)
    version = values.pop(_ENERGY_FROM, 1)
    if not all(name in _FIELDS and _fits(value, _FIELDS[name]) for name, value in values.items()):
        return None
    if version != ENERGY_VERSION:
        values.pop('energy', None)
    return Result(Path(path), **values)


# ----- what the person put right -----

def _chosen_path() -> Path:
    return settings.config_path().parent / CHOSEN_FILE


def chosen() -> dict[str, dict]:
    """For showing: nothing, when it cannot be read just now."""
    try:
        return _read_chosen()
    except OSError:
        return {}


def _read_chosen() -> dict[str, dict]:
    """OSError when another program holds the file: then nothing may be written over it. A damaged one is set aside."""
    path = _chosen_path()
    for wait in (0.05, 0.15, None):         # a virus scanner lets go of it in a moment
        try:
            data = path.read_bytes()
            break
        except FileNotFoundError:
            return {}
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)
    try:
        stored = json.loads(data)
        if not isinstance(stored, dict):
            raise ValueError('no list of songs')
    except ValueError:
        os.replace(path, path.with_name(f'bpm-key-chosen.broken-{datetime.now():%Y-%m-%d-%H%M%S}.json'))
        return {}
    return {key: value for key, value in stored.items() if isinstance(value, dict)}


def _write_chosen(songs: dict):
    path = _chosen_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_bytes(json.dumps(songs, ensure_ascii=False, separators=(',', ':')).encode('utf-8', 'surrogatepass'))
    os.replace(temp, path)


def choose(path, *, bpm: float | None = None, key: str = ''):
    """Remember it for this song. Raises OSError when it cannot be written."""
    songs = _read_chosen()
    songs.setdefault(_key(path), {}).update({**({'bpm': bpm} if bpm else {}), **({'key': key} if key else {})})
    _write_chosen(songs)


def forget_choice(path):
    songs = _read_chosen()
    if songs.pop(_key(path), None) is not None:
        _write_chosen(songs)


def _put_right(result: Result, songs: dict) -> Result:
    choice = songs.get(_key(result.path)) or {}
    bpm, key = choice.get('bpm'), choice.get('key')
    return logic.with_choice(result, bpm if isinstance(bpm, (int, float)) and bpm > 0 else None, key if isinstance(key, str) and logic.camelot_of(key) else '')


def outdated(result: Result) -> bool:
    """From an older version, which heard less (before v.8.42.0) or counted a song at 220 (before v.8.44.0): a DJ set keeps its songs' results."""
    if result.bpm and result.bpm > FASTEST and not result.bpm_chosen:
        return True
    return not (result.beat_steady or result.key_votes or result.octave_sure or result.bpm_chosen or result.key_chosen)


class Remembered:
    """The remembered results. Read it on a background thread (a full one takes a moment); any thread may use it."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else file_path()
        self._lock = threading.Lock()
        self._songs: dict[str, list] = {}       # key: [size, change time, {field: value}], oldest first
        self._changed = False
        self._chosen = chosen()
        try:
            stored = json.loads(self.path.read_bytes())
            if stored['version'] == ANALYSIS_VERSION and isinstance(stored['songs'], dict):
                self._songs = stored['songs']
        except (OSError, ValueError, KeyError, TypeError):
            pass                    # nothing remembered yet, or a damaged file: the songs are analyzed again

    def __len__(self):
        return len(self._songs)

    def find(self, path) -> Result | None:
        """The result of this song, if the file is still the one that was analyzed."""
        now = stamp(path)
        with self._lock:
            song = self._songs.get(_key(path))
        if now is None or not isinstance(song, list) or len(song) != 3 or tuple(song[:2]) != now:
            return None
        result = from_stored(path, song[2])
        return None if result is None else self.put_right(result)

    def put_right(self, result: Result) -> Result:
        """With what the person chose for this song."""
        return _put_right(result, self._chosen)

    def add(self, result: Result, seen: Stamp | None):
        """Remember a result. ``seen``: the file's stamp from before it was read, so a file that changed meanwhile is
        analyzed again next time. After the app itself changed the file (tags saved), add the result with the new
        stamp."""
        if seen is None:
            return
        values = to_stored(result)
        with self._lock:
            key = _key(result.path)
            self._songs.pop(key, None)          # known longest ago = first out: this one goes to the end
            self._songs[key] = [*seen, values]
            while len(self._songs) > MAX_SONGS:
                del self._songs[next(iter(self._songs))]
            self._changed = True

    def save(self):
        """Write the file if something was added. Raises OSError when it cannot be written."""
        with self._lock:
            if not self._changed:
                return
            data = json.dumps({'version': ANALYSIS_VERSION, 'songs': self._songs}, ensure_ascii=False,
                              separators=(',', ':')).encode('utf-8', 'surrogatepass')
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            temp.write_bytes(data)
            os.replace(temp, self.path)
            self._changed = False


def fill_energy(paths: list[Path], *, cancel=None, on_song=lambda done: None) -> dict[Path, float]:
    """The energy of songs that were analyzed before the app knew it, or worked it out in another way; their other results stay, so nothing is analyzed twice.
    Songs that cannot be read are left out."""
    logic.check_ready()
    store, done, new = Remembered(), [], {}
    seen = {path: stamp(path) for path in paths}

    def one(_index, path):
        known = store.find(path)
        energy = known.energy if known is not None and known.energy is not None else logic.energy_of(path, cancel=cancel)
        if known is not None and known.energy is None:
            new[path] = energy
        done.append(path)
        on_song(len(done))
        return energy
    try:
        outcomes = parallel.run_all(one, paths, workers=parallel.file_workers(), cancel=cancel)
    finally:
        store = Remembered()            # read again: an analysis may have ended meanwhile, and its results must stay
        for path, energy in new.items():
            known = store.find(path)
            if known is not None and known.energy is None:
                store.add(replace(known, energy=energy), seen[path])
        try:
            store.save()
        except OSError:
            pass                    # worked out again next time
    return {path: energy for path, energy in zip(paths, outcomes) if isinstance(energy, float)}


def analyze_many(paths: list[Path], *, again: bool = False, cancel=None, on_known=lambda results: None,
                 on_start=lambda index: None, on_result=lambda index, outcome: None, on_problem=lambda error: None) -> tuple[int, int]:
    """Analyze the songs that are not known yet (``again``: all of them) and remember their results, also when it is
    cancelled half-way. ``on_known({index: Result})`` comes first, then ``on_start`` and ``on_result`` as each other song begins and finishes;
    ``on_problem`` when the results could not be remembered. Returns (how many were analyzed, how many known)."""
    store = Remembered()
    known = {} if again else {index: result for index, path in enumerate(paths) if (result := store.find(path))}
    if known:
        on_known(known)
    rest = [index for index in range(len(paths)) if index not in known]
    if not rest:
        return 0, len(known)
    logic.check_ready()
    seen = [stamp(paths[index]) for index in rest]          # before they are read

    def finished(number, outcome):
        if isinstance(outcome, Result):
            store.add(outcome, seen[number])
            outcome = store.put_right(outcome)
        on_result(rest[number], outcome)

    try:
        outcomes = logic.analyze_many([paths[index] for index in rest], cancel=cancel, on_result=finished, on_start=lambda number: on_start(rest[number]))
    finally:
        try:
            store.save()
        except OSError as error:
            on_problem(error)
    return sum(1 for outcome in outcomes if isinstance(outcome, Result)), len(known)
