"""Playlist files in the Player: added, dropped, opened from Explorer, and saved (v.8.10.0)."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QFileDialog

from conftest import make_tone
from core import playlist
from core.safety import PLAYLISTS
from tools.player import logic, texts

from .test_list_speed import loose
from .test_ui import make_tab, playing_title, titles, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def road_trip(tmp_path):
    """b, a, b again, one song that is gone and a web address."""
    make_tone(tmp_path / 'a.mp3')
    make_tone(tmp_path / 'b.mp3')
    path = tmp_path / 'Road trip.m3u8'
    path.write_bytes(b'#EXTM3U\nb.mp3\na.mp3\nb.mp3\ngone.mp3\nhttp://radio.example/live\n')
    return path


def test_a_playlist_among_files_and_folders_keeps_the_order(road_trip, tmp_path):
    album = tmp_path / 'Album'
    album.mkdir()
    make_tone(album / 'c.mp3')
    (album / 'inside.m3u8').write_bytes(b'c.mp3\n')             # a playlist inside an added folder would double its songs
    tracks, notes = logic.load_many([tmp_path / 'a.mp3', road_trip, album, tmp_path / 'no.m3u'])
    assert [t.path.name for t in tracks] == ['a.mp3', 'b.mp3', 'a.mp3', 'b.mp3', 'c.mp3']
    assert [t.folder for t in tracks] == [None] * 4 + [album.resolve()]
    assert notes == ['Road trip.m3u8 (1 song not found)', 'Road trip.m3u8 (1 web address)', 'no.m3u (not found)']


def test_adding_a_playlist_says_what_was_left_out(qtbot, make_tab, road_trip, monkeypatch):    # noqa: F811
    tab = make_tab()
    asked = []
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *args: asked.append(args[-1]) or ([str(road_trip)], ''))
    tab.add_files()
    qtbot.waitUntil(lambda: len(tab.queue) == 3, timeout=10000)
    assert '*.m3u8' in asked[0] and '*.m3u ' in asked[0]
    assert tab.status.text() == ('Added 3 songs. Not added: Road trip.m3u8 (1 song not found); '
                                 'Road trip.m3u8 (1 web address)')


def test_a_playlist_opened_from_explorer_plays(qtbot, make_tab, road_trip):    # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.open_files([road_trip])
    wait_state(qtbot, tab, 'playing')
    assert len(tab.queue) == 3 and playing_title(tab) == titles(tab)[0]


def test_the_list_is_saved_whole_and_can_be_shown(qtbot, make_tab, monkeypatch):    # noqa: F811
    from tools.player import ui
    tab = make_tab()
    tab._fill_more_menu()
    save = next(a for a in tab.more_menu.actions() if a.text() == texts.SAVE_LIST)
    assert not save.isEnabled()                                 # nothing to save
    tab._loaded((loose('one.mp3', 'two.mp3', 'three.mp3'), []))
    tab.finder.open()
    tab.finder.box.setText('two')                               # what Find hides is saved too
    tab.save_playlist('Mix')
    qtbot.waitUntil(lambda: tab.status.text() == 'Saved 3 songs as “Mix.m3u8”.', timeout=5000)
    made = tab.ctx.guard().root / PLAYLISTS / 'Mix.m3u8'
    lines = made.read_text('utf-8').splitlines()
    assert lines[2::2] == [str(t.path) for t in tab.queue.tracks] and playlist.read(made).missing == 3
    shown = []
    monkeypatch.setattr(ui, 'show_file', lambda path, parent: shown.append(path))
    tab.status_button.click()
    assert shown == [made]


def test_the_name_is_asked_without_waiting(qtbot, make_tab):    # noqa: F811
    tab = make_tab()
    tab._loaded((loose('one.mp3'), []))
    given = []
    tab.save_playlist = given.append
    tab.ask_playlist_name()
    assert tab._name_dialog.textValue() == 'Playlist'
    tab._name_dialog.setTextValue('Mix')
    tab._name_dialog.accept()
    assert given == ['Mix']


def test_a_long_message_never_makes_the_page_wider(make_tab):    # noqa: F811
    tab = make_tab()
    before = tab.scroll.widget().minimumSizeHint().width()
    tab._say('long ' * 200)
    assert tab.scroll.widget().minimumSizeHint().width() == before and tab.status.toolTip()
