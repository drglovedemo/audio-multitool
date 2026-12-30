"""A folder opened near the bottom of the Player's list scrolls so that its songs are seen (v.8.31.0)."""
from pathlib import Path

import pytest
from PySide6.QtCore import QPersistentModelIndex, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QApplication

from core import motion

from .test_list_speed import Engine, songs_in
from .test_ui import make_tab    # noqa: F401  (a fixture)

pytestmark = pytest.mark.gui
FOLDERS = 40


@pytest.fixture(params=['row by row', 'by pixels'])
def tab(request, make_tab, qtbot):    # noqa: F811
    tab = make_tab()
    tab.audio = Engine([])
    tab.resize(1000, 900)
    if request.param == 'by pixels':
        tab.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    tab.show()
    qtbot.waitExposed(tab)
    tracks = []
    for number in range(FOLDERS):
        count = 80 if number == 20 else 4
        tracks += songs_in(Path('/music') / f'Album {number}', *(f'{n}.mp3' for n in range(count)))
    tab._loaded((tracks, []))
    QApplication.processEvents()
    tab.table.verticalScrollBar().setValue(0)
    return tab


def rows(tab):
    return tab.table.groups()


def last_in_sight(tab):
    height = tab.table.viewport().height()
    return [group for group in rows(tab) if 0 <= tab.table.visualItemRect(group).top()
            and tab.table.visualItemRect(group).bottom() < height][-1]


def click(tab, group):
    slot = tab.table.arrow_slot(tab.table.indexFromItem(group))
    QTest.mouseClick(tab.table.viewport(), Qt.MouseButton.LeftButton, pos=slot.center())


def place(tab):
    return tab.table.verticalScrollBar().value()


def seen(tab, item):
    rect = tab.table.visualItemRect(item)
    return rect.top() >= 0 and rect.bottom() < tab.table.viewport().height()


def test_the_songs_of_a_folder_at_the_bottom_come_into_sight_and_no_further(tab):
    group = last_in_sight(tab)
    click(tab, group)
    end = tab.table._end(QPersistentModelIndex(tab.table.indexFromItem(group)))
    assert group.isExpanded() and place(tab) > 0 and all(seen(tab, group.child(n)) for n in range(4))
    assert 0 <= tab.table.viewport().height() - end < tab.table.visualItemRect(group).height()          # only as far as needed


def test_a_folder_longer_than_the_list_stops_with_its_row_at_the_top(tab):
    long = rows(tab)[20]
    tab.table.scrollToItem(long, QAbstractItemView.ScrollHint.PositionAtBottom)
    click(tab, long)
    assert long.isExpanded() and tab.table.visualItemRect(long).top() == 0


def test_nothing_scrolls_when_it_fits_or_closes_or_opens_by_itself(tab):
    first, low = rows(tab)[0], last_in_sight(tab)
    click(tab, first)
    assert first.isExpanded() and place(tab) == 0
    click(tab, first)
    low.setExpanded(True)                                       # as the app does it
    assert place(tab) == 0
    low.setExpanded(False)
    click(tab, low)
    there = place(tab)
    click(tab, low)
    assert not low.isExpanded() and place(tab) == there > 0
    tab.finder.box.setText('3')
    tab.finder.box.clear()
    tab._refill()
    assert place(tab) <= there


def test_it_is_one_movement_with_the_opening_and_turns_round(tab, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    group = last_in_sight(tab)
    top = tab.table.visualItemRect(group).bottom() + 1
    click(tab, group)
    slide, animation = tab.table._slide, motion.running(tab.table, 'fold')
    goal = tab.table.visualItemRect(group).bottom() + 1
    assert slide.bottom() == top and goal < top                 # it begins where the row was
    animation.setCurrentTime(animation.duration() // 2)
    assert goal < slide.bottom() < top
    click(tab, group)                                           # closed again half-way: back to where the list was
    assert tab.table._slide is slide and place(tab) == 0
    motion.running(tab.table, 'fold').setCurrentTime(motion.NORMAL)
    assert tab.table._slide is None and tab.table.visualItemRect(group).bottom() + 1 == top
    click(tab, group)
    motion.running(tab.table, 'fold').setCurrentTime(motion.NORMAL)
    assert tab.table.visualItemRect(group).bottom() + 1 == goal


def test_the_next_song_does_not_pull_the_list_away(tab):
    tab.play_row(0)
    QApplication.processEvents()
    group = last_in_sight(tab)
    click(tab, group)
    QApplication.processEvents()
    there = place(tab)
    assert there > 0 and not tab.follower.following
    tab.play_row(1)
    QApplication.processEvents()
    assert place(tab) == there


def test_opening_the_folder_of_the_playing_song_goes_on_following(tab):
    group = last_in_sight(tab)
    tab.play_track(group.child(0).payload)
    QApplication.processEvents()
    click(tab, group)
    QApplication.processEvents()
    assert place(tab) > 0 and tab.follower.following


def test_the_other_lists_are_left_alone():
    from core.foldertree import FolderTree
    from tools.player.rowlook import QueueTree
    assert QueueTree.reveals and not FolderTree.reveals
