"""The right-click menu of the Player's list, Play next, moving songs and Undo (v.8.10.0)."""
from __future__ import annotations

import random
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt

from tools.player import texts, ui
from tools.player.logic import PlayerTrack, Queue

from .test_list_speed import OTHER, ROOT, Engine, loose, same_as_a_redraw, songs_in
from .test_ui import make_tab, playing_title, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


# --- the queue -------------------------------------------------------------------------------------

def queue_of(count, shuffle=False, current=None):
    queue = Queue(random.Random(3))
    queue.add([PlayerTrack(Path(f'{n}.mp3'), str(n)) for n in range(count)])
    if current is not None:
        queue.select(current)
    queue.set_shuffle(shuffle)
    return queue


def names(tracks):
    return [t.title for t in tracks]


def test_bring_next_moves_songs_after_the_current_one():
    queue = queue_of(6, current=2)
    tracks = queue.tracks
    queue.bring_next([tracks[5], tracks[0], tracks[2]])         # the current one itself stays
    assert names(queue.tracks) == ['1', '2', '5', '0', '3', '4']
    assert queue.current is tracks[2] and queue.upcoming() is tracks[5]


def test_bring_next_with_shuffle_changes_only_what_plays():
    queue = queue_of(12, shuffle=True, current=4)
    before, others = queue.tracks, [t for t in queue.play_order() if t.title not in ('4', '9', '1')]
    queue.bring_next([before[9], before[1]])
    assert queue.tracks == before
    assert names(queue.play_order())[:3] == ['4', '9', '1'] and queue.play_order()[3:] == others


@pytest.mark.parametrize('removed, plays_then', [(None, ['3', '0', '1']), (1, ['3', '2', '4']), (4, ['3'])])
def test_bring_next_while_nothing_plays(removed, plays_then):
    queue = queue_of(5)
    chosen = queue.tracks[3]
    if removed is not None:
        queue.select(removed)
        queue.remove([removed])
    queue.bring_next([chosen])
    played = []
    while queue.next() is not None and len(played) < len(plays_then):
        played.append(queue.current.title)
    assert played == plays_then


@pytest.mark.parametrize('shuffle', [False, True])
def test_put_back_keeps_whatever_changed_since(shuffle):
    rng = random.Random(5)
    for _ in range(200):
        queue = queue_of(rng.randint(1, 9), shuffle)
        before = queue.tracks
        rows = rng.sample(range(len(before)), rng.randint(1, len(before)))
        gone = [before[i] for i in sorted(rows)]
        queue.remove(rows)
        if rng.random() < 0.5:
            queue.put_back(before, gone)
            assert queue.tracks == before                       # nothing else happened: exactly as it was
        else:
            new = PlayerTrack(Path('new.mp3'), 'new')
            queue.add([new])
            queue.put_back(before, gone)
            assert [t for t in queue.tracks if t is not new] == list(before)
        assert sorted(map(id, queue.play_order())) == sorted(map(id, queue.tracks))


def test_reorder_takes_only_the_same_songs():
    queue = queue_of(3)
    a, b, c = queue.tracks
    queue.reorder([c, a, b])
    assert queue.tracks == (c, a, b)
    for wrong in ([a, b], [a, b, b], [a, b, PlayerTrack(Path('x'), 'x')]):
        with pytest.raises(ValueError):
            queue.reorder(wrong)


# --- the page --------------------------------------------------------------------------------------

@pytest.fixture
def tab(make_tab):    # noqa: F811
    """Root (Artist/Album: 1 2, Artist/Other: 3, x), Other (Disc: 4, 5), then 6 and 7 on their own."""
    tab = make_tab()
    tab.log = []
    tab.audio = Engine(tab.log)
    tab._loaded((songs_in(ROOT, 'Artist/Album/1.mp3', 'Artist/Album/2.mp3', 'Artist/Other/3.mp3', 'x.mp3')
                 + songs_in(OTHER, 'Disc/4.mp3', '5.mp3') + loose('6.mp3', '7.mp3'), []))
    for group in tab._folder_rows:
        group.setExpanded(True)
    return tab


def order(tab):
    assert [t.title for t in tab.table.payloads()] == [t.title for t in tab.queue.tracks]
    return ''.join(t.title for t in tab.queue.tracks)


def select(tab, *titles):
    """Select songs by title, folder rows by folder name."""
    tab.table.clearSelection()
    rows = {song.payload.title: song for song in tab.table.songs()} | {g.folder.name: g for g in tab._folder_rows}
    for title in titles:
        tab.table.setCurrentItem(rows[title], 0, ui.QItemSelectionModel.SelectionFlag.NoUpdate)
        rows[title].setSelected(True)


def selected(tab):
    return ''.join(t.title for t in tab.selected_tracks())


def test_moving_up_and_down_among_the_rows(tab):
    assert order(tab) == '123x4567'
    select(tab, '7')
    tab.list_menu.move(-1)
    assert order(tab) == '123x4576' and selected(tab) == '7'
    tab.list_menu.move(-1)                                      # over the whole folder Other, open as it is
    assert order(tab) == '123x7456' and tab._folder_rows[4].isExpanded()
    assert same_as_a_redraw(tab)
    select(tab, '7')
    tab.list_menu.move(1)
    tab.list_menu.move(1)
    tab.list_menu.move(1)                                       # at the end: it stays
    assert order(tab) == '123x4567' and same_as_a_redraw(tab)


def test_a_folder_row_moves_with_all_its_songs(tab):
    select(tab, 'Other')                                        # the folder Artist/Other has the same name …
    rows = [g for g in tab._folder_rows if g.folder == OTHER]
    tab.table.clearSelection()
    rows[0].setSelected(True)
    tab.list_menu.move(-1)
    assert order(tab) == '45123x67' and selected(tab) == '45' and all(g.isExpanded() for g in tab._folder_rows)
    assert same_as_a_redraw(tab)


def test_a_song_leaves_its_folder_at_its_edge_and_never_splits_it(tab):
    select(tab, '5')
    tab.list_menu.move(1)                                       # the last in Other: below the folder now
    assert order(tab) == '123x4567' and tab.table.song_for(tab.queue.tracks[5]).parent() is None
    assert selected(tab) == '5' and same_as_a_redraw(tab)
    select(tab, 'x')
    tab.list_menu.move(-1)                                      # among the rows of Root: over the folder Artist
    assert order(tab) == 'x1234567'
    tab.list_menu.move(-1)                                      # the first of the whole list already
    assert order(tab) == 'x1234567' and tab.table.songs()[0].parent() is not None
    assert len([g for g in tab.table.groups() if g.folder == ROOT]) == 1


def test_several_songs_move_together(tab):
    select(tab, '6', '7')
    tab.list_menu.move(-1)
    assert order(tab) == '123x6745' and selected(tab) == '67'
    tab.list_menu.move(-1)
    tab.list_menu.move(-1)
    assert order(tab) == '67123x45' and same_as_a_redraw(tab)


def test_two_parts_of_one_folder_that_meet_become_one_row(tab):
    tab.queue.play_next([])
    tab.queue.add(songs_in(OTHER, '8.mp3'))
    tab._refill()
    assert len([g for g in tab.table.groups() if g.folder == OTHER]) == 2
    select(tab, '6', '7')
    tab.list_menu.move(1)
    assert order(tab) == '123x45867' and selected(tab) == '67'
    assert len([g for g in tab.table.groups() if g.folder == OTHER]) == 1 and same_as_a_redraw(tab)


def test_move_to_top(tab):
    select(tab, '5', '7')
    tab.list_menu.move_to_top()
    assert order(tab) == '57123x46' and selected(tab) == '57'
    assert all(tab.table.song_for(t).parent() is None for t in tab.queue.tracks[:2])
    select(tab, '5')
    tab.list_menu.move_to_top()
    assert order(tab) == '57123x46'


def test_move_to_top_inside_the_only_folder_keeps_it_whole(make_tab):    # noqa: F811
    tab = make_tab()
    tab._loaded((songs_in(ROOT, 'a.mp3', 'b.mp3', 'c.mp3'), []))
    tab._folder_rows[0].setExpanded(True)
    select(tab, 'c')
    tab.list_menu.move_to_top()
    assert order(tab) == 'cab' and len(tab._folder_rows) == 1 and tab._folder_rows[0].song_count == 3


def test_a_folder_inside_a_folder_stays_a_folder_when_it_leaves(tab):
    select(tab, 'Disc')
    tab.list_menu.move_to_top()
    assert order(tab) == '4123x567' and tab.table.groups()[0].folder == OTHER / 'Disc'


def test_play_next_from_the_list(tab):
    tab.play_row(1)                                             # “2”, in Root/Artist/Album
    select(tab, '7', '1')
    tab.list_menu.play_next()
    assert order(tab) == '7213x456' and playing_title(tab) == '2'         # “7” stands above the folder, which stays whole
    assert ''.join(t.title for t in tab.queue.play_order()) == '2173x456'
    assert len([g for g in tab.table.groups() if g.folder == ROOT]) == 1
    assert [entry for entry in tab.log] == [('play', '2.mp3')]  # what plays was not touched
    assert selected(tab) == '71'
    tab.toggle_shuffle()
    select(tab, '5')
    tab.list_menu.play_next()
    assert order(tab) == '7213x456' and tab.queue.upcoming().title == '5'
    assert tab.status.text() == '“5” plays next.'


def test_moving_never_disturbs_the_song_playing(tab):
    tab.play_row(4)
    select(tab, '4')
    tab.list_menu.move_to_top()
    assert tab.log == [('play', '4.mp3')] and order(tab)[0] == '4' and tab.queue.current_index == 0
    assert tab.queue.upcoming().title == '1'


def test_every_move_leaves_the_list_as_a_redraw_would(tab):
    """Many random moves: the rows and the queue always agree, no song is lost, the selection stays."""
    rng = random.Random(11)
    everything = sorted(order(tab))
    for _ in range(150):
        rows = tab.table.songs() + list(tab._folder_rows)
        tab.table.clearSelection()
        for row in rng.sample(rows, rng.randint(1, 3)):
            row.setSelected(True)
        chosen = {id(t) for t in tab.selected_tracks()}
        rng.choice([tab.list_menu.move_to_top, tab.list_menu.play_next] + [lambda: tab.list_menu.move(1)] * 3
                   + [lambda: tab.list_menu.move(-1)] * 3)()
        assert sorted(order(tab)) == everything
        assert {id(t) for t in tab.selected_tracks()} == chosen
        assert same_as_a_redraw(tab)


def test_the_menu(tab, monkeypatch, tmp_path):
    from tools.player import listmenu
    entries = lambda: {a.text().split('\t')[0]: a for a in tab.list_menu.menu.actions() if a.text()}    # noqa: E731
    tab.table.clearSelection()
    tab.list_menu.fill(tab.list_menu.menu)
    assert not entries()                                        # nothing selected, nothing to undo
    select(tab, '7')
    tab.list_menu.fill(tab.list_menu.menu)
    assert list(entries()) == ['Play', 'Play next', 'Move to top', 'Move up', 'Move down', 'Edit tags', 'Send to',
                               f'Show in {listmenu.file_manager_name()}', 'File info…', 'Remove']
    entries()['Play'].trigger()
    assert playing_title(tab) == '7'
    tab.list_menu.fill(tab.list_menu.menu)
    assert not entries()['Play next'].isEnabled()               # it is the one playing
    shown, sent = [], []
    monkeypatch.setattr(listmenu, 'show_file', lambda path, parent: shown.append(path))
    entries()[f'Show in {listmenu.file_manager_name()}'].trigger()
    assert shown == [tab.queue.tracks[7].path]
    monkeypatch.setattr(tab.ctx.bus, 'send', lambda target, paths: sent.append((target, paths)))
    here = tmp_path / 'here.mp3'
    here.write_bytes(b'x')
    tab.queue.tracks[7].path = here
    entries()['Edit tags'].trigger()
    assert sent == [('library', [here])]
    entries()['Remove'].trigger()
    assert order(tab) == '123x456'
    tab.list_menu.fill(tab.list_menu.menu)
    entries()['Put back 1 song'].trigger()
    assert order(tab) == '123x4567'


def test_a_right_click_opens_the_menu_without_waiting(qtbot, tab):
    tab.resize(900, 700)
    tab.show()
    tab.table.scrollToTop()
    where = tab.table.visualItemRect(tab.table.songs()[0]).center()
    qtbot.mouseClick(tab.table.viewport(), Qt.MouseButton.RightButton, pos=where)
    tab.table.customContextMenuRequested.emit(QPoint(where))
    assert tab.list_menu.menu.isVisible() and selected(tab) == '1'
    tab.list_menu.menu.close()


def test_alt_up_and_down_move_the_selected_song(qtbot, tab):
    tab.show()
    tab.activateWindow()
    qtbot.waitUntil(tab.isActiveWindow, timeout=5000)
    select(tab, '7')
    tab.table.setFocus()
    qtbot.keyClick(tab.table, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
    assert order(tab) == '123x4576' and selected(tab) == '7'
    qtbot.keyClick(tab.table, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert order(tab) == '123x4567'


# --- undo ------------------------------------------------------------------------------------------

def test_remove_several_times_and_put_everything_back(tab):
    for title in '4x6':
        select(tab, title)
        tab.remove_selected()
    assert order(tab) == '12357' and not tab.status_button.isHidden() and tab.status_button.text() == 'Undo'
    tab.status_button.click()
    assert order(tab) == '123567' and selected(tab) == '6' and tab.status.text() == '1 song is back in the list.'
    tab.status_button.click()
    tab.status_button.click()
    assert order(tab) == '123x4567' and tab.status_button.isHidden() and same_as_a_redraw(tab)
    tab.list_menu.undo()                                        # nothing left: nothing happens
    assert order(tab) == '123x4567'


def test_undo_after_clear_brings_the_song_back_paused_where_it_was(qtbot, make_tab, fakes):    # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    tab._loaded((songs_in(ROOT, 'a.mp3', 'b.mp3') + loose('c.mp3'), []))
    for song in tab.queue.tracks:
        song.length = 30.0
    tab._folder_rows[0].setExpanded(True)
    tab.play_row(1)
    wait_state(qtbot, tab, 'playing')
    tab.seek(20.0)
    qtbot.waitUntil(lambda: tab.audio.position >= 20.0, timeout=5000)
    tab.clear_list()
    assert not len(tab.queue) and tab.state != 'paused'
    tab.list_menu.undo()                                        # at once: the engine's news about stopping is still coming
    assert order(tab) == 'abc' and playing_title(tab) == 'b' and tab._folder_rows[0].isExpanded()
    qtbot.wait(100)
    assert tab.state == 'paused' and tab._place() >= 20.0
    fakes.FakeDecoder.made.clear()
    tab.toggle_play()
    wait_state(qtbot, tab, 'playing')
    assert fakes.FakeDecoder.made[0].start_at >= 20.0


def test_undo_leaves_a_song_that_plays_meanwhile_alone(tab):
    tab.play_row(7)
    tab.clear_list()
    tab._loaded((loose('new.mp3'), []), play_now=True)
    tab.list_menu.undo()
    assert playing_title(tab) == 'new' and tab.log == [('play', '7.mp3'), ('play', 'new.mp3')]
    assert [t.title for t in tab.queue.tracks] == list('123x4567') + ['new']


def test_the_undo_button_goes_with_its_message_but_ctrl_z_still_works(qtbot, tab):
    tab.show()
    tab.activateWindow()
    qtbot.waitUntil(tab.isActiveWindow, timeout=5000)
    select(tab, '6')
    tab.remove_selected()
    tab._say('something else')
    assert tab.status_button.isHidden()
    tab.table.setFocus()
    qtbot.keyClick(tab.table, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert order(tab) == '123x4567'


def test_moving_in_a_long_list_is_quick(make_tab):    # noqa: F811
    tab = make_tab()
    tracks = [track for n in range(100) for track in songs_in(Path(f'/music/{n}'), *(f'{i}.mp3' for i in range(40)))]
    tab._loaded((tracks + loose(*(f'l{i}.mp3' for i in range(1000))), []))
    tab.table.songs()[4500].setSelected(True)
    began = time.perf_counter()
    for _ in range(10):
        tab.list_menu.move(-1)
    each = (time.perf_counter() - began) / 10
    assert tab.queue.tracks[4490].title == 'l500'
    print(f'one move in 5,000 songs: {each * 1000:.0f} ms')
    assert each < 0.3                                           # about 15 ms on the owner's PC


def test_the_last_list_is_offered_after_a_start_with_songs(qtbot, make_tab, monkeypatch, tmp_path):    # noqa: F811
    from conftest import make_tone
    from tools.player import remember, reopen
    monkeypatch.setattr(reopen, 'OFFER_MS', 50)
    remember.write(remember.SavedList(loose('a.mp3', 'b.mp3')))
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.warm_up()
    tab.open_files([make_tone(tmp_path / 'opened.mp3')])
    qtbot.waitUntil(lambda: len(tab.queue) == 1, timeout=10000)
    tab.last_list._offer()
    assert tab.status.text() == 'Your last list (2 songs) is kept.' and tab.status_button.text() == texts.LIST_ADD
    tab._fill_more_menu()
    assert texts.BRING_BACK in [a.text() for a in tab.more_menu.actions()]
    tab.status_button.click()
    assert [t.title for t in tab.queue.tracks] == ['opened', 'a', 'b']
    tab._fill_more_menu()
    assert texts.BRING_BACK not in [a.text() for a in tab.more_menu.actions()]
