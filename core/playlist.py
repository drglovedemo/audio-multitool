"""Playlist files (.m3u8, .m3u): reading the songs out of one, and saving a list of songs as one (v.8.10.0). No Qt; used
by the Player and meant for any page with a list of songs.

An M3U file is one song per line; lines starting with ``#`` are notes. The paths are full, or relative to the playlist's
own folder. ``.m3u8`` is UTF-8; an old ``.m3u`` may be in the computer's old letter set, so the encoding is tried out.

A playlist can come from anywhere, so nothing on the internet is ever looked up: web addresses are counted and left out,
and so are network folders on a server outside the home network (Windows would send it the sign-in name).
"""
from __future__ import annotations

import ipaddress
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote_to_bytes

from . import texts
from .errors import MultitoolError
from .safety import PLAYLISTS, OutputGuard, safe_filename

SUFFIXES = {'.m3u8', '.m3u'}
KIND = 'playlist'                       # in the output folder's list of files made by the app
MOST_BYTES = 20 * 1024 * 1024           # over 100,000 songs; anything larger is not a playlist
_ADDRESS = re.compile(r'[a-z][a-z0-9+.-]+:(//|\?)', re.IGNORECASE)      # http://, rtsp://, magnet:? …; not C:\


@dataclass
class Found:
    """What a playlist holds: the songs that are there, in its order, and how many were left out."""
    files: list = field(default_factory=list)
    missing: int = 0
    web: int = 0

    def notes(self, name: str) -> list[str]:
        """What was left out, in words."""
        left_out = [words.format(name=name, count=count) for words, count in
                    ((texts.PLAYLIST_MISSING, self.missing), (texts.PLAYLIST_WEB, self.web)) if count]
        return left_out or ([] if self.files else [texts.PLAYLIST_EMPTY.format(name=name)])


def is_playlist(path) -> bool:
    return Path(path).suffix.lower() in SUFFIXES


def read(path, cancel=None) -> Found:
    """The songs in the playlist ``path``. MultitoolError when it cannot be read as one."""
    path = Path(path).absolute()
    try:
        with open(path, 'rb') as file:
            data = file.read(MOST_BYTES + 1)
    except FileNotFoundError:
        raise MultitoolError(texts.MEDIA_NOT_FOUND.format(name=path.name)) from None
    except OSError as error:
        raise MultitoolError(texts.PLAYLIST_UNREADABLE.format(name=path.name)) from error
    text = _decoded(data) if len(data) <= MOST_BYTES else '\0'
    if '\0' in text:
        raise MultitoolError(texts.PLAYLIST_NOT_ONE.format(name=path.name))
    found = Found()
    for line in text.splitlines():
        if cancel is not None:
            cancel.check()
        line = line.strip()
        if not line or line.upper().startswith('#EXT'):
            continue
        entry = _local(line)
        song = _file(path.parent, entry) if entry is not None else None
        if song is not None:
            found.files.append(song)
        elif line.startswith('#'):              # a note (a song may be called "#1 Hit.mp3", so it was looked for)
            continue
        elif entry is None:
            found.web += 1
        else:
            found.missing += 1
    return found


def _decoded(data: bytes) -> str:
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16', 'replace')
    for encoding in ('utf-8-sig', 'mbcs' if sys.platform == 'win32' else 'cp1252', 'cp1252'):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode('latin-1')


def _local(line: str) -> str | None:
    """The line as a path on this computer or the home network, or None for an address that is not."""
    if line[:7].lower() == 'file://':
        line = os.fsdecode(unquote_to_bytes(line[7:]))
        if line[:10].lower() == 'localhost/':
            line = line[9:]
        if re.match(r'/[a-zA-Z]:', line):       # file:///C:/Music
            line = line[1:]
        elif not line.startswith('/'):          # file://server/folder
            line = '//' + line
    elif _ADDRESS.match(line):
        return None
    if os.sep == '/':
        return line.replace('\\', '/')
    line = line.replace('/', '\\')
    if line.startswith('\\\\?\\'):
        line = '\\\\' + line[8:] if line[4:8].upper() == 'UNC\\' else line[4:]
    if line.startswith('\\\\') and not _at_home(line[2:].split('\\')[0]):
        return None
    return line


def _at_home(server: str) -> bool:
    """Is this server on the home network: a plain computer name, name.local, or a private number?"""
    try:
        return ipaddress.ip_address(server).is_private
    except ValueError:
        name = server.lower().removesuffix('.local')
        return bool(name) and not set(name) & set('.@:?')


def _file(folder: Path, entry: str) -> Path | None:
    """The file an entry means, if it is there. Names written on a Mac may spell accents in two parts, and some programs
    write %20 for a space."""
    tried = set()
    for text in (entry, unicodedata.normalize('NFC', entry), unicodedata.normalize('NFD', entry),
                 os.fsdecode(unquote_to_bytes(entry.encode('utf-8', 'surrogatepass')))):
        if text in tried or (text is not entry and os.sep == '\\' and _local(text) is None):
            continue
        tried.add(text)
        try:
            path = Path(os.path.normpath(folder / text))
            if path.is_file() and not is_playlist(path):
                return path
        except (OSError, ValueError):
            continue
    return None


def text(songs) -> str:
    """The playlist file's text for ``songs``: (path, artist, title, seconds or None) each."""
    lines = ['#EXTM3U']
    for path, artist, title, seconds in songs:
        name = ' '.join(' - '.join(part for part in (artist, title) if part).split())
        lines.append(f'#EXTINF:{round(seconds) if seconds else -1},{name}')
        lines.append(_written(Path(path)))
    return '\n'.join(lines) + '\n'


def _written(path: Path) -> str:
    """A full path; one that does not fit on a line of plain text (a line break in a name) as a file:// address."""
    line = str(path)
    try:
        line.encode('utf-8')
    except UnicodeEncodeError:
        return path.as_uri()
    return line if len(line.splitlines()) == 1 and line == line.strip() else path.as_uri()


def save(guard: OutputGuard, name: str, songs) -> Path:
    """Save the songs as ``name``.m3u8 in the output folder's "Playlists" folder, never over another file."""
    name = name.strip()
    if is_playlist(name):
        name = name[:-len(Path(name).suffix)]
    name = safe_filename(name, texts.PLAYLIST_NAME) + '.m3u8'
    with guard.workspace(PLAYLISTS) as temp:
        made = temp / 'playlist.m3u8'
        made.write_bytes(text(songs).encode('utf-8', 'replace'))
        return guard.finalize(made, guard.folder(PLAYLISTS), name, kind=KIND)
