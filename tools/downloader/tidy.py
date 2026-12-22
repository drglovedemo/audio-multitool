"""Tidy names and covers (v.8.10.0): small corrections to a song that was just downloaded, before it is saved.

Video sites name a song for their viewers: channel "DaftPunkVEVO", title "Daft Punk - One More Time (Official Video)", a
16:9 picture, the day it was uploaded. Only what is certain is corrected:
  * the artist comes out of the title only when the channel (or the site's own artist) has that name;
  * only brackets that hold nothing but words such as "Official Video", "Lyrics" or "HD" go: remix, live, feat. and
    remaster always stay;
  * a release date the site knows replaces the upload date;
  * a 16:9 picture of a YouTube music video is cropped to its middle square, as YouTube Music shows it.
The changes are made on a copy and checked; the sound is never touched. If anything is odd, the song stays as it came.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from core import media, proc, safety, tags
from core.errors import MultitoolError, TagError

ARTIST_LENGTH, TITLE_LENGTH = 80, 140       # characters in a file name (the same limits as yt-dlp's template in logic)

_NOISE = {'official', 'oficial', 'officiel', 'music', 'musical', 'video', 'videoclip', 'clip', 'audio', 'lyric', 'lyrics',
          'letra', 'visualizer', 'visualiser', 'hd', 'hq', 'uhd', '4k', '1080p', '720p', 'mv', 'm/v', 'with', 'con', 'in'}
_NOISE_SURE = _NOISE - {'official', 'oficial', 'officiel', 'music', 'musical', 'clip', 'with', 'con', 'in'}   # one must be there
_BRACKETS = re.compile(r'\s*(?:\(([^()\[\]]*)\)|\[([^()\[\]]*)\])')
_DASH = re.compile(r'\s+[-–—]\s+')
_SEVERAL = re.compile(r'\s*(?:,|&|\+|\b(?:x|feat|ft|featuring|and|y)\b\.?)\s*', re.I)
_CHANNEL_WORDS = re.compile(r'(?:vevo|official|oficial|topic|music|tv|channel)+$')
# What yt-dlp writes for characters Windows does not allow in a name; the same here, so names look alike.
_WIDE = str.maketrans({'"': '＂', '*': '＊', ':': '：', '<': '＜', '>': '＞', '?': '？', '|': '｜', '/': '⧸', '\\': '⧹'})


@dataclass
class Tidied:
    artist: str                                     # for the file name
    title: str
    changes: dict = field(default_factory=dict)     # tags to write
    renamed: bool = False                           # the file name changes too


def _plain(name: str) -> str:
    """A name reduced to its letters and digits, for comparing: "DaftPunkVEVO", "Daft Punk - Topic" -> "daftpunk"."""
    letters = unicodedata.normalize('NFKD', name).casefold()
    letters = ''.join(c for c in letters if c.isalnum())
    return _CHANNEL_WORDS.sub('', letters) or letters


def clean_title(title: str) -> str:
    """The title without brackets that only advertise: "(Official Video)", "[HD]", "(Lyrics)". A bracket with any other
    word in it stays whole: "(4K Remaster)", "(Official Remix)", "(Live)"."""
    def keep(match):
        words = [w.casefold() for w in re.split(r'[\s\-]+', match[1] or match[2] or '') if w]
        noise = words and all(w in _NOISE for w in words) and any(w in _NOISE_SURE for w in words)
        return '' if noise else match[0]
    return re.sub(r'\s{2,}', ' ', _BRACKETS.sub(keep, title)).strip() or title


def split_title(title: str, names) -> tuple[str, str]:
    """("Daft Punk", "One More Time") from "Daft Punk - One More Time" when one of ``names`` (the site's artist, the
    channel) is that artist, or the first of several ("Daft Punk feat. X"); else ('', title): a "Part 1 - Intro" stays whole."""
    parts = _DASH.split(title, maxsplit=1)
    if len(parts) != 2 or not all(part.strip() for part in parts):
        return '', title
    known = {_plain(part) for name in names if name for part in (name, *name.split(', '))} - {''}
    artist = parts[0].strip()
    if _plain(artist) in known or _plain(_SEVERAL.split(artist)[0]) in known:     # the first of several is enough
        return artist, parts[1].strip()
    return '', title


def names(info: dict) -> Tidied:
    """What a song should be called, from yt-dlp's details about it (``logic.ITEM_PRINT``)."""
    def text(key):
        return str(info.get(key) or '').strip()
    given, channel, title = text('artist'), text('uploader') or text('channel'), text('title')
    split, rest = split_title(title, (given, channel, text('channel')))
    if given and split and _plain(split) != _plain(_SEVERAL.split(split)[0]) and _plain(split) != _plain(given):
        rest = title            # "Daft Punk feat. X - Song" by "Daft Punk": the guest would be lost
    artist = given or split or re.sub(r'\s+-\s+Topic$', '', channel)
    tidied = Tidied(artist, clean_title(rest))
    tidied.renamed = (artist, tidied.title) != (given or channel, title)
    if artist != (given or channel):
        tidied.changes['artist'] = artist
    if not text('track') and tidied.title != title:         # with "track" the site named the song itself
        tidied.changes['title'] = tidied.title
    date = text('release_date')
    if re.fullmatch(r'\d{8}', date):
        tidied.changes['date'] = f'{date[:4]}-{date[4:6]}-{date[6:]}'
    elif re.fullmatch(r'\d{4}', text('release_year')):
        tidied.changes['date'] = text('release_year')
    return tidied


def file_name(tidied: Tidied, prefix: str, suffix: str) -> str:
    artist = f'{tidied.artist[:ARTIST_LENGTH]} - ' if tidied.artist else ''
    return prefix + (artist + tidied.title[:TITLE_LENGTH]).translate(_WIDE) + suffix


def is_music_video(info: dict) -> bool:
    return (str(info.get('extractor_key') or '').startswith('Youtube')
            and (bool(info.get('track')) or 'Music' in (info.get('categories') or [])))


def square_cover(data: bytes, folder: Path, cancel=None) -> bytes | None:
    """The middle square of a 16:9 picture as JPEG, or None when the picture has another shape."""
    source, output = folder / 'cover-in', folder / 'cover.jpg'
    source.write_bytes(data)
    stream = next(iter(media.probe(source, cancel=cancel).get('streams') or []), {})
    width, height = stream.get('width') or 0, stream.get('height') or 0
    if not height or abs(width / height - 16 / 9) > 0.02:
        return None
    proc.run([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-y', '-i', str(source), '-vf',
              f'crop={height}:{height}', '-frames:v', '1', '-q:v', '2', '-f', 'mjpeg', str(output)], cancel=cancel)
    return output.read_bytes()


def tidy_song(path: Path, info: dict, guard: safety.OutputGuard, *, prefix: str = '', cover: bool = True,
              log=lambda line: None) -> Path:
    """Tidy a finished song in the temp folder. Returns the file to save: a corrected copy under its new name, or
    ``path`` when nothing is to be changed or a step failed (a song is never lost over its looks)."""
    if not info.get('title'):
        return path
    tidied = names(info)
    cover = cover and is_music_video(info)
    target = path.with_name(safety.safe_filename(file_name(tidied, prefix, path.suffix))) if tidied.renamed else path
    try:
        if not (cover or tidied.changes):
            return path.rename(target)
        folder = guard.check(path.parent / 'tidy')
        folder.mkdir()
        copy = guard.copy_in(path, folder)
        found = tags.read_cover(copy) if cover else None
        picture = square_cover(found[0], folder) if found else None
        if tidied.changes or picture:
            before = tags.read_tags(copy)
            after = tags.write_tags(copy, guard, tidied.changes, cover=picture or tags.KEEP)
            wrong = tags.same_fields(tags.expected_fields(before.fields, tidied.changes, False, before.can_explicit),
                                     after.fields)
            if wrong or bool(after.cover_count) != bool(before.cover_count):
                raise TagError('; '.join(wrong) or 'the cover is missing')
            if media.audio_fingerprint(copy) != media.audio_fingerprint(path):
                raise TagError('the sound changed')
        return copy.replace(target)     # both are in the app's own temp folder
    except (MultitoolError, OSError, ValueError) as error:
        log(f'{path.name}: names and cover left as the site gave them: {error}')
        return path
