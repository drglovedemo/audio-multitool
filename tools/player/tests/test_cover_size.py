"""The page's cover: dragged bigger or smaller by its corner, the list gives or takes the room (v.8.14.0)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from tools.player import coversize, logic
from tools.player.tests.test_ui import fill, make_tab     # noqa: F401 (a fixture)

pytestmark = pytest.mark.gui
LEFT, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


@pytest.fixture
def tab(qtbot, make_tab):                           # noqa: F811
    page = make_tab()
    page.resize(1300, 900)
    page.show()
    qtbot.waitExposed(page)
    fill(page, 'a.mp3', 'b.mp3')
    settle()
    return page


def settle():
    for _ in range(5):
        QApplication.processEvents()


def drag(qtbot, tab, dx, dy):
    grip = tab.cover_size.grip
    grip.show()
    start = QPoint(10, 10)
    qtbot.mousePress(grip, LEFT, NONE, start)
    corner = grip.mapToGlobal(start) + QPoint(dx, dy)
    for part in (0.5, 1.0):                         # the grip moves along with the corner
        at = grip.mapToGlobal(start) + (corner - grip.mapToGlobal(start)) * part
        QApplication.sendEvent(grip, QMouseEvent(QEvent.Type.MouseMove, QPointF(grip.mapFromGlobal(at)), QPointF(at),
                                                 LEFT, LEFT, NONE))
        settle()
    qtbot.mouseRelease(grip, LEFT, NONE, start)
    settle()


def middle(tab, widget):
    return widget.mapTo(tab, widget.rect().center()).x()


def test_dragging_the_corner_moves_room_between_the_cover_and_the_list(qtbot, tab):
    side, rows = tab.cover.width(), tab.table.height()
    assert side == logic.COVER_SIZE == tab.cover.height()
    drag(qtbot, tab, 100, 100)
    assert tab.cover.width() == tab.cover.height() == side + 100
    assert tab.table.height() == rows - 100
    assert abs(middle(tab, tab.play_button) - middle(tab, tab.table)) <= 2          # still in the middle of the page
    assert logic.options()['cover_size'] == side + 100                              # remembered
    drag(qtbot, tab, -120, -120)
    assert tab.cover.width() == side - 20 and tab.table.height() == rows + 20
    drag(qtbot, tab, -500, -500)
    assert tab.cover.width() == logic.COVER_LEAST


def test_it_never_reaches_the_play_buttons_nor_squeezes_the_list_away(qtbot, tab):
    drag(qtbot, tab, 3000, 3000)
    corner = tab.cover.mapTo(tab, QPoint(tab.cover.width(), 0)).x()
    assert tab.cover.width() > 250 and corner < tab.shuffle_button.mapTo(tab, QPoint(0, 0)).x()
    assert tab.table.height() >= tab.table.minimumHeight() and tab.scroll.verticalScrollBar().maximum() == 0


def test_a_small_window_borrows_the_room_and_gives_it_back(qtbot, tab):
    drag(qtbot, tab, 200, 200)
    big = tab.cover.width()
    tab.resize(960, 560)
    settle()
    assert logic.COVER_SIZE <= tab.cover.width() < big
    tab.eq_panel.toggle_button.click()              # the sliders need room too
    settle()
    assert tab.cover.width() == logic.COVER_SIZE
    tab.eq_panel.toggle_button.click()
    tab.resize(1300, 900)
    settle()
    assert tab.cover.width() == big == logic.options()['cover_size']


def test_the_songs_name_keeps_its_room_in_a_narrow_window(tab):
    tab.resize(694, 504)
    settle()
    assert tab.scroll.horizontalScrollBar().maximum() == 0
    # how wide the buttons beside it are depends on the computer's letters
    assert tab.now_words.width() >= coversize.WORDS_LEAST or tab.cover.width() == logic.COVER_LEAST
    assert logic.COVER_LEAST <= tab.cover.width() <= logic.COVER_SIZE


def test_a_double_click_brings_the_usual_size_back_and_the_size_survives_a_restart(qtbot, tab, make_tab):    # noqa: F811
    drag(qtbot, tab, 150, 150)
    again = make_tab()
    again.resize(1300, 900)
    again.show()
    settle()
    assert again.cover.width() == logic.COVER_SIZE + 150
    qtbot.mouseDClick(tab.cover_size.grip, LEFT)
    settle()
    assert tab.cover.width() == logic.options()['cover_size'] == logic.COVER_SIZE


@pytest.mark.parametrize('bad', ['x', None, True, float('nan'), -5])
def test_a_damaged_saved_size_is_put_right(isolated_settings, bad):
    logic.save_options(cover_size=bad)
    assert logic.options()['cover_size'] in (logic.COVER_SIZE, logic.COVER_LEAST)


def test_the_corner_takes_double_clicks_also_where_every_click_arrives_twice(tab):
    from core.widgets import _KeyGuard
    grip, handle = tab.cover_size.grip, tab.windowHandle()
    grip.show()
    assert _KeyGuard._takes_double(handle, grip.mapTo(tab, QPoint(5, 5)))
    assert not _KeyGuard._takes_double(handle, tab.play_button.mapTo(tab, QPoint(5, 5)))
