"""FFmpeg conversion engine (ported from audio-converter-codex/engine.py).

Used by the Converter, the Apple/Spotify exports and the Audio Tools. Every
output is built in a temporary workspace inside the output folder and published
through OutputGuard, so sources are never modified and nothing is overwritten.
"""
from __future__ import annotations

import errno
import json
import os
import re
import threading
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path

from . import media, proc, soundbytes, tagcopy, texts
from .errors import Cancelled, ConversionError, FileProblem, ProcessFailed, TagError, file_problem
from .safety import OutputGuard

PRESETS = {
    'MP3': ('libmp3lame', 'mp3', 'mp3'),
    'AAC / M4A': ('aac', 'ipod', 'm4a'),
    'FLAC': ('flac', 'flac', 'flac'),
    'WAV / PCM': ('pcm_s16le', 'wav', 'wav'),
    'ALAC / M4A': ('alac', 'ipod', 'm4a'),
    'Ogg Vorbis': ('libvorbis', 'ogg', 'ogg'),
    'Opus': ('libopus', 'opus', 'opus'),
    'AIFF / PCM': ('pcm_s16be', 'aiff', 'aiff'),
    'WavPack': ('wavpack', 'wv', 'wv'),
}
QUALITY = {'libmp3lame': (0, 9), 'aac': (0.1, 5), 'libvorbis': (-1, 10)}
BITRATE = set('libmp3lame mp3_mf aac aac_mf libvorbis vorbis libopus opus ac3 ac3_fixed ac3_mf eac3 '
              'mp2 mp2fixed libtwolame wmav1 wmav2 libopencore_amrnb'.split())
# kbps an encoder accepts at best (stereo, 44.1 kHz); see ``bitrate_limit`` for mono and low sample rates.
BITRATE_RANGE = {'libmp3lame': (8, 320), 'aac': (8, 512), 'libvorbis': (32, 480), 'libopus': (6, 510), 'ac3': (32, 640)}
LOSSLESS = {'flac', 'alac', 'wavpack', 'tta', 'mlp', 'truehd', 'ape', 'wmalossless', 'tak', 'shorten', 'mp4als', 'ralf', 'dst'}
# Muxers that create secondary files, stream to the network, or don't make audio files.
UNSAFE = set('dash hls hds segment stream_segment ssegment smoothstreaming webm_chunk webm_dash_manifest '
             'tee fifo rtp rtp_mpegts rtsp sap whip image2 image2pipe null chromaprint'.split())
COVER_MUXERS = {'mp3', 'flac', 'ipod', 'mp4', 'mov', 'matroska', 'aiff'}
# What a file type needs beyond FFmpeg's defaults: without its ID3 tag an AIFF holds only a title and a comment.
MUXER_ARGS = {'aiff': ['-write_id3v2', '1']}
# The most a WAV or AIFF file can hold (its sizes are 32-bit numbers), with room for tags and a cover.
BIGGEST_IFF = 2 ** 32 - 64 * 2 ** 20
# Containers FFmpeg writes chapters into (Ogg: only with Opus inside).
CHAPTER_MUXERS = {'mp3', 'aiff', 'ipod', 'mp4', 'mov', 'opus', 'matroska', 'webm', 'asf'}
# An MP4's facts about itself, which FFmpeg would hand on as if they were the song's tags.
NOT_TAGS = ('major_brand', 'minor_version', 'compatible_brands')
# Seconds the converted audio may be shorter than the length the source file states. A damaged source
# decodes short (the decoder skips what it can't read), so the output is shorter than the file says.
SHORTER_TOLERANCE = 0.5


def file_tags_from(info: dict, stream_index: int) -> str:
    """FFmpeg's ``-map_metadata`` source for the new file's tags. Ogg files (Vorbis, Opus) keep title, artist… on the
    audio stream, every other kind on the file itself (where a video's stream only has a language and the like)."""
    ogg = (info.get('format') or {}).get('format_name') == 'ogg'
    return f'0:s:{stream_index}' if ogg else '0'


def replaces_source(source, extension: str, stem: str | None = None) -> bool:
    """True when converting ``source`` "next to originals" gives a file of its own name (its own file type), so the
    result takes its place. Letter case does not count, on Windows and the Mac alike (both drives ignore it)."""
    source = Path(source)
    return f'{stem or source.stem}.{extension}'.casefold() == source.name.casefold()


# What ``soundbytes.extra_chunks`` finds, by the name in ``texts.TAG_NAMES``; any other is data of some other program.
CHUNK_NAMES = {b'smpl': 'loop points', b'acid': 'loop points', b'inst': 'loop points', b'INST': 'loop points',
               b'cue ': 'cue points', b'adtl': 'cue points', b'MARK': 'cue points',
               b'iXML': 'recording notes', b'bext': 'recording notes', b'COMT': 'recording notes'}


def lost_chunks(source, made) -> list[str]:
    """What a WAV or AIFF ``source`` holds beside sound and tags and the finished file ``made`` does not."""
    kept = soundbytes.extra_chunks(made)
    return list(dict.fromkeys(CHUNK_NAMES.get(kind, tagcopy.OTHER_DATA) for kind in soundbytes.extra_chunks(source)
                              if kind not in kept))


def other_tracks(info: dict, stream: dict) -> list[str]:
    """What a file holds beside the audio ``stream`` that is converted and its pictures: a video, more audio..."""
    names = {'video': 'video', 'audio': 'other audio tracks', 'subtitle': 'subtitles'}
    covers = [cover['index'] for cover in media.cover_streams(info)]
    return list(dict.fromkeys(
        names.get(other.get('codec_type'), tagcopy.OTHER_DATA) for other in info.get('streams', [])
        if other['index'] not in (stream['index'], *covers)
        and not (info.get('chapters') and other.get('codec_tag_string') == 'text')))        # the chapters' titles


# FFmpeg's words when part of the source could not be read. ("Packet corrupt" is not one: a WAV written as a stream says so.)
_UNREADABLE = re.compile(r'Error submitting packet to decoder|Decoding error|Error during demuxing|CRC mismatch|asf skip')


def _named(lost: list[str]) -> str:
    return ', '.join(dict.fromkeys(texts.TAG_NAMES.get(name, name) for name in lost))


def is_lossless(codec: str | None) -> bool:
    codec = codec or ''
    return codec in LOSSLESS or codec.startswith(('pcm_', 'dsd_'))


def bit_depth(stream: dict) -> int | None:
    """Bits per sample of lossless/PCM audio as ffprobe reports it, or None when it has no real bit depth
    (lossy codecs decode to float internally, which is not a property of the file)."""
    if not is_lossless(stream.get('codec_name')):
        return None
    for key in ('bits_per_raw_sample', 'bits_per_sample'):
        try:
            value = int(stream.get(key) or 0)
        except (TypeError, ValueError):
            continue
        if value > 0:
            return value
    return None


def pcm_keeping_depth(encoder: str, stream: dict) -> str:
    """The PCM encoder (WAV, AIFF; same byte order as ``encoder``) that keeps the source's bit depth: 16, 24 or 32 bit, or
    floating point. Compressed (lossy) sources have none of their own: 16 bit. DSD: 24 bit."""
    order, codec, fmt = encoder[-2:], stream.get('codec_name') or '', stream.get('sample_fmt') or ''
    if codec.startswith('dsd_') or codec == 'dst':
        return f'pcm_s24{order}'
    if is_lossless(codec) and fmt.startswith(('flt', 'dbl')):
        return f'pcm_f{32 if fmt.startswith("flt") else 64}{order}'
    depth = bit_depth(stream) or 16
    return f'pcm_s{16 if depth <= 16 else 24 if depth <= 24 else 32}{order}'


def block_size(encoder: str, rate, channels: int) -> int:
    """How many samples FLAC and WavPack put in one block, as FFmpeg itself always chose it (0: nothing to set).

    FFmpeg from 2026 on makes every block as long as the first piece of sound it gets, and an MP3 starts with a very
    short one: WavPack refused it ("invalid block size"), FLAC would come out in tiny blocks, a bigger file.
    """
    if not rate or not channels:
        return 0
    if encoder == 'flac':
        return max((n for n in (576, 1152, 2048, 2304, 4096, 4608, 8192, 16384, 32768) if n <= rate * 105 // 1000), default=576)
    if encoder != 'wavpack':
        return 0
    size = rate if rate % 2 else rate // 2
    while size * channels > 150000:
        size //= 2
    while size * channels < 40000:
        size *= 2
    return size


def pcm_bytes(encoder: str, rate: int | None, channels: int, seconds: float) -> int:
    """The size of uncompressed audio (``pcm_s24le``...), 0 when the encoder is not a plain PCM one."""
    bits = re.match(r'pcm_[suf](8|16|24|32|64)', encoder)
    return int(seconds * (rate or 0) * channels * int(bits[1]) / 8) if bits else 0


def drive_problem(error: ProcessFailed, source: Path, name: str) -> FileProblem | None:
    """The plain-language problem when FFmpeg failed because of the drive (full, not allowed), not the settings."""
    for text, code in (('No space left on device', errno.ENOSPC), ('Permission denied', errno.EACCES)):
        line = next((line for line in str(error).splitlines() if text in line), None)
        if line is not None:
            reading = code == errno.EACCES and 'input' in line.lower()
            return file_problem(OSError(code, text, source.name if reading else name))
    return None


def bitrate_limit(encoder: str, rate: int | None, channels: int | None) -> int | None:
    """The highest bitrate (kbps) an encoder takes for this sample rate and number of channels, or None if unknown."""
    rate, channels = rate or 44100, channels or 2
    if encoder == 'libmp3lame':
        return 320 if rate >= 32000 else 160 if rate >= 16000 else 64
    if encoder == 'libopus':
        return min(510, 256 * channels)
    if encoder == 'aac':
        return min(512, 6 * rate * channels // 1000)
    if encoder == 'libvorbis':
        each = next(kbps for least, kbps in ((40000, 240), (26000, 190), (15000, 86), (9000, 44), (0, 32)) if rate >= least)
        return each * channels
    return None


def source_kbps(info: dict, stream: dict) -> int | None:
    """The bitrate of the source's audio; for an audio file that only states the whole file's, that one."""
    value = stream.get('bit_rate')
    if not value and len([s for s in info.get('streams', []) if s not in media.cover_streams(info)]) == 1:
        value = (info.get('format') or {}).get('bit_rate')
    try:
        return round(int(value) / 1000) or None
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class EncodeSettings:
    encoder: str
    muxer: str
    extension: str
    rate: int | None = None
    channels: int | None = None
    bitrate: int | None = None      # kbps
    quality: float | None = None
    keep_depth: bool = False        # WAV/AIFF: the source's own bit depth instead of ``encoder``'s


def run_ffmpeg(args, *, duration=None, progress=None, log=None, cancel=None):
    """Run ffmpeg with machine-readable progress. ``args`` starts with the ffmpeg path."""
    args = [str(a) for a in args]
    args = args[:1] + ['-progress', 'pipe:1', '-nostats'] + args[1:]
    errors: list[str] = []
    log = log or (lambda line: None)

    def on_stdout(line):
        if progress and line.startswith('out_time_us='):
            try:
                seconds = int(line.split('=', 1)[1]) / 1_000_000
            except ValueError:
                return
            progress(min(99.0, seconds / duration * 100) if duration else None)

    def on_stderr(line):
        errors.append(line)
        log(line)

    log(json.dumps(args, ensure_ascii=False))
    code = proc.stream(args, on_stdout=on_stdout, on_stderr=on_stderr, cancel=cancel)
    if code:
        detail = '\n'.join(line for line in errors if line.strip())[-2000:]
        raise ProcessFailed(texts.ENCODE_FFMPEG_FAILED.format(code=code, detail=detail).strip())


class Engine:
    def __init__(self, ffmpeg: str | None = None, ffprobe: str | None = None):
        self.ffmpeg = ffmpeg or proc.exe('ffmpeg')
        self.ffprobe = ffprobe or proc.exe('ffprobe')
        self.encoders: dict[str, str] = {}
        self.muxers: dict[str, str] = {}
        self.experimental: set[str] = set()
        self.decoders = ''
        self._help: dict[str, str] = {}
        self._help_lock = threading.Lock()

    def _capture(self, args) -> str:
        result = proc.run(args, timeout=30)
        return result.stdout + result.stderr

    def discover(self) -> 'Engine':
        self._capture([self.ffprobe, '-version'])
        enc = self._capture([self.ffmpeg, '-hide_banner', '-encoders'])
        mux = self._capture([self.ffmpeg, '-hide_banner', '-muxers'])
        self.encoders = {m[1]: m[2] for m in re.finditer(r'^\s*A[.A-Z]{5}\s+(?!=)(\S+)\s+(.+)$', enc, re.M)}     # not the legend: " A..... = Audio"
        self.experimental = set(re.findall(r'^\s*A..X..\s+(\S+)', enc, re.M))
        self.muxers = {name: m[2] for m in re.finditer(r'^\s*E\s+(\S+)\s+(.+)$', mux, re.M)
                       for name in m[1].split(',') if name not in UNSAFE}
        self.decoders = self._capture([self.ffmpeg, '-hide_banner', '-decoders'])
        return self

    def presets(self) -> dict:
        return {name: value for name, value in PRESETS.items()
                if value[0] in self.encoders and value[1] in self.muxers}

    def encoder_help(self, encoder: str) -> str:
        with self._help_lock:       # several files may be converting at once
            if encoder not in self._help:
                self._help[encoder] = self._capture([self.ffmpeg, '-hide_banner', '-h', f'encoder={encoder}'])
            return self._help[encoder]

    def validate(self, s: EncodeSettings):
        if s.encoder not in self.encoders or s.muxer not in self.muxers:
            raise ConversionError(texts.ENCODE_NOT_AVAILABLE)
        if not re.fullmatch(r'[A-Za-z0-9]{1,16}', s.extension):
            raise ConversionError(texts.ENCODE_BAD_EXTENSION)
        if (s.rate is not None and s.rate <= 0) or (s.channels is not None and not 1 <= s.channels <= 64):
            raise ConversionError(texts.ENCODE_BAD_RATE)
        if s.bitrate is not None and s.bitrate <= 0:
            raise ConversionError(texts.ENCODE_BAD_BITRATE)
        if s.bitrate is not None and s.encoder not in BITRATE:
            raise ConversionError(texts.ENCODE_NO_BITRATE)
        low, high = BITRATE_RANGE.get(s.encoder, (1, 10_000))
        if s.bitrate is not None and not low <= s.bitrate <= high:
            raise ConversionError(texts.ENCODE_BITRATE_RANGE.format(encoder=s.encoder, low=low, high=high))
        if s.quality is not None:
            limits = QUALITY.get(s.encoder)
            if not limits or not limits[0] <= s.quality <= limits[1]:
                raise ConversionError(texts.ENCODE_QUALITY_RANGE.format(
                    encoder=s.encoder, limits=limits or texts.ENCODE_NOT_AVAILABLE_LIMITS))

    @staticmethod
    def _carry_tags(made: Path, song_tags: tagcopy.Tags, muxer: str, cancel) -> list[str]:
        """Write the source's tags and pictures into the finished file; the names of those it cannot hold."""
        if not song_tags:
            return []
        if not tagcopy.writable(muxer):
            return tagcopy.write(made, song_tags, muxer, cancel)
        before = media.audio_fingerprint(made, cancel)
        try:
            lost = tagcopy.write(made, song_tags, muxer, cancel)
        except TagError as error:
            raise ConversionError(texts.ENCODE_TAGS_FAILED.format(error=error)) from error
        if media.audio_fingerprint(made, cancel) != before:
            raise ConversionError(texts.ENCODE_TAGS_DAMAGED)
        return lost

    def convert(self, source, guard: OutputGuard, subfolder: str, s: EncodeSettings, *, stream_index=None,
                filename: str | None = None, progress=lambda p: None, notice=lambda n: None,
                warning=None, log=lambda line: None, cancel=None, publish=nullcontext,
                probed: media.SourceProbe | None = None, beside: bool = False, may_replace: bool = True,
                folders: tuple[str, ...] = ()) -> Path:
        """Convert one file. ``publish()`` is a context manager entered while the finished file is
        given its name (convert_many uses it to keep same-named outputs in list order).

        ``notice(text)``: something worth knowing (cover dropped, sample rate changed).
        ``warning(text)``: something possibly wrong with the result (default: sent to ``notice``); the
        file is still kept.
        ``probed``: the source's ``media.probe_source`` from when it was added; used only while the file's size and
        change time are unchanged, else the source is read again.
        ``beside`` ("Convert next to originals", v.8.8.0): the result goes into the source's own folder
        (``OutputGuard.publish_beside``, never replacing a file), or, when it has the source's own name (same
        file type), takes the source's place (``OutputGuard.replace_original``: the old version goes to the Recycle Bin;
        refused if the source changed while it was converted). ``may_replace=False``: never that; the file goes beside
        it as "name (1).ext" (the same source twice in one batch). The same when the result holds less than the source (a
        tag, chapters, a video's picture, loop points, sound that could not be read...): the original stays, and one
        ``warning`` says what the new file lacks.
        ``folders``: folder names under ``subfolder`` the result goes into (Convert's "Keep album folders"); made only
        when the result is ready, so a failed or cancelled album leaves none behind. Not used with ``beside``."""
        warning = warning or notice
        source = Path(source).resolve()
        stem = Path(filename).stem if filename else source.stem
        replaces = beside and may_replace and replaces_source(source, s.extension, stem)
        less: list[str] = []                # what the source has and the result has not: names in ``texts.TAG_NAMES``

        def loss(text: str, *names: str):
            less.extend(names)
            if not replaces:                # else one sentence at the end names them all
                notice(text)
        stamp = guard.stamp_original(source, cancel) if replaces else None
        if probed is None or not probed.current(source):
            probed = media.probe_source(source, cancel=cancel)
        data = probed.info
        audio = media.audio_streams(data)
        if not audio:
            raise ConversionError(texts.MEDIA_NO_AUDIO)
        if stream_index is None:
            stream = audio[0]
        else:
            stream = next((a for a in audio if a['index'] == stream_index), None)
            if stream is None:
                raise ConversionError(texts.ENCODE_STREAM_GONE)
        self.validate(s)
        if s.keep_depth:
            wanted = pcm_keeping_depth(s.encoder, stream)
            s = replace(s, encoder=wanted if wanted in self.encoders else s.encoder)

        if replaces:                        # else taking the sound out of a video is just what was asked for
            less += other_tracks(data, stream)
        song_tags = tagcopy.read(source, data, stream)
        codec_args = ['-c:a', s.encoder]
        help_text = self.encoder_help(s.encoder)
        match = re.search(r'Supported sample rates:\s*([^\n]+)', help_text)
        rates = [int(x) for x in match[1].split() if x.isdigit()] if match else []
        rate = s.rate or int(stream.get('sample_rate') or 0) or None
        if rates and rate not in rates:
            if s.rate:
                raise ConversionError(texts.ENCODE_RATES.format(encoder=s.encoder, rates=rates, requested=s.rate))
            rate = min(rates, key=lambda n: abs(n - rate)) if rate else (48000 if 48000 in rates else rates[0])
        if rate:
            codec_args += ['-ar', str(rate)]
        if s.channels:
            codec_args += ['-ac', str(s.channels)]
        if s.bitrate:
            limit = bitrate_limit(s.encoder, rate, s.channels or int(stream.get('channels') or 0))
            if limit and s.bitrate > limit:
                notice(texts.ENCODE_BITRATE_LOWERED.format(before=s.bitrate, after=limit))
                s = replace(s, bitrate=limit)
            codec_args += ['-b:a', f'{s.bitrate}k']
        if s.quality is not None:
            codec_args += ['-q:a', str(s.quality)]
        if size := block_size(s.encoder, rate, s.channels or int(stream.get('channels') or 0)):
            codec_args += ['-af', f'aresample={rate},asetnsamples=n={size}:p=0']
        depth_before = bit_depth(stream)
        if s.encoder.startswith('pcm_s16') and ((depth_before or 99) > 16 or rate != int(stream.get('sample_rate') or 0)):
            # Fewer bits: a little noise instead of distortion in the quietest parts.
            codec_args += ['-af', 'aresample=dither_method=triangular']
        if s.encoder in self.experimental:
            codec_args += ['-strict', '-2']

        file_tags, stream_tags = file_tags_from(data, stream['index']), f'0:s:{stream["index"]}'
        if song_tags.odd and tagcopy.writable(s.muxer) and s.muxer not in ('wav', 'aiff'):
            # FFmpeg would copy text that cannot be read into tags that must be Unicode; a WavPack's cannot be opened then.
            file_tags = stream_tags = '-1'
        base = [self.ffmpeg, '-hide_banner', '-nostdin', '-v', 'warning', '-n',
                '-protocol_whitelist', 'file,pipe', '-i', str(source), '-map', f'0:{stream["index"]}',
                '-map_metadata', file_tags, '-map_metadata:s:a:0', stream_tags,
                *(part for name in NOT_TAGS for part in ('-metadata', name + '='))]
        covers = media.cover_streams(data)
        art, no_cover = [], ''       # why FFmpeg leaves the cover out (tagcopy may still write it)
        if covers and s.muxer in COVER_MUXERS:
            art = ['-map', f'0:{covers[0]["index"]}', '-c:v', 'copy', '-disposition:v:0', 'attached_pic']
        elif covers:
            no_cover = texts.ENCODE_NO_COVER
        if is_lossless(s.encoder) and not is_lossless(stream.get('codec_name')):
            notice(texts.ENCODE_LOSSY_TO_LOSSLESS)
        elif not is_lossless(stream.get('codec_name')):
            kbps = source_kbps(data, stream)
            if s.bitrate and kbps and s.bitrate > kbps * 1.05:
                notice(texts.ENCODE_LOSSY_BIGGER.format(before=kbps, after=s.bitrate))
            else:
                notice(texts.ENCODE_LOSSY_AGAIN)

        muxer_args = list(MUXER_ARGS.get(s.muxer, ()))
        size = pcm_bytes(s.encoder, rate, s.channels or int(stream.get('channels') or 0),
                         probed.stated_length(stream['index']) or 0)
        if size > BIGGEST_IFF and s.muxer == 'aiff':
            raise ConversionError(texts.ENCODE_AIFF_TOO_BIG.format(size=f'{size / 1e9:.1f}'))
        if size > BIGGEST_IFF and s.muxer == 'wav':
            # Only for these: "auto" would put a placeholder in every WAV, which some players stumble over.
            muxer_args += ['-rf64', 'auto']
            notice(texts.ENCODE_RF64)
        if data.get('chapters') and not (s.muxer in CHAPTER_MUXERS or s.encoder == 'libopus'
                                         or tagcopy.keeps_chapters(song_tags, s.muxer)):
            loss(texts.ENCODE_NO_CHAPTERS, 'chapters')

        unread: list[str] = []              # what FFmpeg said about parts of the source it could not read

        def listen(line):
            log(line)
            if _UNREADABLE.search(line):
                unread.append(line)

        def command(path, cover_args=()):
            return base + list(cover_args) + codec_args + ['-f', s.muxer, *muxer_args, str(path)]

        with guard.workspace(subfolder) as tmp:
            partial = tmp / ('converted.' + s.extension)
            try:
                total = float(stream.get('duration') or media.duration(data) or 0)
            except (TypeError, ValueError):
                total = 0
            # No trial encode (V8.6.2): the full encode runs at once and every check is made on its result. When it
            # fails with a cover, it is run once more without the cover (a rejected cover costs one wasted encode).
            try:
                run_ffmpeg(command(partial, art), duration=total, progress=progress, log=listen, cancel=cancel)
            except ProcessFailed as error:
                if cancel is not None and cancel.cancelled:
                    raise Cancelled() from error
                problem = drive_problem(error, source, f'{stem}.{s.extension}')
                if problem is not None:         # another try, or other settings, would not help
                    raise problem from error
                if not art:
                    raise ConversionError(texts.ENCODE_REJECTED.format(error=error)) from error
                no_cover = texts.ENCODE_COVER_FAILED
                partial.unlink(missing_ok=True)
                art = []
                unread.clear()
                progress(0.0)
                try:
                    run_ffmpeg(command(partial), duration=total, progress=progress, log=listen, cancel=cancel)
                except ProcessFailed as error2:
                    if cancel is not None and cancel.cancelled:
                        raise Cancelled() from error2
                    problem = drive_problem(error2, source, f'{stem}.{s.extension}')
                    if problem is not None:
                        raise problem from error2
                    raise ConversionError(texts.ENCODE_REJECTED.format(error=error2)) from error2
            if cancel is not None and cancel.cancelled:
                raise Cancelled()
            lost = self._carry_tags(partial, song_tags, s.muxer, cancel)
            if no_cover and (tagcopy.COVER in lost or not song_tags.pictures):
                loss(no_cover, tagcopy.COVER)
                lost = [name for name in lost if name != tagcopy.COVER]
            if lost:
                loss(texts.ENCODE_TAGS_LOST.format(names=_named(lost)), *lost)
            chunks = lost_chunks(source, partial)
            if data.get('chapters'):            # FFmpeg reads cue points as chapters: kept, or named above
                chunks = [name for name in chunks if name != 'cue points']
            less += chunks
            if noted := [name for name in chunks if name in ('loop points', 'cue points')]:
                loss(texts.ENCODE_TAGS_LOST.format(names=_named(noted)))
            if not probed.current(source):      # the source changed while converting: compare with it as it is now
                probed = media.probe_source(source, cancel=cancel)
            # The result must read back as audio; when the source states its length, the result is decoded whole
            # (one ffprobe run gives the samples and the stream facts) and compared with it.
            stated = probed.stated_length(stream['index'])
            if stated:
                samples, checked = media.decoded_audio(partial, cancel)
            else:
                samples, checked = None, media.first_audio(media.probe(partial, cancel=cancel))
            for key, requested in (('sample_rate', s.rate), ('channels', s.channels)):
                if requested and int(checked.get(key) or 0) != requested:
                    raise ConversionError(texts.ENCODE_CANNOT_DELIVER.format(
                        key=texts.ENCODE_KEYS.get(key, key), requested=requested, produced=checked.get(key)))
                if checked.get(key) and str(checked[key]) != str(stream.get(key)):
                    notice(texts.ENCODE_CHANGED.format(key=texts.ENCODE_KEYS.get(key, key), before=stream.get(key),
                                                      after=checked[key]))
            # Only a real bit-depth change is worth a note; "s16 → fltp" is just how a lossy encoder works.
            depth_after = bit_depth(checked)
            if depth_before and depth_after and depth_before != depth_after:
                notice(texts.ENCODE_BIT_DEPTH.format(before=depth_before, after=depth_after))
            if stated:
                made = samples / (int(checked.get('sample_rate') or 0) or 1)
                if stated - made > SHORTER_TOLERANCE:
                    if replaces:
                        less.append(texts.ENCODE_LESS_SECONDS.format(seconds=stated - made))
                    else:
                        warning(texts.ENCODE_SHORTER.format(seconds=stated - made))
                    unread.clear()
                elif stream.get('codec_name') == 'flac' and abs(stated - made) < 0.001:
                    unread.clear()          # every sample is there: it was an old tag behind the sound
            if replaces and unread:
                less.append(texts.ENCODE_LESS_SOUND)
            with publish():
                if replaces and not less:
                    output = guard.replace_original(partial, stamp, kind='convert', cancel=cancel).path
                elif beside:
                    output = guard.publish_beside(partial, source, f'{stem}.{s.extension}', kind='convert',
                                                  cancel=cancel)
                else:
                    output = guard.finalize(partial, guard.folder(subfolder, *folders), f'{stem}.{s.extension}',
                                            source=source, kind='convert', cancel=cancel)
        if replaces and less:
            warning(texts.ENCODE_NOT_REPLACED.format(what=_named(less), name=output.name))
        progress(100.0)
        return output
