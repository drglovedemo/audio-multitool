"""Reading audio files with ffprobe (read-only)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import proc, texts
from .errors import MediaError

# Extensions picked up when a folder is added (single files are always offered to FFmpeg).
MEDIA_EXTENSIONS = {'.mp3', '.m4a', '.m4b', '.mp4', '.aac', '.flac', '.ogg', '.oga', '.opus', '.wav', '.aif', '.aiff',
                    '.wma', '.wv', '.ape', '.tta', '.ac3', '.eac3', '.dts', '.mka', '.mkv', '.webm', '.mov', '.caf',
                    '.amr', '.au', '.w64', '.mpc', '.alac', '.avi', '.flv', '.3gp'}
VIDEO_CONTAINERS = {'.mp4', '.mkv', '.webm', '.mov', '.avi', '.flv', '.3gp'}
# Audio files only (V5.1): what the app offers to open from Explorer/Finder and sends to the Player when opened that way.
AUDIO_EXTENSIONS = MEDIA_EXTENSIONS - VIDEO_CONTAINERS


def collect(paths, *, folder_of: dict[Path, Path] | None = None) -> tuple[list[Path], list[str]]:
    """Files as given, plus media files inside folders (recursively).

    If supplied, ``folder_of`` records which added folder supplied each resolved file.
    """
    files, skipped, seen = [], [], set()
    for raw in paths:
        path = Path(raw)
        folder = path.resolve() if path.is_dir() else None
        if folder is not None:
            found = sorted((p for p in path.rglob('*') if p.is_file() and not p.name.startswith('._') and p.suffix.lower() in MEDIA_EXTENSIONS),
                           key=lambda p: str(p).casefold())
        elif path.is_file():
            found = [path]
        else:
            skipped.append(texts.MEDIA_NOT_FOUND.format(name=path.name))
            continue
        for file in found:
            resolved = file.resolve()
            key = str(resolved).casefold()
            if key not in seen:
                seen.add(key)
                files.append(resolved)
                if folder_of is not None and folder is not None:
                    folder_of[resolved] = folder
    return files, skipped


def probe(path, *, chapters: bool = False, cancel=None) -> dict:
    path = Path(path)
    if not path.is_file():
        raise MediaError(texts.MEDIA_NOT_A_FILE.format(path=path))
    args = [proc.exe('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
            '-show_format', '-show_streams']
    if chapters:
        args.append('-show_chapters')
    result = proc.run(args + ['-of', 'json', str(path)], cancel=cancel, check=False)
    if result.returncode:
        raise MediaError(texts.MEDIA_FFPROBE_FAILED.format(name=path.name, reason=result.stderr.strip()[-400:]))
    try:
        return json.loads(result.stdout or '{}')
    except ValueError as error:
        raise MediaError(texts.MEDIA_FFPROBE_UNREADABLE.format(name=path.name)) from error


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


def stated_length(path, stream_index: int | None = None, cancel=None) -> float | None:
    """The length in seconds the file says it has (that audio stream's, else the whole file's).

    None when unknown, or when ffprobe only guessed it from the bitrate (raw AAC, MP3 without a
    length header): such a guess can be seconds off, so it can't prove anything is missing."""
    result = proc.run([proc.exe('ffprobe'), '-v', 'warning', '-protocol_whitelist', 'file,pipe',
                       '-show_entries', 'stream=index,duration:format=duration', '-of', 'json', str(path)],
                      cancel=cancel, check=False)
    if result.returncode or 'estimating duration from bitrate' in result.stderr.lower():
        return None
    try:
        info = json.loads(result.stdout or '{}')
    except ValueError:
        return None
    values = [s.get('duration') for s in info.get('streams', []) if s.get('index') == stream_index]
    values.append((info.get('format') or {}).get('duration'))
    for value in values:
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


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


def _mp3_audio_region(path) -> tuple[int, int]:
    """Byte range of an MP3's audio: after leading ID3v2 tag(s), before a trailing ID3v1 tag."""
    size = Path(path).stat().st_size
    start, end = 0, size
    with open(path, 'rb') as handle:
        while True:
            handle.seek(start)
            header = handle.read(10)
            if len(header) < 10 or header[:3] != b'ID3':
                break
            length = (header[6] << 21) | (header[7] << 14) | (header[8] << 7) | header[9]
            start += 10 + length + (10 if header[5] & 0x10 else 0)
        if end - start >= 128:
            handle.seek(end - 128)
            if handle.read(3) == b'TAG':
                end -= 128
    return start, max(start, end)


def audio_fingerprint(path, cancel=None) -> str:
    """Proof that a file's audio is unchanged, whatever happened to its tags.

    MP3: SHA-256 of the exact audio bytes between the ID3v2 and ID3v1 tags (a
    cut-off last frame can overlap ID3v1, which ffprobe would count as audio).
    Everything else: the compressed packet fingerprint.
    """
    if Path(path).suffix.lower() != '.mp3':
        return 'packets:' + packet_fingerprint(path, cancel)
    start, end = _mp3_audio_region(path)
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        handle.seek(start)
        remaining = end - start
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
