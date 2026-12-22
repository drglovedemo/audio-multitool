"""Playlist files (core/playlist.py, v.8.10.0)."""
from __future__ import annotations

import os
import sys
import unicodedata

import pytest

from core import playlist
from core.errors import MultitoolError
from core.safety import PLAYLISTS, OutputGuard

WINDOWS = sys.platform == 'win32'


@pytest.fixture
def music(tmp_path):
    folder = tmp_path / 'Music'
    for name in ('a.mp3', 'Ünï côdé.flac', '#1 Hit.mp3', 'sub/b.mp3', 'with space.mp3', '100%25.mp3'):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'x')
    return folder


def write(folder, data, name='list.m3u8'):
    path = folder / name
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    return path


def names(found):
    return [path.name for path in found.files]


def test_relative_and_full_paths_notes_and_line_endings(music):
    text = f'\ufeff#EXTM3U\r\n#EXTINF:12,Somebody - A\r\na.mp3\r\n\r\n# a note\r\nsub/b.mp3\r\n  .\\sub\\..\\a.mp3 \r\n{music / "sub" / "b.mp3"}'
    found = playlist.read(write(music, text))
    assert names(found) == ['a.mp3', 'b.mp3', 'a.mp3', 'b.mp3']         # in order, twice when it is there twice
    assert found.files[2] == music / 'a.mp3' and (found.missing, found.web) == (0, 0) and found.notes('x') == []


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-8-sig', 'cp1252', 'utf-16'])
def test_new_and_old_encodings(music, encoding):
    if encoding == 'cp1252' and WINDOWS:
        import ctypes
        if ctypes.windll.kernel32.GetACP() != 1252:
            pytest.skip('this computer has another old letter set')
    assert names(playlist.read(write(music, 'Ünï côdé.flac\n'.encode(encoding), 'old.m3u'))) == ['Ünï côdé.flac']


def test_accents_in_two_parts_percent_signs_and_a_name_with_a_hash(music):
    text = '\n'.join([unicodedata.normalize('NFD', 'Ünï côdé.flac'), 'with%20space.mp3', '100%25.mp3', '#1 Hit.mp3',
                      '#2 Hit.mp3'])
    found = playlist.read(write(music, text))
    assert len(found.files) == 4 and found.missing == 0                 # "#2 Hit" is just a note
    assert found.files[2].name == '100%25.mp3'                          # the name as written comes first


def test_file_addresses(music):
    found = playlist.read(write(music, '\n'.join([(music / 'with space.mp3').as_uri(), (music / 'a.mp3').as_uri().replace(
        'file:///', 'FILE://localhost/'), 'file:///nowhere/x.mp3'])))
    assert names(found) == ['with space.mp3', 'a.mp3'] and found.missing == 1


def test_what_is_missing_is_counted_and_said(music):
    found = playlist.read(write(music, 'gone.mp3\na.mp3\n/no/such.mp3\nsub\nother.m3u8\nhttp://radio.example/live\n'))
    assert (names(found), found.missing, found.web) == (['a.mp3'], 4, 1)    # a folder or another playlist is no song
    assert found.notes('x.m3u8') == ['x.m3u8 (4 songs not found)', 'x.m3u8 (1 web address)']
    assert playlist.read(write(music, '#EXTM3U\n')).notes('x.m3u8') == ['x.m3u8 (no songs in it)']


@pytest.mark.parametrize('line', ['http://a.example/x.mp3', 'HTTPS://a.example/x.mp3', 'rtsp://a.example/x', 'mms://a/x'])
def test_web_addresses_are_never_looked_up(line, monkeypatch, music):
    path = write(music, line)
    monkeypatch.setattr(playlist, '_file', lambda *_args: pytest.fail('looked up'))
    assert playlist.read(path).web == 1


@pytest.mark.skipif(not WINDOWS, reason='network folders written the Windows way')
@pytest.mark.parametrize('line, home', [
    (r'\\nas\music\a.mp3', True), ('//NAS/music/a.mp3', True), (r'\\nas.local\m\a.mp3', True),
    (r'\\192.168.1.5\m\a.mp3', True), ('file://nas/music/a.mp3', True), (r'\\?\UNC\nas\m\a.mp3', True),
    (r'\\evil.example\m\a.mp3', False), ('//evil.example/m/a.mp3', False), (r'\\8.8.8.8\m\a.mp3', False),
    (r'\\evil@80\m\a.mp3', False), ('file://evil.example/m/a.mp3', False), (r'\\?\UNC\evil.example\m\a.mp3', False),
    (r'\\.\pipe\x', False), (r'\/evil.example\m\a.mp3', False), ('file:////evil.example/m/a.mp3', False),
    ('%5C%5Cevil.example/m/a.mp3', False)])
def test_a_server_outside_the_home_network_is_never_asked(line, home, monkeypatch, music):
    path = write(music, line)
    asked = []
    monkeypatch.setattr(playlist.Path, 'is_file', lambda self: asked.append(str(self)) or False)
    playlist.read(path)
    assert any(a.startswith('\\\\') for a in asked) is home, asked


def test_what_is_not_a_playlist_is_said_plainly(music, tmp_path):
    with pytest.raises(MultitoolError, match='not a playlist'):
        playlist.read(write(music, b'ID3\x00\x01\x02' * 100))
    with pytest.raises(MultitoolError, match='not found'):
        playlist.read(tmp_path / 'gone.m3u8')
    with pytest.raises(MultitoolError, match='could not be read'):
        playlist.read(tmp_path)
    assert playlist.is_playlist('x/Y.M3U') and not playlist.is_playlist('y.mp3')


def test_a_very_large_file_is_not_read_whole(music, monkeypatch):
    monkeypatch.setattr(playlist, 'MOST_BYTES', 10)
    with pytest.raises(MultitoolError, match='not a playlist'):
        playlist.read(write(music, 'a.mp3\n' * 10))


def test_saving_and_reading_back(music, tmp_path):
    guard = OutputGuard(tmp_path / 'out')
    songs = [(music / 'Ünï côdé.flac', 'Ar\ntist', 'Títle', 61.6), (music / '#1 Hit.mp3', '', 'One', None)]
    first = playlist.save(guard, 'Road: trip', songs)
    assert first == guard.root / PLAYLISTS / 'Road_ trip.m3u8' and guard.is_own(first)
    data = first.read_bytes()
    assert data.decode('utf-8').splitlines() == ['#EXTM3U', '#EXTINF:62,Ar tist - Títle', str(songs[0][0]),
                                                 '#EXTINF:-1,One', str(songs[1][0])] and b'\r' not in data
    assert playlist.read(first).files == [path for path, *_ in songs]
    again = playlist.save(guard, 'Road: trip.M3U', songs[:1])           # never over the first one
    assert again.name == 'Road_ trip (1).m3u8' and first.read_bytes() == data
    assert playlist.save(guard, '  ', songs).name == 'Playlist.m3u8'
    assert playlist.save(guard, '..\\..\\x', songs).parent == guard.root / PLAYLISTS
    assert not [entry for entry in os.listdir(guard.root / PLAYLISTS) if entry.startswith('.multitool-')]


@pytest.mark.skipif(WINDOWS, reason='Windows names cannot hold a line break')
def test_a_name_with_a_line_break_survives(tmp_path):
    odd = tmp_path / 'two\nlines.mp3'
    odd.write_bytes(b'x')
    made = playlist.save(OutputGuard(tmp_path / 'out'), 'odd', [(odd, '', 'odd', 1)])
    assert playlist.read(made).files == [odd]
