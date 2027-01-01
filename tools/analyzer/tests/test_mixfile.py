"""The DJ set as one file (mixfile.py): as long as planned, the player's own sound, songs at their times, all or nothing."""
from __future__ import annotations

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
