"""The equalizer panel and its place in the Player page: sliders, presets, on/off, names for screen
readers, remembered settings, and what reaches the sound engine. No real sound."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from core import settings
from tools.player import ui, eq_presets, eq_ui, logic

from .test_ui import fill, make_tab, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui

BASS_BOOST = list(eq_presets.PRESETS['Bass boost'])


@pytest.fixture
def panel(qtbot):
    widget = eq_ui.EqPanel()
    qtbot.addWidget(widget)
    widget.heard = []
    widget.changed.connect(lambda gains, on: widget.heard.append((list(gains), on)))
    return widget


def choose(panel, name):
    index = panel.preset_box.findText(name)
    panel.preset_box.setCurrentIndex(index)
    panel.preset_box.activated.emit(index)           # what a click on the menu does


def test_it_starts_flat_and_on_with_the_sliders_hidden(panel):
    assert panel.gains() == [0] * 10 and panel.on()
    assert panel.preset_box.currentText() == 'Flat'
    assert not panel.bands_widget.isVisibleTo(panel)
    assert [freq for freq in eq_presets.BANDS] == [slider.property('band') for slider in panel.sliders]


def test_the_toggle_button_shows_and_hides_the_sliders(panel):
    panel.toggle_button.click()
    assert panel.bands_widget.isVisibleTo(panel) and panel.toggle_button.text() == 'Hide equalizer'
    panel.toggle_button.click()
    assert not panel.bands_widget.isVisibleTo(panel) and panel.toggle_button.text() == 'Show equalizer'


def test_moving_a_slider_by_hand_says_custom_and_tells_the_page(panel):
    choose(panel, 'Bass boost')
    assert panel.gains() == BASS_BOOST and panel.preset_box.currentText() == 'Bass boost'
    panel.heard.clear()
    panel.sliders[1].setValue(7)
    assert panel.preset_box.currentText() == 'Custom'
    assert panel.heard == [([6, 7, 4, 2, 0, 0, 0, 0, 0, 0], True)]
    panel.sliders[1].setValue(5)                                  # back to exactly the preset
    assert panel.preset_box.currentText() == 'Bass boost'
    assert panel.preset_box.findText('Custom') < 0                # no stray Custom entry


def test_every_preset_sets_the_sliders_and_tells_the_page_once(panel):
    for name, gains in eq_presets.PRESETS.items():
        panel.heard.clear()
        choose(panel, name)
        assert panel.gains() == list(gains), name
        assert panel.heard == [(list(gains), True)], name
        assert [label.text() for label in panel.value_labels] == [eq_ui.gain_text(g) for g in gains]


def test_reset_puts_everything_back_to_flat_but_keeps_on_or_off(panel):
    choose(panel, 'Vocal')
    panel.on_off.buttons['off'].click()
    panel.heard.clear()
    panel.reset()
    assert panel.gains() == [0] * 10 and not panel.on() and panel.preset_box.currentText() == 'Flat'
    assert panel.heard == [([0] * 10, False)]


def test_on_off_tells_the_page_and_dims_the_sliders_which_stay_usable(panel):
    panel.heard.clear()
    panel.on_off.buttons['off'].click()
    assert panel.heard == [([0] * 10, False)]
    assert all(slider.dimmed and slider.isEnabled() for slider in panel.sliders)
    panel.sliders[4].setValue(3)                                  # still usable while off
    assert panel.heard[-1] == ([0, 0, 0, 0, 3, 0, 0, 0, 0, 0], False)
    panel.on_off.buttons['on'].click()
    assert not any(slider.dimmed for slider in panel.sliders) and panel.on()


def test_loading_a_state_does_not_tell_the_page(panel):
    panel.set_state(BASS_BOOST, False)
    assert panel.heard == []
    assert panel.gains() == BASS_BOOST and not panel.on() and panel.preset_box.currentText() == 'Bass boost'
    assert panel.sliders[0].dimmed


def test_sliders_have_names_for_screen_readers_that_follow_the_value(panel):
    names = [slider.accessibleName() for slider in panel.sliders]
    assert names[0] == '31 Hz, 0 dB' and names[5] == '1 kHz, 0 dB' and names[9] == '16 kHz, 0 dB'
    panel.sliders[1].setValue(3)
    panel.sliders[3].setValue(-5)
    assert panel.sliders[1].accessibleName() == '62 Hz, plus 3 dB'
    assert panel.sliders[3].accessibleName() == '250 Hz, minus 5 dB'
    assert panel.sliders[1].toolTip() == '62 Hz: +3 dB'
    for name in ('Equalizer preset', 'Equalizer on or off', 'Show equalizer'):
        assert any(w.accessibleName() == name for w in panel.findChildren(object) if hasattr(w, 'accessibleName')), name


def test_the_text_helpers():
    assert [eq_ui.frequency_text(f) for f in eq_presets.BANDS] == [
        '31', '62', '125', '250', '500', '1k', '2k', '4k', '8k', '16k']
    assert eq_ui.frequency_text(62, True) == '62 Hz' and eq_ui.frequency_text(16000, True) == '16 kHz'
    assert eq_ui.gain_text(0) == '0' and eq_ui.gain_text(5) == '+5' and eq_ui.gain_text(-12) == '−12'
    assert eq_ui.gain_spoken(0) == '0 dB' and eq_ui.gain_spoken(-1) == 'minus 1 dB'


def test_a_slider_follows_the_mouse_and_the_keys(qtbot, panel):
    panel.toggle_button.click()
    panel.show()
    slider = panel.sliders[2]
    top, bottom = slider._top(), slider._bottom()
    centre = slider.width() // 2
    QTest.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(centre, int(top)))
    assert slider.value() == 12                                   # the top is +12
    QTest.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(centre, int(bottom)))
    assert slider.value() == -12
    QTest.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(centre, int(slider._y(0))))
    assert slider.value() == 0
    QTest.keyClick(slider, Qt.Key.Key_Up)
    QTest.keyClick(slider, Qt.Key.Key_PageUp)
    assert slider.value() == 4
    QTest.keyClick(slider, Qt.Key.Key_End)
    assert slider.value() == 12
    QTest.keyClick(slider, Qt.Key.Key_Home)
    assert slider.value() == -12
    slider.grab()                                                 # painting must not raise


# ----- in the page: remembered settings and what reaches the sound engine -----

def test_the_sliders_are_remembered_between_runs(qtbot, make_tab):         # noqa: F811
    tab = make_tab()
    assert tab.eq_panel.gains() == [0] * 10 and tab.eq_panel.on()          # first run: flat, on
    tab.eq_panel.sliders[1].setValue(5)
    tab.eq_panel.on_off.buttons['off'].click()
    qtbot.waitUntil(lambda: logic.eq_options() == {'on': False, 'gains': [0, 5, 0, 0, 0, 0, 0, 0, 0, 0]}, timeout=3000)
    other = make_tab()
    assert other.eq_panel.gains() == [0, 5, 0, 0, 0, 0, 0, 0, 0, 0] and not other.eq_panel.on()
    assert other.eq_panel.preset_box.currentText() == 'Custom'
    assert other.eq_panel.sliders[1].dimmed


def test_a_preset_is_remembered_and_shown_again(qtbot, make_tab):          # noqa: F811
    tab = make_tab()
    choose(tab.eq_panel, 'Loudness')
    tab.shutdown()                                                 # closing the window saves at once
    other = make_tab()
    assert other.eq_panel.preset_box.currentText() == 'Loudness'


@pytest.mark.parametrize('saved', [
    {'eq_gains': 'loud', 'eq_on': 'yes'}, {'eq_gains': [1, 2, 3]}, {'eq_gains': [None] * 10},
    {'eq_gains': [True] * 10}, {'eq_gains': [float('nan')] * 10}])
def test_damaged_settings_fall_back_to_flat(saved):
    settings.current().update_section('player', **saved)
    options = logic.eq_options()
    assert options['gains'] == [0] * 10 and options['on'] is True


def test_remembered_gains_are_made_whole_and_kept_within_12_db():
    settings.current().update_section('player', eq_gains=[20, -20, 2.4, 2.6, 0, 0, 0, 0, 0, 0], eq_on=False)
    assert logic.eq_options() == {'on': False, 'gains': [12, -12, 2, 3, 0, 0, 0, 0, 0, 0]}


def test_the_sound_engine_gets_the_sliders_when_it_starts_and_when_they_move(qtbot, make_tab):   # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.eq_panel.set_state(BASS_BOOST, True)                       # as if loaded from the settings
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    feeder = tab.audio._feeder
    assert feeder._eq_gains == tuple(float(g) for g in BASS_BOOST) and feeder._eq_on
    assert feeder._eq is not None
    tab.eq_panel.sliders[4].setValue(-12)
    qtbot.waitUntil(lambda: feeder._eq_gains[4] == -12, timeout=3000)
    tab.eq_panel.on_off.buttons['off'].click()
    qtbot.waitUntil(lambda: not feeder._eq_on, timeout=3000)


def test_the_equalizer_row_and_sliders_fit_the_smallest_window(qtbot, make_tab):     # noqa: F811
    """UX-11: in the 504 px a 960×600 window leaves, with the sliders open, the page scrolls instead of squeezing the
    list: the list keeps room for about five songs, and every control can be scrolled to."""
    tab = make_tab()
    tab.eq_panel.toggle_button.click()
    assert tab.minimumSizeHint().height() <= 504
    tab.resize(720, 504)
    tab.show()
    qtbot.waitExposed(tab)
    assert tab.table.height() >= ui.LIST_MIN_HEIGHT
    assert tab.scroll.verticalScrollBar().maximum() > 0                  # it scrolls, nothing is squashed
    tab.eq_panel.toggle_button.click()                                    # sliders hidden: everything fits again
    qtbot.wait(50)
    assert tab.scroll.verticalScrollBar().maximum() == 0
