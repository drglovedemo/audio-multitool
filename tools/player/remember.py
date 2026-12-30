"""The Player's list between two starts (v.8.10.0): the file it is kept in. No Qt, no sound.

``player-list.json`` sits next to settings.json and holds what the list shows of every song (so no song file is opened to
show it again), the current song and its place in it. ``player-list-earlier.json`` is a list that was put aside: the app
was started by opening songs from Explorer or Finder and the owner then made a new list (``reopen.LastList``). Both are the
app's own notes, like settings.json; nothing else is written.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from core import settings

from .logic import PlayerTrack

VERSION = 1
TRIES, TRY_AGAIN_S = 4, 0.05        # a file that is busy for a moment (a virus scanner, a backup)


@dataclass
class SavedList:
    tracks: list[PlayerTrack]
    current: int | None = None      # the current song's place in the list
    position: float = 0.0           # seconds into it
    finished: bool = False          # the list had been played to its end
    own: bool = True                # False: nothing but songs opened from Explorer or Finder
    detour: tuple[PlayerTrack, list[PlayerTrack]] | None = None     # the music goes back to after this song, once these ended


def list_file() -> Path:
    return settings.config_path().parent / 'player-list.json'


def earlier_file() -> Path:
    return settings.config_path().parent / 'player-list-earlier.json'


def _line(track: PlayerTrack) -> str:
    return json.dumps([str(track.path), track.title, track.artist, track.album, track.length, track.has_cover,
                       str(track.folder) if track.folder is not None else None])


def _places(saved: SavedList) -> list | None:
    """The detour as places in the list (``Queue.detour``)."""
    if saved.detour is None:
        return None
    place = {id(track): i for i, track in enumerate(saved.tracks)}
    return [place[id(saved.detour[0])], [place[id(track)] for track in saved.detour[1]]]


def _detour(places, known: dict[int, PlayerTrack]):
    """The detour of a saved list (None: there was none, or a song of it could not be read)."""
    try:
        after, songs = places
        return known[after], [known[place] for place in songs]
    except (TypeError, ValueError, KeyError):
        return None


def write(saved: SavedList) -> None:
    """Replace the list's file in one step. An empty list has no file."""
    path = list_file()
    if not saved.tracks:
        path.unlink(missing_ok=True)
        return
    head = json.dumps({'version': VERSION, 'current': saved.current, 'position': round(saved.position, 1),
                       'finished': saved.finished, 'own': saved.own, 'detour': _places(saved)})
    # song by song, not in one call: that would hold up the sound thread for as long as it takes
    text = head[:-1] + ', "songs": [\n' + ',\n'.join(_line(track) for track in saved.tracks) + '\n]}\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_bytes(text.encode('ascii'))
    _replace(temp, path)


def _replace(source: Path, target: Path) -> None:
    for attempt in range(TRIES):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == TRIES - 1:
                raise
            time.sleep(TRY_AGAIN_S)


def _seconds(value) -> float | None:
    good = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0
    return float(value) if good else None


def read(path: Path) -> SavedList | None:
    """The list in this file; None when there is none. ValueError when the file is damaged; a single song that cannot be
    used is left out."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    try:
        data = json.loads(raw)
        songs = data['songs']
        if not isinstance(songs, list):
            raise ValueError('no songs')
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        raise ValueError(f'{path.name} is damaged: {error}') from None
    folders: dict[str, Path] = {}           # one object per folder, as when a folder is added
    current, tracks, known = None, [], {}
    for place, song in enumerate(songs):
        if not (isinstance(song, list) and len(song) == 7 and all(isinstance(text, str) for text in song[:4]) and song[0]
                and (song[6] is None or isinstance(song[6], str))):
            continue
        if place == data.get('current') and type(data['current']) is int:
            current = len(tracks)
        folder = folders.setdefault(song[6], Path(song[6])) if song[6] else None
        tracks.append(PlayerTrack(Path(song[0]), song[1], song[2], song[3], _seconds(song[4]), song[5] is True, folder))
        known[place] = tracks[-1]
    if not tracks:
        return None
    return SavedList(tracks, current, _seconds(data.get('position')) or 0.0, data.get('finished') is True,
                     data.get('own') is not False, _detour(data.get('detour'), known))


class Keeper:
    """Writes the list on a thread of its own, one write at a time; only the newest one counts."""

    def __init__(self, log=lambda text: None):
        self._log = log
        self._lock = threading.Lock()
        self._newest = 0
        self.keep_old = False           # before the next write: put the list in the file aside as the earlier one
        self.drop_earlier = False       # with the next write: the earlier list is back in the list, so forget its file

    def save(self, saved: SavedList, wait: bool = False) -> None:
        """``wait``: the app is closing."""
        self._newest += 1
        if wait:
            self._write(saved, self._newest)
        else:
            threading.Thread(target=self._write, args=(saved, self._newest), name='player-list', daemon=True).start()

    def forget(self) -> None:
        """The owner switched reopening off: nothing stays on the disk."""
        self._newest += 1
        self.keep_old = self.drop_earlier = False
        with self._lock:
            for path in (list_file(), earlier_file()):
                try:
                    path.unlink(missing_ok=True)
                except OSError as error:
                    self._log(f'The list file {path.name} could not be removed: {error}')

    def _write(self, saved: SavedList, number: int) -> None:
        with self._lock:
            if number < self._newest:
                return
            try:
                if self.keep_old:
                    if list_file().is_file():
                        _replace(list_file(), earlier_file())
                    self.keep_old = False
                write(saved)
                if self.drop_earlier:
                    earlier_file().unlink(missing_ok=True)
                    self.drop_earlier = False
            except OSError as error:
                self._log(f'The list could not be saved: {error}')
