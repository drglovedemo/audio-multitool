"""Convert: presets or any FFmpeg encoder/container, built on core.encode. No window code here.

Every output goes to the output folder's ``Converted`` subfolder; sources are only read.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

from core import media, parallel, safety, settings
from core.encode import BITRATE, PRESETS, QUALITY, EncodeSettings, Engine
from core.errors import Cancelled, ConversionError, MultitoolError, explain
from core.safety import OutputGuard

from . import texts

ADVANCED = 'Advanced'
PRESERVE = 'Preserve'                       # the saved name of "keep the file's value" (texts.PRESERVE is its shown name)
DEFAULT = 'Encoder default'
BITRATE_MODE = 'Bitrate (kbps)'
QUALITY_MODE = 'Quality'
RATES = [PRESERVE, '8000', '16000', '22050', '24000', '32000', '44100', '48000', '88200', '96000', '192000']
CHANNELS = [PRESERVE, '1', '2', '6', '8']
BITS = ['16', '24', '32']
PCM_PRESETS = {'WAV / PCM': 'le', 'AIFF / PCM': 'be'}
MEDIA_EXTENSIONS = media.MEDIA_EXTENSIONS   # picked up when a folder is added

DEFAULTS = {'preset': 'FLAC', 'encoder': 'flac', 'muxer': 'flac', 'extension': 'flac', 'rate': 'Preserve',
            'channels': 'Preserve', 'bits': '16', 'mode': DEFAULT, 'amount': '192'}


def options() -> dict:
    return settings.current().section('converter', DEFAULTS)


def save_options(**values):
    settings.current().update_section('converter', **values)


# ---------- engine (discovered once per program paths) ----------

_engine: Engine | None = None
_engine_key = None
_engine_lock = threading.Lock()


def get_engine(refresh: bool = False) -> Engine:
    """The FFmpeg capability list. Re-discovered when the program paths in Settings change."""
    global _engine, _engine_key
    from core import proc
    key = (proc.exe('ffmpeg'), proc.exe('ffprobe'))
    with _engine_lock:
        if refresh or _engine is None or _engine_key != key:
            _engine = Engine(*key).discover()
            _engine_key = key
        return _engine


# ---------- settings from the form ----------

@dataclass
class Choice:
    preset: str = 'FLAC'
    encoder: str = 'flac'
    muxer: str = 'flac'
    extension: str = 'flac'
    rate: str = 'Preserve'
    channels: str = 'Preserve'
    bits: str = '16'
    mode: str = DEFAULT
    amount: str = '192'


def preset_format(preset: str, bits: str = '16') -> tuple[str, str, str]:
    """(encoder, muxer, extension) of a preset; WAV/AIFF follow the chosen bit depth."""
    encoder, muxer, extension = PRESETS[preset]
    if preset in PCM_PRESETS:
        encoder = f'pcm_s{bits}{PCM_PRESETS[preset]}'
    return encoder, muxer, extension


def modes_for(encoder: str) -> list[str]:
    return [DEFAULT] + ([BITRATE_MODE] if encoder in BITRATE else []) + ([QUALITY_MODE] if encoder in QUALITY else [])


class FieldProblem(ConversionError):
    """A setting that cannot be used, naming the form field it is about (``field``: a ``Choice`` attribute), so the page
    can point at that field instead of only showing a message (UX-15)."""

    def __init__(self, message: str, field: str):
        super().__init__(message)
        self.field = field


def _number(text: str, label: str, kind=int, field: str = ''):
    text = (text or '').strip()
    if not text or text in (PRESERVE, texts.PRESERVE):
        return None
    try:
        value = kind(text)
    except ValueError:
        raise FieldProblem(texts.MUST_BE_NUMBER.format(label=label, text=text), field) from None
    return value


def amount_label(encoder: str, mode: str) -> str:
    """What the rate-control number means, instead of "Value": "Bitrate (kbps)" or the encoder's quality range."""
    if mode == BITRATE_MODE:
        return texts.FIELD_BITRATE
    if mode == QUALITY_MODE and encoder in QUALITY:
        low, high = QUALITY[encoder]
        return texts.AMOUNT_QUALITY_RANGE.format(
            low=low, high=high, better=texts.BETTER_LOWER if encoder == 'libmp3lame' else texts.BETTER_HIGHER)
    return texts.AMOUNT_QUALITY


def build_settings(choice: Choice) -> EncodeSettings:
    """Turn the form into EncodeSettings, with messages a person can act on."""
    if choice.preset == ADVANCED:
        encoder, muxer, extension = choice.encoder, choice.muxer, choice.extension.strip().lstrip('.')
    elif choice.preset in PRESETS:
        encoder, muxer, extension = preset_format(choice.preset, choice.bits)
    else:
        raise ConversionError(texts.UNKNOWN_PRESET.format(name=choice.preset))
    if not encoder or not muxer:
        raise FieldProblem(texts.CHOOSE_ENCODER, 'encoder' if not encoder else 'muxer')
    if not extension:
        raise FieldProblem(texts.TYPE_EXTENSION, 'extension')
    rate = _number(choice.rate, texts.LABEL_RATE, field='rate')
    channels = _number(choice.channels, texts.LABEL_CHANNELS, field='channels')
    bitrate = quality = None
    if choice.mode == BITRATE_MODE:
        bitrate = _number(choice.amount, texts.LABEL_BITRATE, field='amount')
        if bitrate is None:
            raise FieldProblem(texts.TYPE_BITRATE, 'amount')
    elif choice.mode == QUALITY_MODE:
        quality = _number(choice.amount, texts.LABEL_QUALITY, float, field='amount')
        if quality is None:
            raise FieldProblem(texts.TYPE_QUALITY, 'amount')
    elif choice.mode != DEFAULT:
        raise ConversionError(texts.UNKNOWN_MODE.format(name=choice.mode))
    return EncodeSettings(encoder, muxer, extension, rate=rate, channels=channels, bitrate=bitrate, quality=quality)


def note_for(choice: Choice) -> str:
    """The hint shown under the settings."""
    encoder = choice.encoder if choice.preset == ADVANCED else (
        preset_format(choice.preset, choice.bits)[0] if choice.preset in PRESETS else '')
    if choice.mode == QUALITY_MODE and encoder in QUALITY:
        low, high = QUALITY[encoder]
        better = texts.NOTE_LOWER_BETTER if encoder in ('libmp3lame',) else texts.NOTE_HIGHER_BETTER
        return texts.NOTE_QUALITY_RANGE.format(encoder=encoder, low=low, high=high, better=better)
    if choice.mode == BITRATE_MODE:
        return texts.NOTE_BITRATE
    return ''


# ---------- files ----------

@dataclass
class Item:
    path: Path
    streams: list[dict] = field(default_factory=list)
    stream_index: int | None = None
    duration: float | None = None
    status: str = field(default_factory=lambda: texts.STATUS_READY)
    output: Path | None = None
    notices: list[str] = field(default_factory=list)
    made_with: object = None        # the EncodeSettings ``output`` was made with (Convert again skips it)
    probed: media.SourceProbe | None = None     # the probe from inspect(), reused while the file is unchanged


def describe(stream: dict) -> str:
    depth = stream.get('bits_per_raw_sample') or stream.get('sample_fmt') or '?'
    language = (stream.get('tags') or {}).get('language', '')
    parts = [f'#{stream["index"]}: {stream.get("codec_name", "?")}', f'{stream.get("sample_rate", "?")} Hz',
             f'{stream.get("channels", "?")} ch', str(depth)]
    if language and language != 'und':
        parts.append(language)
    return ' • '.join(parts)


def inspect(path) -> Item:
    path = Path(path).resolve()
    probed = media.probe_source(path)
    info = probed.info
    streams = media.audio_streams(info)
    if not streams:
        raise ConversionError(texts.NO_AUDIO.format(name=path.name))
    return Item(path, streams, streams[0]['index'], media.duration(info), probed=probed)


def inspect_many(files, *, cancel=None, report=lambda done, total: None,
                 workers: int | None = None) -> tuple[list[Item], list[str]]:
    """inspect() several files at a time. Returns (items in the given order, skipped descriptions)."""
    files = list(files)
    finished = []

    def one(number, file):
        try:
            return inspect(file)
        finally:
            finished.append(number)
            report(len(finished), len(files))

    outcomes = parallel.run_all(one, files, workers=workers or parallel.file_workers(), cancel=cancel)
    if cancel is not None:
        cancel.check()
    items, skipped = [], []
    for file, outcome in zip(files, outcomes):
        if isinstance(outcome, MultitoolError):
            skipped.append(f'{Path(file).name}: {str(outcome).splitlines()[0]}')
        elif outcome is not parallel.NOT_RUN:
            items.append(outcome)
    return items, skipped


collect = media.collect


def convert_many(items: list[Item], encode_settings: EncodeSettings, guard: OutputGuard, *, engine: Engine | None = None,
                 cancel=None, on_status=lambda index, text: None, on_output=lambda index, path: None,
                 progress=lambda p: None, log=lambda line: None, workers: int | None = None,
                 beside: bool = False) -> list[Path | None]:
    """Convert each item into the Converted folder (``beside``: into each file's own folder, see
    ``Engine.convert``), several at a time. A failing file is reported and
    the rest continue. Outputs keep the order of ``items`` (None where a file failed). ``on_output(index, path)``
    reports each finished file as soon as it is published, so a later Cancel (which raises Cancelled) never hides
    the files that were already made: they stay in the Converted folder and the page knows about them."""
    engine = engine or get_engine()
    engine.validate(encode_settings)
    meter = parallel.Progress(len(items), progress)
    order = parallel.NameOrder(safety.safe_filename(f'{Path(item.path).stem}.{encode_settings.extension}')
                               for item in items)
    # a source listed twice (two of its audio streams) is never replaced: each result goes beside it
    keys = [os.path.normcase(str(Path(item.path).resolve())) for item in items]
    twice = {key for key in keys if keys.count(key) > 1}

    def one(number, item):
        try:
            return convert_one(number, item)
        finally:
            order.finish(number)

    def convert_one(number, item):
        if cancel is not None:
            cancel.check()
        on_status(number, texts.STATUS_CONVERTING_PERCENT.format(percent=0))

        def step(percent):
            if percent is None:
                on_status(number, texts.STATUS_CONVERTING_UNKNOWN)
            else:
                on_status(number, texts.STATUS_CONVERTING_PERCENT.format(percent=f'{percent:.0f}'))
                meter.set(number, percent)

        notices, warnings = [], []
        try:
            output = engine.convert(item.path, guard, safety.CONVERTED, encode_settings, stream_index=item.stream_index,
                                    progress=step, notice=notices.append, warning=warnings.append, log=log,
                                    cancel=cancel, publish=lambda: order.turn(number), probed=item.probed,
                                    beside=beside,
                                    may_replace=os.path.normcase(str(Path(item.path).resolve())) not in twice)
        except Cancelled:
            on_status(number, texts.STATUS_CANCELLED)
            raise
        except (MultitoolError, OSError) as error:
            problem = explain(error)        # disk full, access denied… become a message for this file
            if problem is None:
                raise
            on_status(number, texts.STATUS_FAILED_WITH.format(error=str(problem).splitlines()[0]))
            log(f'{item.path.name}: {problem}')
            if problem is error:
                raise
            raise problem from error
        for notice in warnings + notices:
            log(f'{item.path.name}: {notice}')
        if warnings:
            on_status(number, (texts.STATUS_WARNING_NOTES if notices else texts.STATUS_WARNING_AS).format(
                name=output.name, warnings=' '.join(warnings), notes='; '.join(notices)))
        else:
            on_status(number, (texts.STATUS_DONE_NOTES if notices else texts.STATUS_DONE_AS).format(
                name=output.name, notes='; '.join(notices)))
        on_output(number, output)
        return output

    outcomes = parallel.run_all(one, items, workers=workers or parallel.file_workers(), cancel=cancel)
    if cancel is not None:
        cancel.check()
    return [outcome if isinstance(outcome, Path) else None for outcome in outcomes]


def capabilities_text(engine: Engine) -> str:
    return (texts.CAPS_ENCODERS + '\n' + '\n'.join(f'  {k}: {v}' for k, v in sorted(engine.encoders.items()))
            + '\n\n' + texts.CAPS_CONTAINERS + '\n'
            + '\n'.join(f'  {k}: {v}' for k, v in sorted(engine.muxers.items()))
            + '\n\n' + texts.CAPS_DECODERS + '\n' + engine.decoders)
