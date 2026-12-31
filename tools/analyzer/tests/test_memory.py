"""PRODUCT-10: the results of songs analyzed before are remembered on disk (bpm-key-results.json)."""
import json
import os

import pytest

from core.errors import Cancelled
from core.proc import CancelToken
from tools.analyzer import logic, memory


@pytest.fixture
def songs(tmp_path):
    made = [tmp_path / f'{name}.mp3' for name in ('a', 'b', 'ñ é')]
    for path in made:
        path.write_bytes(b'music ' + path.name.encode())
    return made


@pytest.fixture
def analyzed(monkeypatch):
    """The names of the songs really analyzed; b.mp3 cannot be read."""
    names = []

    def analyze(path, *, cancel=None):
        names.append(path.name)
        analyze.calls += 1
        if path.name == 'b.mp3':
            raise logic.MediaError('broken')
        return logic.Result(path, bpm=120.0 + analyze.calls, bpm_slowest=118.0, bpm_fastest=124.5, beat_strength=0.7,
                            key='A minor', camelot='8A', key_score=0.8, key_margin=0.1, seconds=200.5, partial=True, places=10)

    analyze.calls = 0
    monkeypatch.setattr(logic, 'analyze', analyze)
    monkeypatch.setattr(logic, 'check_ready', lambda: None)
    return names


def run(paths, **options):
    known, new = {}, {}
    counts = memory.analyze_many(paths, on_known=known.update, on_result=new.__setitem__, **options)
    return counts, known, new


def test_known_songs_are_not_analyzed_again(songs, analyzed):
    counts, known, first = run(songs)
    assert counts == (2, 0) and not known and sorted(first) == [0, 1, 2]
    analyzed.clear()
    counts, known, new = run(songs)
    assert counts == (0, 2) and analyzed == ['b.mp3']           # a song that failed is tried again
    assert known == {0: first[0], 2: first[2]}                  # every value of the result, and its path
    analyzed.clear()
    assert run(songs, again=True)[0] == (2, 0) and len(analyzed) == 3
    assert run(songs)[1][0].bpm != first[0].bpm                 # and the newer result is the one remembered


def test_a_changed_file_is_analyzed_again(songs, analyzed):
    run(songs)
    analyzed.clear()
    before = os.stat(songs[0])
    os.utime(songs[0], ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
    songs[2].write_bytes(b'something longer than before')
    os.utime(songs[2], ns=(before.st_atime_ns, before.st_mtime_ns))
    assert run(songs)[0] == (2, 0)
    songs[0].unlink()
    assert memory.Remembered().find(songs[0]) is None


def test_a_file_that_changed_while_it_was_read_is_not_known(songs, analyzed, monkeypatch):
    real = logic.analyze

    def analyze(path, *, cancel=None):
        result = real(path)
        path.write_bytes(b'saved by another program meanwhile')
        return result

    monkeypatch.setattr(logic, 'analyze', analyze)
    run(songs[:1])
    assert memory.Remembered().find(songs[0]) is None


def test_another_analysis_version_forgets_everything(songs, analyzed, monkeypatch):
    run(songs)
    monkeypatch.setattr(memory, 'ANALYSIS_VERSION', memory.ANALYSIS_VERSION + 1)
    assert run(songs)[0] == (2, 0)


@pytest.mark.parametrize('damage', [b'', b'{"version": 1, "songs"', b'[]', b'{"version": 1, "songs": []}', b'\xff\xfe\x00'])
def test_a_damaged_store_is_ignored(songs, analyzed, damage):
    memory.file_path().parent.mkdir(parents=True, exist_ok=True)
    memory.file_path().write_bytes(damage)
    assert run(songs)[0] == (2, 0)
    assert run(songs)[0] == (0, 2)                              # and replaced by a good one


@pytest.mark.parametrize('values', [None, {'bpm': 'fast'}, {'key': 8}, {'partial': 1}, {'bpm': True}, {'other': 1}])
def test_a_damaged_song_is_ignored(songs, analyzed, values):
    run(songs)
    stored = json.loads(memory.file_path().read_bytes())
    for song in stored['songs'].values():
        song[2] = values
    memory.file_path().write_bytes(json.dumps(stored).encode())
    assert run(songs)[0] == (2, 0)


def test_the_store_is_bounded_and_the_oldest_go_first(songs, analyzed, monkeypatch):
    monkeypatch.setattr(memory, 'MAX_SONGS', 1)
    run(songs[:1])
    run(songs[2:])
    store = memory.Remembered()
    assert len(store) == 1 and store.find(songs[0]) is None and store.find(songs[2])


def test_finished_songs_are_remembered_when_the_rest_is_cancelled(songs, analyzed, monkeypatch):
    monkeypatch.setattr(logic.parallel, 'file_workers', lambda: 1)
    token = CancelToken()
    memory.analyze_many([songs[0], songs[2]], cancel=token, on_result=lambda index, outcome: token.cancel())
    assert analyzed == ['a.mp3'] and memory.Remembered().find(songs[0]) and not memory.Remembered().find(songs[2])
    with pytest.raises(Cancelled):
        token.check()


def test_a_store_that_cannot_be_written_is_told_and_the_results_still_come(songs, analyzed, monkeypatch):
    def refuse(*_):
        raise PermissionError('no access')
    monkeypatch.setattr(memory.os, 'replace', refuse)
    problems = []
    assert memory.analyze_many(songs, on_problem=problems.append) == (2, 0)
    assert [str(problem) for problem in problems] == ['no access']


def test_an_energy_from_an_older_version_is_found_again_and_the_rest_stays(songs, analyzed, monkeypatch):
    path = songs[0]
    store = memory.Remembered()
    store.add(logic.Result(path, bpm=120.0, camelot='8A', key='A minor', energy=8.0), memory.stamp(path))
    store.save()
    assert memory.Remembered().find(path).energy == 8.0
    stored = json.loads(memory.file_path().read_bytes())
    for song in stored['songs'].values():
        del song[2]['energy_version']                           # as every version before v.9.0.0 wrote it
    memory.file_path().write_bytes(json.dumps(stored).encode())
    known = memory.Remembered().find(path)
    assert (known.bpm, known.camelot, known.energy) == (120.0, '8A', None)
    monkeypatch.setattr(logic, 'energy_of', lambda path, cancel=None: 6.5)
    assert memory.fill_energy([path]) == {path: 6.5}
    monkeypatch.setattr(logic, 'energy_of', None)
    assert memory.fill_energy([path]) == {path: 6.5}            # remembered with its version
    assert memory.Remembered().find(path).bpm == 120.0 and not analyzed
    monkeypatch.setattr(memory, 'ENERGY_VERSION', memory.ENERGY_VERSION + 1)
    assert memory.Remembered().find(path).energy is None


def test_a_result_is_the_same_after_it_was_stored(tmp_path):
    for result in (logic.Result(tmp_path / 'a.mp3', bpm=120.0, energy=7.5, partial=True), logic.Result(tmp_path / 'b.mp3')):
        values = memory.to_stored(result)
        before = dict(values)
        assert memory.from_stored(result.path, values) == result and values == before
