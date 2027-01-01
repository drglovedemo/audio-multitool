"""The links that were not finished, kept in a small file, so closing the app or a crash does not lose them (v.8.10.0).
No window code here.

The file sits beside settings.json and only holds what was asked for: links, choices, and which songs are done. It is
written on a helper thread and removed when nothing is unfinished. The page offers them at the next start; they never
start by themselves. A chosen album cover is not kept (it can be large); ``cover`` says there was one.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path

from core import smallfile

from . import logic

NAME = 'unfinished-downloads.json'


# What an entry holds of a request: what the page asks for (never a folder or a name for the files).
REQUEST = ('url', 'mode', 'audio_rule', 'playlist', 'use_history', 'new_copy', 'done', 'tidy', 'quality', 'playlist_file',
           'audio_quality', 'video_format')
ALBUM = ('name', 'audio_rule', 'tidy', 'only', 'audio_quality')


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
                                  **{name: entry[name] for name in ALBUM if name in entry})
            request.only = tuple(request.only)
            links = [track.url for track in request.tracks]
            fits = bool(links) and isinstance(request.name, str) and all(isinstance(n, int) for n in request.only)
        else:
            request = logic.Request(**{name: entry[name] for name in REQUEST if name in entry})
            request.done = tuple(request.done)
            links = [request.url]
            fits = (request.mode in ('audio', 'video') and request.quality in logic.VIDEO_QUALITY
                    and request.video_format in logic.VIDEO_FORMATS
                    and all(isinstance(song, str) for song in request.done)
                    and request.playlist in (None, logic.PLAYLIST_VIDEO, logic.PLAYLIST_ALL))
        web = all(isinstance(link, str) and link.lower().startswith(('http://', 'https://')) for link in links)
        fits = fits and request.audio_rule in logic.AUDIO_RULES and request.audio_quality in logic.MP3_QUALITY
        return request if web and fits else None
    except (TypeError, KeyError):
        return None


class UnfinishedFile(smallfile.ListFile):
    """The one file."""

    def __init__(self, folder: Path):
        super().__init__(Path(folder) / NAME, lambda entry: request_of(entry) is not None, 'save-settings unfinished downloads')
