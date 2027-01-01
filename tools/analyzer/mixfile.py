"""A DJ set as one audio file (v.9.1.0): what "Play the set" plays, with every transition, and a list of its songs with their times.
No window code here.

The sound comes from the player's own mixer (``live/mixer.py``), as fast as it can be made, and goes straight into FFmpeg, so a long set
needs no room of its own on the drive. Where a kind of file can hold chapters, each song is one.
"""
from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from core import encode, media, proc, safety
from core import texts as core_texts
from core.errors import MultitoolError
from core.safety import OutputGuard, safe_filename

from . import logic, setsave, texts

KINDS = ('AAC / M4A', 'MP3', 'WAV / PCM', 'FLAC')           # these first, then what else this FFmpeg makes (core.encode.PRESETS)
RATE, HIGH_RATE = 44100, 48000
ONLY_HIGH = ('libopus',)            # knows no 44100 Hz
LISTENERS = 4                       # songs listened to at once
BEST = {'libmp3lame': 320, 'aac': 256, 'libopus': 160, 'libvorbis': 256}    # kbps …
SMALL = {'libmp3lame': 192, 'aac': 128, 'libopus': 96, 'libvorbis': 128}    # … and for a smaller file
QUALITY = {256: '8', 128: '4'}      # Vorbis goes by quality
PLANAR = ('alac', 'wavpack')        # want each channel by itself
FLAC_SHARE = 0.72                   # about what is left of loud music without loss
MIX_S = 12.0                        # about how much shorter a set gets per transition
IN_TAGS = ('ogg', 'opus', 'flac')   # chapters are ordinary tags here. (FFmpeg writes them for Opus, but up to a second late: it rounds the seconds up)
AT_ONCE, FRAME_BYTES = 2048, 8      # frames of float32 stereo
WAIT_S, PATIENCE_S = 0.001, 20.0
GIVE_WAY_S, EVERY = 0.002, 8        # a rest after so many pieces while something plays: the sound card comes first
TEMP = 'mix'
LOST_S = 0.1                        # the finished file may be this much shorter than what went into it (measured with all kinds: 0.0005 s), …
BESIDE_S = 0.1                      # … and a chapter this much beside its song (0.0003 s)
MOST_TAGGED = 1000                  # chapters that are tags: FFmpeg reads no more of them back


@dataclass(frozen=True)
class MixFile:
    folder: Path
    path: Path
    starts: tuple[float, ...]       # s: where each song comes in
    seconds: float

PLAYED = 0.77                       # of each song, about, where it is left as a DJ would (measured on 46 songs)


def plans(heards, songs, hows, whole: bool = False, *, cancel=None) -> list:
    """How each song goes into the next (``live.plan.Mix``), as the set's player does it."""
    from .live import chain, heard, plan
    planner = chain.planner()
    planner.learn(songs, cancel=cancel)
    ends = {}

    def by_ends(n: int):
        """The end of the one into the beginning of the other: for songs whose bars are not sure."""
        for each in list(ends):
            if each < n:
                del ends[each]
        for each in (n, n + 1):
            ends[each] = ends.get(each) or heard.listen(songs[each].path, cancel=cancel)
        return plan.make(ends[n], ends[n + 1], songs[n].result, songs[n + 1].result, *hows[n])
    return [mix or by_ends(n) for n, mix in enumerate(planner.mixes(songs, hows, whole))]


# ---------------------------------------------------------------- what there is to choose

def kinds(engine: encode.Engine | None = None) -> list[str]:
    """The kinds of file that can be made. Without ``engine``: all, nothing is asked of FFmpeg."""
    found = engine.presets() if engine is not None else encode.PRESETS
    return [*(kind for kind in KINDS if kind in found), *(kind for kind in found if kind not in KINDS)]


def has_sizes(kind: str) -> bool:
    """Whether this kind can be made smaller for less quality."""
    return encode.PRESETS[kind][0] in BEST


def room(kind: str, size: int) -> int:
    """What it needs on the drive for a moment: where the songs' names go in afterwards, the file is there twice."""
    muxer = encode.PRESETS[kind][1]
    return size * 2 if muxer in encode.CHAPTER_MUXERS or muxer in IN_TAGS else size


def estimate(songs, kind: str, small: bool = False, whole: bool = False) -> tuple[float, int]:
    """About how long the mix gets (s), and how big (bytes)."""
    seconds = max(0.0, sum(song.seconds or 0 for song in songs) * (1.0 if whole else PLAYED) - MIX_S * max(0, len(songs) - 1))
    encoder = encode.PRESETS[kind][0]
    if encoder in BEST:
        return seconds, int(seconds * (SMALL if small else BEST)[encoder] * 125)
    return seconds, int(seconds * RATE * 4 * (1.0 if encoder.startswith('pcm') else FLAC_SHARE))


# ---------------------------------------------------------------- making it

def make(songs, hows, name: str, kind: str, guard: OutputGuard, *, small: bool = False, whole: bool = False, cancel=None, progress=lambda share, name: None) -> MixFile:
    """The songs in this order as one file; ``hows``: how each goes into the next (``live.knobs.How``). ``progress(0 … 1, song)``. All or
    nothing: a song that cannot be read stops it and is named, and Cancel leaves nothing."""
    logic.check_ready()
    songs, cancel = list(songs), cancel or proc.CancelToken()
    if not songs:
        raise MultitoolError(texts.SETSAVE_NOTHING.format(reason='').strip())
    heards, rate = _listen(songs, kind, cancel, lambda share: progress(0.1 * share, ''))
    mixes = plans(heards, songs, hows, whole, cancel=cancel)
    total, starts = lasts(heards, mixes), []
    extension, muxer = encode.PRESETS[kind][2], encode.PRESETS[kind][1]
    if muxer == 'aiff' and total * rate * 4 > encode.BIGGEST_IFF:            # known before all the work: it would only be refused at its end
        raise MultitoolError(core_texts.ENCODE_AIFF_TOO_BIG.format(size=f'{total * rate * 4 / 1e9:.1f}'))
    title = ' '.join(name.split()) or texts.SETSAVE_NAME.format(date=date.today().isoformat())
    with guard.workspace(safety.DJ_SETS) as work:
        temp, made = work / f'{TEMP}.{extension}', [0]

        def pieces():
            with closing(sound(songs, heards, mixes, rate, starts, cancel)) as whole_mix:
                for data in whole_mix:
                    yield data
                    made[0] += len(data) // FRAME_BYTES
                    progress(0.1 + 0.85 * min(1.0, made[0] / rate / max(1.0, total)), songs[max(0, len(starts) - 1)].name)
        said: list[str] = []
        code = proc.feed(_command(kind, small, rate, title, temp), pieces(), on_stderr=said.append, cancel=cancel)
        if code:
            raise MultitoolError(texts.MIXFILE_FAILED.format(reason=' '.join(said[-3:])).strip())
        seconds = made[0] / rate
        chapters = (muxer in encode.CHAPTER_MUXERS or muxer in IN_TAGS) and len(songs) > 1
        if chapters:
            temp = _with_chapters(temp, songs, starts, seconds, title, muxer, cancel)
        progress(0.97, '')
        wrong = _wrong(temp, len(songs), starts, seconds, (starts[:MOST_TAGGED] if muxer in IN_TAGS else starts) if chapters else None, cancel)
        if wrong:
            raise MultitoolError(texts.MIXFILE_CHECK.format(reason=wrong))
        cancel.check()
        folder, written = guard.new_folder(safety.DJ_SETS, title), []
        try:
            written.append(guard.finalize(temp, folder, safe_filename(folder.name + f'.{extension}', f'{TEMP}.{extension}'), kind=setsave.KIND, cancel=cancel))
            written.append(setsave._write(guard, work, folder, f'{texts.SETSAVE_TRACK_LIST}.txt', times(songs, starts, seconds).encode('utf-8', 'replace'), setsave.KIND))
        except BaseException:
            setsave._take_back(guard, folder, written)
            raise
    progress(1.0, '')
    return MixFile(folder, written[0], tuple(starts), seconds)


def _wrong(made: Path, count: int, starts, seconds: float, chapters, cancel) -> str:
    """What is wrong with the finished file, '' when nothing is. Only what it says about itself is read (about 0.05 s, however long it is): that FFmpeg said
    "done" is not yet a file with the whole mix in it. (MP3, M4A, FLAC and WavPack write their length at the front: one whose end was lost afterwards, without
    FFmpeg hearing of it, still says the full length.) ``chapters``: where they have to be, None for a file without."""
    if len(starts) != count or list(starts) != sorted(starts):
        return texts.MIXFILE_WRONG['songs'].format(found=min(len(starts), count), wanted=count)
    try:
        info = media.probe(made, chapters=True, cancel=cancel)
    except MultitoolError:
        cancel.check()
        return texts.MIXFILE_WRONG['unreadable']
    if len(media.audio_streams(info)) != 1:
        return texts.MIXFILE_WRONG['sound']
    found = media.duration(info) or 0.0
    if found < seconds - LOST_S:                    # (never longer: a mix of less than half a second as Ogg says it lasts a day)
        return texts.MIXFILE_WRONG['short'].format(**{name: _clock(value, seconds >= 3600) for name, value in (('found', found), ('wanted', seconds))})
    there = [float(one['start_time']) for one in info.get('chapters', [])]
    if chapters is not None and (len(there) != len(chapters) or any(abs(one - other) > BESIDE_S for one, other in zip(there, chapters))):
        return texts.MIXFILE_WRONG['chapters']
    return ''


def _listen(songs, kind: str, cancel, progress) -> tuple[list, int]:
    """Every song heard once, and the rate the mix gets: that of most songs."""
    from .live import heard
    from .live.tone import _ready
    _ready()
    done = []

    def one(song):
        cancel.check()
        try:
            found = heard.listen(song.path, cancel=cancel)
            found = replace(found, head=found.head[:0].copy(), tail=found.tail[:0].copy())       # (both ends are 9 MB; ``plans`` listens again where it needs them)
            rate = _rate(song.path, cancel)
        except MultitoolError as error:
            cancel.check()
            raise MultitoolError(texts.MIXFILE_UNREADABLE.format(name=song.name, reason=error)) from error
        done.append(song)
        progress(len(done) / len(songs))
        return found, rate
    with ThreadPoolExecutor(LISTENERS) as pool:
        waiting = [pool.submit(one, song) for song in songs]
        try:
            found = [each.result() for each in waiting]
        except BaseException:
            for each in waiting:
                each.cancel()
            raise
    high = encode.PRESETS[kind][0] in ONLY_HIGH or sum(rate >= HIGH_RATE for _heard, rate in found) * 2 > len(songs)
    return [each for each, _rate in found], HIGH_RATE if high else RATE


def _rate(path: Path, cancel) -> int:
    streams = media.audio_streams(media.probe(path, cancel=cancel))
    return int(streams[0].get('sample_rate') or 0) if streams else 0


def lasts(heards, mixes) -> float:
    """How long the mix will be (s)."""
    total, at, before = 0.0, heards[0].begins, None
    for here, mix in zip(heards, [*mixes, None]):
        end = mix.out_at if mix is not None else here.seconds
        total += _between(before, at, max(at, end))
        at, before = (mix.in_at, mix) if mix is not None else (0.0, None)
    return total


def _between(mix, begin: float, end: float) -> float:
    """How long a song that came in with ``mix`` plays from one of its places to another: it may be faster or slower at first."""
    if mix is None or abs(mix.tempo - 1) < 1e-9:
        return end - begin
    steps = max(1, math.ceil((min(end, mix.back_to) - begin) / 0.05)) if mix.back_to > begin else 0
    wide = (min(end, mix.back_to) - begin) / steps if steps else 0.0
    bent = sum(wide / mix.speed(begin + (n + 0.5) * wide) for n in range(steps))
    return bent + max(0.0, end - max(begin, mix.back_to))


def sound(songs, heards, mixes, rate: int, starts: list, cancel):
    """The whole mix in pieces (float32 stereo). ``starts`` gets the time at which each song comes in."""
    from core.sound import output

    from .live import mixer, plan
    decks = [mixer.Song(number, song.path, plan.trim_db(known)) for number, (song, known) in enumerate(zip(songs, heards), 1)]
    stream = mixer.MixStream(decks[0], heards[0].begins, rate).start()
    made, playing, pieces, moved = 0, 0, 0, time.monotonic()
    starts.append(0.0)
    try:
        while not stream.finished:
            cancel.check()
            now = stream.now[0]
            if now != playing and not stream.mixing:
                if now > len(starts):                       # it came in without a mix
                    starts.append(made / rate)
                playing = now
                if now < len(decks):
                    stream.set_next(decks[now], mixes[now - 1])
            data = stream.read(AT_ONCE * FRAME_BYTES) if stream.fed() else b''
            if stream.failed:
                raise MultitoolError(texts.MIXFILE_UNREADABLE.format(name=songs[stream.failed[0][0] - 1].name, reason=stream.failed[0][1]))
            if stream.mixing and len(starts) == playing:
                starts.append(made / rate)
            if data:
                made, moved = made + len(data) // FRAME_BYTES, time.monotonic()
                yield data
                pieces += 1
                if pieces % EVERY == 0 and output.sounding():
                    time.sleep(GIVE_WAY_S)
            elif time.monotonic() - moved > PATIENCE_S:
                raise MultitoolError(texts.MIXFILE_UNREADABLE.format(name=songs[min(len(songs), len(starts)) - 1].name, reason='').strip())
            else:
                time.sleep(WAIT_S)
    finally:
        stream.stop()                               # … and waited for: a decoder still holds its song open, and Windows lets nobody rename that


def _command(kind: str, small: bool, rate: int, title: str, target: Path) -> list:
    """FFmpeg: raw sound from its stdin into this kind of file."""
    encoder, muxer, _extension = encode.PRESETS[kind]
    args = [proc.exe('ffmpeg'), '-hide_banner', '-v', 'error', '-f', 'f32le', '-ar', str(rate), '-ac', '2', '-i', 'pipe:0', '-map_metadata', '-1', '-c:a', encoder]
    if encoder == 'libvorbis':
        args += ['-q:a', QUALITY[(SMALL if small else BEST)[encoder]]]
    elif encoder in BEST:
        args += ['-b:a', f'{(SMALL if small else BEST)[encoder]}k']
    else:
        args += ['-af', f'aresample=osf={"s16p" if encoder in PLANAR else "s16"}:dither_method=triangular']
    if muxer == 'wav':
        args += ['-rf64', 'auto']                   # more than 4 GB (6 hours) needs another kind of WAV
    return [*args, '-metadata', f'title={title}', *_container(muxer), '-f', muxer, target]


def _container(muxer: str) -> list:
    return [*encode.MUXER_ARGS.get(muxer, []), *(['-id3v2_version', '3'] if muxer in ('mp3', 'aiff') else []), *(['-movflags', '+faststart'] if muxer == 'ipod' else [])]


# ---------------------------------------------------------------- which song is where

def label(song) -> str:
    return ' '.join((f'{song.artist} - {song.name}' if song.artist else song.name).split())


def times(songs, starts, seconds: float) -> str:
    """The list of songs as video and music sites read it: "0:00 Artist - Title"."""
    hours = seconds >= 3600
    return ''.join(f'{_clock(start, hours)} {label(song)}\n' for song, start in zip(songs, starts))


def _clock(seconds: float, hours: bool, digits: int = 1) -> str:
    minutes, rest = divmod(int(seconds), 60)
    return f'{minutes // 60:0{digits}}:{minutes % 60:02}:{rest:02}' if hours else f'{minutes}:{rest:02}'


def _with_chapters(made: Path, songs, starts, seconds: float, title: str, muxer: str, cancel) -> Path:
    """The same file with a chapter per song. Their times are only known once the mix is made, so this is a second, quick step."""
    ends = [*starts[1:], seconds]
    lines = [';FFMETADATA1', f'title={_escaped(title)}']
    for number, (song, start, end) in enumerate(zip(songs, starts, ends)):
        if muxer in IN_TAGS:
            exact = round(start * 1000)
            lines += [f'CHAPTER{number:03}={_clock(exact // 1000, True, 2)}.{exact % 1000:03}', f'CHAPTER{number:03}NAME={_escaped(label(song))}']
            continue
        lines += ['[CHAPTER]', 'TIMEBASE=1/1000', f'START={round(start * 1000)}', f'END={round(end * 1000)}', f'title={_escaped(label(song))}']
    listed, target = made.with_name('chapters.txt'), made.with_name(f'{TEMP}-2{made.suffix}')
    listed.write_bytes('\n'.join([*lines, '']).encode('utf-8', 'replace'))
    encode.run_ffmpeg([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-i', made, '-f', 'ffmetadata', '-i', listed, '-map', '0:a', '-map_metadata', '1',
                       '-map_chapters', '1', '-c', 'copy', *_container(muxer), '-f', muxer, target], cancel=cancel)
    return target


def _escaped(words: str) -> str:
    """(A space after a last backslash: FFmpeg takes one at the end of a line for "the line goes on", also when it is escaped, and the next chapter was lost.)"""
    return ''.join('\\' + letter if letter in '=;#\\\n' else letter for letter in words) + ' ' * words.endswith('\\')
