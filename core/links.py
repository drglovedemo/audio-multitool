"""Finding web links in text the owner pasted or dropped (v.8.10.0). No window code here.

Links come out of chats, notes and web pages with things around them: "(https://…)", "[song](https://…)", "Link:https://…",
quotes, a comma or full stop behind them, or without "https://" ("youtu.be/…"). ``find`` takes all of those.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse

# Sites whose links are taken without "https://" in front (others need "www.").
_KNOWN = (r'(?:[\w-]+\.)*(?:youtube\.com|youtu\.be|soundcloud\.com|bandcamp\.com|vimeo\.com|mixcloud\.com|'
          r'dailymotion\.com|twitch\.tv)/')
_START = re.compile(rf'https?://|(?<![\w.@/-])(?:www\.[\w-]+\.|{_KNOWN})', re.I)
# A link ends at white space, quotes or <>, in front of "](" (Markdown), or at a comma before the next link.
_END = re.compile(r'[\s<>"`“”„«»‘’]|\]\(|[,;|](?=https?://|www\.)', re.I)
_PAIRS = {')': '(', ']': '[', '}': '{'}
_YOUTUBE = re.compile(r'(?:.+\.)?(?:youtube\.com|youtu\.be|youtube-nocookie\.com)')


@dataclass
class Found:
    urls: list[str] = field(default_factory=list)       # in order, each once (``same``)
    others: list[str] = field(default_factory=list)     # the lines without a link


def find(text: str) -> Found:
    found, seen = Found(), set()
    for line in (text or '').splitlines():
        links = _in_line(line)
        if not links and line.strip():
            found.others.append(line.strip())
        for link in links:
            if same(link) not in seen:
                seen.add(same(link))
                found.urls.append(link)
    return found


def _in_line(line: str) -> list[str]:
    links, position = [], 0
    while start := _START.search(line, position):
        end = _END.search(line, start.end())
        position = end.start() if end else len(line)
        link = _without_what_follows(line[start.start():position])
        if not link.lower().startswith('http'):
            link = f'https://{link}'
        if _parsed(link).netloc.strip('.'):
            links.append(link)
    return links


def _without_what_follows(link: str) -> str:
    """Without the punctuation behind a link; a closing bracket stays when the link itself opened it."""
    while link:
        last = link[-1]
        if last in '.,;:!?…*\'' or last in _PAIRS and link.count(last) > link.count(_PAIRS[last]):
            link = link[:-1]
        else:
            break
    return link


def _parsed(link: str):
    try:
        return urlparse(link)
    except ValueError:                      # "https://[": not an address
        return urlparse('')


def same(link: str) -> tuple:
    """Links to the same thing have the same key: youtu.be/X, watch?v=X and music.youtube.com/watch?v=X are one video (a
    video inside a playlist is another thing than the video alone). Other sites: only what surely says nothing about the
    song is left out (http or https, a slash at the end, where the link was shared)."""
    parsed = _parsed(link)
    host = (parsed.hostname or '').removeprefix('www.')
    if _YOUTUBE.fullmatch(host):
        query = parse_qs(parsed.query)
        parts = [part for part in parsed.path.split('/') if part]
        video = (query.get('v') or [''])[0]
        if not video and host.endswith('youtu.be'):
            video = parts[0] if parts else ''
        elif not video and len(parts) > 1 and parts[0] in ('shorts', 'live', 'embed', 'v'):
            video = parts[1]
        playlist = (query.get('list') or [''])[0]
        if video or playlist:
            return 'youtube', video, playlist
    query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
             if not key.lower().startswith('utm_') and not (key == 'si' and host.endswith('soundcloud.com'))]
    return host, parsed.path.rstrip('/'), urlencode(query), parsed.fragment
