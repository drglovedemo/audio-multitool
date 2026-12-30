"""Saving a DJ set as a folder that any DJ program or player can use (v.8.26.0). No window code here.

``DJ Sets/<name>`` gets numbered copies ("01 - 8A - 128 - Artist - Title.mp3"), so the order is right even where playlists are
not read; BPM, key and track number in the copies' tags; a playlist beside them that names only the files, so the folder can
be moved or put on a USB stick; and a track list to print. The songs themselves are only read. Everything goes through
``OutputGuard``; every copy is checked (``core.tagsave.edit_copy``) before it gets its place.

All copies are made and checked first. Then they are put in the new folder one after another, in the order of the set: some
older players play a folder in the order in which its files were written.
"""
from __future__ import annotations

import errno
import html
import shutil
import stat
import threading
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from core import media, parallel, playlist, safety, tagcopy, tags
from core.encode import run_ffmpeg
from core.errors import Cancelled, MultitoolError
from core.proc import exe
from core.safety import OutputGuard, safe_filename
from core.tagsave import edit_copy

from . import logic, setorder, tagging, texts

KIND = 'dj set'
# What the makers of DJ players name for their current ones: MP3, AAC, WAV, AIFF, FLAC, ALAC. Everything else can become an MP3.
PLAYER_FILES = {'.mp3', '.m4a', '.aac', '.wav', '.aif', '.aiff', '.flac'}
MP3_KBPS = 320
LONGEST_NAME = 120              # characters of a copy's name without its extension: long paths trouble some programs
SPARE = 50 * 1024 * 1024        # bytes that must stay free on the drive
FULL = {errno.ENOSPC, getattr(errno, 'EDQUOT', errno.ENOSPC)}


@dataclass(frozen=True)
class Item:
    """A song of the set and what becomes of it."""
    song: object                # setlist.SetSong
    number: int
    name: str                   # the copy's file name
    to_mp3: bool = False


@dataclass
class Plan:
    items: list[Item] = field(default_factory=list)
    missing: list = field(default_factory=list)         # songs whose files are gone: left out
    unusual: int = 0            # songs of a kind that DJ players may not open
    bytes: int = 0
    free: int | None = None     # on the output folder's drive; None: not known

    @property
    def fits(self) -> bool:
        return self.free is None or self.bytes + SPARE < self.free


def file_name(number: int, total: int, song, suffix: str) -> str:
    """"01 - 8A - 128 - Artist - Title.mp3"; what is not known is left out."""
    result = song.result
    parts = [f'{number:0{max(2, len(str(total)))}}', result.camelot, result.bpm_text(), song.artist, song.name]
    words = ' - '.join(' '.join(part.split()) for part in parts if part and part.strip())
    # (letters no file system takes would also be unreadable in the playlist)
    words = words.encode('utf-8', 'replace').decode('utf-8')
    return safe_filename(words[:LONGEST_NAME].rstrip(' .-') + suffix, f'{number:02}{suffix}')


def plan(songs, *, to_mp3: bool = False, root: Path | None = None) -> Plan:
    """What "Save set" would write for these songs, in their order. ``to_mp3``: also songs of an unusual kind play on DJ
    players. Reads only sizes."""
    result = Plan()
    here = []
    for song in songs:
        try:
            size = song.path.stat().st_size
        except OSError:
            result.missing.append(song)
            continue
        here.append((song, size))
    for number, (song, size) in enumerate(here, 1):
        suffix = song.path.suffix.lower()
        unusual = suffix not in PLAYER_FILES
        result.unusual += unusual
        convert = unusual and to_mp3
        if convert:
            size = int((song.seconds or 0) * MP3_KBPS * 125) or size
        result.bytes += size
        result.items.append(Item(song, number, file_name(number, len(here), song, '.mp3' if convert else suffix), convert))
    if root is not None:
        try:
            result.free = shutil.disk_usage(root).free
        except OSError:
            pass
    return result


@dataclass
class SavedSet:
    folder: Path
    files: list[tuple[object, Path]]                    # (song, its copy), in order
    notes: list[str]                                    # what went differently, a line per song
    failed: list[tuple[object, str]]                    # (song, why it is not in the folder)


def save(items: list[Item], name: str, guard: OutputGuard, *, key_style: str = tagging.NAME, cancel=None,
         progress=lambda done, total, name: None, workers: int | None = None) -> SavedSet:
    """Write the set. A song that cannot be saved is left out and named; Cancel before the folder is filled leaves nothing."""
    total, lock, ended = len(items), threading.Lock(), []

    def make(_index: int, item: Item) -> tuple[Path, str]:
        try:
            return _copy(item, total, work, guard, key_style, cancel)
        finally:
            with lock:
                ended.append(item.number)
                progress(len(ended), total, item.song.name)

    with guard.workspace(safety.DJ_SETS) as work:
        outcomes = parallel.run_all(make, items, workers=workers or parallel.file_workers(), cancel=cancel)
        if cancel is not None:
            cancel.check()
        ready, notes, failed = [], [], []
        for item, outcome in zip(items, outcomes):
            if isinstance(outcome, tuple):
                ready.append((item, outcome[0]))
                notes += [f'{item.name}: {outcome[1]}'] if outcome[1] else []
            elif isinstance(outcome, Cancelled) or getattr(outcome.__cause__, 'errno', None) in FULL:
                raise outcome                   # a full drive: half a set is no set
            else:
                failed.append((item.song, str(outcome)))
        if not ready:
            raise MultitoolError(texts.SETSAVE_NOTHING.format(reason=failed[0][1] if failed else '').strip())
        folder = guard.new_folder(safety.DJ_SETS, name.strip() or texts.SETSAVE_NAME.format(date=date.today().isoformat()))
        files, written = [], []
        try:
            for item, temp in ready:        # one after another: the order in which they stand in the folder
                if cancel is not None:
                    cancel.check()
                written.append(guard.finalize(temp, folder, item.name, source=item.song.path, kind=KIND, cancel=cancel))
                files.append((item.song, written[-1]))
                temp.unlink(missing_ok=True)        # a drive without hard links holds every song twice until here
            for data, name_, kind in ((_playlist(files), folder.name + '.m3u8', playlist.KIND),
                                      (track_list(folder.name, files), texts.SETSAVE_TRACK_LIST + '.html', KIND)):
                written.append(_write(guard, work, folder, name_, data.encode('utf-8', 'replace'), kind))
        except BaseException:
            _take_back(guard, folder, written)      # half a set is no set
            raise
    return SavedSet(folder, files, notes, failed)


def _take_back(guard: OutputGuard, folder: Path, written: list[Path]):
    """Delete what this save has just put into its own new folder, and the folder. Never a file it did not write."""
    for path in written:
        try:
            guard.delete_own(path)
        except (OSError, MultitoolError):
            pass
    try:
        folder.rmdir()                      # refuses when anything else is in it
    except OSError:
        pass


def _own_copy(source: Path, place: Path, guard: OutputGuard, cancel) -> Path:
    """A copy to work on. A read-only song gives a read-only copy, whose tags could not be written."""
    temp = guard.copy_in(source, place, cancel)
    temp.chmod(temp.stat().st_mode | stat.S_IWRITE)
    return temp


def _copy(item: Item, total: int, work: Path, guard: OutputGuard, key_style: str, cancel) -> tuple[Path, str]:
    """The finished copy of one song in a folder of its own inside ``work``, and what went differently."""
    place = work / f'song-{item.number}'
    place.mkdir()
    source = item.song.path
    lost: list[str] = []
    if item.to_mp3:
        temp = place / 'song.mp3'
        lost = _to_mp3(source, temp, cancel)
    else:
        temp = _own_copy(source, place, guard, cancel)
    result = item.song.result
    changes = {'track': f'{item.number}/{total}'}
    if result.bpm is not None:
        changes['bpm'] = result.bpm_text()
    if result.key:
        changes['key'] = tagging.key_text(result, key_style)
    note = texts.SETSAVE_AS_MP3 if item.to_mp3 else ''
    if temp.suffix.lower() not in tags.SUPPORTED_EXTENSIONS:
        return temp, texts.SETSAVE_NO_TAGS
    try:
        edit_copy(temp, changes, guard, source.name, cancel=cancel)
    except Cancelled:
        raise
    except MultitoolError as error:         # the song is worth more than its tags: an untouched copy instead
        if item.to_mp3:
            raise
        temp.unlink()
        return _own_copy(source, place, guard, cancel), texts.SETSAVE_TAGS_FAILED.format(reason=error)
    if lost:
        note = f'{note} {texts.SETSAVE_LOST.format(names=", ".join(lost))}'
    return temp, note


def _to_mp3(source: Path, target: Path, cancel) -> list[str]:
    """``source`` as an MP3 with its tags; returns what of them an MP3 cannot hold."""
    info = media.probe(source, cancel=cancel)
    if not media.audio_streams(info):
        raise MultitoolError(texts.NO_AUDIO)
    run_ffmpeg([exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-i', source, '-map', '0:a:0', '-vn', '-c:a', 'libmp3lame',
                '-b:a', f'{MP3_KBPS}k', '-ar', '44100', '-ac', '2', '-map_metadata', '-1', '-id3v2_version', '3', target], cancel=cancel)
    want, got = logic.song_length(source, cancel), logic.song_length(target, cancel)
    if want and abs(want - got) > max(1.0, 0.01 * want):
        raise MultitoolError(texts.SETSAVE_SHORT)
    return tagcopy.write(target, tagcopy.read(source, info), 'mp3', cancel)


def _write(guard: OutputGuard, work: Path, folder: Path, name: str, data: bytes, kind: str) -> Path:
    temp = work / f'file-{len(list(work.iterdir()))}'
    temp.write_bytes(data)
    return guard.finalize(temp, folder, name, kind=kind)


def _playlist(files) -> str:
    """File names only: the playlist finds its songs wherever the folder goes."""
    return playlist.text((Path(path.name), song.artist, song.name, song.seconds) for song, path in files)


def track_list(name: str, files) -> str:
    """A page to print: number, song, BPM, key, length and how each song goes into the next."""
    songs = [song for song, _path in files]
    steps = setorder.changes([song.result for song in songs])
    cell, rows = html.escape, []
    for number, song in enumerate(songs, 1):
        result = song.result
        key = ' '.join(filter(None, (result.camelot, logic.short_key(result.key)))) + (' ?' if song.unsure_key else '')
        minutes, seconds = divmod(round(song.seconds or 0), 60)
        step = steps[number - 1] if number <= len(steps) else None
        into = f'{texts.CHANGE_WORDS[step.fit]}: {step.reason()}' if step else ''
        rows.append('<tr>' + ''.join(f'<td>{cell(value)}</td>' for value in (
            str(number), song.name, song.artist, result.bpm_text(), key, f'{minutes}:{seconds:02}' if song.seconds else '', into)) + '</tr>')
    head = ''.join(f'<th>{cell(word)}</th>' for word in texts.SETSAVE_COLUMNS)
    return f'''<!DOCTYPE html>
<html lang="{texts.SETSAVE_LANG}"><head><meta charset="utf-8"><title>{cell(name)}</title><style>
body {{ font: 11pt "Segoe UI", "Helvetica Neue", sans-serif; color: #111; background: #fff; margin: 2em; }}
h1 {{ font-size: 16pt; margin: 0 0 .8em; }}
table {{ border-collapse: collapse; width: 100%; }}
th {{ text-align: left; border-bottom: 2px solid #111; }}
td {{ border-bottom: 1px solid #bbb; vertical-align: top; }}
th, td {{ padding: .35em .8em .35em 0; }}
td:nth-child(1), td:nth-child(4), td:nth-child(6), th:nth-child(1), th:nth-child(4), th:nth-child(6) {{ text-align: right; white-space: nowrap; }}
td:nth-child(2) {{ font-weight: 600; }}
td:nth-child(5) {{ white-space: nowrap; }}
tr {{ page-break-inside: avoid; }}
@media print {{ body {{ margin: 0; font-size: 9.5pt; }} }}
</style></head><body><h1>{cell(name)}</h1><table><thead><tr>{head}</tr></thead><tbody>
{chr(10).join(rows)}
</tbody></table></body></html>
'''
