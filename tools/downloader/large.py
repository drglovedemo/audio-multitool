"""A link that would download very many songs is asked about first (v.8.10.0): how many are they? No window code here.

Only links that can hold many are counted: YouTube playlists and channels, SoundCloud profiles and sets. A song or a video
starts at once, as does a link to another site (counting would read every one of those pages twice).
"""
from __future__ import annotations

import json
from urllib.parse import urlparse

from core import links, parallel, proc
from core.errors import Cancelled, MultitoolError, explain

from . import logic, texts
from .publish import Earlier

MOST = 200                      # more new songs than this are asked about
COUNT_TO = 1000                 # nobody needs the exact number beyond this: a large channel took minutes to count
NESTED_MOST = 150               # sets inside a profile that are looked into (they go on one command line)
_SITES = {'Youtube': 'youtube', 'Soundcloud': 'soundcloud'}     # yt-dlp's name for one song's page -> in its archive
_SOUNDCLOUD_PAGES = {'sets', 'tracks', 'albums', 'popular-tracks', 'likes', 'reposts', 'spotlight'}


class _Enough(Exception):
    """Counted far enough (stops yt-dlp)."""


def may_be(request: logic.Request) -> bool:
    """Can this link hold more than a song? Fast: only the link is looked at."""
    key = links.same(request.url)
    if key[0] == 'youtube':
        return bool(key[2]) and (not key[1] or request.playlist == logic.PLAYLIST_ALL)
    host = key[0]
    if host == 'youtube.com' or host.endswith('.youtube.com'):
        return True                                     # a channel: /@name, /channel/…
    if host != 'soundcloud.com' and not host.endswith('.soundcloud.com'):
        return False
    parts = [part for part in urlparse(request.url).path.split('/') if part]
    return len(parts) < 2 or parts[1].lower() in _SOUNDCLOUD_PAGES


def count(request: logic.Request, log=lambda line: None, cancel=None, guard=None) -> int:
    """How many songs this link would download now (those in the download history are not counted), or COUNT_TO + 1 for
    more than that. 0 when it cannot be read: the download then says why."""
    known = set()
    history = logic.archive_path(request.mode)
    if request.use_history and history.is_file():
        known = {line.strip() for line in history.read_text('utf-8', errors='replace').splitlines()}
        if guard is not None:                           # one that is only there in another format downloads again
            earlier, endings = Earlier(guard, audio=request.mode == 'audio'), logic.suffixes(request)
            known = {line for line in known if not earlier.only_other(line.rpartition(' ')[2], endings)}
    songs, nested = set(), [request.url]

    def stdout(line: str):
        try:
            entry = json.loads(line) if line.startswith('{') else {}
        except ValueError:
            return
        site = _SITES.get(entry.get('ie_key') or '')
        if site and entry.get('id'):
            if (name := f'{site} {entry["id"]}') not in known:
                songs.add(name)
            if len(songs) > COUNT_TO:
                raise _Enough
        elif entry.get('_type') == 'url' and str(entry.get('url') or '').startswith('http'):    # (a song has a url too)
            nested.append(entry['url'])

    for _level in range(2):                             # a profile, then the sets on it
        urls, nested[:] = nested[:NESTED_MOST], []
        if not urls or len(songs) > MOST:
            break
        try:
            proc.stream([*logic._ytdlp(), '--ignore-errors', '--flat-playlist', '--lazy-playlist',
                         *(['--yes-playlist'] if request.playlist == logic.PLAYLIST_ALL else []),
                         '--print', '%(.{_type,id,ie_key,url})j', '--', *urls], on_stdout=stdout,
                        on_stderr=lambda line: log(logic.hide_cookies(line)), cancel=cancel)
        except _Enough:
            break
    return len(songs)


def count_all(requests, log=lambda line: None, cancel=None, guard=None) -> list[int]:
    """``count`` for several links at once. Raises Cancelled."""
    def one(_number, request):
        try:
            return count(request, log, cancel, guard)
        except Cancelled:
            raise
        except (MultitoolError, OSError) as error:
            log(texts.COUNT_FAILED.format(url=request.url, reason=explain(error) or error))
            return 0
    found = parallel.run_all(one, requests, workers=parallel.download_workers(), cancel=cancel)
    if cancel is not None:
        cancel.check()
    return [number if isinstance(number, int) else 0 for number in found]
