"""Which bytes of a file are certainly a tag, and which must count as sound (v.8.10.0). Read-only.

A tag says itself how long it is. When that number is wrong (a damaged file, a careless program), "the tag" covers real
music: removing it cuts the song, and a sound check that skips the same bytes sees nothing. So nothing is skipped here
only because a tag says so: every skipped part has to prove that it is one. What cannot prove it counts as sound, and
``Layout.doubts`` names it, so ``tags.write_tags`` leaves such a file alone and says why.

  MP3, AAC, WavPack   the ID3v2 tag in front, the APEv2 and ID3v1 tags at the end
  FLAC                the metadata blocks in front
  WAV, AIFF           the ID3 and text chunks

The other formats (M4A, Ogg, WMA) have no layout: ``media.packet_fingerprint`` finds their sound by itself, not by the
size of a tag.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import struct
from dataclasses import dataclass

from .errors import Cancelled

ID3, ID3V1, APE, BLOCKS, CHUNKS = 'id3', 'id3v1', 'ape', 'blocks', 'chunks'      # what ``doubts`` can name
AIFF_TEXT = {b'NAME': 'title', b'AUTH': 'artist', b'ANNO': 'comment'}


@dataclass(frozen=True)
class Layout:
    sound: tuple[tuple[int, int], ...]          # byte ranges: the sound, and everything that may be sound
    ape: tuple[int, int] | None = None          # a proven APEv2 tag
    ape_readable: bool = False                  # its entries are whole too, and as many as it says
    doubts: frozenset[str] = frozenset()        # tags that claim bytes without proving they are only a tag


# ---------- MPEG and ADTS frames ----------

_KBPS = {'1-1': (32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448),
         '1-2': (32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
         '1-3': (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
         '2-1': (32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256),
         '2-3': (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}
_KBPS['2-2'] = _KBPS['2-3']
_SYNC = re.compile(rb'\xff(?=[\xe0-\xff])')
FRAMES_IN_A_ROW = 4         # that many, each where the one before ends, are sound and no coincidence
ODD_LETTERS = 8             # an ID3v1 tag with so many control characters at most still counts as text, given more proof


def _frame(data: bytes, at: int) -> tuple[int, tuple] | None:
    """(length, kind) of the MP3 or raw AAC frame whose header is at ``at``, or None if there is none."""
    head = data[at:at + 6]
    if len(head) < 6 or head[0] != 0xFF or head[1] & 0xE0 != 0xE0:
        return None
    if head[1] & 0xF6 == 0xF0:                  # AAC (ADTS)
        length = (head[3] & 3) << 11 | head[4] << 3 | head[5] >> 5
        return (length, ('aac', head[1], head[2] & 0xFC)) if length > 7 and head[2] >> 2 & 15 < 13 else None
    version, layer, rate = head[1] >> 3 & 3, 4 - (head[1] >> 1 & 3), head[2] >> 2 & 3
    if version == 1 or layer == 4 or rate == 3 or not 0 < head[2] >> 4 < 15:
        return None
    bits = _KBPS[f'{1 if version == 3 else 2}-{layer}'][(head[2] >> 4) - 1] * 1000
    hertz = (44100, 48000, 32000)[rate] >> {3: 0, 2: 1, 0: 2}[version]
    padding = head[2] >> 1 & 1
    if layer == 1:
        length = (12 * bits // hertz + padding) * 4
    else:
        length = (72 if layer == 3 and version != 3 else 144) * bits // hertz + padding
    return length, ('mpeg', version, layer, rate)


def _in_a_row(data: bytes, at: int) -> tuple[int, int]:
    """(how many frames of one kind follow each other from ``at``, at most FRAMES_IN_A_ROW; where the last one ends)"""
    kind, count = None, 0
    while count < FRAMES_IN_A_ROW and (frame := _frame(data, at)) and kind in (None, frame[1]):
        kind, count, at = frame[1], count + 1, at + frame[0]
    return count, at


def holds_frames(data: bytes) -> bool:
    """Is there MP3 or AAC sound in ``data``: several frames in a row?"""
    return any(_in_a_row(data, found.start())[0] == FRAMES_IN_A_ROW for found in _SYNC.finditer(data))


# ---------- ID3v2 ----------

_FRAME_NAME = re.compile(rb'[A-Z0-9]{3}[A-Z0-9\x00]')       # a zero: an ID3v2.2 name in a v2.3 tag


@dataclass(frozen=True)
class StoredFrame:
    """One ID3v2 frame as it is in the file."""
    name: str
    flags: int
    data: bytes


def id3_frames(tag: bytes) -> tuple[object, list[StoredFrame], bytes] | None:
    """(mutagen's header, the frames, what comes after them) of an ID3v2 tag, read with the sizes mutagen uses. After
    them there should only be zeros. None: the header itself makes no sense."""
    from mutagen import MutagenError
    from mutagen.id3 import _tags
    try:
        header = _tags.ID3Header(io.BytesIO(tag))
    except (MutagenError, EOFError):
        return None
    body = tag[10 + (4 + len(header._extdata) if header.f_extended else 0):]
    version = header.version[1]
    if version < 4 and header.f_unsynch:
        try:
            body = _tags.unsynch.decode(body)
        except ValueError:
            pass                                # as mutagen: some programs only say so
    number = _tags.determine_bpi(body, _tags.Frames) if version == 4 else int
    length, name_length = (6, 3) if version == 2 else (10, 4)
    frames, at = [], 0
    while len(body) - at >= length and body[at:at + name_length].strip(b'\0'):
        if version == 2:
            name, size, flags = body[at:at + 3], int.from_bytes(body[at + 3:at + 6]), 0
            good = _FRAME_NAME.fullmatch(name + b'\0')
        else:
            name, size, flags = struct.unpack('>4sLH', body[at:at + 10])
            size, good = number(size), _FRAME_NAME.fullmatch(name)
        if not good or size > len(body) - at - length:
            break
        at += length
        frames.append(StoredFrame(name.rstrip(b'\0').decode('ascii'), flags, body[at:at + size]))
        at += size
    return header, frames, body[at:].rstrip(b'\0') and body[at:]


def _id3_size(head: bytes) -> int | None:
    """The length of the ID3v2 tag that begins with these 10 bytes, by its own account (None: there is no tag)."""
    if len(head) < 10 or head[:3] != b'ID3':
        return None
    return 10 + (head[6] << 21 | head[7] << 14 | head[8] << 7 | head[9])


def _proven_id3(handle, start: int, length: int) -> int | None:
    """Where the ID3v2 tag at ``start`` ends, if everything up to there is certainly the tag."""
    handle.seek(start)
    head = handle.read(10)
    end = start + (_id3_size(head) or length)
    if len(head) < 10 or any(byte & 0x80 for byte in head[6:]) or end > length:
        return None
    handle.seek(start)
    tag = handle.read(end - start)
    if head[5] & 0x10:                          # a footer: the header again, spelled the other way round
        if handle.read(10) != b'3DI' + head[3:]:
            return None
        end += 10
    read = id3_frames(tag)
    if read is None or holds_frames(tag):
        return None
    if read[2]:
        handle.seek(end)
        if not _only_litter(read[2], tag, handle.read(FRAMES_IN_A_ROW * 4096)):
            return None
    return end


def _only_litter(rest: bytes, tag: bytes, after: bytes) -> bool:
    """Some programs leave bits of an older, longer tag behind the last frame. That is no sound if the sound goes on
    frame by frame right after the tag, and no frame in those bits leads up to that place. With the name of a frame in
    it, it may be a tag that is damaged half-way: what is behind the damage would be lost."""
    from mutagen.id3 import Frames, Frames_2_2
    names = {name.encode() for name in Frames} | {name.encode() + b'\0' for name in Frames_2_2}
    if any(match[1] in names for match in re.finditer(rb'(?=([A-Z0-9]{3}[A-Z0-9\0]))', rest)):
        return False
    if _in_a_row(after, 0)[0] < FRAMES_IN_A_ROW:
        return False
    end = tag[-len(rest):] + after
    return not any(_leads_to(end, found.start(), len(rest)) for found in _SYNC.finditer(end, 0, len(rest)))


def _leads_to(data: bytes, at: int, place: int) -> bool:
    while at < place and (frame := _frame(data, at)):
        at += frame[0]
    return at == place


def stored_id3(path) -> tuple[object, list[StoredFrame], bytes] | None:
    """``id3_frames`` of the ID3v2 tag of an MP3, AAC, WAV or AIFF file (None: no tag)."""
    with open(path, 'rb') as handle:
        order, chunks, _length = iff_chunks(handle)
        start = 0
        if order is not None:
            start = next((chunk.start + 8 for chunk in chunks if chunk.id.lower() == b'id3 '), None)
            if start is None:
                return None
        handle.seek(start)
        size = _id3_size(handle.read(10))
        if size is None:
            return None
        handle.seek(start)
        return id3_frames(handle.read(size))


# ---------- the tags at the end ----------

def _odd_letters(tag: bytes) -> int:
    """128 bytes that begin with TAG: how many control characters its fields hold before their first zero. 0: readable
    text, as sound never is."""
    fields = (tag[3:33], tag[33:63], tag[63:93], tag[93:97], tag[97:127])
    return sum(byte < 32 and byte not in b'\t\n\r' for field in fields for byte in field.partition(b'\0')[0])


def _sound_ends_with(data: bytes) -> bool:
    """Do several frames of one kind in a row end exactly where ``data`` ends?"""
    for found in _SYNC.finditer(data):
        kind, count, at = None, 0, found.start()
        while (frame := _frame(data, at)) and kind in (None, frame[1]):
            kind, count, at = frame[1], count + 1, at + frame[0]
        if at == len(data) and count >= FRAMES_IN_A_ROW:
            return True
    return False


def _ape_entries(body: bytes) -> int | None:
    """How many APEv2 entries fill ``body`` exactly, or None if they do not."""
    at = count = 0
    while at < len(body):
        size = int.from_bytes(body[at:at + 4], 'little')
        end = body.find(b'\0', at + 8, at + 8 + 256)
        name = body[at + 8:end]
        if end < 0 or len(name) < 2 or any(not 32 <= byte <= 126 for byte in name) or end + 1 + size > len(body):
            return None
        at, count = end + 1 + size, count + 1
    return count


def _ape(at, start: int, end: int) -> tuple[int, bool] | None:
    """(where the APEv2 tag that ends at ``end`` begins, are its entries whole) or None: there is none that is proven."""
    footer = at(end - 32, 32)
    if len(footer) < 32 or footer[:8] != b'APETAGEX':
        return None
    size, stated = struct.unpack('<II', footer[12:20])      # the size counts the footer, not the header
    begin = end - size
    body = at(begin, size - 32) if size >= 32 and begin >= start else None
    readable = body is not None and _ape_entries(body) == stated
    header = at(begin - 32, 32)
    has_header = header[:8] == b'APETAGEX' and header[8:20] == footer[8:20]
    if body is None or not (readable or has_header) or holds_frames(body):
        return None
    return begin - (32 if has_header else 0), readable


def _tagged_stream(handle, length: int) -> Layout:
    """MP3, AAC, WavPack: sound with tags in front and behind."""
    doubts = set()

    def at(position, count):
        if position < start:
            return b''
        handle.seek(position)
        return handle.read(count)

    start, first = 0, True
    while at(start, 3) == b'ID3':
        end = _proven_id3(handle, start, length)
        if end is None:
            if first:                           # a second one is never written to: it only counts as sound
                doubts.add(ID3)
            break
        start, first = end, False
    end = length
    last = at(end - 128, 128)
    if last[:3] == b'TAG' and at(end - 131, 8) != b'APETAGEX':      # else it is an APEv2 tag of 131 bytes
        odd, before = _odd_letters(last), end - 128
        near = max(start, before - FRAMES_IN_A_ROW * 4096)
        if not odd or odd <= ODD_LETTERS and (_ape(at, start, before) or _sound_ends_with(at(near, before - near))):
            end -= 128
        else:
            doubts.add(ID3V1)
    tag_end = end
    if at(end - 9, 9) == b'LYRICS200' and at(end - 15, 6).isdigit():
        tag_end -= 15 + int(at(end - 15, 6))
    if at(tag_end - 32, 8) != b'APETAGEX':
        return Layout(((start, end),), doubts=frozenset(doubts))
    found = _ape(at, start, tag_end)
    if found is None:
        return Layout(((start, end),), doubts=frozenset(doubts | {APE}))
    begin, readable = found
    return Layout(((start, begin), (tag_end, end)), (begin, tag_end), readable, frozenset(doubts))


# ---------- FLAC ----------

def _flac(handle, start: int, length: int) -> Layout:
    """The sound begins after the last metadata block. Proof: a frame begins there, and it is the song's first one, or
    the empty blocks (the only ones a save drops) really are empty."""
    at, last, empty = start + 4, False, True
    while not last:
        handle.seek(at)
        head = handle.read(4)
        size = int.from_bytes(head[1:4])
        if len(head) < 4 or at + 4 + size > length:
            return Layout(((start, length),), doubts=frozenset({BLOCKS}))
        if head[0] & 0x7F == 1:
            empty = empty and not handle.read(size).strip(b'\0')
        last, at = bool(head[0] & 0x80), at + 4 + size
    handle.seek(at)
    frame = handle.read(5)
    begins = len(frame) == 5 and frame[0] == 0xFF and frame[1] & 0xFE == 0xF8
    if begins and (frame[4] == 0 or empty):
        return Layout(((at, length),))
    return Layout(((start, length),), doubts=frozenset({BLOCKS}))


# ---------- WAV and AIFF ----------

@dataclass(frozen=True)
class Chunk:
    id: bytes
    start: int                  # where its 8-byte header is
    last: int                   # where its contents end (at the end of the file if it claims more)
    end: int                    # where the next one begins: an odd length is followed by one empty byte
    whole: bool                 # False: a recording that was cut off, it claims more than the file has


def iff_chunks(handle) -> tuple[str | None, list[Chunk], int]:
    """(byte order, top-level chunks, file length) of a RIFF/WAVE (little-endian) or FORM/AIFF (big-endian) file; the
    order is None for anything else. Only the headers are read."""
    length = os.fstat(handle.fileno()).st_size
    handle.seek(0)
    head = handle.read(12)
    if head[:4] == b'RIFF' and head[8:12] == b'WAVE':
        order = '<I'
    elif head[:4] == b'FORM' and head[8:12] in (b'AIFF', b'AIFC'):
        order = '>I'
    else:
        return None, [], length
    chunks, at = [], 12
    while at + 8 <= length:
        handle.seek(at)
        header = handle.read(8)
        size = struct.unpack(order, header[4:])[0]
        last = at + 8 + size
        chunks.append(Chunk(header[:4], at, min(last, length), min(last + (size & 1), length), last <= length))
        at = last + (size & 1)
    return order, chunks, length


_PLAIN = {b'fmt ', b'data', b'fact', b'ds64', b'PEAK', b'JUNK', b'junk', b'PAD ', b'FLLR', b'COMM', b'SSND', b'FVER', b'CHAN',
          b'(c) '}                                  # the sound, facts about it, padding, and text FFmpeg reads


def _named_chunks(handle, order: str):
    """``iff_chunks`` one by one, also of a WAV made for more than 4 GB (RF64, BW64: the sound's length is in 'ds64').
    Ends at the first one without a proper name: stray bytes, or the sound of a recording that was cut off."""
    length = os.fstat(handle.fileno()).st_size
    at, sound = 12, None
    while at + 8 <= length:
        handle.seek(at)
        header = handle.read(8)
        if not all(0x20 <= byte < 0x7F for byte in header[:4]):
            return
        size = struct.unpack(order, header[4:])[0]
        if header[:4] == b'ds64':
            sound = int.from_bytes(handle.read(16)[8:], 'little')
        elif header[:4] == b'data' and size == 0xFFFFFFFF and sound is not None:
            size = sound
        last = at + 8 + size
        yield Chunk(header[:4], at, min(last, length), min(last + (size & 1), length), last <= length)
        at = last + (size & 1)


def _says_nothing(handle, chunk: Chunk) -> bool:
    """A sampler's or a recorder's chunk that is there but empty: no loops, no cue points, only zeros."""
    if chunk.last - chunk.start > 64 * 1024:
        return False
    handle.seek(chunk.start + 8)
    data = handle.read(chunk.last - chunk.start - 8)
    if chunk.id == b'smpl' and len(data) >= 36:         # the root note (60 = not set), its fine tuning, loops, own data
        note, tuning, loops, own = (struct.unpack_from('<I', data, at)[0] for at in (12, 16, 28, 32))
        return note in (0, 60) and not (tuning or loops or own)
    if chunk.id == b'cue ':
        return not any(data[:4])
    if chunk.id == b'bext':
        data = data[:346] + data[348:]                  # without its version number
    return not any(data)


def extra_chunks(path) -> list[bytes]:
    """The kinds of chunks in a WAV or AIFF file that are neither sound nor tags nor padding, each once: loop points
    (b'smpl'), a recorder's notes (b'iXML'), cue labels (b'adtl', the kind of list)... Empty ones do not count. [] for
    any other file."""
    found = []
    with open(path, 'rb') as handle:
        head = handle.read(12)
        order = {b'WAVE': '<I', b'AIFF': '>I', b'AIFC': '>I'}.get(head[8:])
        if order is None or head[:4] not in ((b'FORM',) if order == '>I' else (b'RIFF', b'RF64', b'BW64')):
            return []
        for chunk in _named_chunks(handle, order):
            if chunk.id in _PLAIN or _is_text(handle, order, chunk) or _says_nothing(handle, chunk):
                continue
            handle.seek(chunk.start + 8)
            found.append(handle.read(4) if chunk.id == b'LIST' else chunk.id)
    return list(dict.fromkeys(found))


def _is_text(handle, order: str, chunk: Chunk) -> bool:
    if chunk.id.lower() == b'id3 ':
        return True
    if order == '>I':
        return chunk.id in AIFF_TEXT
    handle.seek(chunk.start + 8)
    return chunk.id == b'LIST' and handle.read(4) == b'INFO'


def _iff(handle, order: str, chunks: list[Chunk]) -> Layout:
    """Every chunk but the text ones. The chunks prove each other: one with a wrong size leads to nonsense, and the
    sound's own chunk is not found after it."""
    sound = tuple((chunk.start + 8, chunk.last) for chunk in chunks
                  if not (chunk.whole and _is_text(handle, order, chunk)))
    found = any(chunk.id == (b'data' if order == '<I' else b'SSND') for chunk in chunks)
    return Layout(sound, doubts=frozenset() if found else frozenset({CHUNKS}))


# ---------- a file ----------

def layout(path) -> Layout | None:
    """The bytes of a file that count as sound; None for a format that has none (see above)."""
    with open(path, 'rb') as handle:
        order, chunks, length = iff_chunks(handle)
        if order is not None:
            return _iff(handle, order, chunks)
        handle.seek(0)
        head = handle.read(16)
        flac = 0 if head[:4] == b'fLaC' else _id3_size(head)
        if flac is not None:
            handle.seek(flac)
            if handle.read(4) == b'fLaC':
                return _flac(handle, flac, length)
        ending = os.path.splitext(str(path))[1].lower()
        frame = head[:1] == b'\xff' and head[1:2] >= b'\xe0'
        others = head[:4] == b'OggS' or head[4:8] == b'ftyp' or head[:4] == b'\x30\x26\xb2\x75'
        if head[:3] == b'ID3' or head[:4] == b'wvpk' or frame or ending in ('.mp3', '.aac') and not others:
            return _tagged_stream(handle, length)
    return None


def digest(path, found: Layout, cancel=None) -> str:
    """SHA-256 of the bytes that count as sound."""
    total = hashlib.sha256()
    with open(path, 'rb') as handle:
        for first, last in found.sound:
            handle.seek(first)
            remaining = last - first
            while remaining > 0:
                if cancel is not None and cancel.cancelled:
                    raise Cancelled()
                block = handle.read(min(remaining, 1024 * 1024))
                if not block:
                    break
                total.update(block)
                remaining -= len(block)
    return total.hexdigest()
