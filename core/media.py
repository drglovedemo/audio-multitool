"""Reading audio files with ffprobe (read-only)."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from . import proc, texts
from .errors import MediaError
from .safety import WORKSPACE_PREFIX

# Extensions picked up when a folder is added (single files are always offered to FFmpeg).
MEDIA_EXTENSIONS = {'.mp3', '.m4a', '.m4b', '.mp4', '.aac', '.flac', '.ogg', '.oga', '.opus', '.wav', '.aif', '.aiff',
                    '.wma', '.wv', '.ape', '.tta', '.ac3', '.eac3', '.dts', '.mka', '.mkv', '.webm', '.mov', '.caf',
                    '.amr', '.au', '.w64', '.mpc', '.alac', '.avi', '.flv', '.3gp'}
VIDEO_CONTAINERS = {'.mp4', '.mkv', '.webm', '.mov', '.avi', '.flv', '.3gp'}
# Audio files only (V5.1): what the app offers to open from Explorer/Finder and sends to the Player when opened that way.
AUDIO_EXTENSIONS = MEDIA_EXTENSIONS - VIDEO_CONTAINERS


def folder_files(path, suffixes) -> tuple[Path, list[Path]]:
    """An added folder, resolved, and the files inside it at any depth whose extension is in ``suffixes``
    (Mac ``._`` copies and the app's own ``.multitool-*`` left out), sorted by path, each as a full resolved path.

    The folder is resolved once and the names found are joined to it: ``Path.resolve()`` on every file was
    ~70 % of the time on Windows (V8.6.1). A file that is itself a link is still resolved on its own, and a Windows
    junction is entered by its real path (as resolving each file did). Like ``Path.rglob('*')``, linked folders are not
    entered and folders that can't be read are skipped."""
    folder = Path(path).resolve()
    found = []
    pending = [str(folder)]
    junctions = {os.path.normcase(str(folder))}
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    if entry.name.startswith(WORKSPACE_PREFIX):     # the app's own temporary files and folders
                        continue
                    try:
                        if entry.is_junction():
                            real = str(Path(entry.path).resolve())
                            if os.path.normcase(real) not in junctions:      # one that loops back is entered once
                                junctions.add(os.path.normcase(real))
                                pending.append(real)
                        elif entry.is_dir(follow_symlinks=False):
                            pending.append(entry.path)
                        elif (not entry.name.startswith('._')
                              and os.path.splitext(entry.name)[1].lower() in suffixes and entry.is_file()):
                            found.append(Path(entry.path).resolve() if entry.is_symlink() else Path(entry.path))
                    except OSError:
                        continue
        except OSError:
            continue
    found.sort(key=lambda p: str(p).casefold())
    return folder, found


def _same_file(a: Path, b: Path) -> bool:
    """For two paths that differ at most in capitals: "Maße.mp3" and "Masse.mp3" look alike that way but are two files."""
    if os.path.normcase(a) == os.path.normcase(b):
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def collect(paths, *, folder_of: dict[Path, Path] | None = None) -> tuple[list[Path], list[str]]:
    """Files as given, plus media files inside folders (recursively).

    If supplied, ``folder_of`` records which added folder supplied each resolved file.
    """
    files, skipped, seen = [], [], {}
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            folder, found = folder_files(path, MEDIA_EXTENSIONS)
        elif path.is_file():
            folder, found = None, [path.resolve()]
        else:
            skipped.append(texts.MEDIA_NOT_FOUND.format(name=path.name))
            continue
        for resolved in found:
            alike = seen.setdefault(str(resolved).casefold(), [])
            if not any(_same_file(resolved, other) for other in alike):
                alike.append(resolved)
                files.append(resolved)
                if folder_of is not None and folder is not None:
                    folder_of[resolved] = folder
    return files, skipped


def _probe(path, chapters: bool, cancel, level: str) -> tuple[dict, str]:
    """ffprobe's streams and format as JSON, and what it wrote to stderr at ``level``."""
    path = Path(path)
    if not path.is_file():
        raise MediaError(texts.MEDIA_NOT_A_FILE.format(path=path))
    args = [proc.exe('ffprobe'), '-v', level, '-protocol_whitelist', 'file,pipe',
            '-show_format', '-show_streams']
    if chapters:
        args.append('-show_chapters')
    result = proc.run(args + ['-of', 'json', str(path)], cancel=cancel, check=False)
    if result.returncode:
        raise MediaError(texts.MEDIA_FFPROBE_FAILED.format(name=path.name, reason=result.stderr.strip()[-400:]))
    try:
        return json.loads(result.stdout or '{}'), result.stderr
    except ValueError as error:
        raise MediaError(texts.MEDIA_FFPROBE_UNREADABLE.format(name=path.name)) from error


def probe(path, *, chapters: bool = False, cancel=None) -> dict:
    return _probe(path, chapters, cancel, 'error')[0]


def _signature(path) -> tuple[int, ...]:
    stat = Path(path).stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino


@dataclass(frozen=True)
class SourceProbe:
    """A source file as ffprobe read it (``info``: as ``probe`` returns it), plus whether ffprobe only guessed the
    length from the bitrate, and the file's size, times and file ID from just before it was read.

    Made once when a file is added to Convert and reused when it is converted, but only while ``current`` says the
    file is unchanged (V8.6.1: each program start costs ~50 ms on Windows)."""
    info: dict
    length_guessed: bool
    signature: tuple[int, ...]

    def current(self, path) -> bool:
        try:
            return _signature(path) == self.signature
        except OSError:
            return False

    def stated_length(self, stream_index: int | None = None) -> float | None:
        """See ``stated_length``: the same answer, without running ffprobe again."""
        return None if self.length_guessed else _stated(self.info, stream_index)


def probe_source(path, *, cancel=None) -> SourceProbe:
    """``probe`` with ffprobe's warnings kept, so the stated length can be taken from the same run."""
    signature = _signature(path) if Path(path).is_file() else ()
    info, stderr = _probe(path, False, cancel, 'warning')
    return SourceProbe(info, _GUESSED in stderr.lower(), signature)


def audio_streams(info: dict) -> list[dict]:
    return [s for s in info.get('streams', []) if s.get('codec_type') == 'audio']


def first_audio(info: dict) -> dict:
    streams = audio_streams(info)
    if not streams:
        raise MediaError(texts.MEDIA_NO_AUDIO)
    return streams[0]


def cover_streams(info: dict) -> list[dict]:
    return [s for s in info.get('streams', []) if (s.get('disposition') or {}).get('attached_pic')]


def duration(info: dict) -> float | None:
    for value in ((info.get('format') or {}).get('duration'),
                  *(s.get('duration') for s in audio_streams(info))):
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


# What ffprobe says (at -v warning) when it only guessed a file's length from its bitrate.
_GUESSED = 'estimating duration from bitrate'


def _stated(info: dict, stream_index: int | None) -> float | None:
    values = [s.get('duration') for s in info.get('streams', []) if s.get('index') == stream_index]
    values.append((info.get('format') or {}).get('duration'))
    for value in values:
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


def stated_length(path, stream_index: int | None = None, cancel=None) -> float | None:
    """The length in seconds the file says it has (that audio stream's, else the whole file's).

    None when unknown, or when ffprobe only guessed it from the bitrate (raw AAC, MP3 without a
    length header): such a guess can be seconds off, so it can't prove anything is missing.
    ``SourceProbe.stated_length`` gives the same answer from a probe already made."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'warning', '-protocol_whitelist', 'file,pipe',
                       '-show_entries', 'stream=index,duration:format=duration', '-of', 'json', str(path)],
                      cancel=cancel, check=False)
    if result.returncode or _GUESSED in result.stderr.lower():
        return None
    try:
        info = json.loads(result.stdout or '{}')
    except ValueError:
        return None
    return _stated(info, stream_index)


def packet_fingerprint(path, cancel=None) -> str:
    """SHA-256 over every compressed audio packet (data hash + duration), in order.

    Two files with the same fingerprint contain exactly the same audio, whatever
    their tags. Used to prove tag edits never touched the audio.
    """
    result = proc.run([proc.exe('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-show_packets',
                       '-show_entries', 'packet=data_hash,duration', '-show_data_hash', 'sha256',
                       '-of', 'csv=p=0', str(path)], cancel=cancel, check=False)
    if result.returncode:
        raise MediaError(texts.MEDIA_NO_PACKETS_READ.format(name=Path(path).name, reason=result.stderr.strip()[-300:]))
    # Keep only duration + data hash: ffprobe appends side data (e.g. Ogg tag updates) after them.
    lines = [','.join(line.split(',')[:2]) for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise MediaError(texts.MEDIA_NO_PACKETS.format(name=Path(path).name))
    return hashlib.sha256('\n'.join(lines).encode()).hexdigest()


def decoded_samples(path, cancel=None) -> int:
    """Number of audio samples after decoding (includes gapless trimming)."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-show_frames',
                       '-show_entries', 'frame=nb_samples', '-of', 'csv=p=0', str(path)],
                      cancel=cancel, check=False)
    if result.returncode:
        raise MediaError(texts.MEDIA_NO_DECODE.format(name=Path(path).name, reason=result.stderr.strip()[-300:]))
    total = 0
    for line in result.stdout.splitlines():
        # Only the first value: ffprobe appends side data, e.g. "1024,AVReplayGain" for files with ReplayGain.
        line = line.strip().split(',')[0]
        if line.isdigit():
            total += int(line)
    if total <= 0:
        raise MediaError(texts.MEDIA_NO_DECODED.format(name=Path(path).name))
    return total


def decoded_audio(path, cancel=None) -> tuple[int, dict]:
    """``decoded_samples`` and the first audio stream's facts (codec_name, sample_rate, channels, bit depth) in one ffprobe run
    instead of a ``probe`` plus a ``decoded_samples`` (V8.6.1). The whole stream is still decoded; it fails the same
    ways: unreadable file, no audio stream, nothing decoded."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'error', '-select_streams', 'a:0',
                       '-show_entries', 'stream=index,codec_type,codec_name,sample_rate,channels,bits_per_sample,bits_per_raw_sample:frame=nb_samples',
                       '-of', 'compact=p=1:nk=0', str(path)], cancel=cancel, check=False)
    if result.returncode:
        raise MediaError(texts.MEDIA_NO_DECODE.format(name=Path(path).name, reason=result.stderr.strip()[-300:]))
    total, stream = 0, None
    for line in result.stdout.splitlines():
        section, _, rest = line.strip().partition('|')
        # key=value fields; frames may carry side data after nb_samples (e.g. ReplayGain), which is ignored.
        fields = dict(part.partition('=')[::2] for part in rest.split('|') if '=' in part)
        if section == 'frame':
            value = fields.get('nb_samples', '')
            if value.isdigit():
                total += int(value)
        elif section == 'stream' and stream is None:
            stream = fields
    if stream is None or stream.get('codec_type') != 'audio':
        raise MediaError(texts.MEDIA_NO_AUDIO)
    if total <= 0:
        raise MediaError(texts.MEDIA_NO_DECODED.format(name=Path(path).name))
    return total, stream


def _after_id3(handle) -> int:
    """Where the leading ID3v2 tag(s) of an open file end (0 when there are none)."""
    start = 0
    while True:
        handle.seek(start)
        header = handle.read(10)
        if len(header) < 10 or header[:3] != b'ID3':
            return start
        length = (header[6] << 21) | (header[7] << 14) | (header[8] << 7) | header[9]
        start += 10 + length + (10 if header[5] & 0x10 else 0)


def _mp3_audio_region(path) -> tuple[int, int]:
    """Byte range of an MP3's audio: after leading ID3v2 tag(s), before a trailing ID3v1 tag."""
    start, end = 0, Path(path).stat().st_size
    with open(path, 'rb') as handle:
        start = _after_id3(handle)
        if end - start >= 128:
            handle.seek(end - 128)
            if handle.read(3) == b'TAG':
                end -= 128
    return start, max(start, end)


def ape_region(path) -> tuple[int, int] | None:
    """Byte range of an MP3's APEv2 tag (at the end, before ID3v1 and Lyrics3), or None. v.8.10.0"""
    start, end = _mp3_audio_region(path)
    with open(path, 'rb') as handle:
        def at(position, count):
            if position < start:
                return b''
            handle.seek(position)
            return handle.read(count)
        if at(end - 9, 9) == b'LYRICS200' and at(end - 15, 6).isdigit():
            end -= 15 + int(at(end - 15, 6))
        footer = at(end - 32, 32)
        if len(footer) < 32 or footer[:8] != b'APETAGEX':
            return None
        size, flags = int.from_bytes(footer[12:16], 'little'), int.from_bytes(footer[20:24], 'little')
        first = end - size                          # the size counts the footer, not the header
        if flags >> 31 and at(first - 32, 8) == b'APETAGEX':
            first -= 32
        return (first, end) if size >= 32 and first >= start else None


def container(path) -> str | None:
    """What an audio file really is, from its first bytes and not its name (v.8.10.0): 'mp3', 'aac', 'flac', 'wav',
    'aiff', 'ogg' (Vorbis, Opus…), 'mp4', 'wma', or None when they do not say (then the name decides, as before)."""
    with open(path, 'rb') as handle:
        start = _after_id3(handle)
        handle.seek(start)
        head = handle.read(16)
        if head[:4] == b'fLaC':
            return 'flac'
        if len(head) >= 10 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0:
            if head[1] & 0xF6 == 0xF0:              # raw AAC: the next frame must start where this one says it ends
                length = (head[3] & 3) << 11 | head[4] << 3 | head[5] >> 5
                handle.seek(start + length)
                following = handle.read(2)
                return 'aac' if length > 7 and following[:1] in (b'', b'\xff') else None
            if head[1] & 0x18 != 0x08 and head[1] & 0x06 and head[2] & 0xF0 != 0xF0 and head[2] & 0x0C != 0x0C:
                return 'mp3'
    if start:
        return None
    if head[:4] == b'RIFF' and head[8:12] == b'WAVE':
        return 'wav'
    if head[:4] == b'FORM' and head[8:12] in (b'AIFF', b'AIFC'):
        return 'aiff'
    if head[:4] == b'OggS':
        return 'ogg'
    if head[4:8] == b'ftyp':
        return 'mp4'
    return 'wma' if head == bytes.fromhex('3026b2758e66cf11a6d900aa0062ce6c') else None


def audio_fingerprint(path, cancel=None) -> str:
    """Proof that a file's audio is unchanged, whatever happened to its tags.

    MP3: SHA-256 of the exact audio bytes between the ID3v2 and ID3v1 tags, without an
    APEv2 tag (a cut-off last frame can overlap ID3v1, which ffprobe would count as audio).
    Everything else: the compressed packet fingerprint. The contents decide which, not the name.
    """
    kind = container(path)
    if kind != 'mp3' and (kind is not None or Path(path).suffix.lower() != '.mp3'):
        return 'packets:' + packet_fingerprint(path, cancel)
    start, end = _mp3_audio_region(path)
    ape = ape_region(path) or (end, end)
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for first, last in ((start, ape[0]), (ape[1], end)):
            handle.seek(first)
            remaining = last - first
            while remaining > 0:
                if cancel is not None and cancel.cancelled:
                    from .errors import Cancelled
                    raise Cancelled()
                block = handle.read(min(remaining, 1024 * 1024))
                if not block:
                    break
                digest.update(block)
                remaining -= len(block)
    return 'mp3bytes:' + digest.hexdigest()
