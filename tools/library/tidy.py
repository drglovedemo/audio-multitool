"""Tidy names… (v.8.10.0): better titles and artists for songs that were downloaded or never had tags. No window code here,
and nothing is written: ``propose`` only says what a song could be called, the page makes it an ordinary unsaved edit.

The rules shared with Download are in ``core/tidynames.py``. Here the owner looks at every change before it is made, so
two more things are proposed: names read from the file's name, and an artist taken out of a title although the Artist tag
says somebody else (a label, a radio station). That second one is a guess: ``Proposal.sure`` is False, and its tick is off.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from core import tags
from core.errors import TagError
from core.tidynames import WIDE, clean_title, main_artist, plain, without_topic

from . import logic

TEXT_FIELDS = ('title', 'artist', 'album', 'album_artist', 'genre', 'comment')      # where find and replace works
_DASH = re.compile(r'\s+[-–—]\s+')
_BRACKETS = re.compile(r'\([^()]*\)|\[[^\[\]]*\]')
_FROM_WIDE = {ord(wide): chr(plain_one) for plain_one, wide in WIDE.items()}
_YOUTUBE_ID = re.compile(r'\s*\[([\w-]{11})\]$')                # yt-dlp's own names end like this
_DISC_TRACK = re.compile(r'(\d)-(\d\d)[\s._-]+(?=\S)')         # "1-05 Song"
# "05 Song", "5 - Song", "5. Song", "5_Song"; never "99 Problems", "7 rings", "2-Step", "24-7", "3.14" or "311 - Down"
_TRACK = re.compile(r'(0\d)[\s._)–—-]+(?=[^\s\d])|(\d{1,2}|0\d\d)(?:\s*[-–—]\s+|[.)]\s+|_+)(?=\S)')
_NOBODY = {'unknown', 'unknown artist', 'artista desconocido', 'desconocido', 'various artists', 'varios artistas', 'na'}
_VERSION = re.compile(                                          # "Song - 2011 Remaster" names a version, not an artist
    r'(?:live|en vivo|acoustic|ac[uú]stic[oa]|unplugged|instrumental|demo|karaoke|bonus track|remaster(?:ed|izado)?)'
    r'(?:\s+(?:at|in|from|on|en|desde|version|versi[oó]n|\d{4})\b.*)?'
    r'|.*\b(?:remix|mix|edit|version|versi[oó]n|remaster(?:ed)?)(?:\s+\d{4})?', re.I)
_PART = re.compile(r'(?:part|parte|pt|cd|disc|disco|track|pista|vol|volume|volumen|chapter|cap[ií]tulo|episode|ep|side)'
                   r'?\.?\s*\d+', re.I)                         # "Part 1 - Intro"
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_STAY_CAPITAL = {'DJ', 'MC', 'TV', 'USA', 'UK', 'EP', 'LP', 'II', 'III', 'IV', 'VI', 'VII', 'VIII', 'IX', 'XI', 'XII'}
_STAY_SMALL = {'feat', 'ft', 'vs'}


@dataclass(frozen=True)
class Options:
    extras: bool = True             # "(Official Video)", "[HD]", "VEVO", "- Topic", double spaces
    split: bool = True              # "Artist - Title" in the title
    fill: bool = True               # empty tags from the file's name
    capitals: bool = False          # NAMES IN CAPITALS or in small letters
    album_artist: bool = False      # an empty Album artist gets the Artist
    number: bool = False            # 1, 2, 3… per album and disc (``number_albums``) …
    totals: bool = False            # … as 3/12
    find: str = ''
    replace: str = ''
    where: tuple[str, ...] = ('title',)


@dataclass
class Proposal:
    changes: dict[str, str] = field(default_factory=dict)       # only the fields that would change
    sure: bool = True               # False: a guess, so its tick starts off


def halves(name: str) -> tuple[str, str]:
    """("Artist", "Title") from "Artist - Title", split at the first dash with spaces around it; ('', name) without one."""
    parts = _DASH.split(name.strip(), maxsplit=1)
    return (parts[0].strip(), parts[1].strip()) if len(parts) == 2 and all(p.strip() for p in parts) else ('', name)


def from_file_name(stem: str) -> dict[str, str]:
    """What a file's name says: its disc, track, artist and title (only those it really says; the title always)."""
    name = stem.strip()
    if '_' in name and ' ' not in name:
        name = name.replace('_', ' ').strip()
    if not any(unicodedata.east_asian_width(c) == 'W' for c in name):       # in Japanese or Chinese they belong there
        name = name.translate(_FROM_WIDE)
    found = _YOUTUBE_ID.search(name)
    if found and re.search(r'[A-Z]', found[1]) and re.search(r'[a-z]', found[1]) and re.search(r'[\d_-]', found[1]):
        name = name[:found.start()] or name
    said = {}
    if number := _DISC_TRACK.match(name):
        said['disc'], said['track'] = number[1], str(int(number[2]))
    elif number := _TRACK.match(name):
        said['track'] = str(int(number[1] or number[2]))
    if number:
        name = name[number.end():]
    artist, title = halves(name)
    if artist and _may_be_artist(artist, title):
        if artist.casefold() not in _NOBODY:
            said['artist'] = artist
        name = title
        if not number and (number := re.match(r'(0\d)[\s.–—-]+(?=[^\s\d])', title)):       # "Bonobo - 02 Break Apart"
            said['track'], name = str(int(number[1])), title[number.end():]
    said['title'] = name
    return said


def _may_be_artist(left: str, right: str) -> bool:
    return not _PART.fullmatch(left) and not _VERSION.fullmatch(_BRACKETS.sub('', right).strip())


def _same_artist(left: str, artist: str) -> bool:
    known = {plain(part) for part in (artist, *re.split(r'\s*[,;]\s*', artist))} - {''}
    return plain(left) in known or plain(main_artist(left)) in known


def _split(title: str, artist: str) -> tuple[str, str, bool]:
    """(artist, title, sure) with the artist taken out of the title."""
    left, right = halves(title)
    if not left:
        return artist, title, True
    if artist and _same_artist(left, artist):
        guest = plain(main_artist(left)) != plain(left) and plain(artist) == plain(main_artist(left))
        better = guest or plain(left) == plain(artist) and ' ' in left and ' ' not in artist.strip()    # "DaftPunkVEVO"
        return left if better else artist, right, True
    if not _may_be_artist(left, right):
        return artist, title, True
    return left, right, not artist


def _without_channel(artist: str) -> str:
    return re.sub(r'(?<=\w)\s*VEVO$', '', without_topic(artist))


def capitals(text: str) -> str:
    """"DAFT PUNK" and "daft punk" become "Daft Punk". A text with both kinds of letters was written that way on purpose;
    so was a short word in capitals ("ABBA", "MGMT")."""
    words = _WORD.findall(text)
    if text.isupper():
        if len(words) == 1 and len(words[0]) < 6:
            return text
    elif not text.islower():
        return text
    shouted = text.isupper()

    def word(match):
        found = match[0]
        if shouted and found in _STAY_CAPITAL:
            return found
        return found.lower() if match.start() and found.lower() in _STAY_SMALL else found[0].upper() + found[1:].lower()
    return _WORD.sub(word, text)


def propose(fields: dict[str, str], stem: str, options: Options) -> Proposal:
    """What this song's tags could be. ``fields``: its tags now; ``stem``: its file's name without the extension."""
    new = dict(fields)
    get = lambda key: (new.get(key) or '').strip()
    if options.fill:
        said = from_file_name(stem)
        if not get('title'):
            artist, title = said.get('artist', ''), said['title']
            if artist and get('artist') and not _same_artist(artist, get('artist')):
                title = f'{artist} - {title}'                       # somebody else than the tag says: leave it to the eye
            new['title'] = title
            if not get('artist'):
                new['artist'] = artist
        elif not get('artist') and plain(clean_title(said['title'])) == plain(clean_title(get('title'))):
            new['artist'] = said.get('artist', '')
        for key in ('track', 'disc'):
            if not get(key) and key in said:
                new[key] = said[key]
    if options.extras:
        new['title'], new['artist'] = clean_title(get('title')), _without_channel(get('artist'))
        for key in ('title', 'artist', 'album', 'album_artist'):
            new[key] = re.sub(r'\s{2,}', ' ', get(key))
    sure = True
    if options.split:
        artist, title, sure = _split(get('title'), get('artist'))
        if title != get('title'):
            new['artist'], new['title'] = artist, title
    if options.find:
        wanted = re.compile(re.escape(options.find), re.I)
        for key in options.where:
            changed = wanted.sub(lambda _match: options.replace, new.get(key) or '')
            if changed.strip() or key != 'title':                   # a song never ends up without a title
                new[key] = changed
    if options.capitals:
        for key in ('title', 'artist', 'album', 'album_artist'):
            new[key] = capitals(new.get(key) or '')
    if options.album_artist and not get('album_artist'):
        new['album_artist'] = get('artist')
    return Proposal({key: value for key, value in new.items() if value != (fields.get(key) or '')}, sure)


def number_albums(songs: list[tuple[logic.Track, Proposal]], totals: bool) -> None:
    """Add track numbers to the proposals: every album (album artist, album, disc) 1, 2, 3… in the order given, with the
    number of its songs behind them (``totals``) or the total they have. Songs without an album are left alone. Albums are
    told apart by the album artist they have now, so a compilation whose songs only now get one stays together."""
    albums: dict[tuple, list[tuple[logic.Track, Proposal]]] = {}
    for track, proposal in songs:
        artist, album, _disc = logic.album_key(track)
        if album.strip():
            disc = logic.disc_number({**track.current, **proposal.changes})
            albums.setdefault((artist.strip(), album.strip(), disc), []).append((track, proposal))
    for album in albums.values():
        for number, (track, proposal) in enumerate(album, 1):
            now = track.current.get('track') or ''
            wanted = (number, len(album) if totals else logic.track_total(now))
            try:
                same = tuple(tags.split_number(now)) == wanted          # "01/12" is 1/12
            except TagError:
                same = False
            proposal.changes.pop('track', None)
            if not same:
                proposal.changes['track'] = tags.join_number(*wanted)
