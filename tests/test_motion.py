"""V5.2 animations: the shared helpers (core/motion.py) and each of the six animations, sampled in the middle and at the
end, interrupted half-way (it must still end in the right state with nothing left over), and switched off (Settings,
the computer's reduce-motion setting). Animations are switched on here only; every other test runs without them."""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QGraphicsOpacityEffect, QWidget

from core import motion, settings

pytestmark = pytest.mark.gui
MAX = 16777215                              # QWIDGETSIZE_MAX


@pytest.fixture
def moving(monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')


def middle(animation):
    animation.setCurrentTime(animation.duration() // 2)


def finish(animation):
    animation.setCurrentTime(animation.duration())


# ----- the helpers -----

def test_on_off_follows_the_setting_and_the_computers_reduce_motion(monkeypatch, isolated_settings):
    monkeypatch.setenv(motion.ENV, 'off')
    assert not motion.enabled()
    monkeypatch.delenv(motion.ENV)
    assert motion.enabled()                                   # default: on
    settings.current().set(motion.SETTING, False)
    assert not motion.enabled()
    settings.current().set(motion.SETTING, True)
    monkeypatch.setattr(motion, 'system_reduces_motion', lambda: True)
    assert not motion.enabled()


def test_a_tween_eases_out_ends_exactly_and_an_interrupted_one_carries_on(qtbot, moving):
    owner, seen, ended = QObject(), [], []
    first = motion.tween(owner, 'x', 0, 100, seen.append, done=lambda: ended.append('first'))
    assert first.duration() == motion.NORMAL and 120 <= motion.NORMAL <= 250
    middle(first)
    assert 50 < seen[-1] < 100                                 # ease-out: past half-way at half the time, no overshoot
    second = motion.tween(owner, 'x', seen[-1], 0, seen.append, done=lambda: ended.append('second'))
    finish(second)
    assert seen[-1] == 0 and ended == ['second']               # the first one's end never runs
    assert motion.running(owner, 'x') is None and max(seen) <= 100


def test_without_animation_everything_jumps_to_the_end(qtbot):
    owner, seen, ended = QObject(), [], []
    assert motion.tween(owner, 'x', 0, 100, seen.append, done=lambda: ended.append(True)) is None
    assert seen == [100] and ended == [True]


def test_fade_in_removes_its_effect_at_the_end(qtbot, moving):
    widget = QWidget()
    qtbot.addWidget(widget)
    widget.setVisible(False)
    animation = motion.fade_in(widget)
    middle(animation)
    effect = widget.graphicsEffect()
    assert isinstance(effect, QGraphicsOpacityEffect) and 0 < effect.opacity() < 1 and not widget.isHidden()
    finish(animation)
    assert widget.graphicsEffect() is None


# ----- the six animations -----

@pytest.fixture
def window(qtbot, moving, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def picture(colour):
    image = QImage(400, 400, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    return image


def test_nothing_moves_while_the_window_opens(qtbot, window):
    assert not any(motion.running(w, key) for w in [window, *window.findChildren(QObject)]
                   for key in ('fade', 'cover', 'reveal', 'glide', 'drawer'))
    assert all(w.graphicsEffect() is None for w in window.findChildren(QWidget))


def test_1_the_cover_cross_fades_to_the_next_songs(qtbot, window):
    view = window.tool_widgets['player'].big_cover
    view.set_image(picture('#ff0000'))
    view.set_image(picture('#0000ff'), animate=True)
    animation = motion.running(view, 'cover')
    middle(animation)
    assert view._before is not None and 0 < view._fade < 1
    finish(animation)
    assert view._before is None and view._fade == 1 and view.has_image()
    view.set_image(None, animate=True)                         # no cover: fades to the quiet square
    finish(motion.running(view, 'cover'))
    assert not view.has_image() and view._before is None


def test_2_big_view_and_list_view_fade_in_and_rapid_toggling_ends_right(qtbot, window):
    tab = window.tool_widgets['player']
    window.show_tool('player')
    tab.set_big_view(True)
    animation = motion.running(tab.big_panel, 'fade')
    middle(animation)
    assert 0 < tab.big_panel.graphicsEffect().opacity() < 1 and not tab.table.isVisible()
    tab.set_big_view(False)
    tab.set_big_view(True)                                     # quickly back again
    for widget in (tab.big_panel, tab.cover, tab.now_words, tab.eq_panel, tab.table):
        running = motion.running(widget, 'fade')
        if running:
            finish(running)
    assert tab.big_panel.isVisible() and not tab.table.isVisible() and not tab.eq_panel.isVisible()
    assert all(w.graphicsEffect() is None for w in (tab.big_panel, tab.cover, tab.now_words, tab.eq_panel, tab.table))


def test_3_the_equalizer_opens_and_closes_smoothly_and_can_turn_round(qtbot, window):
    panel = window.tool_widgets['player'].eq_panel
    window.show_tool('player')
    panel.toggle_sliders()
    animation = motion.running(panel, 'reveal')
    target = animation.endValue()
    middle(animation)
    assert panel.bands_widget.isVisible() and 0 < panel.bands_widget.maximumHeight() < target
    finish(animation)
    assert panel.bands_widget.isVisible() and panel.bands_widget.maximumHeight() == MAX
    qtbot.wait(20)                                             # the layout catches up, as between two clicks
    panel.toggle_sliders()                                     # close…
    middle(motion.running(panel, 'reveal'))
    half = panel.bands_widget.maximumHeight()
    assert 0 < half < target
    panel.toggle_sliders()                                     # …and open again half-way: from where it is
    again = motion.running(panel, 'reveal')
    assert again.startValue() == half
    finish(again)
    assert panel.bands_widget.isVisible() and panel.bands_widget.maximumHeight() == MAX
    assert panel.toggle_button.text() == 'Hide equalizer'
    qtbot.wait(20)
    panel.toggle_sliders()
    finish(motion.running(panel, 'reveal'))
    assert not panel.bands_widget.isVisible() and panel.bands_widget.maximumHeight() == MAX


def test_4_sliders_glide_to_a_preset_but_never_while_dragged(qtbot, window):
    panel = window.tool_widgets['player'].eq_panel
    window.show_tool('player')
    panel.toggle_sliders()
    finish(motion.running(panel, 'reveal'))
    index = panel.preset_box.findText('Bass boost')
    panel.preset_box.setCurrentIndex(index)
    panel.preset_box.activated.emit(index)
    slider = panel.sliders[0]
    assert slider.value() == 6                                 # the sound changes at once; only the drawing glides
    middle(motion.running(slider, 'glide'))
    assert 0 < slider.drawn < 6
    finish(motion.running(slider, 'glide'))
    assert slider.drawn is None
    panel.reset()
    assert motion.running(slider, 'glide') is not None
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(slider.width() // 2, int(slider._y(3))))
    assert motion.running(slider, 'glide') is None and slider.drawn is None and slider.value() == 3
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=QPoint(slider.width() // 2, int(slider._y(3))))


def test_5_activity_slides_open_and_closed_and_turns_round(qtbot, window):
    window.toggle_drawer()
    animation = motion.running(window, 'drawer')
    target = animation.endValue()
    middle(animation)
    assert window.drawer.isVisible() and 0 < window.split.sizes()[1] < target
    finish(animation)
    assert window.split.sizes()[1] == pytest.approx(target, abs=1)
    assert window.drawer.minimumHeight() == window.drawer.MIN_HEIGHT
    window.toggle_drawer()                                     # close, and open again half-way
    middle(motion.running(window, 'drawer'))
    window.toggle_drawer()
    finish(motion.running(window, 'drawer'))
    assert window.drawer.isVisible() and window.split.sizes()[1] == pytest.approx(target, abs=1)
    window.toggle_drawer()
    finish(motion.running(window, 'drawer'))
    assert not window.drawer.isVisible() and window.drawer.minimumHeight() == window.drawer.MIN_HEIGHT


def test_6_the_bottom_bar_control_fades_in_only_when_a_song_starts(qtbot, window):
    bar = window.bottom_bar
    window.show_tool('library')
    bar.show_playing('Song', True)
    animation = motion.running(bar.playing, 'fade')
    middle(animation)
    assert bar.playing.isVisible() and 0 < bar.playing.graphicsEffect().opacity() < 1
    finish(animation)
    assert bar.playing.graphicsEffect() is None
    bar.set_on_player_page(True)
    bar.set_on_player_page(False)                              # switching pages: shown at once, nothing moves
    assert bar.playing.isVisible() and motion.running(bar.playing, 'fade') is None
    bar.show_playing('Song', False)                            # pausing: no animation either
    assert motion.running(bar.playing, 'fade') is None


def test_with_animations_off_in_settings_nothing_moves(qtbot, window, monkeypatch, isolated_settings):
    monkeypatch.delenv(motion.ENV)
    window.settings_page.animations.setChecked(False)
    assert settings.current().get(motion.SETTING) is False
    window.toggle_drawer()
    panel = window.tool_widgets['player'].eq_panel
    panel.toggle_sliders()
    assert motion.running(window, 'drawer') is None and motion.running(panel, 'reveal') is None
    assert window.drawer.isVisible() and panel.bands_widget.isVisibleTo(panel) and panel.bands_widget.maximumHeight() == MAX
