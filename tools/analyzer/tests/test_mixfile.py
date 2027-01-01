"""The DJ set as one file (mixfile.py): as long as planned, the player's own sound, songs at their times, all or nothing."""
from __future__ import annotations

import os
import sys
import threading
from dataclasses import replace

import numpy as np
import pytest

from core import encode, media, proc, safety, tags
from core.errors import Cancelled, MultitoolError
from core.safety import OutputGuard
from tools.analyzer import dsp, logic, mixfile, setlist, texts
from tools.analyzer.live import heard, mixer, plan
from tools.analyzer.live.knobs import CUT, FADE, LAYERS, How
from tools.analyzer.tests import live_sounds as sounds
from tools.analyzer.tests.conftest import write_wav

HOWS = [How(), How(LAYERS, 8)]


@pytest.fixture
def guard(tmp_path):
    return OutputGuard(tmp_path / 'Output')


@pytest.fixture
def songs(tmp_path):
    """Three real files; the last two have another speed than the first."""
    folder, made = tmp_path / 'My music', []
    folder.mkdir()
    for n, (bpm, title) in enumerate(((120, 'Uno; dos = #3'), (124, 'Ñandú'), (122, 'Back\\slash')), 1):
        path = folder / f'{n}.wav'
        write_wav(path, sounds.SONGS[str(sounds.song(f'mixfile-{n}', bpm, bars=10, lead=0.3 * n, tail=0.5, seed=n))][:, 0], dsp.RATE)
        found = logic.Result(path, bpm=float(bpm), camelot='8A', key='A minor', beat_strength=0.9, key_score=0.9, key_margin=0.9)
        made.append(setlist.song(path, found, title=title, artist='Somebody' if n != 2 else '', seconds=21.0))
    return made


def decoded(path, rate):
    out = proc.run([proc.exe('ffmpeg'), '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(rate), '-'], text=False).stdout
    return np.frombuffer(out, '<f4').reshape(-1, 2)


def leftovers(guard):
    folder = guard.root / safety.DJ_SETS
    return sorted(path.name for path in folder.iterdir()) if folder.exists() else []


def test_it_is_what_the_player_plays_and_as_long_as_planned(guard, songs):
    before = [safety.file_sha256(song.path) for song in songs]
    seen = []
    made = mixfile.make(songs, HOWS, 'Friday', 'WAV / PCM', guard, progress=lambda share, name: seen.append(share))
    assert made.folder == guard.root / safety.DJ_SETS / 'Friday'
    assert leftovers(guard) == ['Friday'] and sorted(path.name for path in made.folder.iterdir()) == ['Friday.wav', f'{texts.SETSAVE_TRACK_LIST}.txt']
    heards = [heard.listen(song.path) for song in songs]
    mixes = mixfile.plans(heards, songs, HOWS)
    got = decoded(made.path, mixfile.RATE)
    assert made.seconds == pytest.approx(mixfile.lasts(heards, mixes), abs=0.3) and len(got) / mixfile.RATE == pytest.approx(made.seconds, abs=0.001)
    # (these songs are so short that the second is still on its way back to its own speed when the third comes in: a tenth of a second)
    # the times: where the change into each song begins
    first = mixes[0].out_at - heards[0].begins
    second = first + mixfile._between(mixes[0], mixes[0].in_at, mixes[1].out_at)
    assert made.starts == pytest.approx((0.0, first, second), abs=0.15)
    # the sound: the stream of the set's player, but for the dither
    stream = mixer.MixStream(mixer.Song(1, songs[0].path, plan.trim_db(heards[0])), heards[0].begins, mixfile.RATE).start()
    parts, given = [], 0
    while not stream.finished:
        if not stream.mixing and stream.now[0] != given:
            given = stream.now[0]
            if given < 3:
                stream.set_next(mixer.Song(given + 1, songs[given].path, plan.trim_db(heards[given])), mixes[given - 1])
        if stream.fed():
            parts.append(np.frombuffer(stream.read(8192), '<f4'))
    stream.stop()
    wanted = np.concatenate(parts).reshape(-1, 2)
    assert len(wanted) == len(got)
    apart = float(np.abs(wanted - got).max())
    assert apart < 3 / 32768
    assert seen == sorted(seen) and seen[-1] == 1.0
    assert [safety.file_sha256(song.path) for song in songs] == before
    assert guard.is_own(made.path) and guard.unchanged_since_recorded(made.path)


@pytest.mark.parametrize('kind', mixfile.kinds())
def test_every_kind_opens(guard, songs, kind):
    if kind not in encode.Engine().discover().presets():
        pytest.skip('this FFmpeg cannot make it')
    made = mixfile.make(songs[:2], [How(CUT)], 'Kinds', kind, guard, small=True)
    info = media.probe(made.path, chapters=True)
    assert float(info['format']['duration']) == pytest.approx(made.seconds, abs=0.1) and len(media.audio_streams(info)) == 1
    assert tags.read_tags(made.path).fields['title'] == 'Kinds'
    if encode.PRESETS[kind][1] in (*encode.CHAPTER_MUXERS, *mixfile.IN_TAGS):
        chapters = info['chapters']
        assert [one['tags']['title'] for one in chapters] == ['Somebody - Uno; dos = #3', 'Ñandú']
        assert [float(one['start_time']) for one in chapters] == pytest.approx(made.starts, abs=0.03)
        assert float(chapters[-1]['end_time']) == pytest.approx(made.seconds, abs=0.1)


def test_the_list_of_songs(songs):
    assert mixfile.times(songs, (0.0, 61.9, 754.0), 800.0) == '0:00 Somebody - Uno; dos = #3\n1:01 Ñandú\n12:34 Somebody - Back\\slash\n'
    assert mixfile.times(songs, (0.0, 61.9, 3754.0), 3900.0).splitlines()[1:] == ['0:01:01 Ñandú', '1:02:34 Somebody - Back\\slash']


def test_nothing_is_overwritten_and_odd_names_are_fine(guard, songs):
    names = [mixfile.make(songs[:1], [], name, 'FLAC', guard).path for name in ('Set: a/b?', 'Set: a/b?', '  ')]
    assert len({path.parent for path in names}) == 3 and all(path.stem == path.parent.name and path.is_file() for path in names)
    assert tags.read_tags(names[0]).fields['title'] == 'Set: a/b?'


def test_a_song_that_cannot_be_read_is_named_and_nothing_is_made(guard, songs):
    songs[1].path.write_bytes(b'no music at all')
    with pytest.raises(MultitoolError, match='Ñandú'):
        mixfile.make(songs, HOWS, 'Friday', 'FLAC', guard)
    assert leftovers(guard) == []


def test_cancel_leaves_nothing(guard, songs):
    for at in (0.05, 0.4, 0.97):
        token = proc.CancelToken()
        with pytest.raises(Cancelled):
            mixfile.make(songs, HOWS, 'Friday', 'AAC / M4A', guard, cancel=token, progress=lambda share, _name, at=at, token=token: share >= at and token.cancel())
        assert leftovers(guard) == []


def test_a_failure_at_the_end_takes_the_folder_back(guard, songs, monkeypatch):
    real = OutputGuard.finalize

    def full(self, temp, folder, name, **more):
        if name.endswith('.txt'):
            raise MultitoolError('full')
        return real(self, temp, folder, name, **more)
    monkeypatch.setattr(OutputGuard, 'finalize', full)
    with pytest.raises(MultitoolError, match='full'):
        mixfile.make(songs[:2], [How(FADE)], 'Friday', 'FLAC', guard)
    assert leftovers(guard) == []


def test_how_long_a_song_lasts_that_came_in_faster():
    mix = plan.Mix(LAYERS, 100.0, 0.0, 10.0, tempo=1.1, back_from=11.0, back_to=22.0)
    steps = np.linspace(0, 30, 300001)
    assert mixfile._between(mix, 0.0, 30.0) == pytest.approx(np.mean([1 / mix.speed(at) for at in steps[::50]]) * 30, abs=0.01)
    assert mixfile._between(mix, 25.0, 30.0) == 5.0 and mixfile._between(None, 1.0, 3.0) == 2.0


def test_sizes(songs):
    seconds, best = mixfile.estimate(songs, 'MP3')
    assert mixfile.estimate(songs, 'MP3', True)[1] < best < mixfile.estimate(songs, 'WAV / PCM')[1] and seconds > 0
    assert mixfile.kinds()[0] == 'AAC / M4A' and set(mixfile.kinds()) == set(encode.PRESETS)
    assert mixfile.has_sizes('MP3') and not mixfile.has_sizes('FLAC')


# ----- the finished file is looked at before it is published (v.9.1.3) -----

def faked(monkeypatch, left):
    """An FFmpeg that takes all of the sound, says that all is well (0), and leaves the file ``left``."""
    script = 'import shutil, sys; n = sum(len(data) for data in iter(lambda: sys.stdin.buffer.read(65536), b"")); shutil.copyfile(sys.argv[1], sys.argv[2])'
    monkeypatch.setattr(mixfile, '_command', lambda kind, small, rate, title, target: [sys.executable, '-c', script, left, target])


def short_wav(folder, seconds=3.0):
    path = folder / 'short.wav'
    write_wav(path, np.zeros(int(seconds * dsp.RATE), np.float32), dsp.RATE)
    return path


@pytest.mark.parametrize('broken', ('short', 'no sound', 'empty'))
def test_a_file_that_is_not_what_was_made_is_not_published(guard, songs, tmp_path, monkeypatch, broken):
    left = short_wav(tmp_path)
    if broken != 'short':
        left.write_bytes(b'no music at all' * 100 if broken == 'no sound' else b'')
    faked(monkeypatch, left)
    with pytest.raises(MultitoolError) as said:
        mixfile.make(songs[:2], [How(CUT)], 'Friday', 'WAV / PCM', guard)
    assert str(said.value).startswith(texts.MIXFILE_CHECK.split('{')[0]) and ('0:03' in str(said.value)) == (broken == 'short')
    assert leftovers(guard) == []


@pytest.mark.parametrize(('old', 'new', 'reason'), ((('-map_chapters', '1'), ('-map_chapters', '-1', '-map_metadata', '-1'), 'chapters'),
                                                    (('-c', 'copy'), ('-c', 'copy', '-t', '3'), 'short')))
def test_the_step_that_adds_the_chapters_is_looked_at_too(guard, songs, monkeypatch, old, new, reason):
    real = encode.run_ffmpeg

    def other(args, **more):
        args, at = list(args), args.index(old[0])
        args[at:at + 2] = new
        return real(args, **more)
    monkeypatch.setattr(encode, 'run_ffmpeg', other)
    with pytest.raises(MultitoolError) as said:
        mixfile.make(songs[:2], [How(CUT)], 'Friday', 'MP3', guard)
    assert texts.MIXFILE_WRONG[reason].split('{')[0] in str(said.value)
    assert leftovers(guard) == []


def test_a_mix_without_one_of_its_songs_is_not_published(guard, songs, monkeypatch):
    real = mixfile.sound

    def forgetful(songs, heards, mixes, rate, starts, cancel):
        for data in real(songs, heards, mixes, rate, starts, cancel):
            del starts[2:]
            yield data
    monkeypatch.setattr(mixfile, 'sound', forgetful)
    with pytest.raises(MultitoolError, match='2.*3'):
        mixfile.make(songs, HOWS, 'Friday', 'FLAC', guard)
    assert leftovers(guard) == []


def test_every_song_has_its_line(songs):
    """Whatever is in a title: a line break in it would put all later times beside the wrong songs."""
    odd = [setlist.song(song.path, song.result, title=f'a{mark}b', artist=f'c{mark}d') for song, mark in zip(songs, ('\r\n', '\u2028', '\x85\x0b'))]
    assert mixfile.times(odd, (0.0, 5.0, 9.0), 20.0).splitlines() == ['0:00 c d - a b', '0:05 c d - a b', '0:09 c d - a b']


# ----- nothing stays behind -----

def decoders() -> list[str]:
    return [thread.name for thread in threading.enumerate() if thread.name.startswith(('player-decoder', 'set-player'))]


@pytest.fixture
def programs(monkeypatch):
    """Every program that was started for a mix."""
    started, real = [], proc._start

    def start(args, **options):
        started.append(real(args, **options))
        return started[-1]
    monkeypatch.setattr(proc, '_start', start)
    return started


@pytest.mark.parametrize('end', ('made', 'cancelled', 'ffmpeg ends early', 'a song breaks'))
def test_no_thread_and_no_program_stays_behind(guard, songs, monkeypatch, programs, end):
    """The moment it is over, however it ends, and while the error is still being shown: a decoder holds a song open, and Windows lets nobody rename that."""
    token, kept = proc.CancelToken(), None
    if end == 'ffmpeg ends early':
        monkeypatch.setattr(mixfile, '_command', lambda *_args: [sys.executable, '-c', 'import sys; sys.stdin.buffer.read(200000); sys.exit(1)'])
    if end == 'a song breaks':
        real = mixer.MixStream.read

        def breaks(self, size):
            if self.now[0] == 2:
                self.failed.append((2, 'broken'))
            return real(self, size)
        monkeypatch.setattr(mixer.MixStream, 'read', breaks)
    try:
        mixfile.make(songs, HOWS, 'Friday', 'FLAC', guard, cancel=token, progress=lambda share, _name: end == 'cancelled' and share > 0.4 and token.cancel())
    except MultitoolError as error:
        kept = error                                                            # (it holds on to all that was going on)
    assert (kept is None) == (end == 'made') and isinstance(kept, Cancelled) == (end == 'cancelled')
    assert decoders() == []
    assert len(programs) > 3 and [program.args[0] for program in programs if program.poll() is None] == [] and not token._processes
    for song in songs:
        os.rename(song.path, song.path.with_suffix('.moved'))
    assert [path.name for path in guard.root.rglob('.multitool-*') if path.is_dir()] == []


@pytest.mark.parametrize('kind', ['MP3', 'FLAC', 'AAC / M4A'])
def test_a_title_that_ends_in_a_backslash_loses_no_chapter(guard, songs, kind):
    """FFmpeg read the next chapter's first line as part of the title, and the check of the finished file then refused a good mix, every time."""
    songs = [replace(songs[0], title='Slash\\'), replace(songs[1], title='Two\\\\'), songs[2]]
    made = mixfile.make(songs, HOWS, 'Friday\\', kind, guard)
    found = media.probe(made.path, chapters=True)['chapters']
    assert len(found) == 3 and 'Slash\\' in (found[0]['tags'].get('title') or found[0]['tags'].get('TITLE'))


def test_an_aiff_that_gets_too_big_is_refused_before_the_work(guard, songs, monkeypatch):
    monkeypatch.setattr(encode, 'BIGGEST_IFF', 100_000)
    monkeypatch.setattr(proc, 'feed', lambda *_args, **_more: pytest.fail('the mix was begun'))
    with pytest.raises(MultitoolError, match='AIFF'):
        mixfile.make(songs, HOWS, 'Friday', 'AIFF / PCM', guard)
    assert leftovers(guard) == []
