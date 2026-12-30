"""Folder rows of the Player's list (v.8.23.0): a cover from a song inside, compact or roomy, and the tint on the closed folder that
holds the playing song."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from core import theme
from core.foldertree import GroupItem
from tools.player import logic
from tools.player.rowlook import playing_ground

from .test_covers import quiet, reads    # noqa: F401  (a fixture)
from .test_list_queue import colour_of
from .test_ui import make_tab    # noqa: F401  (a fixture)

pytestmark = pytest.mark.gui
MUSIC = Path('/m')


def track(folder, name, has_cover=True):
    return logic.PlayerTrack(MUSIC / folder / f'{name}.mp3', name, 'A', 'B', 1.0, folder=MUSIC, has_cover=has_cover)


@pytest.fixture
def tab(qtbot, make_tab, reads):    # noqa: F811
    tab = make_tab()
    tab.resize(900, 700)
    tab.show()
    qtbot.waitExposed(tab)
    tab._loaded(([track('one', 'bare', False), track('one', 'x'), track('one', 'y'), track('two', 'z', False)], []))
    tab.table.topLevelItem(0).setExpanded(True)
    return tab


def folder(tab, name) -> GroupItem:
    return next(g for g in tab.folder_rows() if g.title == name)


def test_a_folder_shows_the_first_cover_in_it_and_the_whole_music_folder_its_icon(qtbot, tab, reads):    # noqa: F811
    table = tab.table
    assert table.folder_cover(tab.table.topLevelItem(0)) == (False, None)
    placed, song = table.folder_cover(folder(tab, 'one'))
    assert placed and song.title == 'x'
    assert table.folder_cover(folder(tab, 'two')) == (True, None)          # the quiet square
    quiet(qtbot, tab)
    assert {name for name, _ in reads} == {'x.mp3'}                         # only what is on screen
    table.remove_payloads([song])
    assert table.folder_cover(folder(tab, 'one'))[1].title == 'y'           # another one when that song goes


def test_the_closed_folder_with_the_playing_song_has_the_tint(tab):
    one, two = folder(tab, 'one'), folder(tab, 'two')
    song = one.child(1).payload
    tab.play_track(song)
    tab._mark_all()
    one.setExpanded(False)
    assert tab.table.shown_playing() is one and tab._playing_cell() == tab.table.indexFromItem(one, 0)
    assert colour_of(tab, one, 0)[1] == playing_ground() == colour_of(tab, one, 3)[1]
    assert colour_of(tab, two, 0)[1] != playing_ground()
    one.setExpanded(True)
    assert tab.table.shown_playing() is tab.table.song_for(song) and colour_of(tab, one, 0)[1] != playing_ground()


def test_settings_switches_between_compact_and_roomy_at_once(qtbot, tab, reads):    # noqa: F811
    one = folder(tab, 'one')
    one.setExpanded(True)

    def heights():
        qtbot.wait(20)
        tab.table.viewport().grab()
        return [tab.table.visualItemRect(row).height() for row in (one, one.child(0), tab.table.topLevelItem(0))]
    low = heights()
    assert low[0] == low[1]
    tab.ctx.settings.update_section('player', folder_rows='roomy')
    high = heights()
    assert high[0] >= theme.FOLDER_ROW and high[1:] == low[1:]              # only the folders with a cover are higher
    quiet(qtbot, tab)
    assert {side for _track, side in tab.thumbs._done} >= {theme.FOLDER_COVER, theme.LIST_COVER}
    tab.ctx.settings.update_section('player', folder_rows='compact')
    assert heights() == low


def test_a_wrong_saved_value_is_compact(isolated_settings):
    logic.save_options(folder_rows='huge')
    assert logic.options()['folder_rows'] == 'compact'


def test_a_long_roomy_list_is_quick(qtbot, tab):
    tab.ctx.settings.update_section('player', folder_rows='roomy')
    tab._loaded(([track(f'f{n // 10}', str(n)) for n in range(5000)], []))
    for group in tab.folder_rows():
        group.setExpanded(True)
    tab.table.viewport().grab()
    bar, took = tab.table.verticalScrollBar(), []
    for step in range(30):
        began = time.perf_counter()
        bar.setValue(bar.maximum() * step // 30)
        tab.table.viewport().grab()
        took.append(time.perf_counter() - began)
    print(f'roomy, 5,000 songs: {sorted(took)[15] * 1000:.1f} ms a step, slowest {max(took) * 1000:.1f} ms')
    assert sorted(took)[15] < 0.2


def test_monochrome_has_no_stripes_and_the_others_keep_theirs(tab, qapp):
    old = qapp.styleSheet(), theme._state['skin'], qapp.font()
    try:
        theme.apply('dark', skin='mono')
        assert not tab.table.alternatingRowColors()
        theme.apply('dark', skin='jukebox')
        assert tab.table.alternatingRowColors()
    finally:
        theme.apply('light', skin=old[1])
        qapp.setStyleSheet(old[0])
        qapp.setFont(old[2])
