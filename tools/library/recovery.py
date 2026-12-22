"""Unsaved tag edits kept in a small file, so a crash or a power cut does not lose them. No window code here.

The file sits beside settings.json and only holds text: which song, its tags as read and as edited. It is written on
a helper thread a moment after an edit (``write_later``) and removed when nothing is unsaved or the app closes
normally. New cover pictures are not kept (they can be large). Edits are only brought back to a song whose tags are
still the ones they were made on (``find``); the others stay in the file until the owner forgets them: the drive may only
be unplugged. It never touches a music file.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from core import tags
from core.errors import MultitoolError
from core.tags import FIELD_KEYS, KEEP

from . import logic

NAME = 'library-unsaved.json'
READ_WAIT, WRITE_WAIT = 0.2, 1.0        # s, while another program has it open (a read holds up the window)
NOT_REACHED, CHANGED, SAVED = 'not reached', 'changed', 'saved'        # why edits were not brought back (``find``)


def entry_of(track: logic.Track, folder: Path | None) -> dict:
    return {'path': str(track.path), 'source': str(track.source or track.path), 'folder': str(folder) if folder else '',
            'original': dict(track.original), 'current': dict(track.current), 'clear_all': track.clear_all,
            'cover': '' if track.cover is KEEP else 'removed' if track.cover is None else 'new'}


def _usable(entry) -> bool:
    return (isinstance(entry, dict) and all(isinstance(entry.get(key), str) for key in ('path', 'source', 'folder'))
            and all(isinstance(entry.get(key), dict) and set(entry[key]) <= set(FIELD_KEYS)
                    and all(isinstance(value, str) for value in entry[key].values()) for key in ('original', 'current')))


def _again(action, seconds: float):
    """``action()``, tried again for so long while the file is in use (a virus scanner, or a read and a write that meet)."""
    end = time.monotonic() + seconds
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() >= end:
                raise
        time.sleep(0.02)


class RecoveryFile:
    """The one file. The newest call wins, also over a write that is still on its way."""

    def __init__(self, folder: Path):
        self.path = Path(folder) / NAME
        self._lock = threading.Lock()
        self._newest = 0

    def read(self) -> list[dict]:
        """The edits a session that did not close normally left behind ([] when there are none). OSError when the file
        is there and cannot be read just now: nothing may be written over it then."""
        try:
            found = json.loads(_again(lambda: self.path.read_text('utf-8'), READ_WAIT))
        except (FileNotFoundError, ValueError):
            return []
        return [entry for entry in found if _usable(entry)] if isinstance(found, list) else []

    def write(self, entries: list[dict]):
        self._newest += 1
        self._write(entries, self._newest)

    def write_later(self, entries: list[dict], failed=lambda error: None):
        self._newest += 1
        number = self._newest

        def run():
            try:
                self._write(entries, number)
            except OSError as error:
                failed(error)
        threading.Thread(target=run, name='library recovery', daemon=True).start()

    def _write(self, entries: list[dict], number: int):
        with self._lock:
            if number != self._newest:
                return
            if not entries:
                _again(lambda: self.path.unlink(missing_ok=True), WRITE_WAIT)
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            with open(temp, 'wb') as out:               # plain letters only: a file name may hold half a character
                out.write(json.dumps(entries).encode('ascii'))
                out.flush()
                os.fsync(out.fileno())
            _again(lambda: os.replace(temp, self.path), WRITE_WAIT)


def saved_copies(guard) -> dict[str, list[Path]]:
    """Every song a tagged copy was made of (its place, normcased), with those copies."""
    found: dict[str, list[Path]] = {}
    for made in guard.entries():
        if made.get('kind') == 'tag' and made.get('source') and made.get('path'):
            found.setdefault(os.path.normcase(made['source']), []).append(guard.root / made['path'])
    return found


def find(entry: dict, copies: dict[str, list[Path]], listed: logic.Track | None = None) -> tuple[logic.Track | None, str]:
    """(the song these edits belong to: ``listed``, or read again without the edits; '') or (None, why not):
    NOT_REACHED when it cannot be read now, CHANGED when its tags are no longer the ones the edits were made on, SAVED
    when the app had saved these edits and ended before this file followed (``copies``: from ``saved_copies``)."""
    track = listed
    try:
        if track is None:
            track = logic.load_track(entry['path'])
            track.source = Path(entry['source'])
        if not fits(entry, track):
            return None, SAVED if _same_text(entry, track) and (not _no_cover(entry) or not track.cover_count) else CHANGED
        own = os.path.normcase(entry['path'])
        if any(_is_saved_in(entry, track, copy) for copy in copies.get(own, ()) if os.path.normcase(copy) != own):
            return None, SAVED
    except (MultitoolError, OSError):
        return None, NOT_REACHED
    return track, ''


def _no_cover(entry: dict) -> bool:
    return bool(entry.get('clear_all')) or entry.get('cover') == 'removed'


def _same_text(entry: dict, track: logic.Track) -> bool:
    """Letter for letter: ``tags.same_fields`` takes 2020 for 2020-05-31, and that may be the very edit."""
    return all(track.original.get(key, '').strip() == value.strip() for key, value in entry['current'].items()
               if key != 'explicit' or track.can_explicit)


def _is_saved_in(entry: dict, track: logic.Track, copy: Path) -> bool:
    """Does ``copy`` hold every one of the edits? Only a clear yes counts: a song offered twice costs nothing."""
    try:
        made = logic.load_track(copy)
        if not _same_text(entry, made):
            return False
        if _no_cover(entry):
            return not made.cover_count and not (entry.get('clear_all') and tags.other_tags(copy))
        if entry.get('cover') == 'new':
            picture = tags.read_cover(copy)
            return picture is not None and picture != tags.read_cover(track.path)
        return bool(made.cover_count) == bool(track.cover_count)
    except (MultitoolError, OSError):
        return False


def fits(entry: dict, track: logic.Track) -> bool:
    return {k: v for k, v in track.original.items() if v} == {k: v for k, v in entry['original'].items() if v}


def joined(older: dict, newer: dict) -> dict | None:
    """The edits of two crashes on one song as one entry, or None when they contradict each other (both changed a field, or
    the cover, in another way, or one is a Clear all): then only one of them can be made again."""
    changed = {key: value for key, value in older['current'].items() if value != older['original'].get(key, '')}
    clash = any(newer['current'].get(key, '') not in (value, newer['original'].get(key, '')) for key, value in changed.items())
    covers = {older.get('cover') or '', newer.get('cover') or ''} - {''}
    if clash or len(covers) > 1 or older.get('clear_all') or newer.get('clear_all'):
        return None
    return {**newer, 'current': {**newer['current'], **changed}, 'cover': covers.pop() if covers else ''}


def bring_back(entry: dict, track: logic.Track):
    """Make the edits again. A new cover picture was not kept: the song keeps the one it has (none after Clear all)."""
    track.current = {key: entry['current'].get(key, '') for key in track.current}
    track.clear_all = bool(entry.get('clear_all'))
    track.cover = None if _no_cover(entry) else KEEP
