"""dj-sets.json and dj-songs.json as older versions of the app wrote them (made with the code of V8.27.0, V8.44.0 and V9.0.1)."""
import json
from pathlib import Path

import pytest

from tools.analyzer import memory, setlist, setstore
from tools.analyzer.live import chain

A, B, C, FOLDER = (str(Path(one)) for one in ('/music/a.mp3', '/music/b.mp3', '/music/c.mp3', '/sets/Friday'))      # (as this system writes them)


def file_of(version: str) -> dict:
    """Three songs: the first goes into the second in a chosen way (from V8.44.0), the second counts double, the third is put aside."""
    def song(path, bpm, camelot, **more):
        found = {'bpm': bpm, 'beat_strength': 0.5, 'key': 'A minor', 'camelot': camelot, 'key_score': 0.8, 'energy': 6.5}
        if version == 'V9.0.1':
            found['energy_version'] = 2
        return {'path': path, 'found': found, 'title': Path(path).stem, 'artist': 'X', 'seconds': 200.0, **more}
    into = {'V8.27.0': {}, 'V8.44.0': {'into': ['blend', B]}, 'V9.0.1': {'into': ['blend', B, 32]}}[version]
    songs = [song(A, 120.0, '8A', **into), song(B, 62.0, '9A', decided=True, pinned=True, times=2)]
    saved = {'name': 'Friday', 'folder': FOLDER, 'when': '2026-12-20T07:17',
             'songs': [{**one, 'copy': f'{place} - {one["title"]}.mp3'} for place, one in enumerate(songs)]}
    return {'version': 1, **({} if version == 'V8.27.0' else {'name': 'Friday'}), 'songs': songs, 'aside': [song(C, 128.0, '1B')], 'saved': [saved]}


@pytest.mark.parametrize('version, into, energy', [('V8.27.0', setlist.NOT_CHOSEN, None), ('V8.44.0', ('blend', B, 0), None),
                                                   ('V9.0.1', ('blend', B, 32), 6.5)])
def test_a_set_of_an_older_version_is_all_there(tmp_path, version, into, energy):
    path = tmp_path / 'sets.json'
    path.write_text(json.dumps(file_of(version)), 'utf-8')
    for _ in range(2):                                          # as it was written, and after this version saved it
        store = setstore.Store(path)
        (a, b), (c,) = store.current()
        assert [str(one.path) for one in (a, b, c)] == [A, B, C]
        assert (a.into, a.energy, a.title, a.seconds) == (into, energy, 'a', 200.0)
        assert (b.result.bpm, b.decided, b.pinned, b.into) == (124.0, True, True, setlist.NOT_CHOSEN)
        assert store.whole and store.was_whole(Path(FOLDER)) and store.name == ('' if version == 'V8.27.0' else 'Friday')
        assert store.saved()[0][0] == 'Friday' and store.saved()[0][3] == 2
        store.keep([a, b], [c], store.name, store.whole)
        store.save()
    assert not list(tmp_path.glob('*broken*'))


def test_saved_sets_of_an_older_version_open(tmp_path):
    path = tmp_path / 'sets.json'
    data = file_of('V8.44.0')
    path.write_text(json.dumps(data), 'utf-8')
    songs = setstore.Store(path).open(Path(FOLDER))
    assert [one.title for one in songs] == ['a', 'b'] and songs[0].into == ('blend', B, 0)


def test_a_preset_that_is_gone_lets_the_app_choose_and_keeps_the_song(tmp_path):
    path, data = tmp_path / 'sets.json', file_of('V9.0.1')
    data['songs'][0]['into'] = ['swirl', B, 16]
    path.write_text(json.dumps(data), 'utf-8')
    a, b = setstore.Store(path).current()[0]
    assert a.into == setlist.NOT_CHOSEN and (a.title, b.title) == ('a', 'b')


def test_a_set_with_half_a_character_in_a_name_comes_back(tmp_path):
    path, data = tmp_path / 'sets.json', file_of('V9.0.1')
    data['songs'][0]['path'] = '/music/half \ud83d.mp3'
    path.write_bytes(json.dumps(data, ensure_ascii=False).encode('utf-8', 'surrogatepass'))     # as every version before wrote it
    store = setstore.Store(path)
    store.keep(*store.current(), 'Friday \ud83d')
    store.save()
    again = setstore.Store(path)
    assert again.name == 'Friday \ud83d' and again.current()[0][0].path == Path('/music/half \ud83d.mp3')


@pytest.mark.parametrize('stored', [{'version': chain.VERSION - 1, 'songs': {'x': {}}}, {'version': chain.VERSION, 'songs': {'x': {'stamp': 5}}},
                                    {'version': chain.VERSION, 'songs': {'x': 5}}, {'version': chain.VERSION, 'songs': []}, []])
def test_what_was_heard_by_an_older_version_is_heard_again(tmp_path, stored):
    song, path = tmp_path / 'a.mp3', tmp_path / 'songs.json'
    song.write_bytes(b'x')
    if isinstance(stored, dict) and isinstance(stored['songs'], dict):
        stored = {**stored, 'songs': {str(song): next(iter(stored['songs'].values()))}}
    path.write_text(json.dumps(stored), 'utf-8')
    assert memory.stamp(song) and chain.Ears(path).find(song, 120.0) is None
