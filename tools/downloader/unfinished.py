"""The links that were not finished, kept in a small file, so closing the app or a crash does not lose them (v.8.10.0).
No window code here.

The file sits beside settings.json and only holds what was asked for: links, choices, and which songs are done. It is
written on a helper thread and removed when nothing is unfinished. The page offers them at the next start; they never
start by themselves. A chosen album cover is not kept (it can be large); ``cover`` says there was one.
"""
from __future__ import annotations

import dataclasses
import json
import os
import threading
import time
from pathlib import Path

from . import logic

NAME = 'unfinished-downloads.json'
TRIES = 5


# What an entry holds of a request: what the page asks for (never a folder or a name for the files).
REQUEST = ('url', 'mode', 'audio_rule', 'playlist', 'use_history', 'new_copy', 'done', 'tidy', 'quality', 'playlist_file')
ALBUM = ('name', 'audio_rule', 'tidy', 'only')


def entry_of(request: logic.Request | logic.Album) -> dict:
    if isinstance(request, logic.Album):
        return {**{name: getattr(request, name) for name in ALBUM}, 'cover': bool(request.cover),
                'tracks': [dataclasses.asdict(track) for track in request.tracks]}
    return {name: getattr(request, name) for name in REQUEST}


def request_of(entry) -> logic.Request | logic.Album | None:
    """What an entry asked for, or None when it does not say that (a damaged file)."""
    try:
        if 'tracks' in entry:
            request = logic.Album(tracks=[logic.AlbumTrack(**track) for track in entry['tracks']],
                                  **{name: entry[name] for name in ALBUM})
            request.only = tuple(request.only)
            links = [track.url for track in request.tracks]
            fits = bool(links) and isinstance(request.name, str) and all(isinstance(n, int) for n in request.only)
        else:
            request = logic.Request(**{name: entry[name] for name in REQUEST if name in entry})
            request.done = tuple(request.done)
            links = [request.url]
            fits = (request.mode in ('audio', 'video') and request.quality in logic.VIDEO_QUALITY
                    and all(isinstance(song, str) for song in request.done)
                    and request.playlist in (None, logic.PLAYLIST_VIDEO, logic.PLAYLIST_ALL))
        web = all(isinstance(link, str) and link.lower().startswith(('http://', 'https://')) for link in links)
        return request if web and fits and request.audio_rule in logic.AUDIO_RULES else None
    except (TypeError, KeyError):
        return None


class UnfinishedFile:
    """The one file. The newest call wins, also over a write that is still on its way."""

    def __init__(self, folder: Path):
        self.path = Path(folder) / NAME
        self._lock = threading.Lock()
        self._newest = 0

    def read(self) -> list[dict]:
        try:
            found = json.loads(self.path.read_text('utf-8'))
        except (OSError, ValueError):
            return []
        return [entry for entry in found if request_of(entry) is not None] if isinstance(found, list) else []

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
        threading.Thread(target=run, name='save-settings unfinished downloads', daemon=True).start()

    def _write(self, entries: list[dict], number: int):
        with self._lock:
            if number != self._newest:
                return
            for tries_left in range(TRIES - 1, -1, -1):
                try:
                    self._put(entries)
                    return
                except PermissionError:     # Windows: an antivirus program is just looking at it
                    if not tries_left:
                        raise
                    time.sleep(0.05)

    def _put(self, entries: list[dict]):
        if not entries:
            self.path.unlink(missing_ok=True)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(entries, ensure_ascii=False), 'utf-8')
        os.replace(temp, self.path)
