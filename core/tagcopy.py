"""Carries a song's tags over to its converted copy, whatever the two file types (v.8.10.0).

FFmpeg copies tags by its own names: a FLAC's BPM ends up in an MP3 as a text frame no DJ program looks at, an MP3's key
in a FLAC as "tkey", an M4A loses both. So the source is read here (``read``) and its tags are written into the finished
file under that file type's own names (``write``), over what FFmpeg put there:

- the same tag family on both sides (MP3 to AIFF, FLAC to Opus...): every tag exactly as stored, also the ones the app
  doesn't know (ratings, cue points of DJ programs), except those that describe the old file's encoding;
- another family: the app's own fields, the tags in ``MORE``, free-text tags under their own name, and the pictures.

Text that cannot be read (an old letter set, a title that names the wrong one) is never guessed at: the same family gets
its bytes as they are, for another one it counts as not kept (``Tags.odd``).

``write`` reads the result back and returns what is missing or different, so the owner is told. A source or a result
this module cannot open keeps what FFmpeg copied, compared the same way.
"""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from pathlib import Path

import mutagen
from mutagen import aiff, apev2, asf, flac, id3, mp3, mp4, oggflac, oggopus, oggvorbis, wave, wavpack
from mutagen._vorbis import VCommentDict

from . import media, tags
from .errors import MultitoolError, TagError

# Tags outside the app's fields that have a proper place in more than one family:
# name: (ID3 frame, Vorbis names (the first is written; also the free-text name in M4A and WavPack), M4A atom, WMA name)
MORE = {
    'composer': ('TCOM', ('COMPOSER',), '\xa9wrt', 'WM/Composer'),
    'label': ('TPUB', ('LABEL', 'PUBLISHER', 'ORGANIZATION'), '', 'WM/Publisher'),
    'ISRC': ('TSRC', ('ISRC',), '', 'WM/ISRC'),
    'remixer': ('TPE4', ('REMIXER', 'MIXARTIST'), '', 'WM/ModifiedBy'),
    'conductor': ('TPE3', ('CONDUCTOR',), '', 'WM/Conductor'),
    'lyricist': ('TEXT', ('LYRICIST',), '', 'WM/Writer'),
    'lyrics': ('USLT', ('LYRICS', 'UNSYNCEDLYRICS', 'UNSYNCED LYRICS'), '\xa9lyr', 'WM/Lyrics'),
    'copyright': ('TCOP', ('COPYRIGHT',), 'cprt', 'Copyright'),
    'grouping': ('TIT1', ('GROUPING',), '\xa9grp', 'WM/ContentGroupDescription'),
    'subtitle': ('TIT3', ('SUBTITLE',), '', 'WM/SubTitle'),
    'mood': ('TMOO', ('MOOD',), '', 'WM/Mood'),
    'language': ('TLAN', ('LANGUAGE',), '', 'WM/Language'),
    'original date': ('TDOR', ('ORIGINALDATE',), '', 'WM/OriginalReleaseTime'),
    'encoded by': ('TENC', ('ENCODEDBY', 'ENCODED_BY', 'ENCODED-BY'), '', 'WM/EncodedBy'),
    'compilation': ('TCMP', ('COMPILATION',), 'cpil', 'WM/IsCompilation'),
    'title sort': ('TSOT', ('TITLESORT', 'SORT_NAME', 'TITLE-SORT'), 'sonm', 'WM/TitleSortOrder'),
    'artist sort': ('TSOP', ('ARTISTSORT', 'SORT_ARTIST', 'ARTIST-SORT'), 'soar', 'WM/ArtistSortOrder'),
    'album sort': ('TSOA', ('ALBUMSORT', 'SORT_ALBUM', 'ALBUM-SORT'), 'soal', 'WM/AlbumSortOrder'),
    'album artist sort': ('TSO2', ('ALBUMARTISTSORT', 'SORT_ALBUM_ARTIST'), 'soaa', 'WM/AlbumArtistSortOrder'),
    'composer sort': ('TSOC', ('COMPOSERSORT', 'SORT_COMPOSER'), 'soco', 'WM/ComposerSortOrder'),
}
_FRAMES = {spec[0]: name for name, spec in MORE.items()}
_ATOMS = {spec[2]: name for name, spec in MORE.items() if spec[2]}
_ASF = {spec[3]: name for name, spec in MORE.items()}

# Every free-text name that means one of the above or one of the app's fields, in lower case.
_ALIASES = {'track': 'track', 'disc': 'disc'}
for _key, _names in tags.VORBIS_KEYS.items():
    _ALIASES.update({_name.lower(): _key for _name in _names})
for _key, _frame in tags.ID3_FRAMES.items():
    _ALIASES[_frame.lower()] = _key
for _key, _spec in MORE.items():
    _ALIASES.update({_name.lower(): _key for _name in (_spec[0], *_spec[1])})
_TOTALS = {name.lower(): key for key, names in tags.VORBIS_TOTALS.items() for name in names}

# What describes the old file rather than the song: never carried over, not worth a word.
_FRAMES_OF_THE_FILE = {'TSSE', 'TLEN', 'TSIZ', 'TFLT', 'TDTG', 'AENC', 'ASPI', 'MLLT', 'SEEK', 'ENCR', 'GRID', 'LINK'}
_NAMES_OF_THE_FILE = {'duration', 'creation_time', 'handler_name', 'vendor_id', 'timecode', 'number_of_frames',
                      'number_of_bytes', 'bps', 'gapless_playback', 'media_type', 'itunsmpb', 'accurateripresult',
                      'encoder_options'}
_CHAPTER = re.compile(r'chapter\d+(name|url)?$', re.I)
_APPLICATION = 2                                    # the FLAC block other programs keep data of their own in
_MAX_FLAC_PICTURE = 16 * 1024 * 1024 - 64 * 1024     # a FLAC block holds just under 16 MB

COVER = 'cover art'         # names used in the "not kept" note (core.texts.TAG_NAMES has the Spanish ones)
MORE_PICTURES = 'extra pictures'
SECOND_TAG = 'second tag'
OTHER_DATA = 'data of other programs'

# Container (FFmpeg's muxer) → the classes of file ``write`` may touch there.
_WRITABLE = {'mp3': mp3.MP3, 'wav': wave.WAVE, 'aiff': aiff.AIFF, 'ipod': mp4.MP4, 'mp4': mp4.MP4, 'flac': flac.FLAC,
             'ogg': (oggvorbis.OggVorbis, oggopus.OggOpus, oggflac.OggFLAC), 'opus': oggopus.OggOpus,
             'oga': (oggvorbis.OggVorbis, oggopus.OggOpus, oggflac.OggFLAC), 'wv': wavpack.WavPack, 'asf': asf.ASF}


@dataclass
class Picture:
    data: bytes
    type: int = 3           # 3 front cover, 4 back (the ID3 numbers, used by every family that has them)
    mime: str = ''
    desc: str = ''


@dataclass
class Tags:
    """The tags of one file under neutral names."""
    kind: str = ''                                          # id3 / mp4 / vorbis / asf / ape; '' = as FFmpeg lists them
    fields: dict[str, str] = field(default_factory=lambda: {key: '' for key in tags.FIELD_KEYS})
    more: dict[str, str] = field(default_factory=dict)      # MORE's names
    custom: dict[str, str] = field(default_factory=dict)    # free-text tags under their own name
    pictures: list[Picture] = field(default_factory=list)
    other: list[str] = field(default_factory=list)          # what only the same family can hold, by friendly name
    lost: list[str] = field(default_factory=list)           # what no converted file keeps (a FLAC's cue sheet)
    odd: list[str] = field(default_factory=list)            # text that cannot be read, by friendly name: in ``raw``
    old_text: list[bytes] = field(default_factory=list)     # such text in a WAV's or AIFF's old text chunks, as stored
    raw: object = None                                      # mutagen's own tags as stored, for the same family
    version: int = 0                                        # ID3v2.3 or v2.4, as ``raw`` is
    opus: bool = False                                      # its loudness tags count from Opus's own reference
    listed: bool = False                                    # being filled from ffprobe's list, with its sign for
                                                            # every letter that could not be read

    def __bool__(self):
        return bool(any(self.fields.values()) or self.more or self.custom or self.pictures or self.other or self.lost
                    or self.odd or getattr(self.raw, 'unknown_frames', None))

    def add(self, name: str, value, *, only_missing: bool = False):
        """One free-text tag: a field, one of MORE, or a tag of its own. ``only_missing``: known names only fill gaps."""
        value = str(value).strip('\x00')
        lower = name.lower()
        if self.listed and '\ufffd' in value:
            if not (_ALIASES.get(lower) and (self.fields.get(_ALIASES[lower]) or self.more.get(_ALIASES[lower]))):
                self.add_odd(name)
            return
        if lower.startswith('lyrics-'):                     # FFmpeg's name for lyrics with a language
            lower = 'lyrics'
        if not value.strip():
            return
        if lower == tags.ADVISORY.lower():
            self.fields['explicit'] = self.fields['explicit'] or tags.EXPLICIT_CODES.get(value.strip(), '')
            return
        if lower in _TOTALS:
            key = _TOTALS[lower]
            if self.fields[key] and '/' not in self.fields[key]:
                self.fields[key] += '/' + value.strip()
            return
        key = _ALIASES.get(lower)
        if key == 'bpm':
            value = tags.bpm_text(value)
        if key is not None:
            place = self.fields if key in self.fields else self.more
            if not place.get(key):
                place[key] = value
                return
            if only_missing or place[key] == value or key in ('track', 'disc', 'bpm', 'explicit'):
                return
        elif (lower in _NAMES_OF_THE_FILE or lower in tags._TECHNICAL or _CHAPTER.match(name)
              or lower.startswith(('id3v2_priv', '_statistics', 'r128_', 'mp3gain_'))
              or (only_missing and re.fullmatch(r'[TW][A-Z0-9]{3}', name))):
            return
        if not any(known.lower() == lower for known in self.custom):
            self.custom[name] = value

    def says_otherwise(self, name: str, value: str) -> bool:
        """Is something else stored for this tag than ``value``? (One of them is lost.) Capitals do not count, nor does
        a loudness measured twice (mp3gain)."""
        key = _ALIASES.get(name.lower())
        if name.lower().startswith('replaygain'):
            return False
        if key in self.fields:
            if key in ('track', 'disc') and '/' not in value:           # "3" says no more than "3/12"
                value += self.fields[key].partition('/')[1] + self.fields[key].partition('/')[2]
            return bool(tags.same_fields({**self.fields, key: value.lower()}, {**self.fields, key: self.fields[key].lower()}))
        held = self.more.get(key, '') if key else next(
            (text for known, text in self.custom.items() if known.lower() == name.lower()), '')
        return bool(held) and not _same_text(held.lower(), value.lower())

    def add_other(self, key: str):
        name = _friendly(key)
        if name and name not in self.other:
            self.other.append(name)

    def add_odd(self, key: str):
        name = _name_of(key)
        if name and name not in self.odd:
            self.odd.append(name)


def _friendly(key: str) -> str | None:
    if 'serato' in key.lower():
        return 'Serato data'
    special = {'SYLT': 'synced lyrics', 'GEOB': 'embedded files', 'TIPL': 'credits', 'TMCL': 'credits',
               'IPLS': 'credits', 'CHAP': None, 'CTOC': None}
    if key in special:
        return special[key]
    return 'web link' if re.fullmatch(r'W[A-Z]{3}', key) else tags._other_name(key)


_FIELD_ATOMS = {**{atom: key for key, atom in tags.MP4_KEYS.items()}, 'trkn': 'track', 'disk': 'disc', tags.MP4_BPM: 'bpm'}


def _name_of(key: str) -> str | None:
    """The friendly name of any stored tag, the app's own fields too (None: it only describes the file)."""
    if key in id3.Frames_2_2:
        key = id3.Frames_2_2[key].__base__.__name__
    if key.startswith(tags.MP4_FREEFORM):
        key = key[len(tags.MP4_FREEFORM):]
    if key in _FRAMES_OF_THE_FILE or key.lower() in _NAMES_OF_THE_FILE or _CHAPTER.match(key):
        return None
    if key in ('APIC', 'covr'):
        return COVER
    known = {'COMM': 'comment'}.get(key) or _FIELD_ATOMS.get(key) or _ATOMS.get(key) or _ALIASES.get(
        key.lower()) or _TOTALS.get(key.lower())
    if known in tags.LABELS:
        return 'BPM' if known == 'bpm' else tags.LABELS[known].lower()
    return known or _friendly(key)


# ---------- reading ----------

def read(path, info: dict | None = None, stream: dict | None = None) -> Tags:
    """The tags of a file. ``info`` / ``stream``: ffprobe's view of it (the same names for every file type), used for
    files mutagen cannot open or finds no tags in, and for what a WAV keeps outside its tag. Never raises for a file
    whose tags are damaged: FFmpeg's view is used then."""
    path = Path(path)
    listed = dict((info or {}).get('format', {}).get('tags') or {})
    if (info or {}).get('format', {}).get('format_name') == 'ogg':
        listed = dict((stream or {}).get('tags') or {})
    try:
        found = _read_file(path)
    except (MultitoolError, mutagen.MutagenError, ValueError, KeyError, IndexError, TypeError):
        found = None
    old = media.container(path) in ('wav', 'aiff')
    only_missing = found is not None                                # broadcast details, copyright... of a WAV
    if found is None or old:
        found = found or Tags()
        found.listed = True
        for name, value in listed.items():
            found.add(name, value, only_missing=only_missing)
        found.listed = False
    if old and found.odd:
        found.old_text = tags.unreadable_legacy_text(path)
    if found.kind in ('', 'vorbis') and _id3_says_more(path, found):
        found.lost.append(SECOND_TAG)
    return found


def _id3_says_more(path: Path, found: Tags) -> bool:
    """Does a FLAC have an ID3 tag, before or behind it, with something its own tags (``found``) do not say?"""
    if path.suffix.lower() != '.flac':
        return False
    known = {part.strip().lower() for value in (*found.fields.values(), *found.more.values(), *found.custom.values())
             for part in (value, *value.split('/'))}
    pictures = [picture.data for picture in found.pictures]
    with open(path, 'rb') as handle:
        front = handle.read(3) == b'ID3'
        handle.seek(-min(128, path.stat().st_size), 2)
        behind = handle.read()
    frames = {}
    if front:
        try:
            frames = id3.ID3(path, load_v1=False)
        except (mutagen.MutagenError, ValueError, KeyError, IndexError, TypeError):
            return True                                             # it cannot be read: say so rather than guess
    for frame in frames.values():
        if frame.FrameID == 'APIC':
            if found.kind and frame.data not in pictures:           # (without tags of its own, FFmpeg copies them)
                return True
        elif frame.FrameID not in _FRAMES_OF_THE_FILE:
            said = getattr(frame, 'genres', None) or getattr(frame, 'text', '\0')         # '\0': no text at all, so more
            said = [str(text).strip().lower() for text in (said if isinstance(said, list) else [said])]
            if any(text and text not in known and text.split('/')[0] not in known for text in said):
                return True
    if behind[:3] == b'TAG':                                        # its texts are cut off after 30 letters
        for field_ in (behind[3:33], behind[33:63], behind[63:93], behind[93:97], behind[97:125]):
            text = field_.split(b'\0')[0].decode('latin-1').strip().lower()
            if text and not any(value.startswith(text) for value in known):
                return True
    return False


def _read_file(path: Path) -> Tags | None:
    audio = tags._open(path)
    _name, kind = tags._format_name(audio, path)        # a TagError for what the app cannot tag
    raw = tags._id3_of(audio, path) if kind == 'id3' else audio.tags
    found = Tags(kind=kind, raw=raw, opus=isinstance(audio, oggopus.OggOpus))
    if kind == 'vorbis' and raw:
        _set_odd_aside(audio, path, found)
    if kind == 'id3' and raw is not None:
        for frame in [*raw.unknown_frames, *tags._unreadable_frames(path)]:
            found.add_odd(bytes(frame[:3 if raw.version[1] == 2 else 4]).rstrip(b'\0').decode('latin-1'))
    for atom in getattr(raw, '_failed_atoms', ()):      # of an M4A
        found.add_odd(atom)
    tagged = bool(raw or found.odd or getattr(raw, 'unknown_frames', None))
    found.fields = tags.fields_of(audio, kind, path, raw)[0]
    ape = tags._read_ape(audio, path)                   # an MP3's second tag, for what the first one does not say
    if ape is None and isinstance(audio, mp3.MP3) and media.ape_region(path) is not None:
        found.lost.append(SECOND_TAG)
    if isinstance(audio, mp3.MP3) and _has_lyrics3(path):
        found.lost.append('lyrics')
    if getattr(audio, 'cuesheet', None):
        found.lost.append('cue sheet')
    if any(block.code == _APPLICATION for block in getattr(audio, 'metadata_blocks', ())):
        found.lost.append(OTHER_DATA)
    pictures = getattr(audio, 'pictures', None)
    if not tagged and not ape and not pictures and not found.lost and not any(found.fields.values()):
        return None
    if tagged:
        _READERS[kind](raw, found)
    if ape:
        _read_ape(ape, found, only_missing=True)
    if kind == 'id3' and tagged:
        # As stored: mutagen's own reading and saving loses frames when it changes the version (see tags._raw_id3).
        stored = raw.version[1]
        found.version = 4 if stored == 4 else 3
        _audio, found.raw = tags._raw_id3(audio, path, found.version)
        if stored != found.version:
            tags._convert_id3(found.raw, found.version)
    for picture in pictures or []:
        found.pictures.append(Picture(picture.data, picture.type, picture.mime, picture.desc))
    return found


def _has_lyrics3(path: Path) -> bool:
    """An old kind of lyrics tag at the end of an MP3, before the ID3v1 tag if there is one."""
    with open(path, 'rb') as handle:
        handle.seek(-min(137, path.stat().st_size), 2)
        end = handle.read()
    return any(part.endswith((b'LYRICS200', b'LYRICSEND')) for part in (end, end[:-128]))


def _set_odd_aside(audio, path: Path, found: Tags):
    """Split what a FLAC, Ogg or Opus file says: ``audio.tags`` keeps the entries that can be read, ``found.raw`` has
    every one of them, the others as the bytes they are."""
    if not any('\ufffd' in value or '?' in name for name, value in audio.tags):
        return
    entries = tags.stored_text(audio, path)
    odd = [entry for entry in entries if _is_odd(entry)]
    if odd:
        found.raw = VCommentDict()
        found.raw.extend(entries)
        audio.tags[:] = [entry for entry in entries if not _is_odd(entry)]
        for name, _value in odd:
            found.add_odd(name)


def _is_odd(entry) -> bool:
    return any(isinstance(part, tags.StoredText) for part in entry)


def _odd_entries(raw) -> list[tuple[bytes, bytes]]:
    """The entries of FLAC or Ogg tags that cannot be read, as stored."""
    return [(name.encode(), value.encode()) for name, value in raw or () if _is_odd((name, value))]


def _read_id3(raw, found: Tags):
    known = set(tags.ID3_FRAMES.values())
    for frame in raw.values():
        name = frame.FrameID
        if name == 'APIC':
            if frame.mime == '-->':                         # a link to a picture, not a picture
                found.add_other('web link')
            else:
                found.pictures.append(Picture(frame.data, int(frame.type), frame.mime, frame.desc))
        elif name in known or name in _FRAMES_OF_THE_FILE or (name == 'COMM' and frame.desc == ''):
            continue
        elif name == 'USLT':
            found.more['lyrics'] = '\n\n'.join(filter(None, (found.more.get('lyrics'), frame.text)))
        elif name in _FRAMES:
            found.more[_FRAMES[name]] = tags._first_text(frame.text)
        elif name in ('TXXX', 'COMM') and frame.desc:
            found.add(frame.desc, tags._first_text(frame.text))
        else:
            found.add_other(frame.desc if name == 'GEOB' and 'serato' in frame.desc.lower() else name)
    found.more = {name: value for name, value in found.more.items() if value}


def _read_mp4(raw, found: Tags):
    known = {*tags.MP4_KEYS.values(), 'trkn', 'disk', 'rtng', tags.MP4_BPM, *tags._mp4_key_atoms(raw)}
    for atom, values in raw.items():
        if atom in known:
            continue
        if atom == 'covr':
            found.pictures += [Picture(bytes(value)) for value in values]
        elif atom == 'cpil':
            if values:
                found.more['compilation'] = '1'
        elif atom in _ATOMS:
            found.more[_ATOMS[atom]] = tags._first_text(values)
        elif atom.startswith(tags.MP4_FREEFORM):
            try:
                found.add(atom[len(tags.MP4_FREEFORM):], tags._first_text([bytes(v).decode('utf-8') for v in values]))
            except UnicodeDecodeError:
                found.add_other(atom[len(tags.MP4_FREEFORM):])
        else:
            found.add_other(atom.rsplit(':', 1)[-1] if 'serato' not in atom else 'serato')


def _read_vorbis(raw, found: Tags):
    grouped: dict[str, tuple[str, list[str]]] = {}
    for name, value in raw:
        grouped.setdefault(name.lower(), (name, []))[1].append(value)
    for lower, (name, values) in grouped.items():
        if lower in ('coverart', 'coverartmime'):
            if lower == 'coverart':
                found.pictures += [Picture(data) for data in map(_decoded, values) if data]
        elif lower == 'metadata_block_picture':
            for data in map(_decoded, values):
                try:
                    picture = flac.Picture(data)
                except (flac.error, TypeError):
                    continue
                found.pictures.append(Picture(picture.data, picture.type, picture.mime, picture.desc))
        else:
            found.add(name, tags._first_text(values))


def _decoded(text: str) -> bytes | None:
    try:
        return base64.b64decode(text)
    except ValueError:
        return None


def _read_ape(raw, found: Tags, only_missing: bool = False):
    for name, value in raw.items():
        if name.lower().startswith('cover art'):
            data = bytes(value.value).partition(b'\x00')[2]
            if only_missing and found.pictures:
                if all(picture.data != data for picture in found.pictures):
                    found.lost.append(MORE_PICTURES)
                continue
            found.pictures.append(Picture(data, tags.ape_picture_kind(name)))
        elif value.kind == apev2.TEXT:
            text = tags._first_text(list(value))
            found.add(name, text, only_missing=only_missing)
            if only_missing and found.says_otherwise(name, text):
                found.lost.append(SECOND_TAG)
        elif only_missing:                              # an MP3's second tag: no converted file gets such an entry
            if other := _friendly(name):
                found.lost.append(other)
        else:
            found.add_other(name)


def _read_asf(raw, found: Tags):
    known = set(tags.ASF_KEYS.values())
    for name in raw.keys():
        values = [value.value if hasattr(value, 'value') else value for value in raw[name]]
        if name in known:
            continue
        if name == 'WM/Picture':
            for data in filter(None, (tags._asf_picture_unpack(bytes(value)) for value in values)):
                found.pictures.append(Picture(data))
        elif name in _ASF:
            found.more[_ASF[name]] = tags._first_text(values)
        elif name.startswith('WM/') or any(isinstance(value, (bytes, bytearray)) for value in values):
            found.add_other(name)
        else:
            found.add(name, tags._first_text(values))
    found.more = {name: value for name, value in found.more.items() if value}


_READERS = {'id3': _read_id3, 'mp4': _read_mp4, 'vorbis': _read_vorbis, 'ape': _read_ape, 'asf': _read_asf}


# ---------- writing ----------

def writable(muxer: str) -> bool:
    """Whether ``write`` changes files of this container (else it only compares what FFmpeg copied)."""
    return muxer in _WRITABLE


def keeps_chapters(source: Tags, muxer: str) -> bool:
    """Whether chapters travel as ordinary tags: ID3 to WAV, Vorbis comments to FLAC and Ogg."""
    names = [key.upper() for key in source.raw.keys()] if source.raw else []
    return (source.kind == 'id3' and muxer == 'wav' and any(name.startswith('CHAP') for name in names)
            or source.kind == 'vorbis' and muxer in ('flac', 'ogg', 'oga') and any(name.startswith('CHAPTER') for name in names))


def write(path, source: Tags, muxer: str, cancel=None) -> list[str]:
    """Write ``source`` into a finished conversion (a temporary file nothing else uses) and return the friendly names
    of the tags it does not hold afterwards. Raises TagError when saving fails (the file may then be damaged)."""
    path = Path(path)
    audio = None
    if muxer in _WRITABLE:
        try:
            audio = tags._open(path)            # a WAV over 4 GB, for one, cannot be opened
        except TagError:
            audio = None
    if audio is None or not isinstance(audio, _WRITABLE[muxer]):
        info = media.probe(path, cancel=cancel)
        result = Tags(pictures=[Picture(b'')] * len(media.cover_streams(info)))
        for name, value in (_ogg_or_file_tags(info)).items():
            result.add(name, value)
        return missing(source, result, same=False) + source.odd
    _name, kind = tags._format_name(audio, path)
    same = source.kind == kind
    try:
        if audio.tags is None:
            audio.add_tags()
        _WRITERS[kind](audio, source, same)
        unread = _save(audio, path, kind, source if same else None)
    except mutagen.MutagenError as error:
        if error.args and isinstance(error.args[0], OSError):       # disk full, access denied: said in those words
            raise error.args[0] from error
        raise TagError(str(error)) from error
    result = _read_file(path) or Tags()
    return list(dict.fromkeys(missing(source, result, same) + unread + _odd_missing(source, result, same, path)))


def _odd_missing(source: Tags, result: Tags, same: bool, path: Path) -> list[str]:
    """The friendly names of the source's unreadable text, unless the result at ``path`` holds the same bytes."""
    if source.kind == 'vorbis' and same:
        kept = set(_odd_entries(source.raw)) <= set(_odd_entries(result.raw))
    elif media.container(path) in ('wav', 'aiff') and (source.old_text or source.kind == 'vorbis'):
        # Their old text chunks may hold any letters: FFmpeg put the bytes there as they are.
        stored = source.old_text or [value for _name, value in _odd_entries(source.raw)]
        kept = set(stored) <= set(tags.unreadable_legacy_text(path))
    else:                                       # ``_save`` compared the frames and atoms that were copied
        kept = same and source.raw is not None and not source.old_text
    return [] if kept else source.odd


def _ogg_or_file_tags(info: dict) -> dict:
    found = dict((info.get('format') or {}).get('tags') or {})
    for stream in media.audio_streams(info)[:1]:
        found.update({k: v for k, v in (stream.get('tags') or {}).items() if k not in found})
    return found


def _save(audio, path: Path, kind: str, same: Tags | None) -> list[str]:
    """Save, read the file again and compare everything, as ``tags.write_tags`` does. ``same``: a source of the same
    family. Returns the friendly names of what did not come out as written."""
    if kind != 'id3':
        wanted = tags._contents(audio, kind)
        audio.save()
        lost = tags._lost(wanted, tags._contents(tags._open(path), kind))
    else:
        # Version 2.3 is what players, cars and Windows read best; a v2.4 tag copied as it is stays v2.4.
        version = same.version if same is not None and same.version else 3
        if same is None or not same.version:            # made here, with mutagen's v2.4 names
            tags._convert_id3(audio.tags, version)
        wanted = tags._id3_contents(audio.tags)
        audio.save(v2_version=version, v23_sep=None)
        lost = tags._lost(wanted, tags._id3_contents(tags._raw_id3(audio, path, version)[1]))
    names = [key.split(':', 1)[1] if key.startswith(('TXXX:', 'COMM:')) else re.split('[: ]', key)[0] for key in lost]
    return [name for name in map(_friendly, names) if name]


def _each_field(audio, kind: str, source: Tags):
    """The app's own fields, one by one: a value this family cannot hold (track "A1" in an M4A) loses only itself."""
    for key, value in source.fields.items():
        if value:
            try:
                tags.apply_fields(audio, kind, {key: value})
            except (TagError, ValueError, TypeError):
                continue


def _write_id3(audio, source: Tags, same: bool):
    made = list(audio.tags.values())            # by FFmpeg
    audio.tags.clear()
    chapters = [frame for frame in made if frame.FrameID in ('CHAP', 'CTOC')]
    for frame in made:
        if frame.FrameID == 'TSSE' or frame in chapters or (frame.FrameID == 'APIC' and not source.pictures):
            audio.tags.add(frame)
    more, custom, pictures = source.more, source.custom, source.pictures
    if same and source.version:
        for frame in source.raw.values():
            if (frame.FrameID in _FRAMES_OF_THE_FILE or (chapters and frame.FrameID in ('CHAP', 'CTOC'))
                    or (frame.FrameID in ('COMM', 'TXXX') and frame.desc.lower() == 'itunsmpb')):
                continue
            audio.tags.add(frame)
        audio.tags.unknown_frames = list(source.raw.unknown_frames)
        audio.tags._unknown_v2_version = source.raw._unknown_v2_version
        # What the source keeps outside this tag (a WAV's text chunks, an MP3's APE tag).
        have, held = {key: '' for key in tags.FIELD_KEYS}, Tags()
        tags._read_id3(audio.tags, have)
        _read_id3(audio.tags, held)
        for frame in audio.tags.getall('TYER'):         # the year, by its v2.3 name
            have['date'] = have['date'] or str(frame)
        for key, value in source.fields.items():
            if value and not have[key]:
                try:
                    tags._apply_id3(audio.tags, {key: value}, tags.KEEP, source.version)
                except (TagError, ValueError, TypeError):
                    continue
        names = {name.lower() for name in held.custom}
        more = {name: value for name, value in more.items() if name not in held.more and name != 'original date'}
        custom = {name: value for name, value in custom.items() if name.lower() not in names}
        pictures = [] if held.pictures else pictures
    else:
        _each_field(audio, 'id3', source)
    used = set()
    for picture in pictures:
        desc = picture.desc
        while desc in used:                     # one frame per description
            desc += ' '
        used.add(desc)
        audio.tags.add(id3.APIC(encoding=3, mime=_mime(picture), type=picture.type, desc=desc, data=picture.data))
    for name, value in more.items():
        frame = MORE[name][0]
        if frame == 'USLT':
            audio.tags.add(id3.USLT(encoding=3, lang='eng', desc='', text=value))
        elif frame != 'TDOR' or re.match(r'\d{4}', value):
            audio.tags.add(getattr(id3, frame)(encoding=3, text=[value]))
    for name, value in custom.items():
        if name.lower().startswith('itun'):     # iTunes keeps its Sound Check values in comments
            audio.tags.add(id3.COMM(encoding=3, lang='eng', desc=name, text=[value]))
        else:
            audio.tags.add(id3.TXXX(encoding=3, desc=name, text=[value]))


def _write_mp4(audio, source: Tags, same: bool):
    made = {key: value for key, value in audio.tags.items()
            if key == '\xa9too' or (key == 'covr' and not source.pictures)}
    audio.tags.clear()
    getattr(audio.tags, '_failed_atoms', {}).clear()    # text FFmpeg copied that is not Unicode, as an M4A's must be
    audio.tags.update(made)
    if same:
        for atom, values in source.raw.items():
            if atom != '\xa9too' and not atom.lower().endswith(':itunsmpb'):
                audio.tags[atom] = values
        getattr(audio.tags, '_failed_atoms', {}).update(getattr(source.raw, '_failed_atoms', {}))   # not understood: kept
        return
    _each_field(audio, 'mp4', source)
    for name, value in source.more.items():
        _frame, names, atom, _asf = MORE[name]
        if atom == 'cpil':
            audio.tags[atom] = value.strip() not in ('0', 'False')
        elif atom:
            audio.tags[atom] = [value]
        else:
            audio.tags[tags.MP4_FREEFORM + names[0]] = [mp4.MP4FreeForm(value.encode('utf-8'))]
    for name, value in source.custom.items():
        audio.tags[tags.MP4_FREEFORM + name] = [mp4.MP4FreeForm(value.encode('utf-8'))]
    formats = {'image/jpeg': mp4.MP4Cover.FORMAT_JPEG, 'image/png': mp4.MP4Cover.FORMAT_PNG}
    covers = [mp4.MP4Cover(picture.data, imageformat=formats[_mime(picture)])
              for picture in sorted(source.pictures, key=lambda p: p.type != 3) if _mime(picture) in formats]
    if covers:
        audio.tags['covr'] = covers


def _write_vorbis(audio, source: Tags, same: bool):
    is_flac = isinstance(audio, flac.FLAC)
    made = [(name, value) for name, value in audio.tags
            if name.lower() == 'encoder' or _CHAPTER.match(name)
            or (name.lower() == 'metadata_block_picture' and not source.pictures)]
    chapters = any(_CHAPTER.match(name) for name, _value in made)
    audio.tags.clear()
    audio.tags.extend(made)
    if same:
        for name, value in source.raw or []:
            lower = name.lower()
            if (lower in ('encoder', 'encoder_options', 'waveformatextensible_channel_mask', 'metadata_block_picture',
                          'coverart', 'coverartmime') or (chapters and _CHAPTER.match(name))
                    or (lower.startswith('r128_') and not isinstance(audio, oggopus.OggOpus))):
                continue
            audio.tags.append((name, value))
    else:
        _each_field(audio, 'vorbis', source)
        named = {MORE[name][1][0]: value for name, value in source.more.items()}
        for name, value in {**named, **source.custom}.items():
            try:
                audio.tags[name] = [value]
            except (ValueError, KeyError):      # a name with accents: not allowed here
                continue
    if source.pictures and is_flac:
        audio.clear_pictures()
    for found in source.pictures:
        picture = flac.Picture()
        picture.data, picture.type, picture.mime, picture.desc = found.data, found.type, _mime(found), found.desc
        if not is_flac:
            audio.tags.append(('METADATA_BLOCK_PICTURE', base64.b64encode(picture.write()).decode('ascii')))
        elif len(found.data) < _MAX_FLAC_PICTURE:
            audio.add_picture(picture)


def _write_ape(audio, source: Tags, same: bool):
    made = {key: audio.tags[key] for key in list(audio.tags.keys()) if key.lower() == 'encoder'}
    audio.tags.clear()
    for key, value in made.items():
        audio.tags[key] = value
    if same:
        for key, value in source.raw.items():
            if key.lower() not in ('encoder', 'encoder settings', 'tool name', 'tool version'):
                audio.tags[key] = value
        return
    _each_field(audio, 'ape', source)
    named = {MORE[name][1][0]: value for name, value in source.more.items()}
    for name, value in {**named, **source.custom}.items():
        try:
            audio.tags[name] = value
        except (KeyError, ValueError, TypeError):
            continue
    for picture in source.pictures:
        key = {3: tags.APE_COVER, 0: tags.APE_COVER, 4: 'Cover Art (Back)'}.get(picture.type)
        if key and key not in audio.tags:
            suffix = b'.png' if _mime(picture) == 'image/png' else b'.jpg'
            audio.tags[key] = apev2.APEValue(b'Cover' + suffix + b'\x00' + picture.data, apev2.BINARY)


def _write_asf(audio, source: Tags, same: bool):
    # What FFmpeg wrote stays: a WMA mixes facts about its audio into its tags.
    if same:
        for name in source.raw.keys():
            if name.lower() not in tags._TECHNICAL:
                audio.tags[name] = source.raw[name]
        return
    _each_field(audio, 'asf', source)
    named = {MORE[name][3]: value for name, value in source.more.items()}
    for name, value in {**named, **source.custom}.items():
        audio.tags[name] = [value]
    if source.pictures:
        audio.tags['WM/Picture'] = [asf.ASFByteArrayAttribute(tags._asf_picture_pack(p.data, _mime(p)))
                                    for p in source.pictures]


_WRITERS = {'id3': _write_id3, 'mp4': _write_mp4, 'vorbis': _write_vorbis, 'ape': _write_ape, 'asf': _write_asf}


def _mime(picture: Picture) -> str:
    try:
        return tags.image_mime(picture.data)
    except TagError:
        return picture.mime if '/' in picture.mime else 'image/' + (picture.mime.lower() or 'unknown')


# ---------- what is missing ----------

def _same_text(a: str, b: str) -> bool:
    return ''.join(a.split()) == ''.join(b.split())         # line ends may differ


def missing(source: Tags, result: Tags, same: bool) -> list[str]:
    """Friendly names of what ``source`` has and ``result`` does not (or holds differently), each once."""
    lost = [tags.LABELS[key].lower() if key != 'bpm' else 'BPM' for key, value in source.fields.items()
            if value and tags.same_fields({**source.fields, key: value}, {**source.fields, key: result.fields[key]})]
    lost += [name for name, value in source.more.items() if not _same_text(value, result.more.get(name, ''))
             and not (name == 'original date' and result.more.get(name, '')[:4] == value[:4])]
    held = {name.lower(): value for name, value in result.custom.items()}
    for name, value in source.custom.items():
        if not _same_text(value, held.get(name.lower(), '')):
            lost.append(_friendly(name) or name)
    if source.pictures and not result.pictures:
        lost.append(COVER)
    elif len(result.pictures) < len(source.pictures):
        lost.append(MORE_PICTURES)
    lost += source.lost + ([] if same else source.other)
    if source.opus and not result.opus and source.raw and any(k.lower().startswith('r128_') for k in source.raw.keys()):
        lost.append('ReplayGain')
    return list(dict.fromkeys(lost))
