"""The DJ sets the app remembers (v.8.27.0): the one being worked on, so closing the app loses nothing, and those saved as a
folder, to open again. ``dj-sets.json`` next to settings.json. No window code here.

Only what the set needs is kept (paths, results, the choices made by hand), never the songs. A damaged file is set aside and
begun anew: a set can be made again, and the folders of saved sets are not touched by it.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from core import settings

from . import memory, setlist
from .live.knobs import KINDS, LENGTHS

FILE_NAME = 'dj-sets.json'
VERSION = 1
MOST_SAVED = 50                 # the oldest go first; their folders stay
_TEXTS, _CHOICES = ('title', 'artist', 'why'), ('decided', 'pinned')


@dataclass(frozen=True)
class SavedSet:
    name: str
    folder: Path
    when: str                   # ISO, to the minute
    songs: tuple[setlist.SetSong, ...]


def file_path() -> Path:
    return settings.config_path().parent / FILE_NAME


def _record(song: setlist.SetSong, copy: Path | None = None) -> dict:
    record = {'path': str(song.path), 'found': memory.to_stored(song.found)}
    record.update({name: value for name in _TEXTS + _CHOICES if (value := getattr(song, name))})
    if song.seconds:
        record['seconds'] = round(float(song.seconds), 1)
    if song.times != 1:
        record['times'] = song.times
    if song.into != setlist.NOT_CHOSEN:
        record['into'] = list(song.into)
    if copy is not None:
        record['copy'] = copy.name
    return record


def _song(record, folder: Path | None = None) -> setlist.SetSong | None:
    """The song of a record; None for one that makes no sense. ``folder``: where its copy is, for a song that is gone."""
    try:
        path = Path(record['path'])
        found = memory.from_stored(path, record['found'])       # (an energy from before v.9.0.0 is found again)
        if not isinstance(record['path'], str) or found is None:
            return None
        copy = record.get('copy')
        if folder is not None and isinstance(copy, str) and Path(copy).name == copy and not path.is_file() and (folder / copy).is_file():
            path = folder / copy
        texts = {name: value for name in _TEXTS if isinstance(value := record.get(name, ''), str)}
        times = record.get('times', 1)
        seconds, into = record.get('seconds'), record.get('into')
        if isinstance(into, list) and len(into) == 2:           # of v.8.44.0: without a length
            into = [*into, 0]
        known = isinstance(into, list) and len(into) == 3 and into[0] in KINDS and isinstance(into[1], str) and into[2] in (0, *LENGTHS)
        return setlist.song(path, replace(found, path=path), **texts, **{name: record.get(name) is True for name in _CHOICES},
                            seconds=float(seconds) if isinstance(seconds, (int, float)) else None,
                            times=times if times in (0.5, 1, 2) else 1, into=tuple(into) if known else setlist.NOT_CHOSEN)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def _songs(records, folder: Path | None = None) -> tuple[setlist.SetSong, ...]:
    return tuple(song for record in records if (song := _song(record, folder)) is not None) if isinstance(records, list) else ()


class Store:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else file_path()
        self._data = {'version': VERSION, 'name': '', 'songs': [], 'aside': [], 'whole': False, 'saved': []}
        self._unread: OSError | None = None
        try:
            stored = json.loads(self._read())
            if stored['version'] != VERSION or not isinstance(stored.get('saved', []), list):
                raise ValueError('not a file of this version')
            self._data.update({key: stored.get(key, []) for key in ('songs', 'aside', 'saved')})
            self._data['whole'] = stored.get('whole', bool(stored.get('songs'))) is True       # (from before v.9.1.0: as it was)
            self._data['name'] = name if isinstance(name := stored.get('name'), str) else ''
        except FileNotFoundError:
            pass
        except OSError as error:            # another program holds it: the sets are in there, so it is not written over
            self._unread = error
        except (ValueError, KeyError, TypeError, AttributeError):
            self._set_aside()

    def _read(self) -> bytes:
        for wait in (0.05, 0.15):           # a virus scanner lets go of it in a moment
            try:
                return self.path.read_bytes()
            except FileNotFoundError:
                raise
            except OSError:
                time.sleep(wait)
        return self.path.read_bytes()

    def _set_aside(self):
        try:
            os.replace(self.path, self.path.with_name(f'dj-sets.broken-{datetime.now():%Y-%m-%d-%H%M%S}.json'))
        except OSError:
            pass

    # ----- the set being worked on -----
    def current(self) -> tuple[tuple[setlist.SetSong, ...], tuple[setlist.SetSong, ...]]:
        return _songs(self._data['songs']), _songs(self._data['aside'])

    @property
    def name(self) -> str:
        return self._data['name']

    @property
    def whole(self) -> bool:
        return self._data['whole']

    def keep(self, songs, aside, name: str = '', whole: bool = False) -> bool:
        """Remember the set as it is now; ``save`` writes it. False when nothing changed."""
        songs, aside = [_record(song) for song in songs], [_record(song) for song in aside]
        if (songs, aside, name, whole) == tuple(self._data[key] for key in ('songs', 'aside', 'name', 'whole')):
            return False
        self._data.update(songs=songs, aside=aside, name=name, whole=whole)
        return True

    # ----- sets that were saved as a folder -----
    def saved(self) -> list[tuple[str, str, Path, int]]:
        """(name, when, folder, how many songs) of each, the newest first."""
        found = []
        for entry in self._data['saved']:
            try:
                found.append((str(entry['name']), str(entry['when']), Path(entry['folder']), len(entry['songs'])))
            except (KeyError, TypeError):
                continue
        return found

    def open(self, folder: Path) -> tuple[setlist.SetSong, ...]:
        """The songs of the set saved in ``folder``: the originals, or the copies in it for those that are gone (slow:
        looks at files)."""
        for entry in self._data['saved']:
            if isinstance(entry, dict) and entry.get('folder') == str(folder):
                return _songs(entry.get('songs'), Path(folder))
        return ()

    def was_whole(self, folder: Path) -> bool:
        """Whether the songs of a saved set are played whole; so were all before v.9.1.0."""
        return next((entry.get('whole', True) is True for entry in self._data['saved'] if isinstance(entry, dict) and entry.get('folder') == str(folder)), False)

    def add(self, name: str, folder: Path, files, whole: bool = False):
        """A set was saved: ``files`` are (song, its copy)."""
        entry = {'name': name, 'folder': str(folder), 'when': datetime.now().isoformat(timespec='minutes'), 'whole': whole,
                 'songs': [_record(song, copy) for song, copy in files]}
        others = [one for one in self._data['saved'] if not isinstance(one, dict) or one.get('folder') != str(folder)]
        self._data['saved'] = [entry, *others][:MOST_SAVED]

    def forget(self, folder: Path):
        """Take a set off the list (its folder is gone)."""
        self._data['saved'] = [one for one in self._data['saved'] if not isinstance(one, dict) or one.get('folder') != str(folder)]

    def save(self):
        """Raises OSError when it cannot be written, or could not be read at the start (its sets would be lost)."""
        if self._unread is not None:
            raise self._unread
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix('.tmp')
        temp.write_bytes(json.dumps(self._data, ensure_ascii=False, separators=(',', ':')).encode('utf-8', 'surrogatepass'))
        os.replace(temp, self.path)
