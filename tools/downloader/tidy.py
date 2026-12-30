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
from dataclasses import dataclass, field
from pathlib import Path

from core import media, proc, safety, tags
from core.errors import MultitoolError, TagError
from core.tidynames import WIDE, clean_title, main_artist, plain, split_title, without_topic

ARTIST_LENGTH, TITLE_LENGTH = 80, 140       # characters in a file name (the same limits as yt-dlp's template in logic)


@dataclass
class Tidied:
    artist: str                                     # for the file name
    title: str
    changes: dict = field(default_factory=dict)     # tags to write
    renamed: bool = False                           # the file name changes too


def names(info: dict) -> Tidied:
    """What a song should be called, from yt-dlp's details about it (``logic.ITEM_PRINT``)."""
    def text(key):
        return str(info.get(key) or '').strip()
    given, channel, title = text('artist'), text('uploader') or text('channel'), text('title')
    split, rest = split_title(title, (given, channel, text('channel')))
    if given and split and plain(split) != plain(main_artist(split)) and plain(split) != plain(given):
        rest = title            # "Daft Punk feat. X - Song" by "Daft Punk": the guest would be lost
    artist = given or split or without_topic(channel)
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
    return prefix + (artist + tidied.title[:TITLE_LENGTH]).translate(WIDE) + suffix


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


def add_cover(path: Path, guard: safety.OutputGuard, log=lambda line: None):
    """Put the picture yt-dlp left beside a finished WAV into it (it cannot do that itself). A problem leaves the song as it is."""
    picture = path.with_suffix('.jpg')
    if not picture.is_file():
        return
    try:
        folder = guard.check(path.parent / 'cover')
        folder.mkdir()
        copy = guard.copy_in(path, folder)
        tags.write_tags(copy, guard, {}, cover=picture.read_bytes())
        if media.audio_fingerprint(copy) != media.audio_fingerprint(path):
            raise TagError('the sound changed')
        copy.replace(path)              # both are in the app's own temp folder
    except (MultitoolError, OSError, ValueError) as error:
        log(f'{path.name}: saved without its cover: {error}')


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
