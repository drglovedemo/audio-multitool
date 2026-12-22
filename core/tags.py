"""Reading and writing tags with mutagen. Only the tag section changes; audio data is never touched.

One field table covers every format:
  ID3     MP3, WAV, AIFF, AAC (ADTS)
  MP4     M4A / MP4 / M4B (iTunes atoms)
  Vorbis  FLAC, Ogg Vorbis, Opus
  ASF     WMA
  APE     WavPack

Writing is only allowed on files inside the output folder (``guard.check``):
callers copy the source into a workspace first, then edit the copy.
"""
from __future__ import annotations

import base64
import functools
import io
import math
import os
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

import mutagen
from mutagen import aac, aiff, apev2, asf, flac, id3, mp3, mp4, oggflac, oggopus, oggvorbis, wave, wavpack
from mutagen._util import resize_bytes
from mutagen._vorbis import is_valid_key
from mutagen.ogg import OggPage

from . import media, soundbytes, texts
from .errors import MultitoolError, TagError, file_problem
from .safety import OutputGuard
from .soundbytes import AIFF_TEXT, iff_chunks

FIELDS = [
    ('title', 'Title'), ('artist', 'Artist'), ('album', 'Album'), ('album_artist', 'Album Artist'),
    ('track', 'Track'), ('disc', 'Disc'), ('date', 'Year'), ('genre', 'Genre'), ('comment', 'Comment'),
    ('bpm', 'BPM'), ('key', 'Key'), ('explicit', 'Explicit'),
]
FIELD_KEYS = [key for key, _ in FIELDS]
LABELS = dict(FIELDS)
EXPLICIT_VALUES = ('', 'Explicit', 'Clean')
SUPPORTED_EXTENSIONS = ('.mp3', '.m4a', '.m4b', '.mp4', '.aac', '.flac', '.ogg', '.oga', '.opus',
                        '.wav', '.aif', '.aiff', '.wma', '.wv')


class _Keep:
    """A single marker object; copies (e.g. of a track handed to a background job) stay the same object."""
    def __repr__(self):
        return 'KEEP'

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    def __reduce__(self):
        return 'KEEP'


KEEP = _Keep()   # "leave the cover art as it is"


class FrontCover(bytes):
    """A new cover that takes the place of the old one only: a back cover, booklet pages and every other picture of the
    song stay (v.8.10.0). Plain bytes replace all pictures. Copies (a track handed to a job) stay the same object."""
    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

# ---------- format tables ----------

ID3_FRAMES = {'title': 'TIT2', 'artist': 'TPE1', 'album': 'TALB', 'album_artist': 'TPE2',
              'track': 'TRCK', 'disc': 'TPOS', 'date': 'TDRC', 'genre': 'TCON', 'bpm': 'TBPM', 'key': 'TKEY'}
# Where other programs (and FFmpeg, converting from FLAC) put these two when the proper frame is missing: read, never written.
ID3_TEXT_NAMES = {'bpm': ('BPM', 'TBPM'), 'key': ('INITIALKEY', 'TKEY')}
ADVISORY = 'ITUNESADVISORY'   # iTunes' explicit/clean tag for non-MP4 formats: 1 explicit, 2 clean
EXPLICIT_CODES = {'1': 'Explicit', '4': 'Explicit', '2': 'Clean'}

MP4_KEYS = {'title': '\xa9nam', 'artist': '\xa9ART', 'album': '\xa9alb', 'album_artist': 'aART',
            'date': '\xa9day', 'genre': '\xa9gen', 'comment': '\xa9cmt'}
MP4_BPM = 'tmpo'                # a whole number: 127.5 is stored as 128
MP4_FREEFORM = '----:com.apple.iTunes:'
MP4_KEY = MP4_FREEFORM + 'initialkey'       # found whatever its letter case (INITIALKEY, initialkey)

VORBIS_KEYS = {'title': ['TITLE'], 'artist': ['ARTIST'], 'album': ['ALBUM'],
               'album_artist': ['ALBUMARTIST', 'ALBUM ARTIST', 'ALBUM_ARTIST'],
               'track': ['TRACKNUMBER'], 'disc': ['DISCNUMBER'], 'date': ['DATE', 'YEAR'],
               'genre': ['GENRE'], 'comment': ['COMMENT', 'DESCRIPTION'],
               'bpm': ['BPM', 'TBPM'], 'key': ['INITIALKEY', 'TKEY', 'KEY'], 'explicit': [ADVISORY]}
VORBIS_TOTALS = {'track': ['TRACKTOTAL', 'TOTALTRACKS'], 'disc': ['DISCTOTAL', 'TOTALDISCS']}
VORBIS_PICTURE_KEYS = ['METADATA_BLOCK_PICTURE', 'COVERART', 'COVERARTMIME']

ASF_KEYS = {'title': 'Title', 'artist': 'Author', 'album': 'WM/AlbumTitle', 'album_artist': 'WM/AlbumArtist',
            'track': 'WM/TrackNumber', 'disc': 'WM/PartOfSet', 'date': 'WM/Year', 'genre': 'WM/Genre',
            'comment': 'Description', 'bpm': 'WM/BeatsPerMinute', 'key': 'WM/InitialKey'}

# APEv2: WavPack's own tags, and a second tag at the end of some older MP3s (mp3gain writes one too). Any letter case.
APE_KEYS = {'title': ['Title'], 'artist': ['Artist'], 'album': ['Album'],
            'album_artist': ['Album Artist', 'AlbumArtist'], 'track': ['Track'], 'disc': ['Disc', 'Discnumber'],
            'date': ['Year', 'Date'], 'genre': ['Genre'], 'comment': ['Comment'],
            'bpm': ['BPM'], 'key': ['INITIALKEY', 'KEY'], 'explicit': [ADVISORY]}
APE_COVER = 'Cover Art (Front)'

# RIFF INFO chunk ids (some WAV files carry tags here instead of, or as well as, ID3)
RIFF_INFO = {b'INAM': 'title', b'IART': 'artist', b'IPRD': 'album', b'ICRD': 'date', b'IGNR': 'genre',
             b'ICMT': 'comment', b'ITRK': 'track', b'IPRT': 'track'}


@dataclass
class TagInfo:
    path: Path
    format: str
    kind: str                       # id3 / mp4 / vorbis / asf / ape
    fields: dict[str, str]
    cover_count: int
    can_explicit: bool
    duration: float | None = None
    sample_rate: int | None = None
    channels: int | None = None
    bitrate: int | None = None
    bits: int | None = None
    id3_version: int | None = None  # 3 or 4 for ID3 files that have a tag
    notes: list[str] = field(default_factory=list)


# ---------- helpers ----------

def image_mime(data: bytes) -> str:
    if data[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    raise TagError(texts.TAGS_COVER_TYPE)


def split_number(value: str) -> tuple[int, int]:
    """'2/12' -> (2, 12); '3' -> (3, 0); '' -> (0, 0). Raises TagError on anything else."""
    value = (value or '').strip()
    if not value:
        return 0, 0
    parts = [p.strip() for p in value.split('/')]
    try:
        if len(parts) == 1:
            return int(parts[0]), 0
        if len(parts) == 2:
            return (int(parts[0]) if parts[0] else 0), int(parts[1])
    except ValueError:
        pass
    raise TagError(texts.TAGS_NUMBER_FORM.format(value=value))


_ID3_DATE = re.compile(r'\d{4}(-\d{2}(-\d{2}([T ]\d{2}(:\d{2}(:\d{2})?)?)?)?)?')


def id3_date(value: str) -> str:
    """ID3 dates must look like 2024, 2024-05 or 2024-05-31 (with optional time)."""
    value = value.strip()
    if not value or _ID3_DATE.fullmatch(value):
        return value
    if re.fullmatch(r'\d{8}', value):
        return f'{value[:4]}-{value[4:6]}-{value[6:]}'
    year = re.match(r'\s*(\d{4})', value)
    if year:
        return year[1]
    raise TagError(texts.TAGS_YEAR_FORM.format(value=value))


BPM_MAX = 9999


def bpm_number(value) -> float | None:
    """The tempo in a BPM tag's text ("128", "127,5", "128.00 BPM"), or None when there is none (empty, 0, no number)."""
    match = re.match(r'\s*(\d+(?:[.,]\d+)?)', str(value or ''))
    number = float(match[1].replace(',', '.')) if match else 0.0
    return number if 0 < number <= BPM_MAX else None


def bpm_text(value) -> str:
    """A tempo as the app shows and writes it: "128", "127.5" (never "128.00"); '' when there is none."""
    number = bpm_number(value)
    return '' if number is None else f'{number:.3f}'.rstrip('0').rstrip('.')


def whole_bpm(value) -> int:
    """The nearest whole tempo (M4A holds only whole numbers); at least 1, because 0 means "no tempo"."""
    return max(1, int((bpm_number(value) or 0) + 0.5))


def _check_bpm(value: str) -> str:
    """The BPM to write, as ``bpm_text``. Raises TagError when it isn't a tempo."""
    if not value.strip():
        return ''
    if bpm_number(value) is None or not re.fullmatch(r'\s*\d+(?:[.,]\d+)?\s*', value):
        raise TagError(texts.TAGS_BPM_FORM.format(value=value))
    return bpm_text(value)


def join_number(number: int, total: int) -> str:
    if not number and not total:
        return ''
    return f'{number}/{total}' if total else str(number)


def _damage_explained(read):
    """A damaged file makes mutagen raise anything (KeyError, struct.error…): it becomes a TagError naming the file, so
    one bad file never stops a whole folder (v.8.10.0)."""
    @functools.wraps(read)
    def wrapped(path, *args, **kwargs):
        try:
            return read(path, *args, **kwargs)
        except MultitoolError:
            raise
        except Exception as error:
            problem = file_problem(error) if isinstance(error, OSError) else None
            raise problem or TagError(texts.TAGS_UNREADABLE.format(
                name=Path(path).name, reason=f'{type(error).__name__}: {error}')) from error
    return wrapped


_BY_CONTENT = {'mp3': mp3.MP3, 'aac': aac.AAC, 'flac': flac.FLAC, 'wav': wave.WAVE, 'aiff': aiff.AIFF,
               'mp4': mp4.MP4, 'wma': asf.ASF,
               'ogg': functools.partial(mutagen.File, options=[oggvorbis.OggVorbis, oggopus.OggOpus, oggflac.OggFLAC])}


@_damage_explained
def _open(path: Path):
    try:
        # What the file really is decides, not its name (an M4A named .mp3 is common in downloads, v.8.10.0). Without
        # a clear answer the name does: raw AAC with an ID3 tag in front would be mistaken for MP3 by auto-detection.
        reader = _BY_CONTENT.get(media.container(path)) or (
            aac.AAC if path.suffix.lower() == '.aac' else mutagen.File)
        audio = reader(path)
    except mutagen.MutagenError as error:
        raise TagError(texts.TAGS_UNREADABLE.format(name=path.name, reason=error)) from error
    if audio is None:
        raise TagError(texts.TAGS_NOT_AUDIO.format(name=path.name))
    return audio


def _format_name(audio, path: Path) -> tuple[str, str]:
    kinds = [
        (mp3.MP3, 'MP3', 'id3'), (wave.WAVE, 'WAV', 'id3'), (aiff.AIFF, 'AIFF', 'id3'), (aac.AAC, 'AAC', 'id3'),
        (mp4.MP4, 'M4A' if path.suffix.lower() != '.mp4' else 'MP4', 'mp4'),
        (flac.FLAC, 'FLAC', 'vorbis'), (oggopus.OggOpus, 'Opus', 'vorbis'),
        (oggvorbis.OggVorbis, 'Ogg Vorbis', 'vorbis'), (oggflac.OggFLAC, 'Ogg FLAC', 'vorbis'),
        (asf.ASF, 'WMA', 'asf'), (wavpack.WavPack, 'WavPack', 'ape'),
    ]
    for cls, name, kind in kinds:
        if isinstance(audio, cls):
            return name, kind
    raise TagError(f'{path.name}: {type(audio).__name__} files are not supported for tagging.')


def _adts_id3(path: Path) -> id3.ID3 | None:
    try:
        return id3.ID3(path)
    except id3.ID3NoHeaderError:
        return None


def _id3_of(audio, path: Path):
    if isinstance(audio, aac.AAC):
        return _adts_id3(path)
    return audio.tags


# ---------- legacy text chunks (WAV LIST/INFO, AIFF NAME/AUTH/ANNO) ----------

def _splice(handle, start: int, end: int, new: bytes):
    """Replace the bytes start..end of an open file, moving the rest without reading it all into memory."""
    resize_bytes(handle, end - start, len(new), start)
    handle.seek(start)
    handle.write(new)


def _mend_cut_off(path: Path):
    """Make the sizes in a cut-off WAV/AIFF copy say what is really there. Until then a tag written after the sound
    counts as sound (v.8.10.0). The sound itself is not touched."""
    with open(path, 'r+b') as handle:
        order, chunks, length = iff_chunks(handle)
        if not chunks or chunks[-1].whole or chunks[-1].id not in (b'data', b'SSND'):
            return
        start = chunks[-1].start
        handle.seek(start + 4)
        handle.write(struct.pack(order, length - start - 8))
        if length & 1:
            handle.seek(length)
            handle.write(b'\x00')
        handle.seek(4)
        handle.write(struct.pack(order, length + (length & 1) - 8))


def _decoded(raw: bytes) -> tuple[str | None, bool]:
    """(old text, is it certain?). Certain: Unicode, and nothing else in there. Other programs wrote it in the computer's
    own language, which the file does not name: read as Western European it can come out as nonsense; None: not even that."""
    text, _, rest = raw.partition(b'\x00')
    try:
        return text.decode('utf-8').strip(), not rest.strip(b'\x00')
    except UnicodeDecodeError:
        pass
    try:
        return text.decode('cp1252').strip(), False
    except UnicodeDecodeError:
        return None, False


def _decode(raw: bytes) -> str:
    return _decoded(raw)[0] or ''


def read_legacy_text(path: Path) -> dict[str, str]:
    """Tags stored in WAV LIST/INFO or AIFF NAME/AUTH/ANNO chunks (not ID3)."""
    found = {}
    for name, raw in _legacy_entries(path):
        key = RIFF_INFO.get(name) or AIFF_TEXT.get(name)
        if key and key not in found:
            found[key] = _decode(raw)
    return {k: v for k, v in found.items() if v}


def unreadable_legacy_text(path: Path) -> list[bytes]:
    """The old text entries of a WAV or AIFF file that are not Unicode, as stored."""
    found = []
    for _name, raw in _legacy_entries(path):
        try:
            raw.decode('utf-8')
        except UnicodeDecodeError:
            found.append(raw.rstrip(b'\0'))
    return found


def _legacy_entries(path: Path):
    """(chunk id, contents) of every old text entry, also those the app has no field for.

    Only the chunk headers and the (small) text chunks are read, not the audio, so
    loading a folder of large WAV/AIFF files doesn't read every file in full.
    """
    with open(path, 'rb') as handle:
        head = handle.read(12)
        if head[:4] == b'RIFF' and head[8:12] == b'WAVE':
            order = '<I'
        elif head[:4] == b'FORM' and head[8:12] in (b'AIFF', b'AIFC'):
            order = '>I'
        else:
            return
        length = os.fstat(handle.fileno()).st_size
        pos = 12
        while pos + 8 <= length:
            handle.seek(pos)
            header = handle.read(8)
            cid = header[:4]
            size = struct.unpack(order, header[4:8])[0]
            end = pos + 8 + size
            if end > length:
                break
            if order == '<I' and cid == b'LIST' and size >= 4 and handle.read(4) == b'INFO':
                body = handle.read(size - 4)
                at = 0
                while at + 8 <= len(body):
                    sub_size = struct.unpack('<I', body[at + 4:at + 8])[0]
                    yield body[at:at + 4], body[at + 8:at + 8 + sub_size]
                    at += 8 + sub_size + (sub_size & 1)
            elif order == '>I' and cid in (*AIFF_TEXT, b'(c) '):
                yield cid, handle.read(size)
            pos = end + (size & 1)


def _info_left(body: bytes, gone) -> bytes:
    """The entries of a LIST/INFO chunk that stay: those ``gone(field, raw text)`` says no to (field None: not one of
    ours), and everything from an entry on that claims more than there is: it may cover others."""
    left, at = b'', 0
    while at + 8 <= len(body):
        size = struct.unpack('<I', body[at + 4:at + 8])[0]
        if at + 8 + size > len(body):
            break
        entry = body[at:at + 8 + size + (size & 1)]
        if not gone(RIFF_INFO.get(entry[:4]), entry[8:8 + size]):
            left += entry + b'\x00' * (len(entry) & 1)
        at += 8 + size + (size & 1)
    rest = body[at:] if body[at:].strip(b'\x00') else b''
    return left + rest + b'\x00' * (len(rest) & 1)


def strip_legacy_text(path: Path, gone=None) -> bool:
    """Remove legacy text from a WAV/AIFF copy: all of it, or the entries ``gone(field, raw text)`` says yes to. True if any was removed.
    Everything else in the file stays, also what comes after a damaged chunk (v.8.10.0)."""
    with open(path, 'r+b') as handle:
        order, chunks, length = iff_chunks(handle)
        change = 0
        for chunk in reversed(chunks):
            cid, start, end = chunk.id, chunk.start, chunk.end
            handle.seek(start + 8)
            if order == '<I' and cid == b'LIST' and chunk.whole and handle.read(4) == b'INFO':
                body = handle.read(end - start - 12)
                left = _info_left(body, gone) if gone is not None else b''
                new = b'LIST' + struct.pack('<I', len(left) + 4) + b'INFO' + left if left else b''
            elif order == '>I' and cid in AIFF_TEXT and chunk.whole:
                new = b'' if gone is None or gone(AIFF_TEXT[cid], handle.read(end - start - 8)) else None
            else:
                continue
            if new is not None and len(new) < end - start:
                _splice(handle, start, end, new)
                change += len(new) - (end - start)
        if change:
            handle.seek(4)
            size = struct.unpack(order, handle.read(4))[0]
            handle.seek(4)
            handle.write(struct.pack(order, min(size, length - 8) + change))
    return bool(change)


def fits_id3(key: str, value: str) -> bool:
    """Whether ID3 can hold this old text (not a year like 'unknown', nor a genre it would read as a number code)."""
    if key == 'genre':
        return '; '.join(id3.TCON(encoding=3, text=[value]).genres) == value
    try:
        return key != 'date' or bool(id3_date(value))
    except TagError:
        return False


# ---------- APEv2 tags in MP3 ----------

def _read_ape(audio, path: Path):
    """An MP3's APEv2 tag, or None (none there, or one that cannot be read whole)."""
    found = soundbytes.layout(path) if isinstance(audio, mp3.MP3) else None
    if found is None or not found.ape_readable:
        return None
    region = found.ape
    with open(path, 'rb') as handle:
        handle.seek(region[0])
        try:
            return apev2.APEv2(io.BytesIO(handle.read(region[1] - region[0])))
        except Exception:               # damaged: left alone, the song itself is fine
            return None


def _ape_fields(ape) -> dict[str, str]:
    """The app's fields found in an APEv2 tag (an MP3's only count where its ID3 tag says nothing)."""
    found = {}
    for key, names in APE_KEYS.items() if ape is not None else ():
        for name in names:
            if name in ape and isinstance(ape[name], apev2.APETextValue) and not found.get(key):
                found[key] = _first_text(list(ape[name]))
    if 'explicit' in found:
        found['explicit'] = EXPLICIT_CODES.get(found['explicit'].strip(), '')
    return {key: value for key, value in found.items() if value}


def _advisory(value: str) -> str:
    return {'Explicit': '1', 'Clean': '2'}.get(value, '')


def _apply_ape(ape, changes: dict) -> bool:
    """Edit the fields the APEv2 tag already has, so no player shows the old text; it gets no new ones."""
    changed = False
    for key, value in changes.items():
        present = [name for name in APE_KEYS.get(key, ()) if name in ape]
        for name in present:
            stored = list(ape[name]) if isinstance(ape[name], apev2.APETextValue) else None
            del ape[name]
            if value and name == present[0]:
                ape[name] = _values(key, _advisory(value) if key == 'explicit' else value, stored)
        changed = changed or bool(present)
    return changed


def _ape_contents(ape) -> dict:
    return {key.lower(): (value.kind, value.value) for key, value in (ape or {}).items()}


def _write_ape(path: Path, ape):
    """Put the edited APEv2 tag in the place of the old one (None or an empty one removes it)."""
    start, end = media.ape_region(path)
    new = io.BytesIO()
    if ape:
        ape.save(new)
    with open(path, 'r+b') as handle:
        _splice(handle, start, end, new.getvalue())


# ---------- ASF picture structure ----------

def _asf_picture_pack(data: bytes, mime: str) -> bytes:
    return (struct.pack('<bI', FRONT, len(data)) + mime.encode('utf-16-le') + b'\x00\x00'
            + b'\x00\x00' + data)


def _asf_picture_unpack(value: bytes) -> bytes | None:
    try:
        _, size = struct.unpack_from('<bI', value, 0)
        pos = 5
        for _ in range(2):          # mime, description: UTF-16LE strings ending in 00 00
            while value[pos:pos + 2] != b'\x00\x00':
                pos += 2
            pos += 2
        return value[pos:pos + size]
    except (struct.error, IndexError):
        return None


# ---------- reading ----------

def _first_text(values) -> str:
    if not values:
        return ''
    unique = []
    for value in values:
        text = str(value)
        if text != '' and text not in unique:
            unique.append(text)
    return '; '.join(unique)


def _comment_frames(tags) -> tuple[list, list]:
    """The frames shown as Comment: plain COMM frames, English first, and ffmpeg's own TXXX:comment (what yt-dlp's MP3s
    have), which only counts without the others."""
    plain = sorted((frame for frame in tags.getall('COMM') if frame.desc == ''), key=lambda f: f.lang != 'eng')
    return plain, [frame for frame in tags.getall('TXXX') if frame.desc.lower() == 'comment']


def _read_id3(tags, fields):
    if tags is None:
        return 0
    for key, frame_id in ID3_FRAMES.items():
        frame = tags.get(frame_id)
        if frame is None:
            continue
        if frame_id == 'TCON':
            fields[key] = '; '.join(frame.genres)
        else:
            fields[key] = _first_text(frame.text)
    plain, ffmpeg = _comment_frames(tags)
    for frame in plain[:1] + ffmpeg:
        fields['comment'] = fields['comment'] or _first_text(frame.text)
    for key, names in ID3_TEXT_NAMES.items():
        for frame in tags.getall('TXXX'):
            if not fields[key] and frame.desc.upper() in names:
                fields[key] = _first_text(frame.text)
    advisory = tags.getall('TXXX:' + ADVISORY)
    if advisory:
        fields['explicit'] = EXPLICIT_CODES.get(_first_text(advisory[0].text).strip(), '')
    return len(tags.getall('APIC'))


def _mp4_key_atoms(tags) -> list[str]:
    return [name for name in tags.keys() if name.lower() == MP4_KEY.lower()]


def _read_mp4(tags, fields):
    if tags is None:
        return 0
    for key, atom in MP4_KEYS.items():
        if atom in tags:
            fields[key] = _first_text(tags[atom])
    for key, atom in (('track', 'trkn'), ('disc', 'disk')):
        if tags.get(atom):
            number, total = tags[atom][0]
            fields[key] = join_number(number, total)
    if tags.get(MP4_BPM):
        fields['bpm'] = str(tags[MP4_BPM][0])
    for atom in _mp4_key_atoms(tags):
        fields['key'] = fields['key'] or _first_text([bytes(v).decode('utf-8', 'replace') for v in tags[atom]])
    if tags.get('rtng'):
        fields['explicit'] = {1: 'Explicit', 4: 'Explicit', 2: 'Clean'}.get(tags['rtng'][0], '')
    return len(tags.get('covr', []))


def _read_vorbis(audio, fields):
    tags = audio.tags
    if tags is None:
        return len(getattr(audio, 'pictures', []))
    for key, names in VORBIS_KEYS.items():
        for name in names:
            if name in tags:
                fields[key] = _first_text(tags[name])
                break
    for key, names in VORBIS_TOTALS.items():
        if fields[key] and '/' not in fields[key]:
            for name in names:
                if name in tags and _first_text(tags[name]).strip():
                    fields[key] = f'{fields[key]}/{_first_text(tags[name]).strip()}'
                    break
    if fields['explicit']:
        fields['explicit'] = EXPLICIT_CODES.get(fields['explicit'].strip(), '')
    pictures = len(getattr(audio, 'pictures', []))
    pictures += len(tags.get('METADATA_BLOCK_PICTURE', [])) + len(tags.get('COVERART', []))
    return pictures


def _read_asf(tags, fields):
    if tags is None:
        return 0
    for key, name in ASF_KEYS.items():
        if name in tags:
            fields[key] = _first_text(tags[name])
    return len(tags.get('WM/Picture', []))


def ape_picture_kind(key: str) -> int:
    """'Cover Art (Front)' → FRONT; without a kind, or '(Other)' → OTHER; '(Leaflet)', '(Artist)'... → ANOTHER."""
    kinds = {'(front)': FRONT, '(back)': BACK, '(other)': OTHER, '': OTHER}
    return kinds.get(key.lower()[len('cover art'):].strip(), ANOTHER)


def _ape_covers(tags) -> list[str]:
    return [key for key in (tags or {}).keys() if key.lower().startswith('cover art')]


def fields_of(audio, kind: str, path: Path, id3_tags=None) -> tuple[dict[str, str], int]:
    """The FIELDS of an opened file and how many pictures it has. ``id3_tags``: the ID3 tag, for kind 'id3'."""
    fields = {key: '' for key in FIELD_KEYS}
    if kind == 'id3':
        covers = _read_id3(id3_tags, fields)
        older = (read_legacy_text(path) if isinstance(audio, (wave.WAVE, aiff.AIFF))
                 else _ape_fields(_read_ape(audio, path)))
        for key, value in older.items():
            fields[key] = fields[key] or value
    elif kind == 'mp4':
        covers = _read_mp4(audio.tags, fields)
    elif kind == 'vorbis':
        covers = _read_vorbis(audio, fields)
    elif kind == 'ape':
        fields.update(_ape_fields(audio.tags))
        covers = len(_ape_covers(audio.tags))
    else:
        covers = _read_asf(audio.tags, fields)
    fields['bpm'] = bpm_text(fields['bpm'])
    return fields, covers


@_damage_explained
def read_tags(path) -> TagInfo:
    path = Path(path)
    audio = _open(path)
    name, kind = _format_name(audio, path)
    id3_tags = _id3_of(audio, path) if kind == 'id3' else None
    fields, covers = fields_of(audio, kind, path, id3_tags)
    info = audio.info
    return TagInfo(
        path=path, format=name, kind=kind, fields=fields, cover_count=covers,
        can_explicit=kind != 'asf',
        duration=getattr(info, 'length', None) or None,
        sample_rate=getattr(info, 'sample_rate', None) or None,
        channels=getattr(info, 'channels', None) or None,
        bitrate=getattr(info, 'bitrate', None) or None,
        bits=getattr(info, 'bits_per_sample', None) or None,
        id3_version=id3_tags.version[1] if id3_tags is not None else None,
    )


FRONT, BACK, OTHER = 3, 4, 0            # kinds of pictures (the ID3 numbers, used by every family that has them)
ANOTHER = 5                             # a leaflet, an artist...: a picture with a purpose of its own, never the cover


def _images(audio, kind: str, tags) -> list[tuple[int, bytes, object]]:
    """(kind, image bytes, where it is) of every picture that can be read, the one shown as the song's cover first: a
    front cover, else one of no particular kind, else what there is. ``tags``: the ID3 tag, for kind 'id3'."""
    images = []
    if kind == 'id3':
        images = [(frame.type, frame.data, frame) for frame in (tags.getall('APIC') if tags is not None else [])]
    elif kind == 'mp4':
        images = [(FRONT, bytes(cover), index) for index, cover in enumerate((audio.tags or {}).get('covr', []))]
    elif kind == 'vorbis':
        images = [(picture.type, picture.data, picture) for picture in getattr(audio, 'pictures', [])]
        for index, value in enumerate((audio.tags or {}).get('METADATA_BLOCK_PICTURE', [])):
            try:
                picture = flac.Picture(base64.b64decode(value))
                images.append((picture.type, picture.data, ('METADATA_BLOCK_PICTURE', index)))
            except Exception:
                continue
        for index, value in enumerate((audio.tags or {}).get('COVERART', [])):
            try:
                images.append((FRONT, base64.b64decode(value), ('COVERART', index)))
            except Exception:
                continue
    elif kind == 'ape':
        for key in _ape_covers(audio.tags):         # a file name, a zero byte, then the picture
            data = bytes(audio.tags[key].value).partition(b'\x00')[2]
            images.append((ape_picture_kind(key), data, key))
    else:
        for index, value in enumerate((audio.tags or {}).get('WM/Picture', [])):
            data = _asf_picture_unpack(bytes(value.value))
            if data:
                images.append((bytes(value.value)[0], data, index))
    images.sort(key=lambda item: {FRONT: 0, OTHER: 1}.get(item[0], 2))
    return images


def _old_front(audio, kind: str, tags):
    """Where the picture is that a new front cover replaces, or None: there is none, or only a back cover and the like
    (that is not the cover, even if it is shown for want of one)."""
    images = _images(audio, kind, tags)
    return images[0][2] if images and images[0][0] in (FRONT, OTHER) else None


@_damage_explained
def has_front_cover(path) -> bool:
    """Would a ``FrontCover`` replace a picture of this file (or join those it has)?"""
    path = Path(path)
    audio = _open(path)
    _, kind = _format_name(audio, path)
    return _old_front(audio, kind, _id3_of(audio, path) if kind == 'id3' else None) is not None


@_damage_explained
def read_cover(path) -> tuple[bytes, str] | None:
    """The front cover (or the first picture) as (image bytes, mime type)."""
    path = Path(path)
    audio = _open(path)
    _, kind = _format_name(audio, path)
    images = _images(audio, kind, _id3_of(audio, path) if kind == 'id3' else None)
    if not images:
        return None
    data = images[0][1]
    try:
        return data, image_mime(data)
    except TagError:
        return data, 'application/octet-stream'


# ---------- tags the app doesn't handle ----------

# Friendly names for common tags outside FIELDS (keys compared in lower case). Anything not listed is
# shown by its own name; the technical ones in _TECHNICAL (encoder, gapless info…) are not shown.
_OTHER_NAMES = {
    'uslt': 'lyrics', 'sylt': 'lyrics', '\xa9lyr': 'lyrics', 'lyrics': 'lyrics', 'unsyncedlyrics': 'lyrics',
    'wm/lyrics': 'lyrics',
    'tcom': 'composer', '\xa9wrt': 'composer', 'composer': 'composer', 'wm/composer': 'composer',
    'rva2': 'ReplayGain', 'replaygain': 'ReplayGain', 'r128_track_gain': 'ReplayGain',
    'r128_album_gain': 'ReplayGain', 'itunnorm': 'Sound Check',
    'tbpm': 'BPM', 'tmpo': 'BPM', 'bpm': 'BPM', 'wm/beatsperminute': 'BPM',
    'tkey': 'key', 'initialkey': 'key', 'wm/initialkey': 'key',
    'tpub': 'label', 'label': 'label', 'organization': 'label', 'publisher': 'label', 'wm/publisher': 'label',
    'tcop': 'copyright', 'cprt': 'copyright', 'copyright': 'copyright',
    'tsrc': 'ISRC', 'isrc': 'ISRC', 'wm/isrc': 'ISRC',
    'text': 'lyricist', 'lyricist': 'lyricist', 'wm/writer': 'lyricist',
    'tit1': 'grouping', '\xa9grp': 'grouping', 'grouping': 'grouping',
    'tit3': 'subtitle', 'subtitle': 'subtitle', 'tpe3': 'conductor', 'conductor': 'conductor',
    'tpe4': 'remixer', 'remixer': 'remixer', 'tcmp': 'compilation', 'cpil': 'compilation',
    'compilation': 'compilation', 'tmoo': 'mood', 'mood': 'mood', 'popm': 'rating', 'pcnt': 'play count',
    'tsoa': 'sort order', 'tsop': 'sort order', 'tsot': 'sort order', 'tso2': 'sort order', 'soal': 'sort order',
    'soar': 'sort order', 'sonm': 'sort order', 'soaa': 'sort order', 'soco': 'sort order',
    'albumsort': 'sort order', 'artistsort': 'sort order', 'titlesort': 'sort order',
    'albumartistsort': 'sort order', 'ufid': 'MusicBrainz IDs', 'musicbrainz': 'MusicBrainz IDs',
    'desc': 'description', 'ldes': 'description', 'tlan': 'language', 'language': 'language',
}
_TECHNICAL = {'tsse', 'tenc', 'tlen', 'tdtg', 'priv', 'mcdi', 'encoder', 'encodedby', 'encoded_by', 'encoded-by',
              'encoder settings', 'tool name', 'tool version',
              '\xa9too', 'itunsmpb', 'itunpgap', 'pgap', 'stik', 'wm/encodingsettings', 'wm/toolname',
              'wm/toolversion', 'isvbr', 'wmfsdkversion', 'wmfsdkneeded',
              'deviceconformancetemplate', 'wm/mediaprimaryclassid', 'wm/provider', 'wm/wmcontentid',
              'wm/wmcollectionid', 'wm/wmcollectiongroupid', 'wm/uniquefileidentifier', 'major_brand',
              'minor_version', 'compatible_brands', 'vendor', 'waveformatextensible_channel_mask',
              'itunes_cddb_1', 'itunes_cddb_ids', 'itunmovi', 'purd', 'apid', 'cnid', 'atid', 'plid', 'geid',
              'sfid', 'akid', 'cmid', 'ownr', 'xid ', 'hdvd'}


def _other_name(key: str) -> str | None:
    """Friendly name of one tag key, or None for a technical tag that isn't worth mentioning."""
    lower = key.lower()
    if lower in _TECHNICAL:
        return None
    if lower.startswith(('replaygain_', 'replaygain ')):
        return 'ReplayGain'
    if lower.startswith(('musicbrainz', 'acoustid')):
        return 'MusicBrainz IDs'
    return _OTHER_NAMES.get(lower, key)


@_damage_explained
def other_tags(path) -> list[str]:
    """Friendly names of the tags in a file that the app doesn't edit or export (lyrics, composer,
    ReplayGain…), each once, in alphabetical order. The FIELDS and the cover are not listed."""
    path = Path(path)
    audio = _open(path)
    _, kind = _format_name(audio, path)
    keys: list[str] = []
    if kind == 'id3':
        tags = _id3_of(audio, path)
        handled = set(ID3_FRAMES.values()) | {'APIC'}
        text_handled = {ADVISORY, *(name for names in ID3_TEXT_NAMES.values() for name in names)}
        for frame in (tags.values() if tags is not None else []):
            frame_id = frame.FrameID
            if frame_id in handled or (frame_id == 'COMM' and frame.desc == ''):
                continue
            if frame_id in ('TXXX', 'COMM', 'WXXX'):
                if frame_id == 'TXXX' and (frame.desc.upper() in text_handled or frame.desc.lower() == 'comment'):
                    continue
                keys.append(frame.desc or frame_id)
            elif frame_id.startswith('W'):
                keys.append('web link')
            else:
                keys.append(frame_id)
    elif kind == 'mp4':
        handled = set(MP4_KEYS.values()) | {'trkn', 'disk', 'rtng', 'covr', MP4_BPM, *_mp4_key_atoms(audio.tags or {})}
        for key in (audio.tags or {}).keys():
            if key not in handled:
                keys.append(key.rsplit(':', 1)[-1] if key.startswith('----:') else key)
    elif kind == 'vorbis':
        handled = {name.lower() for names in (*VORBIS_KEYS.values(), *VORBIS_TOTALS.values())
                   for name in names} | {name.lower() for name in VORBIS_PICTURE_KEYS}
        present = {key.lower() for key in (audio.tags or {}).keys()}
        if 'comment' in present:                    # then DESCRIPTION is a tag of its own, not the comment
            handled.discard('description')
        for key in (audio.tags or {}).keys():
            if key.lower() not in handled:
                keys.append(key)
    elif kind == 'ape':
        handled = {name.lower() for names in APE_KEYS.values() for name in names}
        keys = [key for key in (audio.tags or {}).keys()
                if key.lower() not in handled and not key.lower().startswith('cover art')]
    else:
        handled = {name.lower() for name in ASF_KEYS.values()} | {'wm/picture', 'title', 'author', 'description'}
        for key in (audio.tags or {}).keys():
            if key.lower() not in handled:
                keys.append(key)
    names: list[str] = []
    for key in keys:
        name = _other_name(key)
        if name and name not in names:
            names.append(name)
    return sorted(names, key=str.casefold)


# ---------- nothing else may be lost (v.8.10.0) ----------

# ID3 frames that have another name or form in the other version, so a conversion replaces them on purpose.
_CONVERTED = {'TDRC', 'TYER', 'TDAT', 'TIME', 'TDOR', 'TORY', 'TIPL', 'TMCL', 'IPLS', 'TCON'}
_ID3V22_NAMES = {'TDS': 'TDES', 'TCT': 'TCAT', 'TKW': 'TKWD', 'TID': 'TGID', 'WFD': 'WFED', 'PCS': 'PCST'}   # iTunes


def _raw_id3(audio, path: Path, version: int):
    """The file opened again with its ID3 frames exactly as stored: (audio, tags). mutagen's normal reading translates
    them to ID3v2.4, and translating back to v2.3 deletes sort orders, mood, RVA2, release dates and more. Frames it
    cannot read (a title in the wrong encoding, say) it drops without a word: they are kept as they are."""
    options = {'translate': False, 'v2_version': version}
    if isinstance(audio, aac.AAC):
        raw, tags = audio, id3.ID3(path, **options)
    else:
        raw = type(audio)(path, **options)
        tags = raw.tags
    if tags is not None:
        tags.unknown_frames = [*tags.unknown_frames, *_unreadable_frames(path)]
    return raw, tags


def _unreadable_frames(path: Path) -> list[bytes]:
    """The stored ID3 frames mutagen knows but cannot read, header and all."""
    stored = soundbytes.stored_id3(path)
    if stored is None:
        return []
    header, frames, _rest = stored
    version, found = header.version[1], []
    for frame in frames:
        known = header.known_frames.get(frame.name) or id3.Frames_2_2.get(frame.name)
        if known is None or not frame.data.strip(b'\0\1\2\3'):
            continue
        try:
            known._fromData(header, frame.flags, frame.data)
        except NotImplementedError:
            continue                            # encrypted: mutagen keeps it itself
        except Exception:
            name, size = frame.name.encode('ascii'), len(frame.data)
            if version == 2:
                found.append(name + size.to_bytes(3) + frame.data)
                continue
            flags = frame.flags
            if version == 4 and header.f_unsynch:
                flags |= id3.Frame.FLAG24_UNSYNCH       # said for the whole tag before
            length = size if version == 3 else int.from_bytes(bytes(size >> 7 * n & 0x7F for n in (3, 2, 1, 0)))
            found.append(struct.pack('>4sLH', name.ljust(4, b'\0'), length, flags) + frame.data)
    return found


def _convert_id3(tags: id3.ID3, version: int):
    """Turn the tag into ID3v2.3 or v2.4 without losing the frames mutagen would drop."""
    stored = list(tags.values())
    if version == 3:
        tags.update_to_v23()
    else:
        tags.update_to_v24()
    for frame in stored:
        if frame.FrameID not in _CONVERTED and frame.HashKey not in tags:
            tags.add(frame)
    # Frames mutagen does not know can only be written back in the version they came from: keep them as private data.
    old = tags._unknown_v2_version
    if old != version:
        for raw in tags.unknown_frames:
            name = raw[:3 if old == 2 else 4].decode('ascii', 'replace')
            body = bytes(raw[6 if old == 2 else 10:])
            known = _ID3V22_NAMES.get(name) if old == 2 else None
            tags.add(id3.Frames[known]._fromData(tags._header, 0, body) if known
                     else id3.PRIV(owner=f'ID3v2.{old} {name}', data=body))
        tags.unknown_frames = []


def _id3_contents(tags) -> dict:
    found = {}
    for key, frame in tags.items():
        # Not compared: the text encoding (v2.3 has no UTF-8) and a picture's type name ('JPG' in old tags).
        values = {name: value for name, value in vars(frame).items()
                  if name != 'encoding' and (name, frame.FrameID) != ('mime', 'APIC')}
        if isinstance(frame, id3.TextFrame):
            if not str(frame):
                continue                            # an empty text is not written, and says nothing
            values['text'] = [str(text) for text in frame.text]
            while values['text'][-1] == '':
                values['text'].pop()
        if 'sub_frames' in values:
            values['sub_frames'] = _id3_contents(values['sub_frames'])
        found[key] = values
    for raw in tags.unknown_frames:
        found[raw[:4].decode('ascii', 'replace') + ' ' + bytes(raw[10:]).hex()] = True
    return found


def _contents(audio, kind: str) -> dict:
    """Everything the tags of an opened file (not ID3) hold, also what the app does not know."""
    tags = audio.tags
    if kind == 'mp4':
        return {**{key: list(value) if isinstance(value, list) else value for key, value in tags.items()},
                **{key: value for key, value in getattr(tags, '_failed_atoms', {}).items() if key not in tags}}
    if kind == 'asf':
        return {key: [value.value for value in values] for key, values in tags.as_dict().items()}
    if kind == 'ape':
        return _ape_contents(tags)
    found = {key.lower(): list(tags[key]) for key in tags.keys()}
    if isinstance(audio, flac.FLAC):
        found['pictures'] = [picture.write() for picture in audio.pictures]
        found['other blocks'] = [block.write() for block in audio.metadata_blocks if not isinstance(
            block, (flac.StreamInfo, flac.VCFLACDict, flac.Picture, flac.Padding, flac.SeekTable))]
    return found


def _lost(wanted: dict, found: dict) -> list[str]:
    return [key for key, value in wanted.items() if found.get(key) != value]


def _refuse_losses(path: Path, wanted: dict, found: dict):
    """The check after every write: everything that should be in the file is, also what the owner cannot see here."""
    lost = [re.sub(r'[^ -~]', '', key[:40]) for key in _lost(wanted, found)]
    if lost:
        raise TagError(texts.TAGS_LOST.format(name=path.name, tags=', '.join(lost[:5])))


class StoredText(str):
    """FLAC or Ogg text that is not Unicode: it reads as mutagen shows it, with a sign for every letter that cannot be
    read, and is written as the bytes it was (``stored``)."""
    stored: bytes

    def __new__(cls, stored: bytes, shown: str | None = None):
        made = super().__new__(cls, stored.decode('utf-8', 'replace') if shown is None else shown)
        made.stored = stored
        return made

    def encode(self, *_args) -> bytes:
        return self.stored


def _comment_block(audio, path: Path) -> bytes:
    """The Vorbis comments of an opened FLAC, Ogg or Opus file as stored."""
    with open(path, 'rb') as handle:
        if isinstance(audio, flac.FLAC):
            handle.seek(media._after_id3(handle) + 4)
            last = False
            while not last:
                head = handle.read(4)
                last, size = bool(head[0] & 0x80), int.from_bytes(head[1:4])
                if head[0] & 0x7F == 4:
                    return handle.read(size)
                handle.seek(size, 1)
            return b''
        prefix = {oggvorbis.OggVorbis: b'\x03vorbis', oggopus.OggOpus: b'OpusTags'}.get(type(audio), b'')
        pages = []
        while not pages or not (pages[-1].complete or len(pages[-1].packets) > 1):
            page = OggPage(handle)              # EOFError at the end of the file: no comments found
            if page.serial == audio.info.serial and (pages or not page.first):
                pages.append(page)
        packet = OggPage.to_packets(pages)[0]
        return packet[len(prefix) or 4:]        # Ogg FLAC: a block header


def stored_text(audio, path: Path) -> list[tuple[str, str]]:
    """The entries of an opened FLAC, Ogg or Opus file as mutagen has them, each name and value that it could not read
    as a ``StoredText``."""
    try:
        data, found = _comment_block(audio, path), []
    except (EOFError, IndexError, mutagen.MutagenError) as error:
        raise TagError(f'{path.name}: {error}') from error
    if len(data) < 4:
        return list(audio.tags or [])
    at = 4 + int.from_bytes(data[:4], 'little')             # after the name of the program that wrote them
    count, at = int.from_bytes(data[at:at + 4], 'little'), at + 4
    for number in range(count):
        size = int.from_bytes(data[at:at + 4], 'little')
        entry, at = data[at + 4:at + 4 + size], at + 4 + size
        raw_name, sign, raw_value = entry.partition(b'=')
        if not sign:
            raw_name, raw_value = f'unknown{number}'.encode(), entry
        name = raw_name.decode('utf-8', 'replace').encode('ascii', 'replace').decode('ascii')
        value = raw_value.decode('utf-8', 'replace')
        if is_valid_key(name):
            found.append((name if name.encode() == raw_name else StoredText(raw_name, name),
                          value if value.encode() == raw_value else StoredText(raw_value, value)))
    if found != list(audio.tags or []):         # not the text mutagen read: nothing is known for sure
        raise TagError(f'{path.name}: the comments could not be read twice alike.')
    return found


def _refuse_odd_text(path: Path, tags):
    """FLAC and Ogg text that is not Unicode is read with a sign in place of every letter it cannot read, and saving
    would write those signs over the owner's text. Not when the sign itself is in the file, or the field is edited."""
    odd = [(key, value) for key, value in tags if '\ufffd' in value or '?' in key]
    if not odd:
        return
    data = path.read_bytes()
    lost = dict.fromkeys(key.lower() for key, value in odd if value.encode() not in data
                         or '?' in key and key.encode() + b'=' not in data)
    if lost:
        raise TagError(texts.TAGS_ODD_TEXT.format(name=path.name, tags=', '.join(lost)))


def _refuse_doubts(path: Path, clear_all: bool):
    """Before a write: no tag that may have sound in it is written over or removed (``soundbytes``)."""
    try:
        found = soundbytes.layout(path)
    except OSError as error:
        raise file_problem(error) or error
    doubts = set(found.doubts) if found is not None else set()
    if not clear_all and not _is_wavpack(path):
        doubts.discard(soundbytes.APE)          # an edit leaves a damaged second tag of an MP3 where it is
    if doubts:
        raise TagError(texts.TAGS_MAY_BE_SOUND.format(name=path.name))


def _is_wavpack(path: Path) -> bool:
    with open(path, 'rb') as handle:
        return handle.read(4) == b'wvpk'


# ---------- writing ----------

def _drop(tags, key):
    if key in tags:
        del tags[key]


SEVERAL = ('artist', 'album_artist', 'genre')     # fields a file can hold several separate values of


def _parts(value: str) -> list[str]:
    return list(dict.fromkeys(part.strip() for part in value.split(';') if part.strip()))


def _values(key: str, value: str, stored) -> list[str]:
    """What to write for one field. Where the file has several artists (shown as 'A; B'), an edit such as 'A; B; C'
    keeps them separate; a field with one value stays one text, whatever it contains (v.8.10.0)."""
    if key in SEVERAL and len({str(text) for text in stored or () if str(text)}) > 1:
        return _parts(value) or [value]
    return [value]


def _id3_date_frames(value: str, version: int) -> list:
    """The frames that hold a date: TDRC in ID3v2.4, TYER (and TDAT, TIME) in v2.3."""
    tag = id3.ID3Tags()
    tag.add(id3.TDRC(encoding=3, text=[value]))
    if version == 3:
        tag.update_to_v23()
    return list(tag.values())


def _drop_unreadable(tags: id3.ID3, frame_id: str):
    """A field gets a new value: an unreadable frame for it (``_unreadable_frames``) goes, or there would be two."""
    names = {frame_id.encode(), *(old.encode() for old, new in id3.Frames_2_2.items() if new.__base__.__name__ == frame_id)}
    tags.unknown_frames = [raw for raw in tags.unknown_frames
                           if raw[:4].rstrip(b'\0') not in names and not (
                               getattr(tags, '_unknown_v2_version', 4) == 2 and raw[:3] in names)]


def _apply_id3(tags: id3.ID3, changes: dict, cover, version: int):
    for key, value in changes.items():
        if key == 'comment':
            plain, ffmpeg = _comment_frames(tags)
            for frame in (plain[:1] if value else plain) + ffmpeg:      # a comment in another language stays
                _drop(tags, frame.HashKey)
            if value:
                tags.add(id3.COMM(encoding=3, lang='eng', desc='', text=[value]))
        elif key == 'explicit':
            tags.delall('TXXX:' + ADVISORY)
            if value:
                tags.add(id3.TXXX(encoding=3, desc=ADVISORY, text=['1' if value == 'Explicit' else '2']))
        else:
            frame_id = ID3_FRAMES[key]
            _drop_unreadable(tags, frame_id)
            old = tags.get(frame_id)
            stored = old.genres if frame_id == 'TCON' and old else getattr(old, 'text', None)
            tags.delall(frame_id)
            for frame in tags.getall('TXXX'):
                if frame.desc.upper() in ID3_TEXT_NAMES.get(key, ()):
                    tags.delall(frame.HashKey)
            if frame_id == 'TDRC':
                for old in ('TYER', 'TDAT', 'TIME'):
                    tags.delall(old)
                for frame in _id3_date_frames(id3_date(value), version) if value else ():
                    tags.add(frame)
            elif value:
                frame = getattr(id3, frame_id)(encoding=3, text=_values(key, value, stored))
                if frame_id == 'TCON' and frame.genres != frame.text:       # '80' would come out as 'Folk'
                    raise TagError(texts.TAGS_GENRE_CODE.format(value=value, shown='; '.join(frame.genres)))
                tags.add(frame)
    if isinstance(cover, FrontCover):
        old = _old_front(None, 'id3', tags)
        if old is not None:
            del tags[old.HashKey]
        for frame in tags.getall('APIC'):
            if frame.type == FRONT:                     # a second "front cover": they are stored by size, so it could be
                frame.type = OTHER                      # shown instead of the new one
        desc = old.desc if old is not None else 'Cover'
        while f'APIC:{desc}' in tags:                   # one picture per description
            desc += ' '
        tags.add(id3.APIC(encoding=3, mime=image_mime(cover), type=FRONT, desc=desc, data=bytes(cover)))
    elif cover is not KEEP:
        _drop_unreadable(tags, 'APIC')
        tags.delall('APIC')
        if cover is not None:
            tags.add(id3.APIC(encoding=3, mime=image_mime(cover), type=FRONT, desc='Cover', data=cover))


def _apply_mp4(tags, changes: dict, cover):
    for key, value in changes.items():
        if key in MP4_KEYS:
            atom = MP4_KEYS[key]
            if key == 'genre':
                _drop(tags, 'gnre')
            values = _values(key, value, tags.get(atom))
            _drop(tags, atom)
            if value:
                tags[atom] = values
        elif key in ('track', 'disc'):
            atom = 'trkn' if key == 'track' else 'disk'
            _drop(tags, atom)
            number, total = split_number(value)
            if number or total:
                tags[atom] = [(number, total)]
        elif key == 'bpm':
            _drop(tags, MP4_BPM)
            if value:
                tags[MP4_BPM] = [whole_bpm(value)]
        elif key == 'key':
            for atom in _mp4_key_atoms(tags):
                del tags[atom]
            if value:
                tags[MP4_KEY] = [mp4.MP4FreeForm(value.encode('utf-8'))]
        elif key == 'explicit':
            _drop(tags, 'rtng')
            if value:
                tags['rtng'] = [1 if value == 'Explicit' else 2]
    if cover is not KEEP:
        others = list(tags.get('covr', []))[1:] if isinstance(cover, FrontCover) else []       # the first is the cover
        _drop(tags, 'covr')
        if cover is not None:
            fmt = mp4.MP4Cover.FORMAT_JPEG if image_mime(cover) == 'image/jpeg' else mp4.MP4Cover.FORMAT_PNG
            tags['covr'] = [mp4.MP4Cover(cover, imageformat=fmt), *others]


def _apply_vorbis(audio, changes: dict, cover):
    tags = audio.tags
    for key, value in changes.items():
        values = _values(key, value, next((tags[name] for name in VORBIS_KEYS[key] if name in tags), None))
        # A COMMENT with a separate DESCRIPTION beside it: only the comment is edited (v.8.10.0). An emptied one stays as
        # an empty entry, or the description would be shown as the comment.
        both = key == 'comment' and all(name in tags for name in VORBIS_KEYS[key])
        for name in VORBIS_KEYS[key][:1 if both else None]:
            _drop(tags, name)
        if key in VORBIS_TOTALS:
            for name in VORBIS_TOTALS[key]:
                _drop(tags, name)
            number, total = split_number(value)
            if number:
                tags[VORBIS_KEYS[key][0]] = [str(number)]
            if total:
                tags[VORBIS_TOTALS[key][0]] = [str(total)]
        elif key == 'explicit':
            if value:
                tags[ADVISORY] = ['1' if value == 'Explicit' else '2']
        elif value or both:
            tags[VORBIS_KEYS[key][0]] = values
    if cover is KEEP:
        return
    if isinstance(cover, FrontCover):
        old = _old_front(audio, 'vorbis', None)
    else:
        old = None
        for name in VORBIS_PICTURE_KEYS:
            _drop(tags, name)
        if isinstance(audio, flac.FLAC):
            audio.clear_pictures()
    if cover is None:
        return
    picture = flac.Picture()
    picture.type = FRONT
    picture.mime = image_mime(cover)
    picture.desc = old.desc if isinstance(old, flac.Picture) else 'Cover'
    picture.data = bytes(cover)
    if isinstance(audio, flac.FLAC) and len(picture.write()) >= 1 << 24:        # the most a FLAC block can hold
        raise TagError(texts.TAGS_COVER_TOO_BIG.format(size=math.ceil(len(cover) / (1 << 20))))
    if isinstance(old, flac.Picture):
        audio.metadata_blocks[next(n for n, block in enumerate(audio.metadata_blocks) if block is old)] = picture
        return
    if old is not None:                                     # in the text part: that one entry goes
        name, index = old
        for key in (name, *(['COVERARTMIME'] if name == 'COVERART' else [])):
            values = list(tags.get(key, []))
            if index < len(values):
                del values[index]
                _drop(tags, key)
                if values:
                    tags[key] = values
    if isinstance(audio, flac.FLAC):
        audio.add_picture(picture)
    else:
        tags['METADATA_BLOCK_PICTURE'] = [base64.b64encode(picture.write()).decode('ascii'),
                                          *tags.get('METADATA_BLOCK_PICTURE', [])]


def _apply_asf(audio, changes: dict, cover):
    tags = audio.tags
    for key, value in changes.items():
        if key == 'explicit':
            continue
        name = ASF_KEYS[key]
        values = _values(key, value, tags.get(name))
        _drop(tags, name)
        if value:
            tags[name] = values
    if cover is not KEEP:
        others = []
        if isinstance(cover, FrontCover):
            old, others = _old_front(audio, 'asf', None), list(tags.get('WM/Picture', []))
            if old is not None:
                del others[old]
        _drop(tags, 'WM/Picture')
        if cover is not None:
            tags['WM/Picture'] = [asf.ASFByteArrayAttribute(_asf_picture_pack(cover, image_mime(cover))), *others]


def _apply_wavpack(audio, changes: dict, cover):
    tags = audio.tags
    for key, value in changes.items():
        names = APE_KEYS[key]
        stored = next((list(tags[name]) for name in names if name in tags and tags[name].kind == apev2.TEXT), None)
        for name in names:
            _drop(tags, name)
        if value:
            tags[names[0]] = _values(key, _advisory(value) if key == 'explicit' else value, stored)
    if cover is not KEEP:
        old = _old_front(audio, 'ape', None)
        for name in ([old] if old else []) if isinstance(cover, FrontCover) else _ape_covers(tags):
            del tags[name]
        if cover is not None:
            name = b'Cover.jpg' if image_mime(cover) == 'image/jpeg' else b'Cover.png'
            tags[APE_COVER] = apev2.APEValue(name + b'\x00' + cover, apev2.BINARY)


def apply_fields(audio, kind: str, changes: dict, cover=KEEP):
    """Put ``changes`` (see ``write_tags``) into an opened file that has a tag section, without saving it. ID3 tags are
    taken as mutagen reads them (v2.4 names); ``write_tags`` edits them as stored instead."""
    if kind == 'id3':
        _apply_id3(audio.tags, changes, cover, 4)
    elif kind == 'mp4':
        _apply_mp4(audio.tags, changes, cover)
    elif kind == 'vorbis':
        _apply_vorbis(audio, changes, cover)
    elif kind == 'ape':
        _apply_wavpack(audio, changes, cover)
    else:
        _apply_asf(audio, changes, cover)


def write_tags(path, guard: OutputGuard, changes: dict | None = None, *, cover=KEEP,
               clear_all: bool = False, id3_version: int | None = None) -> TagInfo:
    """Edit tags of a file inside the output folder and return what was written.

    changes:   {field: value}; an empty value removes that tag.
    cover:     KEEP (unchanged), None (remove all pictures), a FrontCover (replace the front cover, keep every other
               picture) or image bytes (replace all with this one).
    clear_all: remove every tag and picture first, then apply ``changes`` and ``cover``.
    id3_version: 3 or 4 for ID3 formats; default keeps the file's version (new tags get 2.3).
    """
    path = guard.check(path)
    changes = {key: (value or '').strip() for key, value in (changes or {}).items()}
    unknown = set(changes) - set(FIELD_KEYS)
    if unknown:
        raise TagError(f'Unknown tag fields: {sorted(unknown)}')
    if 'explicit' in changes and changes['explicit'] not in EXPLICIT_VALUES:
        raise TagError("Explicit must be '', 'Explicit' or 'Clean'.")
    for key in ('track', 'disc'):
        if key in changes:
            split_number(changes[key])   # validates
    if 'bpm' in changes:
        changes['bpm'] = _check_bpm(changes['bpm'])
    if cover is not KEEP and cover is not None:
        cover = cover if isinstance(cover, FrontCover) else bytes(cover)
        image_mime(cover)

    _refuse_doubts(path, clear_all)
    audio = _open(path)
    name, kind = _format_name(audio, path)
    for key in ('track', 'disc'):
        numbers = split_number(changes.get(key, ''))
        if min(numbers) < 0 or kind == 'mp4' and max(numbers) > 65535:
            raise TagError(texts.TAGS_NUMBER_RANGE.format(value=changes[key]))

    if kind == 'id3' and name in ('WAV', 'AIFF'):
        # Fold WAV INFO / AIFF text chunks into ID3 so the file ends up with one consistent tag set. What ID3 cannot
        # hold, or what says something else, stays where it is (v.8.10.0).
        _mend_cut_off(path)
        if clear_all:
            strip_legacy_text(path)
        else:
            current = {key: '' for key in FIELD_KEYS}
            _read_id3(audio.tags, current)
            shown = read_legacy_text(path)
            folded = {key: value for key, value in shown.items()
                      if key not in changes and not current[key] and fits_id3(key, value)}
            current.update(folded)

            def gone(key, raw):
                text, certain = _decoded(raw)
                if key is None or not text:             # not ours, or the owner was shown nothing: it stays
                    return False
                if key in changes:                      # a second one (AIFF notes) was not shown, and not edited
                    return not changes[key] or text == shown.get(key)
                return certain and text == current[key]
            strip_legacy_text(path, gone)
            changes = {**folded, **changes}
        audio = _open(path)

    ape = None
    try:
        if name == 'MP3' and media.ape_region(path) is not None:
            ape = _read_ape(audio, path)
            if clear_all:
                _write_ape(path, None)
                ape = None
            elif ape is not None:
                if _apply_ape(ape, changes):
                    _write_ape(path, ape)
                # Most players look at ID3 only once there is one: the other fields must be in it too.
                current = {key: '' for key in FIELD_KEYS}
                _read_id3(audio.tags, current)
                changes = {**{key: value for key, value in _ape_fields(ape).items()
                              if key not in changes and not current[key] and fits_id3(key, value)}, **changes}
        if kind == 'id3':
            if isinstance(audio, aac.AAC):
                tags = _adts_id3(path)
                original = tags.version[1] if tags is not None else None
                if tags is None:
                    tags = id3.ID3()
            else:
                if audio.tags is None:
                    audio.add_tags()
                    original = None
                else:
                    original = audio.tags.version[1]
                tags = audio.tags
            version = id3_version or (4 if original == 4 else 3)
            if original is not None:
                audio, tags = _raw_id3(audio, path, version)
            if clear_all:
                tags.clear()
                tags.unknown_frames = []
            _apply_id3(tags, changes, None if clear_all and cover is KEEP else cover, version)
            wanted = _id3_contents(tags)
            if original != version:
                stored = {frame.HashKey for frame in tags.values() if frame.FrameID not in _CONVERTED}
                _convert_id3(tags, version)
                wanted = _id3_contents(tags) | {key: value for key, value in wanted.items() if key in stored}
            # v23_sep=None: several artists in an ID3v2.3 tag stay separate instead of becoming 'A/B' (v.8.10.0).
            if isinstance(audio, aac.AAC):
                tags.save(path, v2_version=version, v23_sep=None, v1=0 if clear_all else 1)
            elif isinstance(audio, mp3.MP3):
                audio.save(v2_version=version, v23_sep=None, v1=0 if clear_all else 1)
            else:
                audio.save(v2_version=version, v23_sep=None)
            _, written = _raw_id3(audio, path, version)
            _refuse_losses(path, wanted, _id3_contents(written))
            _refuse_losses(path, _ape_contents(ape), _ape_contents(_read_ape(audio, path)))
        else:
            if audio.tags is None:
                audio.add_tags()
            if clear_all:
                audio.tags.clear()
                getattr(audio.tags, '_failed_atoms', {}).clear()     # MP4 atoms mutagen could not read
                if isinstance(audio, flac.FLAC):
                    audio.clear_pictures()
            apply_fields(audio, kind, changes, None if clear_all and cover is KEEP else cover)
            if kind == 'vorbis':
                _refuse_odd_text(path, audio.tags)
            wanted = _contents(audio, kind)
            audio.save()
            _refuse_losses(path, wanted, _contents(_open(path), kind))
    except TagError:
        raise
    except Exception as error:
        raise TagError(texts.TAGS_NOT_WRITTEN.format(name=path.name, reason=error)) from error
    return read_tags(path)


def expected_fields(before: dict, changes: dict, clear_all: bool, can_explicit: bool) -> dict:
    """What read_tags should report after write_tags(changes, clear_all)."""
    result = {key: '' for key in FIELD_KEYS} if clear_all else dict(before)
    result.update(changes)
    if not can_explicit:
        result['explicit'] = ''
    return result


def same_fields(expected: dict, actual: dict) -> list[str]:
    """Differences between expected and actual tag values (track numbers and tempos compared as numbers, a tempo a
    format could only store whole counts as the same; several artists or genres one by one: 'A;B' is 'A; B')."""
    problems = []
    for key in FIELD_KEYS:
        want, got = (expected.get(key) or '').strip(), (actual.get(key) or '').strip()
        if key in ('track', 'disc'):
            try:
                if split_number(want) == split_number(got):
                    continue
            except TagError:
                pass
        if key == 'bpm' and bpm_text(want) and bpm_text(got) in (bpm_text(want), str(whole_bpm(want))):
            continue
        if key == 'date' and want and got:
            dw, dg = re.sub(r'\D', '', want), re.sub(r'\D', '', got)
            if len(dw) >= 4 and len(dg) >= 4 and (dw.startswith(dg) or dg.startswith(dw)):
                continue
        if want != got and not (key in SEVERAL and _parts(want) == _parts(got)):
            problems.append(texts.TAGS_CAME_OUT.format(field=texts.TAGS_FIELD_NAMES[key], got=got, want=want))
    return problems
