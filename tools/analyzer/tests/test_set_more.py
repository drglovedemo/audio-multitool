"""More of the DJ set (v.8.27.0): sets that are remembered, energy and what the set does with it, one change to listen to."""
from __future__ import annotations

import json
import random
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from core.errors import MultitoolError
from tools.analyzer import dsp, logic, memory, setlist, setorder, setstore, transition


def song(name='a', bpm=120.0, code='8A', energy=None, path=None, **more):
    path = Path(path or f'{name}.mp3')
    return setlist.song(path, logic.Result(path, bpm=bpm, camelot=code, key='A minor', beat_strength=0.9, key_score=0.9, key_margin=0.9,
                                           energy=energy), title=name, **more)


# ----- remembered -----

def same(one, other):
    return replace(one, id=0) == replace(other, id=0)


def test_the_set_is_there_again_after_a_restart(tmp_path):
    songs = [song('Ñandú', times=2, decided=True, seconds=200.5, artist='X'), song('b', pinned=True, energy=6.5)]
    aside = [song('c', bpm=None, why='failed')]
    store = setstore.Store(tmp_path / 'sets.json')
    assert store.current() == ((), ()) and store.keep(songs, aside) and not store.keep(songs, aside)
    store.save()
    again = setstore.Store(tmp_path / 'sets.json').current()
    assert all(map(same, again[0], songs)) and all(map(same, again[1], aside))
    assert len({one.id for one in (*again[0], *again[1], *songs, *aside)}) == 6


def test_a_saved_set_opens_from_the_originals_or_from_its_copies(tmp_path):
    folder, music = tmp_path / 'Set', tmp_path / 'Music'
    folder.mkdir()
    music.mkdir()
    songs, files = [], []
    for name in 'ab':
        (music / f'{name}.mp3').write_bytes(b'x')
        (folder / f'0 - {name}.mp3').write_bytes(b'x')
        songs.append(song(name, path=music / f'{name}.mp3'))
        files.append((songs[-1], folder / f'0 - {name}.mp3'))
    store = setstore.Store(tmp_path / 'sets.json')
    store.add('Set', folder, files)
    store.save()
    (music / 'b.mp3').unlink()
    store = setstore.Store(tmp_path / 'sets.json')
    [(name, _when, where, count)] = store.saved()
    assert (name, where, count) == ('Set', folder, 2)
    assert [one.path for one in store.open(folder)] == [music / 'a.mp3', folder / '0 - b.mp3']
    store.forget(folder)
    assert store.saved() == [] and store.open(folder) == ()


@pytest.mark.parametrize('data', [b'', b'{', b'[]', b'{"version": 9}', b'{"version": 1, "saved": 5}', b'\xff\xfe\x00'])
def test_a_damaged_file_is_set_aside(tmp_path, data):
    path = tmp_path / 'sets.json'
    path.write_bytes(data)
    store = setstore.Store(path)
    assert store.current() == ((), ()) and store.saved() == []
    assert [p.read_bytes() for p in tmp_path.glob('dj-sets.broken-*')] == [data]


@pytest.mark.parametrize('record', [None, 5, {}, {'path': 5, 'found': {}}, {'path': 'a', 'found': {'bpm': 'x'}}, {'path': 'a', 'found': {'odd': 1}}])
def test_a_damaged_song_is_left_out(tmp_path, record):
    path = tmp_path / 'sets.json'
    good = setstore._record(song('good'))
    path.write_bytes(json.dumps({'version': 1, 'songs': [record, good], 'aside': None, 'saved': [record]}).encode())
    store = setstore.Store(path)
    assert [one.title for one in store.current()[0]] == ['good'] and store.saved() == []


def test_a_copys_name_never_leads_out_of_the_folder(tmp_path):
    record = {**setstore._record(song('a', path=tmp_path / 'gone.mp3')), 'copy': '../outside.mp3'}
    (tmp_path / 'outside.mp3').write_bytes(b'x')
    (tmp_path / 'Set').mkdir()
    assert setstore._song(record, tmp_path / 'Set').path == tmp_path / 'gone.mp3'


# ----- energy -----

def test_energy_tells_calm_from_full(synth):
    calm = synth.chords([('A', True), ('D', True)] * 4, 2.0) * 0.12
    middle = synth.song('A minor', 100, 16) * 0.35
    full = np.clip(synth.drums(140, 16, 'rock') * 0.9 + synth.song('A minor', 140, 16) * 0.8, -1, 1)
    calm, middle, full = (dsp.estimate_energy(part.astype(np.float32)) for part in (calm, middle, full))
    assert 1 <= calm < middle < full <= 10 and full - calm > 3
    assert dsp.estimate_energy(np.zeros(dsp.RATE * 5, np.float32)) == 1 and dsp.estimate_energy(np.zeros(10, np.float32)) == 1


def test_songs_known_from_before_get_only_their_energy(tmp_path, isolated_settings, synth, monkeypatch):
    path = synth.write_wav(tmp_path / 'a.wav', synth.song('A minor', 120, 8))
    store = memory.Remembered()
    store.add(logic.Result(path, bpm=99.0, camelot='1A', key='Ab minor'), memory.stamp(path))      # (not what an analysis would find)
    store.save()
    energy = memory.fill_energy([path, tmp_path / 'gone.wav'])
    assert set(energy) == {path}
    known = memory.Remembered().find(path)
    assert (known.bpm, known.camelot, known.energy) == (99.0, '1A', energy[path])
    monkeypatch.setattr(logic, 'energy_of', None)
    assert memory.fill_energy([path]) == energy                         # remembered


def crate(count=40, seed=2):
    dice = random.Random(seed)
    return [song(f'{n:02}', dice.randint(118, 130), f'{dice.randint(1, 12)}A', energy=dice.randint(20, 95) / 10) for n in range(count)]


def test_the_shapes_of_a_set():
    songs = crate()
    def energies(shape):
        order = setlist.propose(songs, shape)
        assert sorted(order) == list(range(len(songs)))
        values = [songs[n].energy for n in order]
        return [sum(values[n:n + 10]) / 10 for n in range(0, 40, 10)], setorder.count([songs[n].result for n in order])
    rising, fits = energies(setorder.RISING)
    assert rising == sorted(rising) and rising[-1] - rising[0] > 2
    assert fits[setorder.GOOD] > 25                                     # the keys still matter
    peak, _ = energies(setorder.PEAK)
    assert max(peak) == peak[2] and peak[3] < peak[2] and peak[0] < peak[1]


def test_without_energies_the_shapes_are_slow_to_fast():
    songs = [replace(one, found=replace(one.found, energy=None)) for one in crate(20)]
    assert setlist.propose(songs, setorder.PEAK) == setlist.propose(songs)


# ----- one change to listen to -----

def test_the_beats_fall_together(synth):
    rate = 44100
    drums = np.repeat(np.interp(np.arange(20 * rate) * synth.RATE / rate, np.arange(20 * synth.RATE), synth.drums(120, 20))[:, None], 2, axis=1).astype(np.float32)
    late = np.concatenate([np.zeros((round(0.2 * rate), 2), np.float32), drums])       # the beat comes 0.2 s later
    shift = transition.beat_shift(drums[:8 * rate], late[:11 * rate], rate, 120) / rate
    assert min(abs((shift - 0.2) % 0.5), abs((0.2 - shift) % 0.5)) < 0.02               # a whole number of beats (0.5 s) more is right too


@pytest.fixture
def pair(tmp_path, synth):
    def make(first, second, seconds=30):
        made = []
        for name, bpm in (('one', first), ('two', second)):
            path = synth.write_wav(tmp_path / f'{name}.wav', np.concatenate([np.zeros(synth.RATE), synth.song('A minor', bpm, seconds), np.zeros(2 * synth.RATE)]))
            made.append(song(name, bpm, path=path))
        return made
    return make


@pytest.mark.parametrize('first, second, matched', [(120, 124, True), (124, 62, True), (90, 130, False)])
def test_a_change_to_listen_to(pair, first, second, matched):
    clip = transition.make(*pair(float(first), float(second)), rate=44100)
    sound = np.frombuffer(clip.samples, '<f4').reshape(-1, 2)
    assert clip.matched is matched and abs(clip.seconds - (2 * transition.ALONE_S + transition.TOGETHER_S)) < 0.1
    assert len(sound) == round(clip.seconds * 44100) and np.abs(sound).max() <= 1
    quarter = np.sqrt((sound[:len(sound) // 40 * 40].reshape(40, -1) ** 2).mean(axis=1))
    assert (quarter[1:-1] > 0.01).all()                                 # no hole: the silence at both ends was skipped


def test_songs_that_are_too_short_or_gone(pair, tmp_path):
    one, two = pair(120.0, 120.0, seconds=1)
    with pytest.raises(MultitoolError):
        transition.make(one, two)
    with pytest.raises(MultitoolError):
        transition.make(replace(one, path=tmp_path / 'gone.wav'), two)


# ----- found by a review before v.8.27.0 -----

def test_a_file_that_is_held_for_a_moment_is_not_a_damaged_one(tmp_path, monkeypatch):
    path = tmp_path / 'sets.json'
    store = setstore.Store(path)
    store.keep([song('a')], [])
    store.save()
    before = path.read_bytes()

    def held(self):
        raise PermissionError(13, 'in use')
    monkeypatch.setattr(Path, 'read_bytes', held)
    store = setstore.Store(path)
    monkeypatch.undo()
    assert store.current() == ((), ())
    store.keep([song('b')], [])
    with pytest.raises(OSError):
        store.save()                                                    # never over sets that could not be read
    assert path.read_bytes() == before and not list(tmp_path.glob('dj-sets.broken-*'))


def test_a_set_opens_exactly_as_it_was_also_with_songs_placed_by_hand():
    new = setlist.SetList()
    new.put([song('a'), song('no beat', bpm=None), song('b')])
    assert [one.name for one in new.songs] == ['a', 'no beat', 'b'] and not new.aside and new.last_change == 'new'


def test_finding_energy_keeps_what_an_analysis_remembered_meanwhile(tmp_path, isolated_settings, synth, monkeypatch):
    old, new = (synth.write_wav(tmp_path / f'{name}.wav', synth.song('A minor', 120, 6)) for name in ('old', 'new'))
    store = memory.Remembered()
    store.add(logic.Result(old, bpm=99.0), memory.stamp(old))
    store.save()

    def meanwhile(path, cancel=None):
        store = memory.Remembered()
        store.add(logic.Result(new, bpm=140.0), memory.stamp(new))
        store.save()
        return 5.0
    monkeypatch.setattr(logic, 'energy_of', meanwhile)
    assert memory.fill_energy([old]) == {old: 5.0}
    store = memory.Remembered()
    assert store.find(new).bpm == 140 and (store.find(old).bpm, store.find(old).energy) == (99, 5)
