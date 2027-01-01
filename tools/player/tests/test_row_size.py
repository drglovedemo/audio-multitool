"""The grip above the covers of the Player's list (v.8.33.0): the size of its rows and covers."""
from __future__ import annotations

import time

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFontMetrics, QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QStyleOptionViewItem

from core import theme
from tools.player import covers, logic
from tools.player.rowlook import row_height, text_growth

from .test_covers import quiet, reads    # noqa: F401  (a fixture)
from .test_folder_rows import tab, track    # noqa: F401  (a fixture)
from .test_ui import make_tab    # noqa: F401  (a fixture)

pytestmark = pytest.mark.gui


def rows(tab):    # noqa: F811
    tab.table.viewport().grab()
    return {tab.table.visualItemRect(row).height() for row in [*tab.folder_rows(), *tab.table.songs()]
            if tab.table.visualItemRect(row).isValid() and not tab.table.visualItemRect(row).isEmpty()}


def drag(tab, *steps, let_go=True):    # noqa: F811
    grip, start = tab.row_size, QPoint(12, 12)
    QTest.mousePress(grip, Qt.MouseButton.LeftButton, pos=start)
    for step in steps:
        QTest.mouseMove(grip, start + QPoint(0, step))
    if let_go:
        QTest.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=start + QPoint(0, steps[-1]))


def test_the_presets_fit_the_one_rule_for_heights():
    assert row_height(24) == 30 and row_height(theme.ROOMY_COVER) == theme.ROOMY_ROW
    heights = [row_height(side) for side in range(logic.ROW_COVER_LEAST, logic.ROW_COVER_MOST + 1)]
    assert heights == sorted(set(heights))                  # every step of the grip is seen


def test_dragging_changes_every_row_and_is_remembered(tab):    # noqa: F811
    tab.folder_rows()[1].setExpanded(True)
    drag(tab, 10, 40)
    assert tab.row_size.side == 64 and rows(tab) == {row_height(64)} and logic.options()['row_cover'] == 64
    drag(tab, 500)
    assert tab.row_size.side == 96 and rows(tab) == {row_height(96)}
    drag(tab, -500)
    assert tab.row_size.side == 20 and logic.options()['row_cover'] == 20 and rows(tab) == {tab.table.visualItemRect(tab.folder_rows()[0]).height()}
    assert max(rows(tab)) < 30


def test_a_double_click_goes_back_to_the_usual_size_also_for_who_chose_roomy_once(tab):    # noqa: F811
    tab.ctx.settings.update_section('player', folder_rows='roomy')
    drag(tab, 30)
    assert tab.row_size.side == 62
    QTest.mouseDClick(tab.row_size, Qt.MouseButton.LeftButton)
    assert tab.row_size.side == theme.ROOMY_COVER and logic.options()['row_cover'] is None and not tab.row_size.dragging


def test_dragging_never_jumps_whichever_way_the_mouse_goes(tab):    # noqa: F811
    """v.9.1.1: down and to the left at once, the size jumped from bigger to smaller where the one way overtook the other."""
    grip, start, last = tab.row_size, QPoint(12, 12), None
    QTest.mousePress(grip, Qt.MouseButton.LeftButton, pos=start)
    for x, y in [(n, n) for n in range(0, 31)] + [(30, 30 - n) for n in range(0, 61)] + [(30 - n, -30) for n in range(0, 61)] + [(-30, n - 30) for n in range(0, 61)]:
        QTest.mouseMove(grip, start + QPoint(x, y))
        assert last is None or abs(tab.row_size.side - last) <= 2, (x, y)
        last = tab.row_size.side
    QTest.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=start)


def test_the_keyboard(tab):    # noqa: F811
    tab.row_size.setFocus()
    before = tab.row_size.side
    QTest.keyClick(tab.row_size, Qt.Key.Key_Down)
    QTest.keyClick(tab.row_size, Qt.Key.Key_Right)
    assert tab.row_size.side == before + 8 == logic.options()['row_cover']
    QTest.keyClick(tab.row_size, Qt.Key.Key_Up)
    assert tab.row_size.side == before + 4
    QTest.keyClick(tab.row_size, Qt.Key.Key_Return)
    assert tab.row_size.side == before and logic.options()['row_cover'] is None
    chain = tab.layouts._focus_chain()
    assert chain.index(tab.row_size) + 1 == chain.index(tab.table)


def test_choosing_in_settings_ends_the_own_size_and_other_settings_do_not(tab, isolated_settings):    # noqa: F811
    drag(tab, 40)
    logic.save_options(volume=33)
    assert tab.row_size.side == 64
    tab.ctx.settings.update_section('player', folder_rows='roomy', row_cover=None)
    assert tab.row_size.side == theme.ROOMY_COVER


@pytest.mark.parametrize('saved, shown', [(5, 20), (1000, 96), ('big', None), (True, None), (float('nan'), None)])
def test_a_wrong_saved_size(isolated_settings, saved, shown):
    logic.save_options(row_cover=saved)
    assert logic.options()['row_cover'] == shown


def test_the_top_row_stays_while_dragging_down_and_back(tab):    # noqa: F811
    tab._loaded(([track('long', str(n)) for n in range(300)], []))
    for group in tab.folder_rows():
        group.setExpanded(True)
    tab.table.viewport().grab()
    bar = tab.table.verticalScrollBar()
    bar.setValue(bar.maximum() // 2)
    top = tab.table.itemAt(1, 1)
    drag(tab, 20, 70, let_go=False)
    assert tab.table.itemAt(1, 1) is top
    QTest.mouseMove(tab.row_size, QPoint(12, 8))
    assert tab.table.itemAt(1, 1) is top
    QTest.mouseRelease(tab.row_size, Qt.MouseButton.LeftButton)


def test_a_row_that_is_half_scrolled_away_stays_so(tab):    # noqa: F811
    tab._loaded(([track('long', str(n)) for n in range(300)], []))
    for group in tab.folder_rows():
        group.setExpanded(True)
    tab.table.viewport().grab()
    tab.table.setVerticalScrollMode(tab.table.ScrollMode.ScrollPerPixel)        # as on a Mac; on Windows a list moves by whole rows
    bar, seen = tab.table.verticalScrollBar(), []
    bar.setValue(bar.maximum() // 2)
    place = tab.table.visualItemRect(tab.table.itemAt(1, 1))
    bar.setValue(bar.value() + place.top() + place.height() // 2)               # half of the top row
    top = tab.table.itemAt(1, 1)
    for step in (1, 2, 20, 45, 3):
        drag(tab, step, let_go=False)
        place = tab.table.visualItemRect(top)
        seen.append(-place.top() / place.height())
        QTest.mouseRelease(tab.row_size, Qt.MouseButton.LeftButton)
    assert all(0.4 < part < 0.6 for part in seen), seen


def test_a_folder_opening_or_rows_gliding_meanwhile_end_at_once(tab, monkeypatch):    # noqa: F811
    from core import motion
    monkeypatch.setattr(motion, 'enabled', lambda: True)
    one = tab.folder_rows()[1]
    with tab.table.folding(tab.table.indexFromItem(one)):
        one.setExpanded(not one.isExpanded())
    assert tab.table._slide is not None
    drag(tab, 20)
    assert tab.table._slide is None
    one.setExpanded(True)
    tab.table.viewport().grab()
    with tab.table.shifting():
        tab.table.remove_payloads([one.child(0).payload])
    assert tab.table._shift is not None
    drag(tab, 20)
    assert tab.table._shift is None


def test_covers_are_read_again_only_when_let_go(qtbot, tab, reads):    # noqa: F811
    tab.folder_rows()[1].setExpanded(True)
    quiet(qtbot, tab)
    before = len(reads)
    drag(tab, 10, 20, 30, 40, let_go=False)
    quiet(qtbot, tab)
    assert len(reads) == before
    QTest.mouseRelease(tab.row_size, Qt.MouseButton.LeftButton)
    quiet(qtbot, tab)
    assert len(reads) > before and 64 in {side for _track, side in tab.thumbs._done}


def test_kept_covers_are_limited_by_memory(tab, monkeypatch):    # noqa: F811
    thumbs, picture = tab.thumbs, QPixmap.fromImage(QImage(192, 192, QImage.Format.Format_ARGB32_Premultiplied))
    songs = [track('many', str(n)) for n in range(600)]
    for song in songs:
        thumbs._keep(song, 96, picture)
    assert thumbs._bytes <= covers.KEPT_BYTES and 100 < len(thumbs._done) < 300
    assert thumbs._bytes == sum(covers._bytes(kept) for kept in thumbs._done.values())
    assert (songs[-1], 96) in thumbs._done and (songs[0], 96) not in thumbs._done and songs[0] not in thumbs._sizes


def test_letters_grow_with_the_rows_and_pixel_letters_in_whole_steps(monkeypatch):
    assert text_growth(None) == text_growth(24) == text_growth(32) == 1 < text_growth(41) < text_growth(64)
    assert all(text_growth(side) == pytest.approx(row_height(side) / theme.ROOMY_ROW) for side in range(32, 97))
    from dataclasses import replace
    monkeypatch.setattr(theme, 'skin', lambda real=theme.skin(): replace(real, text_step=12))
    assert text_growth(64) == 1 and text_growth(96) == 2


def test_bigger_letters_fit_their_rows_and_the_length_column(tab):    # noqa: F811
    tab.columns.own.clear()
    before = tab.table.columnWidth(3)
    tab.row_size.choose(96)
    title = tab.titles
    option = QStyleOptionViewItem()
    option.initFrom(tab.table)
    title.initStyleOption(option, tab.table.model().index(0, 0))
    letters = QFontMetrics(option.font)
    assert 2 * letters.height() <= row_height(96)               # a folder's two lines
    assert before * 1.9 < tab.table.columnWidth(3) and letters.horizontalAdvance('83:45') < tab.table.columnWidth(3) - 16
    tab.row_size.reset()
    assert tab.table.columnWidth(3) == before


def test_dragging_in_a_long_list_is_quick(tab):    # noqa: F811
    tab._loaded(([track(f'f{n // 10}', str(n)) for n in range(5000)], []))
    for group in tab.folder_rows():
        group.setExpanded(True)
    tab.table.viewport().grab()
    took = []
    drag(tab, 1, let_go=False)
    for step in range(2, 42):
        began = time.perf_counter()
        QTest.mouseMove(tab.row_size, QPoint(12, 12 + step))
        tab.table.viewport().grab()
        took.append(time.perf_counter() - began)
    QTest.mouseRelease(tab.row_size, Qt.MouseButton.LeftButton)
    print(f'dragging, 5,000 songs: {sorted(took)[20] * 1000:.1f} ms a step, slowest {max(took) * 1000:.1f} ms')
    assert sorted(took)[20] < 0.2
