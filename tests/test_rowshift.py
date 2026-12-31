"""Songs join, leave and move in a list smoothly (core/rowshift.py, v.8.28.0), seen in the Player's list."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import motion
from tools.player import ui
from tools.player.tests.test_list_speed import OTHER, ROOT, Engine, loose, songs_in
from tools.player.tests.test_ui import make_tab    # noqa: F401  (a fixture)
from tools.player.tests.conftest import fakes    # noqa: F401  (a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(make_tab, qtbot, monkeypatch):    # noqa: F811
    tab = make_tab()
    tab.audio = Engine([])
    tab.resize(1000, 900)
    tab.show()
    qtbot.waitExposed(tab)
    tab._loaded((loose(*(f'{n}.mp3' for n in range(8))), []))
    monkeypatch.setenv(motion.ENV, 'on')
    return tab


def pick(tab, *names):
    tab.table.clearSelection()
    for track in tab.queue.tracks:
        if track.title in names:
            tab.table.song_for(track).setSelected(True)


def tops(tab):
    """Where each song is seen now."""
    shift, table = tab.table._shift, tab.table
    rows = shift.places() if shift is not None else table._rows_in_sight()
    names = {id(track): track.title for track in [*tab.queue.tracks, *table._held.values()]}
    return {names.get(key, key): row.top for key, row in rows.items()}


def at(tab, part):
    animation = motion.running(tab.table, 'shift')
    animation.setCurrentTime(round(animation.duration() * part))


def hold(tab):
    """The movement stands still until ``at`` moves it on. By the clock it lasts 250 ms, and on a busy computer one step of a test can
    take longer: then it had ended by itself (v.8.42.0 to v.8.44.0, on the Mac)."""
    motion.running(tab.table, 'shift').pause()


def test_a_song_that_leaves_fades_and_the_ones_below_move_up(tab):
    before = tops(tab)
    high = before['3'] - before['2']
    pick(tab, '3')
    tab.remove_selected()
    assert [t.title for t in tab.queue.tracks] == ['0', '1', '2', '4', '5', '6', '7']        # the list itself: at once
    assert motion.running(tab.table, 'shift').duration() == motion.LONG == 250
    assert tops(tab) == before
    at(tab, 0.5)
    now = tops(tab)
    assert now['2'] == before['2'] and before['4'] - high < now['4'] < before['4'] and now['3'] == before['3']
    at(tab, 1)
    after = tops(tab)
    assert tab.table._shift is None and after['4'] == before['3'] and '3' not in after
    assert not tab.table._row_names and not tab.table._held                                 # nothing is kept


def test_songs_that_come_fade_in_and_undo_makes_room(tab):
    before = tops(tab)
    pick(tab, '3')
    tab.remove_selected()
    at(tab, 1)
    tab.list_menu.undo()
    shift = tab.table._shift
    assert len(shift.come) == 1 and tops(tab)['4'] == before['3']
    at(tab, 0.5)
    assert before['3'] < tops(tab)['4'] < before['4']
    at(tab, 1)
    assert tops(tab) == before
    tab._loaded((loose('new.mp3'), []))
    assert list(tab.table._shift.come.values())[0].top > before['7'] and not tab.table._shift.gone
    at(tab, 1)


def test_quick_deletes_go_on_from_what_is_seen(tab):
    before = tops(tab)
    pick(tab, '2')
    tab.remove_selected()
    at(tab, 0.3)
    seen = tops(tab)
    tab.remove_selected()                       # the next one is selected by itself
    assert tops(tab) == pytest.approx(seen)
    at(tab, 1)
    assert tops(tab)['4'] == before['2'] and tab.table._shift is None


def test_a_folder_that_loses_its_first_song_stays_the_same_row(tab):
    tab._loaded((songs_in(ROOT, 'a.mp3', 'b.mp3') + songs_in(OTHER, 'c.mp3'), []))
    at(tab, 1)
    folder = tab._folder_rows[0]
    folder.setExpanded(True)
    pick(tab, 'a')
    tab.remove_selected()
    shift = tab.table._shift
    assert len(shift.gone) == 1 and not shift.come
    at(tab, 1)
    tab.list_menu.undo()                        # drawn again: the folder is another row object, but the same folder
    shift = tab.table._shift
    assert len(shift.come) == 1 and not shift.gone
    at(tab, 1)


def test_moved_songs_glide(tab):
    before = tops(tab)
    pick(tab, '6')
    tab.list_menu.move_to_top()
    assert not tab.table._shift.come and not tab.table._shift.gone and tops(tab) == before
    at(tab, 1)
    assert tops(tab)['6'] == before['0'] and tops(tab)['0'] == before['1']


def test_an_emptied_list_goes_over_as_a_whole(tab):
    tab.clear_list()
    assert tab.table._shift is not None and not tab.table._shift.moves
    at(tab, 0.5)
    tab.table._shift.grab()                     # (draws)
    at(tab, 1)
    assert tab.table._shift is None and not tab.queue.tracks


def test_the_scroll_bar_may_come_and_go(tab):
    """v.8.28.0, before its release: with a scroll bar that went, the list changed at once."""
    bar = tab.table.verticalScrollBar()
    wide = tab.table.viewport().width()         # (before: the bar may be there at once, then this was measured too late, on the Mac v.8.42.0 to v.9.0.0)
    assert not bar.isVisible()
    tab._loaded((loose(*(f'more {n}.mp3' for n in range(60))), []))
    hold(tab)
    QApplication.processEvents()                # (or it comes a moment later)
    assert bar.isVisible() and tab.table.viewport().width() < wide and tab.table._shift.come
    assert tab.table._shift.size() == tab.table.viewport().size()
    at(tab, 1)
    tab.clear_list()
    hold(tab)
    QApplication.processEvents()
    assert not bar.isVisible() and tab.table._shift is not None
    at(tab, 1)
    tab.list_menu.undo()
    hold(tab)
    QApplication.processEvents()
    assert bar.isVisible() and tab.table._shift is not None
    at(tab, 1)


def test_using_the_list_ends_it_at_once(tab):
    def click():
        QTest.mouseClick(tab.table.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(200, 5))
    for use in (click, lambda: QTest.keyClick(tab.table, Qt.Key.Key_Down), lambda: tab.table.resize(tab.table.width() - 9, 300)):
        pick(tab, tab.queue.tracks[-1].title)
        tab.remove_selected()
        assert tab.table._shift is not None
        use()
        QApplication.processEvents()
        assert tab.table._shift is None and motion.running(tab.table, 'shift') is None


def test_without_motion_or_out_of_sight_nothing_is_drawn_over_the_list(tab, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'off')
    pick(tab, '1')
    tab.remove_selected()
    assert tab.table._shift is None
    monkeypatch.setenv(motion.ENV, 'on')
    tab.hide()
    pick(tab, '2')
    tab.remove_selected()
    assert tab.table._shift is None and len(tab.queue.tracks) == 6


def test_what_is_seen_starts_as_the_old_list_and_ends_as_the_new_one(tab):
    view = tab.table.viewport()
    old = view.grab().toImage()
    pick(tab, '3')
    chosen = view.grab().toImage()
    tab.remove_selected()
    first = view.grab().toImage()
    differ = [(x, y) for y in range(first.height()) for x in range(0, first.width(), 3) if first.pixel(x, y) != chosen.pixel(x, y)]
    assert not differ, (differ[0], differ[-1], len(differ), first.pixelColor(*differ[0]).name(), chosen.pixelColor(*differ[0]).name(), tops(tab))
    assert chosen != old
    animation = motion.running(tab.table, 'shift')
    tab.table._shift.step(1.0)
    last = view.grab().toImage()
    animation.setCurrentTime(animation.duration())
    assert view.grab().toImage() == last


# ----- the cover -----

def flat(colour):
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    return image


def seen(view):
    return view.grab().toImage().pixelColor(view.square().center().toPoint())


def test_the_cover_goes_straight_over_and_never_through_the_grey_square(tab):
    view = tab.cover
    view.set_image(flat('#ffffff'))
    view.set_image(flat('#ffffff'), animate=True)
    animation = motion.running(view, 'cover')
    assert animation.duration() == motion.COVER == 350
    for part in range(1, 10):
        animation.setCurrentTime(35 * part)
        assert seen(view).name() == '#ffffff'
    view.set_image(flat('#000000'), animate=True)
    motion.running(view, 'cover').setCurrentTime(175)
    half = seen(view).lightness()
    assert 100 < half < 155
    view.set_image(flat('#ffffff'), animate=True)               # another song half-way: on from what is seen
    assert abs(seen(view).lightness() - half) <= 2
    motion.running(view, 'cover').setCurrentTime(350)
    assert seen(view).name() == '#ffffff' and view._before is None and view._now is None


def test_the_side_menus_cover_waits_for_the_next_one(tab, qtbot, monkeypatch):
    from tools.player.compact import CompactPlayer
    small = CompactPlayer(tab, cover_size=48)
    qtbot.addWidget(small)
    monkeypatch.setattr(tab, '_load_cover', lambda track: None)     # read later, below
    first, second = tab.queue.tracks[:2]
    first.has_cover = second.has_cover = True
    tab.queue.select(0)
    tab._show_now_playing(first)
    tab._show_cover(first, flat('#ff0000'))
    small.sync()
    assert small.cover.has_image()
    tab.queue.select(1)
    tab._show_now_playing(second)
    small.sync()
    assert small.cover.has_image()                                  # still the first one
    tab._show_cover(second, None)                                   # it could not be read after all
    small.sync()
    assert not small.cover.has_image()
