"""The last list comes back at the start, paused (v.8.10.0). Fake sound card, no real sound."""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from conftest import make_tone
from core import settings
from core.settings import REOPEN_LIST
from tools.player import logic, remember, reopen, texts

from .test_ui import fill, make_tab, playing_title, titles, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


def track(name, folder=None, length=30.0):
    path = Path('/music') / name
    return logic.PlayerTrack(path, path.stem, 'Artist', 'Album', length, True, Path(folder) if folder else None)


def saved(*tracks, **values):
    remember.write(remember.SavedList(list(tracks), **values))


def paths(tab):
    return [t.path.name for t in tab.queue.tracks]


def start(qtbot, tab):
    """What the window does once it is up."""
    tab.warm_up()
    qtbot.waitUntil(lambda: tab.last_list.ready, timeout=5000)
    return tab


def saved_now():
    """The saved list, or None while the app is just replacing the file (Windows refuses to open it for that moment)."""
    try:
        return remember.read(remember.list_file())
    except PermissionError:
        return None


# --- the file --------------------------------------------------------------------------------------

def test_what_is_saved_comes_back_the_same():
    songs = [track('Ünï “x”, #1.mp3', '/music/A'), track('b.mp3', '/music/A', None), track('c.mp3')]
    saved(*songs, current=1, position=72.44, finished=True, own=False)
    back = remember.read(remember.list_file())
    assert [vars(t) for t in back.tracks] == [vars(t) for t in songs]
    assert back.tracks[0].folder is back.tracks[1].folder       # one object, as when a folder is added
    assert (back.current, back.position, back.finished, back.own) == (1, 72.4, True, False)
    assert b'\r' not in remember.list_file().read_bytes()
    assert not remember.list_file().with_suffix('.tmp').exists()
    saved()                                                     # an empty list has no file
    assert remember.read(remember.list_file()) is None


@pytest.mark.parametrize('text', ['', '{', '[]', '{"songs": 5}', '{"version": 1}', '\x00\x00', '[' * 100_000])
def test_a_damaged_file_is_an_error_not_a_crash(text):
    remember.list_file().write_text(text, 'utf-8')
    with pytest.raises(ValueError):
        remember.read(remember.list_file())


def test_songs_that_cannot_be_used_are_left_out_and_the_current_one_is_still_the_same():
    good = ['/music/a.mp3', 'a', '', '', 5, False, None]
    data = {'songs': [['x'], [1, 2, 3, 4, 5, 6, 7], good, ['', 'no path', '', '', 1, True, None],
                      ['/music/b.mp3', 'b', '', '', 'long', 'yes', None]], 'current': 4, 'position': 'far', 'finished': 1}
    remember.list_file().write_text(json.dumps(data), 'utf-8')
    back = remember.read(remember.list_file())
    assert [(t.title, t.length, t.has_cover) for t in back.tracks] == [('a', 5.0, False), ('b', None, False)]
    assert (back.current, back.position, back.finished, back.own) == (1, 0.0, False, True)


def test_only_the_newest_list_is_written():
    keeper = remember.Keeper()
    older = keeper._newest = 1
    keeper.save(remember.SavedList([track('new.mp3')]), wait=True)
    keeper._write(remember.SavedList([track('old.mp3')]), older)            # a slow thread arriving late
    assert remember.read(remember.list_file()).tracks[0].title == 'new'


# --- closing and starting again --------------------------------------------------------------------

def test_the_list_song_and_place_are_back_paused_and_play_goes_on_there(qtbot, make_tab, fakes):    # noqa: F811
    first = start(qtbot, make_tab(seconds=30.0, speed=1.0))
    first.add_tracks([track('a.mp3', '/music/A'), track('b.mp3', '/music/A'), track('c.mp3')])
    first.play_row(1)
    wait_state(qtbot, first, 'playing')
    first.seek(20.0)
    qtbot.waitUntil(lambda: first.audio.position >= 20.0, timeout=5000)
    first.shutdown()
    fakes.FakeDecoder.made.clear()

    tab = start(qtbot, make_tab(seconds=30.0, speed=1.0))
    assert titles(tab) == ['a', 'b', 'c'] and len(tab._folder_rows) == 1
    assert playing_title(tab) == 'b' and tab.title_label.full_text() == 'b'
    assert tab.state == 'paused' and tab.play_button.accessibleName() == 'Play'
    assert 20.0 <= tab._place() < 25.0 and tab.elapsed_label.text().startswith('0:2')
    assert tab.status.text() == 'Your last list is back: 3 songs.'
    qtbot.wait(100)                                             # nothing starts by itself, no output is opened
    assert not fakes.FakeDecoder.made and not tab.backends[0].opened
    tab.skip(5)
    place = tab._place()
    assert place >= 25.0 and tab.seek_slider.value() == int(place * 1000)
    tab.toggle_play()
    wait_state(qtbot, tab, 'playing')
    assert fakes.FakeDecoder.made[0].start_at == pytest.approx(place) and playing_title(tab) == 'b'


def test_a_list_played_to_its_end_starts_again_from_the_first_song(qtbot, make_tab):    # noqa: F811
    saved(track('a.mp3'), track('b.mp3'), current=1, finished=True)
    tab = start(qtbot, make_tab(seconds=30.0, speed=1.0))
    assert tab.state == 'stopped' and playing_title(tab) == 'b'
    tab.toggle_play()
    assert playing_title(tab) == 'a'


def test_previous_next_and_removing_work_on_a_song_that_only_waits(qtbot, make_tab, fakes):    # noqa: F811
    saved(track('a.mp3'), track('b.mp3'), track('c.mp3'), current=1, position=2.0)
    tab = start(qtbot, make_tab(seconds=30.0, speed=1.0))
    tab.table.setCurrentItem(tab.table.songs()[1])
    tab.remove_selected()
    assert tab.state == 'stopped' and tab.queue.current is None and tab.elapsed_label.text() == '0:00'
    tab.next()
    wait_state(qtbot, tab, 'playing')
    assert playing_title(tab) == 'c' and fakes.FakeDecoder.made[0].start_at == 0.0


def test_with_shuffle_on_the_song_is_the_first_of_a_new_order(qtbot, make_tab):    # noqa: F811
    logic.save_options(shuffle=True)
    songs = [track(f'{n}.mp3') for n in range(20)]
    saved(*songs, current=7, position=1.0)
    tab = start(qtbot, make_tab())
    order = tab.queue.play_order()
    assert order[0] is tab.queue.current and order[0].title == '7'
    assert {id(t) for t in order} == {id(t) for t in tab.queue.tracks}


def test_a_song_whose_drive_is_gone_stays_and_says_so_when_played(qtbot, make_tab, tmp_path):    # noqa: F811
    from tools.player import stream
    gone = logic.PlayerTrack(tmp_path / 'gone' / 'a.mp3', 'a', length=30.0)
    remember.write(remember.SavedList([gone], 0, 5.0))
    tab = start(qtbot, make_tab(decoder=stream.Decoder))
    assert titles(tab) == ['a'] and tab.state == 'paused'
    tab.toggle_play()
    qtbot.waitUntil(lambda: 'could not be found' in tab.status.text(), timeout=10000)
    assert titles(tab) == ['a'] and tab.state == 'stopped'


def test_a_damaged_list_is_said_once_and_the_player_works(qtbot, make_tab):    # noqa: F811
    remember.list_file().write_bytes(b'{"songs": [')
    tab = start(qtbot, make_tab())
    assert tab.status.text() == texts.LIST_DAMAGED and not len(tab.queue)
    fill(tab, 'a.mp3')
    tab.shutdown()
    assert [t.title for t in remember.read(remember.list_file()).tracks] == ['a']


# --- saving ----------------------------------------------------------------------------------------

def test_the_list_is_saved_a_moment_after_a_change_and_clear_forgets_it(qtbot, make_tab, monkeypatch):    # noqa: F811
    monkeypatch.setattr(reopen, 'SAVE_MS', 10)
    tab = start(qtbot, make_tab(seconds=30.0, speed=1.0))
    tab.add_tracks([track('a.mp3'), track('b.mp3')])
    qtbot.waitUntil(remember.list_file().is_file, timeout=5000)
    tab.play_row(1)
    qtbot.waitUntil(lambda: (now := saved_now()) and now.current == 1, timeout=5000)
    tab.clear_list()
    qtbot.waitUntil(lambda: not remember.list_file().exists(), timeout=5000)


def test_closing_before_the_last_list_was_read_never_loses_it(make_tab):    # noqa: F811
    saved(track('a.mp3'))
    before = remember.list_file().read_bytes()
    tab = make_tab()
    fill(tab, 'new.mp3')
    tab.shutdown()
    assert remember.list_file().read_bytes() == before


def test_switched_off_nothing_comes_back_and_nothing_is_kept(qtbot, make_tab, isolated_settings):    # noqa: F811
    saved(track('a.mp3'))
    isolated_settings.set(REOPEN_LIST, False)
    tab = start(qtbot, make_tab())
    assert not len(tab.queue)
    fill(tab, 'b.mp3')
    tab.last_list.save(wait=True)
    assert remember.read(remember.list_file()).tracks[0].title == 'a'       # switched off by hand in the file: untouched
    isolated_settings.set(REOPEN_LIST, True)
    qtbot.waitUntil(lambda: (now := saved_now()) and now.tracks[0].title == 'b', timeout=5000)
    isolated_settings.set(REOPEN_LIST, False)
    assert not remember.list_file().exists()
    tab.shutdown()
    assert not remember.list_file().exists()


# --- songs that arrive at the start ----------------------------------------------------------------

def test_songs_opened_from_explorer_play_alone_and_the_last_list_waits(qtbot, make_tab, tmp_path):    # noqa: F811
    saved(track('a.mp3'), track('b.mp3'), current=1, position=9.0)
    before = remember.list_file().read_bytes()
    song = make_tone(tmp_path / 'opened.mp3')
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.warm_up()                                               # app.main's order: ready first, then the songs
    tab.open_files([song])
    wait_state(qtbot, tab, 'playing')
    qtbot.waitUntil(lambda: tab.last_list.ready, timeout=5000)
    assert paths(tab) == ['opened.mp3']
    tab.last_list.save(wait=True)
    assert remember.list_file().read_bytes() == before          # closing now leaves the last list as it was
    assert tab.last_list.can_bring_back()
    tab.last_list.bring_back()
    assert paths(tab) == ['opened.mp3', 'a.mp3', 'b.mp3'] and playing_title(tab) == 'opened' and tab.state == 'playing'
    assert not tab.last_list.can_bring_back()
    tab.shutdown()
    assert len(remember.read(remember.list_file()).tracks) == 3 and not remember.earlier_file().exists()


def test_a_new_list_made_after_opening_a_song_keeps_the_old_one_as_the_earlier_list(qtbot, make_tab, tmp_path):    # noqa: F811
    saved(track('old.mp3'))
    song = make_tone(tmp_path / 'opened.mp3')
    first = make_tab(seconds=30.0, speed=1.0)
    first.warm_up()
    first.open_files([song])
    qtbot.waitUntil(lambda: first.last_list.ready and len(first.queue) == 1, timeout=10000)
    first._loaded(([track('own.mp3')], []))                     # Add files…
    first.shutdown()

    tab = start(qtbot, make_tab())
    assert paths(tab) == ['opened.mp3', 'own.mp3']
    assert tab.last_list.can_bring_back()
    tab.last_list.bring_back()
    qtbot.waitUntil(lambda: len(tab.queue) == 3, timeout=5000)
    assert paths(tab)[-1] == 'old.mp3'
    tab.shutdown()
    assert not remember.earlier_file().exists() and len(remember.read(remember.list_file()).tracks) == 3


def test_a_list_of_only_opened_songs_gives_way_to_the_ones_opened_today(qtbot, make_tab, tmp_path):    # noqa: F811
    saved(track('yesterday.mp3'), own=False)
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.warm_up()
    tab.open_files([make_tone(tmp_path / 'today.mp3')])
    qtbot.waitUntil(lambda: tab.last_list.ready and len(tab.queue) == 1, timeout=10000)
    assert not tab.last_list.can_bring_back()
    tab.shutdown()
    assert [t.path.name for t in remember.read(remember.list_file()).tracks] == ['today.mp3']


def test_songs_queued_or_played_before_the_list_is_back_stay_after_it(qtbot, make_tab):    # noqa: F811
    saved(track('a.mp3'), track('b.mp3'), current=0, position=3.0)
    tab = make_tab(seconds=30.0, speed=1.0)
    tab._loaded(([track('queued.mp3')], []))                    # Explorer → Add to queue started the app
    start(qtbot, tab)
    assert paths(tab) == ['a.mp3', 'b.mp3', 'queued.mp3'] and playing_title(tab) == 'a' and tab.state == 'paused'

    tab = make_tab(seconds=30.0, speed=1.0)
    saved(track('a.mp3'), current=0, position=3.0)
    tab._loaded(([track('now.mp3')], []), play_now=True)        # Play on another page
    start(qtbot, tab)
    assert paths(tab) == ['a.mp3', 'now.mp3'] and playing_title(tab) == 'now' and tab.state != 'paused'


def test_opening_a_song_later_is_as_before(qtbot, make_tab, tmp_path):    # noqa: F811
    saved(track('a.mp3'), track('b.mp3'), current=0, position=3.0)
    tab = start(qtbot, make_tab(seconds=30.0, speed=1.0))
    tab.open_files([make_tone(tmp_path / 'opened.mp3')])
    wait_state(qtbot, tab, 'playing')
    assert paths(tab) == ['a.mp3', 'opened.mp3', 'b.mp3'] and playing_title(tab) == 'opened'
    assert not tab.last_list.can_bring_back()


def test_a_long_list_comes_back_in_a_moment(qtbot, make_tab):    # noqa: F811
    import time
    rng = random.Random(1)
    songs = [track(f'{n:05d}.mp3', f'/music/folder {n // 40}') for n in range(5000)]
    saved(*songs, current=rng.randrange(5000), position=1.0)
    tab = make_tab()
    began = time.perf_counter()
    found = remember.read(remember.list_file())
    read = time.perf_counter()
    tab.reopen(found)
    shown = time.perf_counter()
    assert len(tab.table.songs()) == 5000
    assert read - began < 2.0 and shown - read < 2.0            # about 0.03 s and 0.25 s on the owner's PC


def test_a_list_that_cannot_be_read_just_now_is_put_aside_not_written_over(qtbot, make_tab, monkeypatch):    # noqa: F811
    saved(track('a.mp3'))
    read = remember.read

    def busy(path):
        raise PermissionError('another program has it')
    monkeypatch.setattr(remember, 'read', busy)
    tab = start(qtbot, make_tab())
    assert tab.status.text() == texts.LIST_DAMAGED
    fill(tab, 'new.mp3')
    tab.shutdown()
    assert [t.title for t in read(remember.list_file()).tracks] == ['new']
    assert [t.title for t in read(remember.earlier_file()).tracks] == ['a']
