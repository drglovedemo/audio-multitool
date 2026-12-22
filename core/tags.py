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
import os
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

import mutagen
from mutagen import aac, aiff, apev2, asf, flac, id3, mp3, mp4, oggflac, oggopus, oggvorbis, wave, wavpack

from .errors import TagError
from .safety import OutputGuard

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

APE_KEYS = {'title': ['Title'], 'artist': ['Artist'], 'album': ['Album'], 'album_artist': ['Album Artist', 'ALBUMARTIST'],
            'track': ['Track'], 'disc': ['Disc'], 'date': ['Year', 'DATE'], 'genre': ['Genre'], 'comment': ['Comment'],
            'bpm': ['BPM'], 'key': ['INITIALKEY', 'KEY'], 'explicit': [ADVISORY]}     # found in any letter case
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
    raise TagError('Cover art must be a JPEG or PNG image.')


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
    raise TagError(f'Track/disc must look like 3 or 3/12, not {value!r}.')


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
    raise TagError(f'Year must look like 2024 or 2024-05-31, not {value!r}.')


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
        raise TagError(f'BPM must be a number such as 128 or 127.5, not {value!r}.')
    return bpm_text(value)


def join_number(number: int, total: int) -> str:
    if not number and not total:
        return ''
    return f'{number}/{total}' if total else str(number)


def _open(path: Path):
    try:
        # Raw AAC with an ID3 tag in front would be mistaken for MP3 by auto-detection.
        audio = aac.AAC(path) if path.suffix.lower() == '.aac' else mutagen.File(path)
    except mutagen.MutagenError as error:
        raise TagError(f'Cannot read tags of {path.name}: {error}') from error
    if audio is None:
        raise TagError(f'{path.name} is not a supported audio file.')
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

AIFF_TEXT = {b'NAME': 'title', b'AUTH': 'artist', b'ANNO': 'comment'}


def _iff_chunks(data: bytes):
    """Top-level chunks of a RIFF/WAVE (little-endian) or FORM/AIFF (big-endian) file."""
    if data[:4] == b'RIFF' and data[8:12] == b'WAVE':
        order = '<I'
    elif data[:4] == b'FORM' and data[8:12] in (b'AIFF', b'AIFC'):
        order = '>I'
    else:
        return None, []
    chunks, pos = [], 12
    while pos + 8 <= len(data):
        cid = data[pos:pos + 4]
        size = struct.unpack(order, data[pos + 4:pos + 8])[0]
        end = pos + 8 + size
        if end > len(data):
            break
        chunks.append((cid, pos, end + (size & 1)))
        pos = end + (size & 1)
    return order, chunks


def _decode(raw: bytes) -> str:
    raw = raw.split(b'\x00')[0]
    for encoding in ('utf-8', 'cp1252'):
        try:
            return raw.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    return ''


def _is_legacy(data: bytes, order: str, cid: bytes, start: int) -> bool:
    if order == '<I':
        return cid == b'LIST' and data[start + 8:start + 12] == b'INFO'
    return cid in AIFF_TEXT


def read_legacy_text(path: Path) -> dict[str, str]:
    """Tags stored in WAV LIST/INFO or AIFF NAME/AUTH/ANNO chunks (not ID3).

    Only the chunk headers and the (small) text chunks are read, not the audio, so
    loading a folder of large WAV/AIFF files doesn't read every file in full.
    """
    found = {}
    with open(path, 'rb') as handle:
        head = handle.read(12)
        if head[:4] == b'RIFF' and head[8:12] == b'WAVE':
            order = '<I'
        elif head[:4] == b'FORM' and head[8:12] in (b'AIFF', b'AIFC'):
            order = '>I'
        else:
            return {}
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
                    sub = body[at:at + 4]
                    sub_size = struct.unpack('<I', body[at + 4:at + 8])[0]
                    key = RIFF_INFO.get(sub)
                    if key and key not in found:
                        found[key] = _decode(body[at + 8:at + 8 + sub_size])
                    at += 8 + sub_size + (sub_size & 1)
            elif order == '>I' and cid in AIFF_TEXT and AIFF_TEXT[cid] not in found:
                found[AIFF_TEXT[cid]] = _decode(handle.read(size))
            pos = end + (size & 1)
    return {k: v for k, v in found.items() if v}


def strip_legacy_text(path: Path) -> bool:
    """Remove legacy text chunks from a WAV/AIFF copy. Returns True if any were removed."""
    data = path.read_bytes()
    order, chunks = _iff_chunks(data)
    keep = [(cid, s, e) for cid, s, e in chunks if not _is_legacy(data, order, cid, s)]
    if order is None or len(keep) == len(chunks):
        return False
    body = data[8:12] + b''.join(data[s:e] for _, s, e in keep)
    path.write_bytes(data[:4] + struct.pack(order, len(body)) + body)
    return True


# ---------- ASF picture structure ----------

def _asf_picture_pack(data: bytes, mime: str) -> bytes:
    return (struct.pack('<bI', 3, len(data)) + mime.encode('utf-16-le') + b'\x00\x00'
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
    comments = [f for f in tags.getall('COMM') if f.desc == '']
    if comments:
        comments.sort(key=lambda f: f.lang != 'eng')
        fields['comment'] = _first_text(comments[0].text)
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


def _ape_covers(tags) -> list[str]:
    return [key for key in (tags or {}).keys() if key.lower().startswith('cover art')]


def _read_ape(tags, fields):
    if tags is None:
        return 0
    for key, names in APE_KEYS.items():
        for name in names:
            if name in tags and tags[name].kind == apev2.TEXT:
                fields[key] = _first_text(list(tags[name]))
                break
    fields['explicit'] = EXPLICIT_CODES.get(fields['explicit'].strip(), '')
    return len(_ape_covers(tags))


def fields_of(audio, kind: str, path: Path, id3_tags=None) -> tuple[dict[str, str], int]:
    """The FIELDS of an opened file and how many pictures it has. ``id3_tags``: the ID3 tag, for kind 'id3'."""
    fields = {key: '' for key in FIELD_KEYS}
    if kind == 'id3':
        covers = _read_id3(id3_tags, fields)
        if isinstance(audio, (wave.WAVE, aiff.AIFF)):
            for key, value in read_legacy_text(path).items():
                fields[key] = fields[key] or value
    elif kind == 'mp4':
        covers = _read_mp4(audio.tags, fields)
    elif kind == 'vorbis':
        covers = _read_vorbis(audio, fields)
    elif kind == 'ape':
        covers = _read_ape(audio.tags, fields)
    else:
        covers = _read_asf(audio.tags, fields)
    fields['bpm'] = bpm_text(fields['bpm'])
    return fields, covers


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


def read_cover(path) -> tuple[bytes, str] | None:
    """The front cover (or the first picture) as (image bytes, mime type)."""
    path = Path(path)
    audio = _open(path)
    _, kind = _format_name(audio, path)
    images: list[tuple[int, bytes]] = []
    if kind == 'id3':
        tags = _id3_of(audio, path)
        for frame in (tags.getall('APIC') if tags is not None else []):
            images.append((frame.type, frame.data))
    elif kind == 'mp4':
        for cover in (audio.tags or {}).get('covr', []):
            images.append((3, bytes(cover)))
    elif kind == 'vorbis':
        for picture in getattr(audio, 'pictures', []):
            images.append((picture.type, picture.data))
        for value in (audio.tags or {}).get('METADATA_BLOCK_PICTURE', []):
            try:
                picture = flac.Picture(base64.b64decode(value))
                images.append((picture.type, picture.data))
            except Exception:
                continue
        for value in (audio.tags or {}).get('COVERART', []):
            try:
                images.append((3, base64.b64decode(value)))
            except Exception:
                continue
    elif kind == 'ape':
        for key in _ape_covers(audio.tags):         # a file name, a zero byte, then the picture
            data = bytes(audio.tags[key].value).partition(b'\x00')[2]
            images.append((3 if key.lower() == APE_COVER.lower() else 0, data))
    else:
        for value in (audio.tags or {}).get('WM/Picture', []):
            data = _asf_picture_unpack(bytes(value.value))
            if data:
                images.append((3, data))
    if not images:
        return None
    images.sort(key=lambda item: item[0] != 3)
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
                if frame.desc.upper() in text_handled and frame_id == 'TXXX':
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


# ---------- writing ----------

def _drop(tags, key):
    if key in tags:
        del tags[key]


def _apply_id3(tags: id3.ID3, changes: dict, cover):
    for key, value in changes.items():
        if key == 'comment':
            for frame in [f for f in tags.getall('COMM') if f.desc == '']:
                tags.delall('COMM:' + frame.desc + ':' + frame.lang)
            tags.delall('COMM::eng')
            if value:
                tags.add(id3.COMM(encoding=3, lang='eng', desc='', text=[value]))
        elif key == 'explicit':
            tags.delall('TXXX:' + ADVISORY)
            if value:
                tags.add(id3.TXXX(encoding=3, desc=ADVISORY, text=['1' if value == 'Explicit' else '2']))
        else:
            frame_id = ID3_FRAMES[key]
            tags.delall(frame_id)
            for frame in tags.getall('TXXX'):
                if frame.desc.upper() in ID3_TEXT_NAMES.get(key, ()):
                    tags.delall(frame.HashKey)
            if frame_id == 'TDRC':
                tags.delall('TYER')
                tags.delall('TDAT')
                value = id3_date(value)
            if value:
                tags.add(getattr(id3, frame_id)(encoding=3, text=[value]))
    if cover is not KEEP:
        tags.delall('APIC')
        if cover is not None:
            tags.add(id3.APIC(encoding=3, mime=image_mime(cover), type=3, desc='Cover', data=cover))


def _apply_mp4(tags, changes: dict, cover):
    for key, value in changes.items():
        if key in MP4_KEYS:
            atom = MP4_KEYS[key]
            if key == 'genre':
                _drop(tags, 'gnre')
            _drop(tags, atom)
            if value:
                tags[atom] = [value]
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
        _drop(tags, 'covr')
        if cover is not None:
            fmt = mp4.MP4Cover.FORMAT_JPEG if image_mime(cover) == 'image/jpeg' else mp4.MP4Cover.FORMAT_PNG
            tags['covr'] = [mp4.MP4Cover(cover, imageformat=fmt)]


def _apply_vorbis(audio, changes: dict, cover):
    tags = audio.tags
    for key, value in changes.items():
        for name in VORBIS_KEYS[key]:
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
        elif value:
            tags[VORBIS_KEYS[key][0]] = [value]
    if cover is not KEEP:
        for name in VORBIS_PICTURE_KEYS:
            _drop(tags, name)
        if isinstance(audio, flac.FLAC):
            audio.clear_pictures()
        if cover is not None:
            picture = flac.Picture()
            picture.type = 3
            picture.mime = image_mime(cover)
            picture.desc = 'Cover'
            picture.data = cover
            if isinstance(audio, flac.FLAC):
                audio.add_picture(picture)
            else:
                tags['METADATA_BLOCK_PICTURE'] = [base64.b64encode(picture.write()).decode('ascii')]


def _apply_asf(tags, changes: dict, cover):
    for key, value in changes.items():
        if key == 'explicit':
            continue
        name = ASF_KEYS[key]
        _drop(tags, name)
        if value:
            tags[name] = [value]
    if cover is not KEEP:
        _drop(tags, 'WM/Picture')
        if cover is not None:
            tags['WM/Picture'] = [asf.ASFByteArrayAttribute(_asf_picture_pack(cover, image_mime(cover)))]


def _apply_ape(tags, changes: dict, cover):
    for key, value in changes.items():
        for name in APE_KEYS[key]:
            _drop(tags, name)
        if key in ('track', 'disc'):
            value = join_number(*split_number(value))
        elif key == 'explicit' and value:
            value = '1' if value == 'Explicit' else '2'
        if value:
            tags[APE_KEYS[key][0]] = value
    if cover is not KEEP:
        for name in _ape_covers(tags):
            del tags[name]
        if cover is not None:
            name = b'Cover.jpg' if image_mime(cover) == 'image/jpeg' else b'Cover.png'
            tags[APE_COVER] = apev2.APEValue(name + b'\x00' + cover, apev2.BINARY)


def apply_fields(audio, kind: str, changes: dict, cover=KEEP):
    """Put ``changes`` (see ``write_tags``) into an opened file that has a tag section, without saving it."""
    if kind == 'id3':
        _apply_id3(audio.tags, changes, cover)
    elif kind == 'mp4':
        _apply_mp4(audio.tags, changes, cover)
    elif kind == 'vorbis':
        _apply_vorbis(audio, changes, cover)
    elif kind == 'ape':
        _apply_ape(audio.tags, changes, cover)
    else:
        _apply_asf(audio.tags, changes, cover)


# In ID3v2.3 only by habit (iTunes and others write them there): mutagen would throw them away.
_V23_EXTRAS = ('TSOA', 'TSOP', 'TSOT', 'TMOO', 'TSST')


def make_v23(tags: id3.ID3):
    """Turn an ID3 tag into version 2.3, keeping the sort names and the mood."""
    extras = [frame for name in _V23_EXTRAS for frame in tags.getall(name)]
    tags.update_to_v23()
    for frame in extras:
        tags.add(frame)


def write_tags(path, guard: OutputGuard, changes: dict | None = None, *, cover=KEEP,
               clear_all: bool = False, id3_version: int | None = None) -> TagInfo:
    """Edit tags of a file inside the output folder and return what was written.

    changes:   {field: value}; an empty value removes that tag.
    cover:     KEEP (unchanged), None (remove all pictures) or image bytes (replace all with this one).
    clear_all: remove every tag and picture first, then apply ``changes`` and ``cover``.
    id3_version: 3 or 4 for ID3 formats; default keeps the file's version (new tags get 2.3).
    """
    path = guard.check(path)
    changes = dict(changes or {})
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
        cover = bytes(cover)
        image_mime(cover)

    audio = _open(path)
    name, kind = _format_name(audio, path)

    if kind == 'id3' and name in ('WAV', 'AIFF'):
        # Fold WAV INFO / AIFF text chunks into ID3 so the file ends up with one consistent tag set.
        info = read_legacy_text(path)
        if info and strip_legacy_text(path):
            if not clear_all:
                current = read_tags(path).fields
                for key, value in info.items():
                    if key not in changes and not current.get(key):
                        changes[key] = value
            audio = _open(path)

    try:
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
            if clear_all:
                tags.clear()
            _apply_id3(tags, changes, None if clear_all and cover is KEEP else cover)
            version = id3_version or (4 if original == 4 else 3)
            if version == 3:
                make_v23(tags)
            if isinstance(audio, aac.AAC):
                tags.save(path, v2_version=version, v1=0 if clear_all else 1)
            elif isinstance(audio, mp3.MP3):
                audio.save(v2_version=version, v1=0 if clear_all else 1)
            else:
                audio.save(v2_version=version)
        else:
            if audio.tags is None:
                audio.add_tags()
            if clear_all:
                audio.tags.clear()
                if isinstance(audio, flac.FLAC):
                    audio.clear_pictures()
            apply_fields(audio, kind, changes, None if clear_all and cover is KEEP else cover)
            audio.save()
    except TagError:
        raise
    except Exception as error:
        raise TagError(f'Could not write tags to {path.name}: {error}') from error
    return read_tags(path)


def expected_fields(before: dict, changes: dict, clear_all: bool, can_explicit: bool) -> dict:
    """What read_tags should report after write_tags(changes, clear_all)."""
    result = {key: '' for key in FIELD_KEYS} if clear_all else dict(before)
    result.update(changes)
    if not can_explicit:
        result['explicit'] = ''
    return result


def same_fields(expected: dict, actual: dict) -> list[str]:
    """Differences between expected and actual tag values (track numbers and tempos compared as numbers; a tempo a
    format could only store whole counts as the same)."""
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
        if want != got:
            problems.append(f'{LABELS[key]} came out as {got!r} instead of {want!r}')
    return problems
