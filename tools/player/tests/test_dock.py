"""Sidebar controls use the same playback engine and saved volume as the Player and mini player."""
import pytest

from .test_ui import fill, make_tab, playing_title, wait_state  # noqa: F401

pytestmark = pytest.mark.gui


def test_sidebar_transport_and_shared_volume(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    dock = tab.sidebar_panel()
    qtbot.addWidget(dock)
    fill(tab, 'a.mp3', 'b.mp3')
    for track in tab.queue.tracks:
        track.length = 30
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    dock.next_button.click()
    assert playing_title(tab) == 'b'
    dock.previous_button.click()
    assert playing_title(tab) == 'a'
    wait_state(qtbot, tab, 'playing')
    dock.play_button.click()
    wait_state(qtbot, tab, 'paused')
    dock.seek_slider.sought.emit(12000)
    qtbot.waitUntil(lambda: tab.audio.position >= 12)
    dock.play_button.click()
    wait_state(qtbot, tab, 'playing')
    tab.show_mini_player()
    dock.volume_slider.setValue(31)
    assert tab.volume_slider.value() == tab.mini.volume_slider.value() == 31
    tab.volume_slider.setValue(68)
    assert dock.volume_slider.value() == tab.mini.volume_slider.value() == 68
    tab.mini.volume_slider.setValue(42)
    assert dock.volume_slider.value() == tab.volume_slider.value() == 42
