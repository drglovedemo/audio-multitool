"""FFmpeg conversion engine (ported from audio-converter-codex/engine.py).

Used by the Converter, the Apple/Spotify exports and the Audio Tools. Every
output is built in a temporary workspace inside the output folder and published
through OutputGuard, so sources are never modified and nothing is overwritten.
"""
from __future__ import annotations

import json
import re
import threading
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from . import media, proc
from .errors import Cancelled, ConversionError, ProcessFailed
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
LOSSLESS = {'flac', 'alac', 'wavpack', 'tta', 'mlp', 'truehd', 'ape'}
# Muxers that create secondary files, stream to the network, or don't make audio files.
UNSAFE = set('dash hls hds segment stream_segment ssegment smoothstreaming webm_chunk webm_dash_manifest '
             'tee fifo rtp rtp_mpegts rtsp sap whip image2 image2pipe null chromaprint'.split())
COVER_MUXERS = {'mp3', 'flac', 'ipod', 'mp4', 'mov', 'matroska'}
# Seconds the converted audio may be shorter than the length the source file states. A damaged source
# decodes short (the decoder skips what it can't read), so the output is shorter than the file says.
SHORTER_TOLERANCE = 0.5


def is_lossless(codec: str | None) -> bool:
    codec = codec or ''
    return codec in LOSSLESS or codec.startswith('pcm_')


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


@dataclass(frozen=True)
class EncodeSettings:
    encoder: str
    muxer: str
    extension: str
    rate: int | None = None
    channels: int | None = None
    bitrate: int | None = None      # kbps
    quality: float | None = None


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
        raise ProcessFailed(f'FFmpeg failed (exit code {code}). {detail}'.strip())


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
        self.encoders = {m[1]: m[2] for m in re.finditer(r'^\s*A[.A-Z]{5}\s+(\S+)\s+(.+)$', enc, re.M)}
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
            raise ConversionError('That encoder or container is not available in this FFmpeg build.')
        if not re.fullmatch(r'[A-Za-z0-9]{1,16}', s.extension):
            raise ConversionError('The extension must be 1–16 letters or digits, without a dot.')
        if (s.rate is not None and s.rate <= 0) or (s.channels is not None and not 1 <= s.channels <= 64):
            raise ConversionError('Sample rate must be positive; channels must be between 1 and 64.')
        if s.bitrate is not None and s.bitrate <= 0:
            raise ConversionError('Bitrate must be positive.')
        if s.bitrate is not None and s.encoder not in BITRATE:
            raise ConversionError('This encoder has no bitrate control in this app; use "Encoder default".')
        if s.quality is not None:
            limits = QUALITY.get(s.encoder)
            if not limits or not limits[0] <= s.quality <= limits[1]:
                raise ConversionError(f'Quality range for {s.encoder}: {limits or "not available"}')

    def convert(self, source, guard: OutputGuard, subfolder: str, s: EncodeSettings, *, stream_index=None,
                filename: str | None = None, progress=lambda p: None, notice=lambda n: None,
                warning=None, log=lambda line: None, cancel=None, publish=nullcontext) -> Path:
        """Convert one file. ``publish()`` is a context manager entered while the finished file is
        given its name (convert_many uses it to keep same-named outputs in list order).

        ``notice(text)``: something worth knowing (cover dropped, sample rate changed).
        ``warning(text)``: something possibly wrong with the result (default: sent to ``notice``); the
        file is still kept."""
        warning = warning or notice
        source = Path(source).resolve()
        data = media.probe(source, cancel=cancel)
        audio = media.audio_streams(data)
        if not audio:
            raise ConversionError('No audio stream found in this file.')
        if stream_index is None:
            stream = audio[0]
        else:
            stream = next((a for a in audio if a['index'] == stream_index), None)
            if stream is None:
                raise ConversionError('The selected audio stream no longer exists.')
        self.validate(s)

        codec_args = ['-c:a', s.encoder]
        help_text = self.encoder_help(s.encoder)
        match = re.search(r'Supported sample rates:\s*([^\n]+)', help_text)
        rates = [int(x) for x in match[1].split() if x.isdigit()] if match else []
        rate = s.rate or int(stream.get('sample_rate') or 0) or None
        if rates and rate not in rates:
            if s.rate:
                raise ConversionError(f'{s.encoder} supports these sample rates: {rates}; requested {s.rate}.')
            rate = min(rates, key=lambda n: abs(n - rate)) if rate else (48000 if 48000 in rates else rates[0])
        if rate:
            codec_args += ['-ar', str(rate)]
        if s.channels:
            codec_args += ['-ac', str(s.channels)]
        if s.bitrate:
            codec_args += ['-b:a', f'{s.bitrate}k']
        if s.quality is not None:
            codec_args += ['-q:a', str(s.quality)]
        if s.encoder in self.experimental:
            codec_args += ['-strict', '-2']

        base = [self.ffmpeg, '-hide_banner', '-nostdin', '-v', 'warning', '-n',
                '-protocol_whitelist', 'file,pipe', '-i', str(source), '-map', f'0:{stream["index"]}',
                '-map_metadata', '0', '-map_metadata:s:a:0', f'0:s:{stream["index"]}']
        covers = media.cover_streams(data)
        art = []
        if covers and s.muxer in COVER_MUXERS:
            art = ['-map', f'0:{covers[0]["index"]}', '-c:v', 'copy', '-disposition:v:0', 'attached_pic']
        elif covers:
            notice('Cover art is not supported for this container; the audio will still convert.')
        if is_lossless(s.encoder) and not is_lossless(stream.get('codec_name')):
            notice('Lossy → lossless keeps the current quality; it cannot restore detail that was already lost.')

        def command(path, preview=False, cover_args=()):
            return (base + list(cover_args) + codec_args + (['-t', '0.25'] if preview else [])
                    + ['-f', s.muxer, str(path)])

        stem = Path(filename).stem if filename else source.stem
        with guard.workspace(subfolder) as tmp:
            trial = tmp / ('check.' + s.extension)
            try:
                run_ffmpeg(command(trial, True, art), log=log, cancel=cancel)
            except ProcessFailed as error:
                if not art:
                    raise ConversionError(f'FFmpeg rejected this codec/container or these settings. {error}') from error
                notice('Cover art could not be copied; converting the audio only.')
                trial.unlink(missing_ok=True)
                art = []
                try:
                    run_ffmpeg(command(trial, True), log=log, cancel=cancel)
                except ProcessFailed as error2:
                    raise ConversionError(f'FFmpeg rejected this codec/container or these settings. {error2}') from error2
            checked = media.first_audio(media.probe(trial, cancel=cancel))
            for key, requested in (('sample_rate', s.rate), ('channels', s.channels)):
                if requested and int(checked.get(key) or 0) != requested:
                    raise ConversionError(f'The encoder cannot deliver {key}={requested}; it produced {checked.get(key)}.')
                if checked.get(key) and str(checked[key]) != str(stream.get(key)):
                    notice(f'{key}: {stream.get(key)} → {checked[key]}')
            # Only a real bit-depth change is worth a note; "s16 → fltp" is just how a lossy encoder works.
            depth_before, depth_after = bit_depth(stream), bit_depth(checked)
            if depth_before and depth_after and depth_before != depth_after:
                notice(f'Bit depth: {depth_before} → {depth_after} bit')

            partial = tmp / ('converted.' + s.extension)
            try:
                total = float(stream.get('duration') or media.duration(data) or 0)
            except (TypeError, ValueError):
                total = 0
            run_ffmpeg(command(partial, False, art), duration=total, progress=progress, log=log, cancel=cancel)
            result = media.first_audio(media.probe(partial, cancel=cancel))
            if cancel is not None and cancel.cancelled:
                raise Cancelled()
            stated = media.stated_length(source, stream['index'], cancel)
            if stated:
                made = media.decoded_samples(partial, cancel) / (int(result.get('sample_rate') or 0) or 1)
                if stated - made > SHORTER_TOLERANCE:
                    warning(f'Output is {stated - made:.1f} s shorter than the original; '
                            'the source file may be damaged.')
            with publish():
                output = guard.finalize(partial, guard.folder(subfolder), f'{stem}.{s.extension}',
                                        source=source, kind='convert', cancel=cancel)
        progress(100.0)
        return output
