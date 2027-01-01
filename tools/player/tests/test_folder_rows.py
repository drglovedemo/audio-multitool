"""The rows of the Player's list (v.8.23.0): a folder's cover from a song inside, compact or roomy, and the tint on the closed folder that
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
    length = 3                                            # v.9.2.1: no quiet words on the tint, like the song's own row
    assert colour_of(tab, one, length)[0] == theme.LIST_TEXT.lower() and colour_of(tab, two, length)[0] == theme.LIST_DIM.lower()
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
    assert len(set(low)) == 1
    tab.ctx.settings.update_section('player', folder_rows='roomy')
    high = heights()
    assert high[0] >= theme.ROOMY_ROW and len(set(high)) == 1               # every row
    quiet(qtbot, tab)
    assert {side for _track, side in tab.thumbs._done} >= {theme.ROOMY_COVER, theme.LIST_COVER}
    tab.ctx.settings.update_section('player', folder_rows='compact')
    assert heights() == low


def picture(tab):
    tab.table.viewport().grab()
    return tab.table.viewport().grab().toImage()


@pytest.mark.parametrize('elsewhere', [False, True])
def test_roomy_changes_a_list_without_folders(qtbot, make_tab, reads, elsewhere):    # noqa: F811
    """v.8.23.0 changed only folder rows: with loose songs the switch did nothing. ``elsewhere``: switched on another page."""
    tab = make_tab()
    tab.resize(900, 700)
    tab.show()
    qtbot.waitExposed(tab)
    tab._loaded(([logic.PlayerTrack(MUSIC / f'{n}.mp3', n, 'A', 'B', 1.0, has_cover=True) for n in 'abc'], []))
    assert not tab.folder_rows()
    quiet(qtbot, tab)
    before = picture(tab)
    if elsewhere:
        tab.hide()
    tab.ctx.settings.update_section('player', folder_rows='roomy')
    tab.show()
    qtbot.waitExposed(tab)
    quiet(qtbot, tab)
    assert [tab.table.visualItemRect(song).height() for song in tab.table.songs()] == [theme.ROOMY_ROW] * 3
    assert picture(tab) != before


def test_the_row_at_the_top_stays_there(tab):
    tab._loaded(([track('long', str(n)) for n in range(300)], []))
    for group in tab.folder_rows():
        group.setExpanded(True)
    tab.table.viewport().grab()
    tab.table.verticalScrollBar().setValue(tab.table.verticalScrollBar().maximum() // 2)
    top = tab.table.itemAt(1, 1)
    tab.ctx.settings.update_section('player', folder_rows='roomy')
    assert tab.table.itemAt(1, 1) is top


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
