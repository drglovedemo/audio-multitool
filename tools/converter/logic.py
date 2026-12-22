"""Convert: presets or any FFmpeg encoder/container, built on core.encode. No window code here.

Every output goes to the output folder's ``Converted`` subfolder; sources are only read.
"""
from __future__ import annotations

import copy
import os
import re
import threading
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from core import media, parallel, safety, settings
from core.encode import (BITRATE, BITRATE_RANGE, PRESETS, QUALITY, EncodeSettings, Engine, bit_depth,
                         is_lossless)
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
BITS = [PRESERVE, '16', '24', '32']
# One choice with nothing else to set: what every car radio, phone and USB player reads (v.8.10.0).
CAR = 'Car or phone'
CAR_KBPS = 320
PCM_PRESETS = {'WAV / PCM': 'le', 'AIFF / PCM': 'be'}
MEDIA_EXTENSIONS = media.MEDIA_EXTENSIONS   # picked up when a folder is added

DEFAULTS = {'preset': 'FLAC', 'encoder': 'flac', 'muxer': 'flac', 'extension': 'flac', 'rate': 'Preserve',
            'channels': 'Preserve', 'bits': PRESERVE, 'mode': DEFAULT, 'amount': '192', 'keep_folders': False}

# What a lossy encoder starts with (v.8.10.0): good quality, stated on the page. FFmpeg's own default is about 128 kbps.
START_MODE = {'libmp3lame': BITRATE_MODE, 'aac': BITRATE_MODE, 'libvorbis': QUALITY_MODE, 'libopus': BITRATE_MODE}
START_AMOUNT = {BITRATE_MODE: {'libmp3lame': '320', 'aac': '256', 'libopus': '160'},
                QUALITY_MODE: {'libmp3lame': '0', 'aac': '2', 'libvorbis': '6'}}
ENCODER_DEFAULT_KBPS = {'libmp3lame': 128, 'aac': 128, 'libvorbis': 112, 'libopus': 96}     # stereo, FFmpeg's own


def options() -> dict:
    """The remembered form. ``rates``: rate control and its numbers per format (see ``rate_for``).

    Before v.8.10.0 there was one rate control for all formats, which went back to "Encoder default" with every preset. A
    bitrate or quality saved then was chosen: it stays, for its format. "Encoder default" was not, so the starting values
    apply. 16 bit stays for whoever last converted to WAV or AIFF (the page showed it); for the others it was never seen
    and becomes Preserve."""
    found = settings.current().section('converter', DEFAULTS)
    if isinstance(found.get('rates'), dict):
        found['rates'] = copy.deepcopy(found['rates'])      # the page changes it; the saved one only through save_options
        return found
    found['rates'] = {}
    if found['mode'] in (BITRATE_MODE, QUALITY_MODE):
        key = rate_key(found['preset'], found['encoder'])
        found['rates'][key] = {'mode': found['mode']}
        if found['mode'] == BITRATE_MODE or found['amount'] != '192':       # quality used to start at the bitrate's 192
            found['rates'][key][found['mode']] = found['amount']
    if found['bits'] == '16' and found['preset'] not in PCM_PRESETS:
        found['bits'] = PRESERVE
    return found


def rate_key(preset: str, encoder: str) -> str:
    """What rate control is remembered under: the preset, or the encoder chosen under Advanced."""
    return encoder if preset == ADVANCED else preset


def rate_for(rates: dict, key: str, encoder: str, mode: str = '') -> tuple[str, str]:
    """(rate control, its number) for a format: as last chosen for it, else a good starting value. ``mode``: the number
    for this rate control instead of the last one."""
    mine = rates.get(key)
    mine = mine if isinstance(mine, dict) else {}
    mode = mode or mine.get('mode') or ''
    if mode not in modes_for(encoder):
        mode = START_MODE.get(encoder, DEFAULT)
    return mode, str(mine.get(mode) or START_AMOUNT.get(mode, {}).get(encoder, '192' if mode == BITRATE_MODE else ''))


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
    bits: str = PRESERVE
    mode: str = DEFAULT
    amount: str = '192'


def preset_format(preset: str, bits: str = PRESERVE) -> tuple[str, str, str]:
    """(encoder, muxer, extension) of a preset; WAV/AIFF follow the chosen bit depth (Preserve: decided per file, see
    ``EncodeSettings.keep_depth``)."""
    encoder, muxer, extension = PRESETS['MP3' if preset == CAR else preset]
    if preset in PCM_PRESETS and bits != PRESERVE:
        encoder = f'pcm_s{bits}{PCM_PRESETS[preset]}'
    return encoder, muxer, extension


def preset_names(engine: Engine) -> list[str]:
    """The choices of "Convert to" this FFmpeg can make, in the order shown."""
    found = engine.presets()
    return ([CAR] if 'MP3' in found else []) + list(found) + [ADVANCED]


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
    if choice.preset == CAR:                # the rest of the form is hidden, so it does not count
        return EncodeSettings(*preset_format(CAR), bitrate=CAR_KBPS)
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
    if rate is not None and rate <= 0:
        raise FieldProblem(texts.RATE_ABOVE_ZERO, 'rate')
    channels = _number(choice.channels, texts.LABEL_CHANNELS, field='channels')
    if channels is not None and not 1 <= channels <= 64:
        raise FieldProblem(texts.CHANNELS_RANGE, 'channels')
    bitrate = quality = None
    if choice.mode == BITRATE_MODE:
        bitrate = _number(choice.amount, texts.LABEL_BITRATE, field='amount')
        if bitrate is None:
            raise FieldProblem(texts.TYPE_BITRATE, 'amount')
        low, high = BITRATE_RANGE.get(encoder, (1, 10_000))
        if not low <= bitrate <= high:
            name = encoder if choice.preset == ADVANCED else texts.PRESET_NAMES.get(choice.preset, choice.preset)
            raise FieldProblem(texts.BITRATE_RANGE.format(low=low, high=high, format=name), 'amount')
    elif choice.mode == QUALITY_MODE:
        quality = _number(choice.amount, texts.LABEL_QUALITY, float, field='amount')
        if quality is None:
            raise FieldProblem(texts.TYPE_QUALITY, 'amount')
        low, high = QUALITY.get(encoder, (quality, quality))
        if not low <= quality <= high:
            raise FieldProblem(_quality_note(encoder), 'amount')
    elif choice.mode != DEFAULT:
        raise ConversionError(texts.UNKNOWN_MODE.format(name=choice.mode))
    return EncodeSettings(encoder, muxer, extension, rate=rate, channels=channels, bitrate=bitrate, quality=quality,
                          keep_depth=choice.preset in PCM_PRESETS and choice.bits == PRESERVE)


def _quality_note(encoder: str) -> str:
    low, high = QUALITY[encoder]
    better = texts.NOTE_LOWER_BETTER if encoder in ('libmp3lame',) else texts.NOTE_HIGHER_BETTER
    return texts.NOTE_QUALITY_RANGE.format(encoder=encoder, low=low, high=high, better=better)


def note_for(choice: Choice) -> str:
    """The hint shown under the settings: what the choice gives."""
    if choice.preset == CAR:
        return texts.NOTE_CAR.format(kbps=CAR_KBPS, size=f'{CAR_KBPS * 60 / 8000:.1f}')
    encoder = choice.encoder if choice.preset == ADVANCED else (
        preset_format(choice.preset, choice.bits)[0] if choice.preset in PRESETS else '')
    if choice.mode == QUALITY_MODE and encoder in QUALITY:
        return _quality_note(encoder)
    if choice.mode == BITRATE_MODE:
        amount = choice.amount.strip()
        if not amount.isdigit() or not int(amount):
            return texts.NOTE_BITRATE
        return texts.NOTE_SIZE.format(size=f'{int(amount) * 60 / 8000:.1f}')
    if choice.mode == DEFAULT and encoder in ENCODER_DEFAULT_KBPS:
        return texts.NOTE_ENCODER_DEFAULT.format(kbps=ENCODER_DEFAULT_KBPS[encoder])
    if choice.preset in PCM_PRESETS:
        return texts.NOTE_KEEP_DEPTH if choice.bits == PRESERVE else texts.NOTE_16_BIT if choice.bits == '16' else ''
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
    folder: Path | None = None      # the added folder it came through
    made_folders: bool = False      # whether ``output`` was made with "Keep album folders"


CODEC_NAMES = {'opus': 'Opus', 'vorbis': 'Vorbis', 'wavpack': 'WavPack', 'wmav1': 'WMA', 'wmav2': 'WMA', 'wmapro': 'WMA Pro',
               'wmalossless': 'WMA Lossless', 'ape': "Monkey's Audio", 'ac3': 'AC-3', 'eac3': 'E-AC-3', 'truehd': 'TrueHD'}


def describe(stream: dict, number: int | None = None) -> str:
    """An audio stream in plain words: "FLAC · 44.1 kHz · stereo · 16-bit" (a lossy one has no bit depth of its own).
    ``number``: said first ("Stream 2"), for a file with several."""
    codec = stream.get('codec_name') or ''
    name = CODEC_NAMES.get(codec) or ('PCM' if codec.startswith('pcm_') else 'DSD' if codec.startswith('dsd_')
                                      else codec.upper())
    parts = [texts.STREAM_NUMBER.format(number=number) if number else '', name or texts.STREAM_UNKNOWN]
    if str(stream.get('sample_rate') or '').isdigit():
        parts.append(f'{int(stream["sample_rate"]) / 1000:g} kHz')
    if channels := stream.get('channels'):
        parts.append({6: '5.1', 8: '7.1'}.get(channels) or texts.STREAM_CHANNELS.get(channels)
                     or texts.STREAM_CHANNELS_MORE.format(count=channels))
    depth = bit_depth(stream) if is_lossless(codec) else None
    if depth and depth > 1:                                     # (DSD has 1 bit: its name says it)
        parts.append((texts.STREAM_FLOAT if (stream.get('sample_fmt') or '').startswith(('flt', 'dbl')) else
                      texts.STREAM_BITS).format(bits=depth))
    language = (stream.get('tags') or {}).get('language', '')
    if language and language != 'und':
        parts.append(language)
    return ' · '.join(filter(None, parts))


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


def album_folders(items: list[Item], guard: OutputGuard) -> list[tuple[str, ...]]:
    """"Keep album folders": for each item the folder names its result gets under Converted: the added folder's name and
    the folders below it (Album/CD1); none for files added one by one.

    Two added folders with the same name (two "Greatest Hits") get one each: "Greatest Hits", "Greatest Hits (1)". Songs
    of a folder converted before (also last week) go where its others went, which the record of made files tells."""
    top = guard.root / safety.CONVERTED
    names: dict[str, str] = {}      # added folder -> its name under Converted
    taken = set()

    def name_for(folder: Path) -> str:
        key = os.path.normcase(str(folder))
        if key in names:
            return names[key]
        wanted = safety.safe_filename(folder.name, 'Untitled')
        number = 0
        while True:
            name = f'{wanted} ({number})' if number else wanted
            path = top / name
            if os.path.normcase(name) not in taken and (not path.exists() or path.is_dir() and any(
                    source.is_relative_to(folder) for source in guard.recorded_sources(path))):
                break
            number += 1
        taken.add(os.path.normcase(name))
        names[key] = name
        return name

    found = []
    for item in items:
        path = Path(item.path)
        if item.folder is None or not path.is_relative_to(item.folder):
            found.append(())
            continue
        below = path.parent.relative_to(item.folder).parts
        found.append((name_for(item.folder), *below) if item.folder.name else below)      # a whole drive has no name
    return found


def convert_many(items: list[Item], encode_settings: EncodeSettings, guard: OutputGuard, *, engine: Engine | None = None,
                 cancel=None, on_status=lambda index, text: None, on_output=lambda index, path: None,
                 progress=lambda p: None, log=lambda line: None, workers: int | None = None,
                 beside: bool = False, keep_folders: bool = False) -> list[Path | None]:
    """Convert each item into the Converted folder (``beside``: into each file's own folder, see
    ``Engine.convert``; ``keep_folders``: into a folder per album there, see ``album_folders``), several at a time. A failing file is reported and
    the rest continue. Outputs keep the order of ``items`` (None where a file failed). ``on_output(index, path)``
    reports each finished file as soon as it is published, so a later Cancel (which raises Cancelled) never hides
    the files that were already made: they stay in the Converted folder and the page knows about them."""
    engine = engine or get_engine()
    engine.validate(encode_settings)
    meter = parallel.Progress(len(items), progress)
    folders = album_folders(items, guard) if keep_folders and not beside else [()] * len(items)
    order = parallel.NameOrder('/'.join((*parts, safety.safe_filename(f'{Path(item.path).stem}.{encode_settings.extension}')))
                               for item, parts in zip(items, folders))
    # a source listed twice (two of its audio streams) is never replaced: each result goes beside it
    counted = Counter(os.path.normcase(str(Path(item.path).resolve())) for item in items)
    twice = {key for key, count in counted.items() if count > 1}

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
                                    beside=beside, folders=folders[number],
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
    decoders = re.findall(r'^\s*A[.A-Z]{5}\s+(?!=)(\S+)\s+(.+)$', engine.decoders, re.M)      # the audio ones
    return (texts.CAPS_ENCODERS + '\n' + '\n'.join(f'  {k}: {v}' for k, v in sorted(engine.encoders.items()))
            + '\n\n' + texts.CAPS_CONTAINERS + '\n'
            + '\n'.join(f'  {k}: {v}' for k, v in sorted(engine.muxers.items()))
            + '\n\n' + texts.CAPS_DECODERS + '\n'
            + '\n'.join(f'  {name}: {what}' for name, what in sorted(decoders)))
