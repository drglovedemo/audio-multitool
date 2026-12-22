"""BPM & Key on real files: reading through FFmpeg, results, notes, CSV and the command line."""
import sys

import numpy as np
import pytest

from conftest import ffmpeg, snapshot
from core import safety
from core.errors import Cancelled, MediaError, MultitoolError
from core.proc import CancelToken
from tools.analyzer import cli, logic, texts


@pytest.fixture
def library(tmp_path, synth):
    """A small folder of songs with known answers (the user's 'music')."""
    folder = tmp_path / 'Music'
    folder.mkdir()
    synth.write_wav(folder / 'a minor 128.wav', synth.song('A minor', 128, 20))
    wav = synth.write_wav(tmp_path / 'e major 110.wav', synth.song('E major', 110, 20))
    ffmpeg('-i', wav, '-c:a', 'libmp3lame', '-q:a', '2', folder / 'e major 110.mp3')
    return folder


def test_camelot_wheel():
    assert logic.camelot(0, False) == '8B' and logic.camelot(9, True) == '8A'      # C major, A minor
    assert logic.camelot(11, False) == '1B' and logic.camelot(8, True) == '1A'     # B major, G# minor
    assert logic.camelot(4, True) == '9A' and logic.camelot(7, False) == '9B'      # E minor, G major
    codes = {logic.camelot(t, m) for t in range(12) for m in (False, True)}
    assert codes == {f'{n}{letter}' for n in range(1, 13) for letter in 'AB'}
    assert logic.key_name(1, False) == 'Db major' and logic.key_name(1, True) == 'C# minor'
    assert sorted(['10A', '2B', '2A', '1B'], key=logic.camelot_order) == ['1B', '2A', '2B', '10A']


def test_bpm_ranges_halve_or_double():
    assert logic.fold(170, 70, 140) == 85 and logic.fold(60, 70, 140) == 120 and logic.fold(100, 70, 140) == 100
    assert logic.fold(130, 90, 120) == 130        # 65 and 130 both outside: left as found
    result = logic.Result(path=safety.Path('x.mp3'), bpm=170.0, bpm_alternative=85.0, beat_strength=0.8)
    shown = logic.in_range(result, '70–140')
    assert shown.bpm == 85.0 and shown.bpm_alternative is None and shown.bpm_sure
    assert result.bpm == 170.0                     # the analysis itself is kept
    assert logic.in_range(result, logic.AUTOMATIC) is result
    assert logic.bpm_text(128.0) == '128' and logic.bpm_text(127.53) == '127.5'


def test_analyze_files(library):
    before = snapshot(library)
    files, skipped = logic.collect([library])
    assert [f.name for f in files] == ['a minor 128.wav', 'e major 110.mp3'] and not skipped
    seen = []
    outcomes = logic.analyze_many(files, on_result=lambda i, o: seen.append(i))
    first, second = outcomes
    assert (first.bpm, first.key, first.camelot) == (128.0, 'A minor', '8A')
    assert (second.bpm, second.key, second.camelot) == (110.0, 'E major', '12B')
    assert first.key_sure and first.status() == 'Done'
    assert sorted(seen) == [0, 1]
    assert snapshot(library) == before             # songs are only read


def test_unreadable_files_are_explained(tmp_path, synth, fixture_dir):
    silent = synth.write_wav(tmp_path / 'silent.wav', np.zeros(synth.RATE * 6, np.float32))
    short = synth.write_wav(tmp_path / 'short.wav', synth.song('A minor', 120, 2))
    good = synth.write_wav(tmp_path / 'good.wav', synth.song('A minor', 120, 10))
    outcomes = logic.analyze_many([silent, short, fixture_dir / 'red.jpg', tmp_path / 'gone.mp3', good])
    assert 'silent' in str(outcomes[0])
    assert 'Too short' in str(outcomes[1])
    assert 'no audio' in str(outcomes[2])
    assert 'Not found' in str(outcomes[3])
    assert all(isinstance(o, MediaError) for o in outcomes[:4])
    assert isinstance(outcomes[4], logic.Result)    # one bad file doesn't stop the others


@pytest.mark.parametrize('name, codec', [('opposite.wav', ['-c:a', 'pcm_s16le']),
                                         ('opposite.mp3', ['-c:a', 'libmp3lame', '-b:a', '128k'])])
def test_opposite_phase_stereo_is_not_silent(tmp_path, synth, name, codec):
    """BPM-4: left and right that cancel each other out in mono; the left side alone has the song."""
    mono = synth.write_wav(tmp_path / 'mono.wav', synth.song('A minor', 128, 12))
    ffmpeg('-i', mono, '-af', 'pan=stereo|c0=c0|c1=-1*c0', *codec, tmp_path / name)
    result = logic.analyze(tmp_path / name)
    assert (result.bpm, result.key) == (128.0, 'A minor')


def test_notes_say_when_unsure(tmp_path):
    result = logic.Result(path=tmp_path / 'x.mp3', bpm=140.0, bpm_alternative=70.0, beat_strength=0.6,
                          key='G minor', camelot='6A', key_alternative='Bb major', key_score=0.7, key_margin=0.01)
    assert result.notes() == ['Could also be 70 BPM', 'Key unsure, could also be Bb major']
    assert logic.Result(path=tmp_path / 'x', bpm=None).notes() == ['No steady beat found', 'No clear key']
    weak = logic.Result(path=tmp_path / 'x', bpm=99.0, beat_strength=0.15, key='C major', key_score=0.8,
                        key_margin=0.2, partial=True)
    assert weak.notes() == ['Weak beat: BPM may be off', 'Only the first 10 minutes were analyzed']


def test_a_changing_tempo_is_noted_and_not_sure(tmp_path):
    result = logic.Result(path=tmp_path / 'x', bpm=124.0, bpm_slowest=118.0, bpm_fastest=130.2, beat_strength=0.9,
                          key='C major', key_score=0.8, key_margin=0.2)
    assert result.notes() == ['Tempo changes (118–130.2 BPM)'] and not result.bpm_sure
    assert logic.in_range(result, '60–120').notes() == ['Tempo changes (59–65.1 BPM)']


def test_long_files_are_cut(tmp_path, synth, monkeypatch):
    monkeypatch.setattr(logic, 'MAX_SECONDS', 6)
    path = synth.write_wav(tmp_path / 'long.wav', synth.song('A minor', 128, 10))
    result = logic.analyze(path)
    assert result.partial and result.seconds == pytest.approx(6, abs=0.1)


def test_a_long_mix_is_heard_at_several_places(tmp_path, synth, monkeypatch):
    """BPM-5: the start of this 'mix' is slower than the rest; the places spread over it find what most of it is."""
    monkeypatch.setattr(logic, 'MAX_SECONDS', 40)
    monkeypatch.setattr(logic, 'PLACES', 5)
    monkeypatch.setattr(logic, 'PLACE_SECONDS', 8)
    mix = np.concatenate([synth.song('E major', 120, 42), synth.song('A minor', 128, 128)])
    path = synth.write_wav(tmp_path / 'mix.wav', mix)
    result = logic.analyze(path)
    assert (result.bpm, result.key, result.places, result.partial) == (128.0, 'A minor', 5, True)
    assert (result.bpm_slowest, result.bpm_fastest) == pytest.approx((120, 128), abs=0.2) and result.seconds == 40
    assert result.notes()[-1] == 'Long file: one minute at each of 5 places was analyzed'
    samples, places = logic.decode(path)
    assert len(samples) == 40 * synth.RATE and places == 5        # never more in memory than a long file's start was

    monkeypatch.setattr(logic, 'song_length', lambda path, cancel=None: 0.0)      # its length is unknown: the start, as before
    result = logic.analyze(path)
    assert (result.bpm, result.places, result.partial) == (120.0, 0, True)
    monkeypatch.setattr(logic, 'song_length', lambda path, cancel=None: 9000.0)   # shorter than it says: the start, too
    assert logic.analyze(path).places == 0


def test_the_length_of_a_file_is_known_before_it_is_read(library, fixture_dir, monkeypatch):
    asked = []
    monkeypatch.setattr(logic.media, 'probe', lambda path, **_: asked.append(path) or {'format': {'duration': '7'}})
    assert logic.song_length(library / 'e major 110.mp3') == pytest.approx(20, abs=0.2) and not asked     # every song: fast
    assert logic.song_length(fixture_dir / 'red.jpg') == 7 and len(asked) == 1


def test_cancel(tmp_path, synth):
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):
        logic.analyze(synth.write_wav(tmp_path / 'a.wav', synth.song('A minor', 128, 8)), cancel=token)


def test_missing_numpy_is_explained(monkeypatch):
    monkeypatch.setitem(sys.modules, 'numpy', None)          # as if numpy were not installed
    monkeypatch.delitem(sys.modules, 'tools.analyzer.dsp')
    with pytest.raises(MultitoolError, match='numpy'):
        logic.check_ready()


def test_csv_and_copy(library, guard):
    results = [r for r in logic.analyze_many(logic.collect([library])[0])]
    first = logic.save_csv(results, guard)
    second = logic.save_csv(results, guard)
    assert first.parent == guard.root / safety.REPORTS and first != second    # never overwritten
    data = first.read_bytes()
    assert data.startswith(b'\xef\xbb\xbf')        # BOM: Excel reads accents correctly
    lines = data.decode('utf-8-sig').splitlines()
    assert lines[0] == 'File,BPM,Key,Camelot,Notes,Folder'
    assert lines[1].startswith('a minor 128.wav,128,A minor,8A,')
    assert guard.is_own(first)
    text = logic.as_text(results).splitlines()
    assert text[0].split('\t') == list(texts.CSV_HEADER) and text[2].split('\t')[:4] == ['e major 110.mp3', '110', 'E major', '12B']


def test_command_line(library, capsys, guard):
    assert cli.main([str(library), '--range', '60-120', '--csv']) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].split('\t')[:4] == ['64', 'A minor', '8A', 'a minor 128.wav']
    assert out[1].split('\t')[:4] == ['110', 'E major', '12B', 'e major 110.mp3']
    assert out[2].startswith('saved: ') and (guard.root / safety.REPORTS).is_dir()
