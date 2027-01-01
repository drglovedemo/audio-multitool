"""The page's cover: its size (dragged by its corner, the list gives or takes the room, v.8.14.0) and its place (v.8.15.0)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from core.narrow import OneLine
from tools.player import coversize, logic
from tools.player.tests.test_ui import fill, make_tab     # noqa: F401 (a fixture)

pytestmark = pytest.mark.gui
LEFT, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


@pytest.fixture
def tab(qtbot, make_tab):                           # noqa: F811
    """The cover on the left: there its usual size costs the list nothing."""
    logic.save_options(cover_place='left')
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


@pytest.mark.parametrize(('place', 'turn', 'most'), [('left', 1, 2), ('centre', 1, 3), ('right', -1, 2)])
def test_dragging_never_jumps_whichever_way_the_mouse_goes(qtbot, tab, place, turn, most):
    """v.9.1.1: to the right and up at once, the size jumped by up to 222 px where the one way overtook the other."""
    tab.cover_size.choose_place(place)
    settle()
    drag(qtbot, tab, 0, 60)
    grip, last = tab.cover_size.grip, None
    grip.show()
    start = grip.mapToGlobal(QPoint(10, 10))
    qtbot.mousePress(grip, LEFT, NONE, QPoint(10, 10))
    for x, y in [(n, n) for n in range(41)] + [(40, 40 - n) for n in range(81)] + [(40 - n, -40) for n in range(81)] + [(-40, n - 40) for n in range(81)]:
        at = QPointF(start + QPoint(turn * x, y))
        QApplication.sendEvent(grip, QMouseEvent(QEvent.Type.MouseMove, QPointF(grip.mapFromGlobal(at)), at, LEFT, LEFT, NONE))
        QApplication.processEvents()
        assert last is None or abs(tab.cover.width() - last) <= most, (x, y)
        last = tab.cover.width()
    qtbot.mouseRelease(grip, LEFT, NONE, QPoint(10, 10))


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
    tab.resize(560, 504)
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


# ----- its place (v.8.15.0) -----

def spots(tab):
    """(left edge, middle, right edge, top, bottom) in the page."""
    def of(widget):
        at = widget.mapTo(tab, QPoint(0, 0))
        return at.x(), at.x() + widget.width() / 2, at.x() + widget.width(), at.y(), at.y() + widget.height()
    return {name: of(getattr(tab, name)) for name in
            ('cover', 'now_words', 'play_button', 'volume_slider', 'table', 'shuffle_button', 'repeat_button')}


def slide(tab, dx, release=True):
    """Drag the cover itself sideways."""
    cover = tab.cover
    start = cover.mapToGlobal(QPoint(30, 30))
    def send(kind, at, buttons=LEFT):
        QApplication.sendEvent(cover, QMouseEvent(kind, QPointF(cover.mapFromGlobal(at)), QPointF(at),
                                                  LEFT if kind != QEvent.Type.MouseMove else Qt.MouseButton.NoButton, buttons, NONE))
    send(QEvent.Type.MouseButtonPress, start)
    for part in (0.25, 0.5, 0.75, 1.0):
        send(QEvent.Type.MouseMove, start + QPoint(round(dx * part), 0))
        settle()
    if release:
        send(QEvent.Type.MouseButtonRelease, start + QPoint(dx, 0), Qt.MouseButton.NoButton)
        settle()


def check_place(tab, place):
    at = spots(tab)
    assert tab.cover_size.place == place
    assert abs(at['play_button'][1] - at['table'][1]) <= 2                  # the play buttons: always in the middle
    if place == 'centre':
        assert abs(at['cover'][1] - at['table'][1]) <= 1
        assert at['cover'][4] < at['now_words'][3] and at['now_words'][4] < at['play_button'][3]      # under each other
        assert abs(at['now_words'][1] - at['table'][1]) <= 1 and tab.title_label.alignment() & Qt.AlignmentFlag.AlignHCenter
    elif place == 'left':
        assert at['cover'][0] == at['table'][0] and at['cover'][2] < at['now_words'][0] + 17
        assert at['volume_slider'][0] > at['repeat_button'][2]
        assert at['cover'][4] == at['play_button'][4]                       # as high as the name and the keys together
    else:
        assert abs(at['cover'][2] - at['table'][2]) <= 1 and tab.title_label.alignment() & Qt.AlignmentFlag.AlignRight
        assert at['volume_slider'][2] < at['shuffle_button'][0] and at['cover'][0] > at['repeat_button'][2]


def test_a_new_player_has_the_cover_in_the_middle_above_the_name_and_the_keys(qtbot, make_tab):     # noqa: F811
    page = make_tab()
    page.resize(1300, 900)
    page.show()
    fill(page, 'a.mp3')
    settle()
    check_place(page, 'centre')
    assert page.cover.width() == logic.COVER_SIZE


def test_dragging_the_cover_snaps_it_left_centre_and_right(qtbot, tab):
    check_place(tab, 'left')
    slide(tab, 60)                                  # not half-way to the middle: it stays
    check_place(tab, 'left')
    slide(tab, 500)
    check_place(tab, 'centre')
    slide(tab, 500)
    check_place(tab, 'right')
    assert logic.options()['cover_place'] == 'right'                        # remembered
    slide(tab, -1100)
    check_place(tab, 'left')


def test_settings_moves_it_too_and_the_corner_works_everywhere(qtbot, tab):
    for place, dx in (('centre', 50), ('right', -100)):
        tab.ctx.settings.update_section('player', cover_place=place)        # what Settings does
        settle()
        check_place(tab, place)
        side = tab.cover.width()
        drag(qtbot, tab, dx, 0)
        assert tab.cover.width() == side + 100
        check_place(tab, place)
        drag(qtbot, tab, 0, -100)


def test_a_low_window_shows_a_centred_cover_on_the_left_meanwhile(qtbot, tab):
    tab.ctx.settings.update_section('player', cover_place='centre')
    settle()
    tab.resize(1000, 480)
    settle()
    check_place(tab, 'left')
    assert logic.options()['cover_place'] == 'centre'
    tab.resize(1300, 900)
    settle()
    check_place(tab, 'centre')


@pytest.mark.parametrize('bad', ['top', None, 3, ['left']])
def test_a_damaged_saved_place_is_put_right(isolated_settings, bad):
    logic.save_options(cover_place=bad)
    assert logic.options()['cover_place'] == 'centre'


def test_the_page_buttons_drop_their_words_before_the_add_buttons_wrap(qtbot, tab):
    buttons = tab.edit_button, tab.view_button, tab.mini_button
    tab.resize(1600, 900)
    settle()
    assert all(b.text() for b in buttons)
    height = tab.add_row.height()
    tab.resize(tab.layouts.words[0].row.sizeHint().width() + tab.layouts.words[0].margins - 10, 900)      # just too narrow for the words
    settle()
    assert not any(b.text() for b in buttons) and tab.add_row.height() == height
    assert all(b.accessibleName() and b.accessibleName() in b.toolTip() for b in buttons)      # still named


@pytest.mark.parametrize('place', ['centre', 'left'])
def test_the_scroll_bar_and_the_buttons_words_never_take_turns_for_ever(qtbot, make_tab, monkeypatch, place):     # noqa: F811
    """GitHub's Mac run (v.8.15.0): at widths where the words fitted only without the scroll bar, the bar took the words
    away, the page then fitted, the bar went, the words came back, and so on until the stack was full."""
    fits = []
    for kind in (OneLine, coversize.CoverSize):
        def fit(self, real=kind.fit):
            fits.append(kind)
            if len(fits) < 300:                     # the old fault ends as a failed test, not as a crash
                real(self)
        monkeypatch.setattr(kind, 'fit', fit)
    logic.save_options(cover_place=place)
    page = make_tab()
    page.show()
    page.resize(1600, 900)
    settle()
    words = page.layouts.words[0].row.sizeHint().width() + 56      # the page's margins
    for width in range(words - 4, words + 24, 4):
        for spare in range(-40, 150, 24):
            page.resize(width, 900)
            settle()
            fits.clear()
            page.resize(width, page.scroll.widget().heightForWidth(width) + spare)
            settle()
            for _ in range(2):                              # the equalizer's sliders open, then close
                page.eq_panel.toggle_button.click()
                settle()
            assert len(fits) < 100, (width, spare)


@pytest.mark.parametrize('artist', ['An artist', ''])
@pytest.mark.parametrize('place', ['centre', 'left', 'right'])
@pytest.mark.parametrize('side', [logic.COVER_SIZE, 325, 2000])
def test_the_cover_never_flashes_while_a_song_is_shown(qtbot, make_tab, monkeypatch, side, place, artist):       # noqa: F811
    """v.8.16.2: with a song's name on the page Qt has no "height for this width" for it and answers -1. Taken for a height,
    it made the cover jump between two sizes for ever."""
    logic.save_options(cover_place=place, cover_size=side)
    page = make_tab()
    page.show()
    fill(page, 'a.mp3', 'b.mp3')
    track = page.queue.tracks[0]
    track.artist, track.album = artist, ''
    page._show_now_playing(track)
    settle()
    changes = []
    real = coversize.CoverSize._show

    def show(self, where, size):
        if (where, size) != (self.place, self.shown):
            changes.append((where, size))
        real(self, where, size)
    monkeypatch.setattr(coversize.CoverSize, '_show', show)
    for height in range(1400, 500, -30):
        page.resize(1700, height)
        settle()
        changes.clear()
        for _ in range(4):
            settle()
        assert not changes, (height, changes[:4])
        if page.scroll.verticalScrollBar().maximum() == 0:          # and it is as big as there is room for, no smaller
            fits = page.cover_size.fitting(side, page.cover_size.place)
            assert page.cover.width() == fits
            if place == 'centre' == page.cover_size.place and fits < side:
                assert page.table.height() - page.table.minimumHeight() <= 1
