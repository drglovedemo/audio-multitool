"""The Find box of the Player's list (v.8.10.0)."""
from __future__ import annotations

import time
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from tools.player import logic
from tools.player.logic import PlayerTrack

from .test_list_menu import order, select, selected, tab    # noqa: F401  (tab is a fixture)
from .test_list_speed import OTHER, loose, songs_in
from .test_ui import make_tab, playing_title    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


def shown(tab):    # noqa: F811
    return ''.join(song.payload.title for song in tab.table.songs() if not song.isHidden())


def find(tab, text):    # noqa: F811
    tab.finder.open()
    tab.finder.box.setText(text)


@pytest.mark.parametrize('text, typed', [
    ('Beyoncé', 'beyonce'), ('BEYONCE', 'Beyoncé'), ('Mañana', 'manana'), ('Sigur Rós', 'ROS'), ('Møme', 'mome'),
    ('Don’t Stop', "don't"), ('Straße', 'strasse'), ('Cafe\u0301', 'café'), ('Ænima', 'aenima'), ('ＡＢＣ', 'abc')])
def test_accents_and_capitals_do_not_matter(text, typed):
    assert logic.folded(typed) in logic.folded(text)


def test_every_word_must_be_found_somewhere_in_the_song():
    track = PlayerTrack(Path('/music/07 kerala.flac'), 'Kerala', 'Bonobo', 'Migration')
    for typed, there in (('bono ker', True), ('migration 07', True), ('flac', True), ('kerala khruangbin', False),
                         ('music', False)):
        assert all(word in track.find_text for word in logic.folded(typed).split()) is there, typed


def test_finding_hides_rows_and_never_touches_the_queue(tab):    # noqa: F811
    tab.play_row(7)
    tab._folder_rows[0].setExpanded(False)                      # Root was closed by the person
    before, upcoming, log = tab.queue.tracks, tab.queue.upcoming(), list(tab.log)
    find(tab, '3.mp3')
    assert shown(tab) == '3' and tab.status.text() == '1 of 8 songs'
    visible = [g.folder.name for g in tab._folder_rows if not g.isHidden()]
    assert visible == [tab._folder_rows[0].folder.name, 'Artist', 'Other'] and tab._folder_rows[0].isExpanded()
    find(tab, 'nothing like this')
    assert shown(tab) == '' and tab.status.text() == 'No song in the list matches “nothing like this”.'
    assert tab.queue.tracks == before and tab.queue.upcoming() is upcoming and tab.log == log
    tab.finder.close_box()
    assert shown(tab) == '123x4567' and not any(g.isHidden() for g in tab._folder_rows)
    assert not tab._folder_rows[0].isExpanded() and tab._folder_rows[1].isExpanded()     # as they were
    assert tab.status.text() == '' and tab.finder.isHidden()


def test_hidden_songs_are_never_removed_moved_or_sent(tab, monkeypatch, tmp_path):    # noqa: F811
    find(tab, '5.mp3')
    tab.table.clearSelection()
    group = next(g for g in tab._folder_rows if g.folder == OTHER)
    group.setSelected(True)                                     # the folder's row: only what is shown of it
    assert selected(tab) == '5'
    assert not tab.list_menu.can_move()
    tab.list_menu.move(-1)
    tab.list_menu.move_to_top()
    assert order(tab) == '123x4567'
    tab.remove_selected()
    assert order(tab) == '123x467' and tab.status.text() == 'Took 1 song off the list.'
    assert all(g.isHidden() for g in tab._folder_rows)          # the folder's other song is not one found
    tab.list_menu.undo()
    assert order(tab) == '123x4567' and shown(tab) == '5'
    tab.table.selectAll()
    assert selected(tab) == '5'
    tab.finder.close_box()
    assert selected(tab) == '5'


def test_play_next_of_a_found_song_leaves_its_hidden_neighbours_where_they_are(tab):    # noqa: F811
    tab.play_row(0)
    find(tab, '4.mp3')
    tab.table.clearSelection()
    next(g for g in tab._folder_rows if g.folder == OTHER).setSelected(True)
    tab.list_menu.play_next()
    assert order(tab) == '1423x567' and tab.queue.tracks[6 - 1].folder == OTHER and shown(tab) == '4'


def test_songs_added_while_finding_are_found_too(tab):    # noqa: F811
    find(tab, 'new')
    tab._loaded((loose('old.mp3', 'new.mp3'), []))
    assert shown(tab) == 'new'
    tab._loaded((songs_in(OTHER, 'new2.mp3'), []), play_now=True)
    assert shown(tab) == 'new2new' and playing_title(tab) == 'new2'


def test_the_keys(qtbot, tab):    # noqa: F811
    tab.set_big_view(True)
    tab.show()
    tab.activateWindow()
    qtbot.waitUntil(tab.isActiveWindow, timeout=5000)
    qtbot.keyClick(tab, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    box = tab.finder.box
    assert box.hasFocus() and not tab.big_view and tab.finder.isVisible()
    qtbot.keyClicks(box, 'mp3 6')
    assert shown(tab) == '6' and tab.log == []                  # the space was typed, it did not play
    qtbot.keyClick(box, Qt.Key.Key_Return)
    assert playing_title(tab) == '6'
    qtbot.keyClick(box, Qt.Key.Key_Down)
    assert tab.table.hasFocus() and selected(tab) == '6'
    qtbot.keyClick(tab.table, Qt.Key.Key_Escape)
    assert not tab.finder.isVisible() and tab.table.hasFocus() and shown(tab) == '123x4567' and selected(tab) == '6'
    qtbot.keyClick(tab, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClick(box, Qt.Key.Key_Escape)
    assert not tab.finder.isVisible() and tab.table.hasFocus()


def test_finding_in_a_long_list_is_quick(make_tab):    # noqa: F811
    tab = make_tab()    # noqa: F811
    tracks = [track for n in range(125) for track in songs_in(Path(f'/music/Ärtist {n}'), *(f'{i} söng.mp3' for i in range(40)))]
    tab._loaded((tracks, []))
    tab.resize(900, 700)
    tab.show()
    took = []
    for typed in ('s', 'so', 'son', 'song', 'song 7', 'song 77', ''):
        began = time.perf_counter()
        tab.finder.box.setText(typed)
        tab.table.viewport().grab()
        took.append(time.perf_counter() - began)
    print('typing in 5,000 songs, ms: ' + ' '.join(f'{t * 1000:.0f}' for t in took))
    assert max(took) < 1.0


@pytest.mark.parametrize('in_language', ['en', 'es-MX'], indirect=True)
@pytest.mark.parametrize('scale', [1.0, 1.3])
def test_the_box_never_makes_the_page_wider(qtbot, qapp, in_language, make_tab, scale):    # noqa: F811
    from core import theme
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), scale))
    try:
        tab = make_tab()    # noqa: F811
        tab._loaded((loose('a.mp3', 'b.mp3'), []))
        tab.resize(750, 560)                                    # the smallest window less the sidebar
        tab.show()
        qtbot.wait(20)
        plain = tab.scroll.widget().minimumSizeHint().width()
        tab.finder.open()
        tab.finder.box.setText('a')
        qtbot.wait(20)
        assert tab.scroll.widget().minimumSizeHint().width() == plain      # it goes under the buttons when it must
        assert tab.finder.geometry().right() < tab.add_row.width() and tab.finder.geometry().bottom() < tab.add_row.height()
    finally:
        qapp.setStyleSheet(old)
