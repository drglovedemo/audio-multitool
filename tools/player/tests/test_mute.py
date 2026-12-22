"""The speaker beside the volume (VIS-18, v.8.10.0)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from tools.player import logic, texts, ui

from .test_list_speed import loose
from .test_ui import make_tab, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(make_tab):    # noqa: F811
    logic.save_options(volume=60)
    tab = make_tab(seconds=30.0, speed=1.0)
    tab._loaded((loose('a.mp3', 'b.mp3'), []))
    return tab


def loud(qtbot, tab, value):
    qtbot.waitUntil(lambda: tab.backends[0].sink.volume == pytest.approx(value), timeout=3000)


def test_the_speaker_mutes_and_brings_the_same_volume_back(qtbot, tab):
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    loud(qtbot, tab, 0.6)
    tab.mute_button.click()
    loud(qtbot, tab, 0.0)
    assert tab.volume_slider.value() == 60 and tab.mute_button.accessibleName() == texts.UNMUTE
    tab.next()                                                  # another song stays muted
    wait_state(qtbot, tab, 'playing')
    loud(qtbot, tab, 0.0)
    tab._save_volume()
    assert tab.ctx.settings.get('player')['volume'] == 60       # never saved as 0
    tab.mute_button.click()
    loud(qtbot, tab, 0.6)
    assert tab.mute_button.accessibleName() == texts.MUTE


def test_moving_the_slider_turns_the_sound_on(qtbot, tab):
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.toggle_mute()
    tab.volume_slider.setValue(30)
    loud(qtbot, tab, 0.3)
    assert not tab.muted and not tab.silent


def test_at_zero_the_speaker_brings_back_the_last_volume_heard(tab):
    tab.volume_slider.setValue(35)
    tab.volume_slider.setValue(0)
    assert tab.silent and tab.mute_button.accessibleName() == texts.UNMUTE
    tab.mute_button.click()
    assert tab.volume_slider.value() == 35 and not tab.silent


def test_a_player_saved_at_zero_can_be_heard_again(make_tab):    # noqa: F811
    logic.save_options(volume=0)
    tab = make_tab()    # noqa: F811
    assert tab.silent
    tab.toggle_mute()
    assert tab.volume_slider.value() == logic.DEFAULTS['volume']


def test_muted_before_the_first_song_stays_muted(qtbot, tab):
    tab.toggle_mute()
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    loud(qtbot, tab, 0.0)


def test_the_keys_and_the_mini_players_speaker(qtbot, tab):
    tab.show_mini_player()
    picture = lambda: tab.mini.speaker.pixmap().toImage()    # noqa: E731
    before = picture()
    tab.show()
    tab.activateWindow()
    qtbot.waitUntil(tab.isActiveWindow, timeout=5000)
    key = Qt.KeyboardModifier.MetaModifier if ui.system.IS_MAC else Qt.KeyboardModifier.ControlModifier
    qtbot.keyClick(tab, Qt.Key.Key_M, key)
    assert tab.muted and picture() != before
    qtbot.keyClick(tab, Qt.Key.Key_M, key)
    assert not tab.muted and picture() == before
