"""The Bus's play request and the window routing it to the Player (no real sound)."""
import pytest

from app.window import MainWindow
from core.bus import Bus, play_note

pytestmark = pytest.mark.gui


def test_play_files_sends_only_files_that_exist(qtbot, tmp_path):
    bus = Bus()
    song = tmp_path / 'a.mp3'
    song.write_bytes(b'x')
    got = []
    bus.play.connect(lambda paths, now: got.append((paths, now)))
    missing = bus.play_files([song, tmp_path / 'gone.mp3'], now=False)
    assert got == [([str(song)], False)]
    assert missing == [str(tmp_path / 'gone.mp3')]


def test_play_files_with_nothing_found_sends_nothing(qtbot, tmp_path):
    bus = Bus()
    got = []
    bus.play.connect(lambda *args: got.append(args))
    assert bus.play_files([tmp_path / 'gone.mp3']) == [str(tmp_path / 'gone.mp3')]
    assert got == []


def test_play_note_says_what_happened_in_plain_words():
    assert play_note(['a', 'b'], [], now=True) == 'Sent 2 songs to the Player to play.'
    assert play_note(['a'], [], now=False) == 'Added 1 song to the Player’s list.'
    lost = play_note(['/x/one.mp3', '/x/two.mp3'], ['/x/two.mp3'], now=True)
    assert 'Sent 1 song' in lost and 'two.mp3 could not be found (moved or deleted).' in lost
    assert play_note(['/x/one.mp3'], ['/x/one.mp3']) == 'one.mp3 could not be found (moved or deleted).'


def test_the_window_hands_play_requests_to_the_player(qtbot, tmp_path, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    player = window.tool_widgets['player']
    got = []
    monkeypatch.setattr(player, 'play_files', lambda paths, now: got.append((paths, now)))
    song = tmp_path / 'a.mp3'
    song.write_bytes(b'x')
    window.bus.play_files([song], now=True)
    window.bus.play_files([song], now=False)
    assert got == [([str(song)], True), ([str(song)], False)]


def test_the_window_survives_a_missing_player(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    del window.tool_widgets['player']
    song = tmp_path / 'a.mp3'
    song.write_bytes(b'x')
    window.bus.play_files([song])                      # a plain message in the bottom bar, no crash


def test_a_dj_set_goes_to_the_player_in_its_order(qtbot, tmp_path, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    got = []
    monkeypatch.setattr(window.tool_widgets['player'], 'play_set', got.append)
    songs = [tmp_path / name for name in ('b.mp3', 'gone.mp3', 'a.mp3')]
    for song in (songs[0], songs[2]):
        song.write_bytes(b'x')
    assert window.bus.play_in_order(songs) == [str(songs[1])]
    assert got == [[str(songs[0]), str(songs[2])]]
