"""The Player's big "now playing" view (V4.9): the toggle, what it hides and shows, that it is remembered, the cover
scaled from the full-size picture, the quiet square without a cover, text that wraps or ends in "…", an empty list,
and playback carrying on while the list is hidden. A hidden window with a fake sound card; no real sound."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import motion
from tools.player import logic, ui
from tools.player.nowplaying import COVER_MIN, CoverView, LinesLabel

from .test_ui import fill, make_tab, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def shown(qtbot, make_tab):                         # noqa: F811
    def build(**options):
        page = make_tab(**options)
        page.resize(900, 700)
        page.show()
        qtbot.waitExposed(page)
        return page
    return build


@pytest.fixture
def moving(shown, monkeypatch):
    monkeypatch.setattr(motion, 'enabled', lambda: True)
    tab = shown()
    for view in (tab.cover, tab.big_cover):
        view.set_image(picture())
    return tab


def at(tab, part):
    animation = motion.running(tab, 'page')
    animation.setCurrentTime(round(animation.duration() * part))
    return animation


def test_the_cover_grows_into_the_big_view_and_back(moving):
    tab, small = moving, moving.cover.square().width()
    tab.set_big_view(True)
    large = tab.big_cover.square().width()
    at(tab, 0.3)
    assert small < tab.flight.place().width() < large
    half = tab.flight.place()
    tab.set_big_view(False)                                 # turned round: from where it is
    assert tab.flight.place() == half
    at(tab, 1)
    assert tab.flight is None and not tab.cover.away and not tab.big_cover.away and tab.cover.isVisible()


def test_the_cover_is_drawn_once_on_its_way(moving):
    tab = moving
    tab.big_cover.set_image(picture('#ff0000', '#ff0000'))
    tab.cover.set_image(picture('#ff0000', '#ff0000'))
    tab.set_big_view(True)
    at(tab, 0.2)
    place, image = tab.flight.place().toRect(), tab.grab().toImage()
    below = place.bottom() + 12                             # there the large cover will be: not yet
    assert image.pixelColor(place.center()).red() > 240 and image.pixelColor(place.center().x(), below).red() < 240
    at(tab, 1)


def test_without_a_cover_on_the_page_the_large_one_grows_in_its_place(moving):
    tab = moving
    tab.toggle_tall_list()
    for big in (True, False):
        tab.set_big_view(big)
        at(tab, 0.5)
        assert tab.flight.fades == (1 if big else -1)
        tab.grab()
        at(tab, 1)
        assert tab.flight is None


def visible(tab, *names):
    return {name: getattr(tab, name).isVisibleTo(tab) for name in names}


HIDDEN_IN_BIG = ('cover', 'now_words', 'eq_panel', 'table')
KEPT = ('play_button', 'previous_button', 'next_button', 'shuffle_button', 'repeat_button', 'volume_slider',
        'seek_slider', 'edit_button', 'view_button', 'status')


def picture(colour='#7a4b2e', inner='#d9c7a0', size=1200):
    image = QImage(size, size, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    painter = QPainter(image)
    painter.fillRect(size // 6, size // 6, size * 2 // 3, size * 2 // 3, QColor(inner))
    for x in range(0, size, 4):                     # fine detail: an upscaled small copy would smear it
        painter.fillRect(x, 0, 2, size // 12, QColor('#000000'))
    painter.end()
    return image


def test_the_play_controls_sit_in_the_middle_in_both_views(qtbot, shown):
    """v.8.2.0 (owner's report): the volume on the right used to push the five buttons about 70 px to the left."""
    tab = shown()
    fill(tab, 'a.mp3')

    def middle(widget):
        return widget.mapTo(tab, widget.rect().center()).x()
    for _ in range(2):                                            # the list view, then the big view
        QApplication.processEvents()
        under = tab.big_panel if tab.big_view else tab.table
        assert abs(middle(tab.play_button) - middle(under)) <= 2, (middle(tab.play_button), middle(under))
        assert abs(middle(tab.play_button) - middle(tab.seek_slider)) <= 2
        assert middle(tab.volume_slider) > middle(tab.repeat_button) + 100      # still right
        tab.view_button.click()


def test_the_toggle_hides_the_list_eq_and_add_row_and_keeps_playback_controls(qtbot, shown):
    tab = shown()
    fill(tab, 'a.mp3', 'b.mp3')
    assert not tab.big_view and tab.view_button.accessibleName() == 'Big view'
    assert all(visible(tab, *HIDDEN_IN_BIG, 'add_row').values()) and not tab.big_panel.isVisibleTo(tab)
    tab.view_button.click()
    assert tab.big_view and tab.big_panel.isVisibleTo(tab)
    assert not any(visible(tab, *HIDDEN_IN_BIG, 'add_row').values())
    assert all(visible(tab, *KEPT).values()), visible(tab, *KEPT)
    assert tab.view_button.text() == tab.view_button.accessibleName() == 'List view'
    assert 'Shortcut:' in tab.view_button.toolTip() and 'song list' in tab.view_button.toolTip()
    tab.view_button.click()                                     # one click back
    assert not tab.big_view and all(visible(tab, *HIDDEN_IN_BIG, 'add_row').values())
    assert tab.view_button.accessibleName() == 'Big view' and not tab.big_panel.isVisibleTo(tab)


def test_the_keyboard_shortcut_toggles_the_view(qtbot, shown):
    tab = shown()
    tab.activateWindow()
    qtbot.waitUntil(lambda: QApplication.activeWindow() is tab, timeout=2000)     # window shortcuts need it active
    for expected in (True, False):
        qtbot.keyClick(tab, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
        qtbot.keyRelease(tab, Qt.Key.Key_Control)          # let go of Ctrl (see tests/test_polish.press)
        assert tab.big_view is expected


def test_the_choice_is_remembered_after_a_restart(qtbot, make_tab):     # noqa: F811
    tab = make_tab()
    tab.set_big_view(True)
    assert logic.options()['big_view'] is True
    again = make_tab()
    assert again.big_view and again.big_panel.isVisibleTo(again) and not again.table.isVisibleTo(again)
    again.set_big_view(False)
    assert make_tab().big_view is False


def test_an_empty_list_in_the_big_view_still_offers_add_files(qtbot, shown, tmp_path, fixture_dir):
    tab = shown()
    tab.set_big_view(True)
    assert tab.add_row.isVisibleTo(tab) and tab.add_files_button.isEnabled()      # never a trap
    assert tab.big_title.full_text() == 'Nothing playing'
    tab.accept_files([fixture_dir / 'tone.mp3'])                                  # what a drop does
    qtbot.waitUntil(lambda: len(tab.queue) == 1, timeout=20000)
    assert not tab.add_row.isVisibleTo(tab)                                       # songs: the row gives way
    tab.clear_list()
    assert tab.add_row.isVisibleTo(tab)


def test_playback_shuffle_repeat_and_keys_keep_working_with_the_list_hidden(qtbot, shown):
    tab = shown(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab.set_big_view(True)
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    assert tab.big_title.full_text() == 'a' and tab.big_artist.full_text() == 'Artist'
    tab.next_button.click()
    assert tab.queue.current.title == 'b' and tab.big_title.full_text() == 'b'
    tab.shuffle_button.click()
    tab.repeat_button.click()
    assert tab.queue.shuffle and tab.queue.repeat == logic.REPEAT_ALL
    tab.play_button.setFocus(Qt.FocusReason.MouseFocusReason)
    QTest.keyClick(tab.play_button, Qt.Key.Key_Space)
    wait_state(qtbot, tab, 'paused')
    QTest.keyClick(tab.play_button, Qt.Key.Key_Space)
    wait_state(qtbot, tab, 'playing')


def test_without_a_cover_a_quiet_square_of_the_same_size(qtbot, shown):
    tab = shown()
    fill(tab, 'a.mp3')
    tab.set_big_view(True)
    tab.play_track(tab.queue.tracks[0])
    qtbot.wait(20)
    assert not tab.big_cover.has_image() and tab.big_cover.picture() is None
    empty = tab.big_cover.square()
    drawn = tab.big_cover.grab().toImage()
    corner = drawn.pixelColor(int(empty.x() + 12), int(empty.bottom() - 12))
    assert corner.name() == QColor(ui.theme.PALETTE['surface']).name()      # a quiet square in the panel colour
    tab.big_cover.set_image(picture())
    assert tab.big_cover.square() == empty and empty.width() >= COVER_MIN     # the same size with a cover
    drawn = tab.big_cover.grab().toImage()
    assert drawn.pixelColor(int(empty.x() + 12), int(empty.bottom() - 12)).name() == '#7a4b2e'


def test_the_cover_is_scaled_from_the_full_size_picture_every_time(qtbot):
    view = CoverView()
    qtbot.addWidget(view)
    full = picture()
    view.set_image(full)
    view.resize(150, 150)
    view.show()
    qtbot.waitExposed(view)
    small = view.picture()
    view.resize(600, 600)
    qtbot.wait(10)
    large = view.picture()
    ratio = view.devicePixelRatioF()
    assert round(small.width() / ratio) == 150 and round(large.width() / ratio) == 600
    expected = full.scaled(large.width(), large.height(), Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
    assert large.toImage().convertToFormat(expected.format()) == expected    # from the original, never the small copy
    view.resize(800, 300)                                        # wide room: the largest square that fits
    qtbot.wait(10)
    assert view.square().width() == 300


@pytest.mark.parametrize('text', ['Short', 'A very long song title that goes on ' * 6, 'Unbreakable' * 30])
def test_long_text_wraps_and_ends_in_an_ellipsis_never_past_the_edge(qtbot, text):
    words = LinesLabel('big_title', 2, 'Song playing')
    qtbot.addWidget(words)
    words.set_full_text(text)
    words.resize(300, 100)
    words.show()
    qtbot.waitExposed(words)
    lines = words.text().split('\n')
    metrics = QFontMetrics(words.font())
    assert 1 <= len(lines) <= 2
    assert all(metrics.horizontalAdvance(line) <= 300 for line in lines), lines
    if metrics.horizontalAdvance(text.strip()) > 600:
        assert lines[-1].endswith('…') and words.toolTip() == ' '.join(text.split())
    assert words.accessibleName() == f'Song playing: {" ".join(text.split())}'


def test_a_long_title_never_makes_the_normal_view_scroll_sideways(qtbot, shown):
    """Found while building the big view: a long "artist · album" line used to push the page 118 px wider than a
    960×600 window, so the list's right side needed a sideways scroll."""
    tab = shown()
    tab.resize(694, 504)
    long = logic.PlayerTrack(ui.Path('/m/x.mp3'), 'T' * 10, 'An Artist With a Really Long Name ' * 3, 'Album ' * 20, 60)
    tab.queue.add([long])
    tab._refill()
    tab._show_now_playing(long)
    qtbot.wait(30)
    assert tab.scroll.horizontalScrollBar().maximum() == 0
    assert tab.detail_label.text().endswith('…') and tab.detail_label.full_text().startswith('An Artist')
