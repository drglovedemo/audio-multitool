"""The equalizer panel and its place in the Player page: sliders, presets, on/off, names for screen
readers, remembered settings, and what reaches the sound engine. No real sound."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from core import fonts, settings, theme
from core.style import AppStyle
from tools.player import eq, ui, eq_presets, eq_ui, logic, texts

from .test_ui import fill, make_tab, tab, wait_state    # noqa: F401  (make_tab and tab are fixtures)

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
    assert panel.toggle_button.text() == 'Adjust bands' and not panel.toggle_button.is_open()
    panel.toggle_button.click()
    assert panel.bands_widget.isVisibleTo(panel) and panel.toggle_button.is_open()
    assert panel.toggle_button.angle() == 90 and panel.toggle_button.accessibleDescription() == 'Open'
    for widget in (panel.limiter_switch, panel.reset_button, panel.add_button, panel.remove_button,
                   panel.standard_button):                         # they fold out with the sliders
        assert widget.isVisibleTo(panel) and panel.bands_widget.isAncestorOf(widget)
    panel.toggle_button.click()
    assert not panel.bands_widget.isVisibleTo(panel) and not panel.toggle_button.is_open()
    assert panel.toggle_button.angle() == 0 and panel.toggle_button.text() == 'Adjust bands'


def test_the_header_row_has_one_switch_the_preset_and_adjust_bands(panel):
    """Redesign step 2: the Equalizer is a switch (no EQ off / EQ on segments); the rest folds out."""
    row = [w for w in panel.header.findChildren(QWidget) if w.isVisibleTo(panel)]
    assert panel.eq_switch in row and panel.preset_box in row and panel.toggle_button in row
    assert panel.eq_switch.text() == 'Equalizer' and panel.eq_switch.isChecked()
    assert panel.toggle_button.property('role') == 'ghost'          # quiet
    assert not panel.header.isAncestorOf(panel.limiter_switch) and not panel.header.isAncestorOf(panel.reset_button)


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
    panel.eq_switch.click()
    panel.heard.clear()
    panel.reset()
    assert panel.gains() == [0] * 10 and not panel.on() and panel.preset_box.currentText() == 'Flat'
    assert panel.heard == [([0] * 10, False)]


def test_on_off_tells_the_page_and_dims_the_sliders_which_stay_usable(panel):
    panel.heard.clear()
    panel.eq_switch.click()
    assert panel.heard == [([0] * 10, False)]
    assert all(slider.dimmed and slider.isEnabled() for slider in panel.sliders)
    panel.sliders[4].setValue(3)                                  # usable, and it turns the equalizer on (v.8.24.0)
    assert panel.heard[-1] == ([0, 0, 0, 0, 3, 0, 0, 0, 0, 0], True)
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
    for name in ('Equalizer preset', 'Equalizer', 'Adjust bands', 'Limiter'):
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
    tab.eq_panel.eq_switch.click()
    qtbot.waitUntil(lambda: logic.eq_options() == {'on': False, 'gains': [0, 5, 0, 0, 0, 0, 0, 0, 0, 0],
                                                   'freqs': list(eq_presets.BANDS), 'limiter': True}, timeout=3000)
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
    assert logic.eq_options() == {'on': False, 'gains': [12, -12, 2, 3, 0, 0, 0, 0, 0, 0],
                                  'freqs': list(eq_presets.BANDS), 'limiter': True}


def test_the_sound_engine_gets_the_sliders_when_it_starts_and_when_they_move(qtbot, make_tab):   # noqa: F811
    eq.load_filters()                       # as the app does early; on a busy computer it can take over ten seconds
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
    tab.eq_panel.eq_switch.click()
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
    assert tab.scroll.verticalScrollBar().maximum() == 0 and tab.table.height() >= ui.LIST_LOW_HEIGHT


def test_the_scroll_bar_goes_when_the_sliders_close_at_any_width(qtbot, make_tab):     # noqa: F811
    """GitHub's Mac run (v.8.11.0): at some widths the scroll bar itself made a row of buttons wrap, so the page stayed
    too tall and the bar stayed too, although everything fits without it."""
    tab = make_tab()
    tab.show()
    qtbot.waitExposed(tab)
    fitted = 0
    for width in range(660, 780, 10):
        tab.resize(width, 900)
        qtbot.wait(5)
        tab.resize(width, tab.scroll.widget().heightForWidth(tab.scroll.widget().width()))
        qtbot.wait(20)
        if tab.scroll.verticalScrollBar().maximum():
            continue
        fitted += 1
        tab.eq_panel.toggle_button.click()
        qtbot.waitUntil(lambda: tab.scroll.verticalScrollBar().maximum() > 0, timeout=3000)
        tab.eq_panel.toggle_button.click()
        qtbot.waitUntil(lambda: tab.scroll.verticalScrollBar().maximum() == 0, timeout=3000)
    assert fitted >= 6


# ----- V5.0: 3 to 20 bands at typed frequencies, and the limiter -----

def type_in(qtbot, box, text):
    """Type into a band's frequency box the way a person does, and press Enter."""
    box.setFocus()
    box.selectAll()
    qtbot.keyClicks(box, text)
    qtbot.keyClick(box, Qt.Key.Key_Return)


@pytest.fixture
def open_panel(qtbot, panel):
    panel.toggle_button.click()
    panel.resize(700, 300)
    panel.show()
    qtbot.waitExposed(panel)
    panel.activateWindow()
    return panel


def test_add_band_adds_one_at_0_db_at_a_free_frequency_up_to_twenty(open_panel):
    panel = open_panel
    assert panel.add_button.isVisible() and panel.add_button.isEnabled()
    panel.add_button.click()
    assert len(panel.freqs()) == 11 and panel.freqs() == sorted(panel.freqs())
    new = (set(panel.freqs()) - set(eq_presets.BANDS)).pop()
    assert panel.gains()[panel.freqs().index(new)] == 0
    assert panel.heard[-1] == ([0] * 11, True) and panel.remove_button.text() == f'Remove {eq_ui.frequency_text(new, True)}'
    for _ in range(10):                          # up to twenty (bounded: a broken button must fail, not hang)
        panel.add_button.click()
    assert len(panel.freqs()) == 20 == len(set(panel.freqs()))
    assert not panel.add_button.isEnabled() and panel.add_button.toolTip() == texts.ADD_FULL.format(count=eq_presets.MAX_BANDS)   # greyed, plain reason


def test_remove_band_removes_the_band_last_touched_down_to_three(qtbot, open_panel):
    panel = open_panel
    assert not panel.remove_button.isEnabled() and panel.remove_button.toolTip() == texts.REMOVE_PICK
    QTest.mouseClick(panel.sliders[1], Qt.MouseButton.LeftButton, pos=panel.sliders[1].rect().center())
    assert panel.remove_button.text() == 'Remove 62 Hz' and panel.remove_button.isEnabled()
    panel.heard.clear()
    panel.remove_button.click()
    assert 62 not in panel.freqs() and len(panel.freqs()) == 9 and len(panel.heard[-1][0]) == 9
    assert not panel.remove_button.isEnabled()                            # nothing picked any more
    for _ in range(6):                                                    # down to three
        QTest.mouseClick(panel.sliders[0], Qt.MouseButton.LeftButton, pos=panel.sliders[0].rect().center())
        panel.remove_button.click()
    assert len(panel.freqs()) == 3
    QTest.mouseClick(panel.sliders[0], Qt.MouseButton.LeftButton, pos=panel.sliders[0].rect().center())
    assert not panel.remove_button.isEnabled() and panel.remove_button.toolTip() == texts.REMOVE_FEW.format(count=eq_presets.MIN_BANDS)


def test_a_typed_frequency_moves_the_band_and_the_box_keeps_the_focus(qtbot, open_panel):
    panel = open_panel
    panel.sliders[5].setValue(4)                                          # the 1 kHz band at +4
    panel.heard.clear()
    type_in(qtbot, panel.columns[5].box, '3.2 kHz')
    assert panel.freqs() == [31, 62, 125, 250, 500, 2000, 3200, 4000, 8000, 16000]
    assert panel.gains() == [0, 0, 0, 0, 0, 0, 4, 0, 0, 0]               # its gain went with it
    focused = QApplication.focusWidget()
    assert focused is panel.columns[6].box and focused.text() == '3.2k'  # sorted again, focus kept
    assert panel.heard == [([0, 0, 0, 0, 0, 0, 4, 0, 0, 0], True)] and not panel.band_note.isVisible()
    assert panel.standard_button.isEnabled()


@pytest.mark.parametrize('text, says', [('abc', '“abc” is not a frequency'), ('5', '5 Hz is outside'),
                                        ('2k', 'Another band already uses 2 kHz')])
def test_a_wrong_or_taken_frequency_is_explained_and_the_old_one_comes_back(qtbot, open_panel, text, says):
    panel = open_panel
    panel.heard.clear()
    type_in(qtbot, panel.columns[5].box, text)
    assert says in panel.band_note.text() and panel.band_note.isVisible()
    assert panel.columns[5].box.text() == '1k' and panel.freqs() == list(eq_presets.BANDS)
    assert panel.heard == []
    type_in(qtbot, panel.columns[5].box, '1100')                          # a good one clears the note
    assert not panel.band_note.isVisible() and 1100 in panel.freqs()


def test_presets_follow_the_curve_on_other_bands_and_standard_bands_come_back(qtbot, open_panel):
    panel = open_panel
    type_in(qtbot, panel.columns[1].box, '45')
    choose(panel, 'Bass boost')
    assert panel.gains() == eq_presets.preset_gains('Bass boost', panel.freqs())
    assert panel.preset_box.currentText() == 'Bass boost'
    panel.reset()
    assert panel.gains() == [0] * 10 and panel.freqs()[1] == 45           # Reset: all 0, bands kept
    panel.sliders[1].setValue(6)
    custom = (panel.freqs(), panel.gains())
    panel.standard_button.click()
    assert panel.freqs() == list(eq_presets.BANDS)
    assert panel.gains() == [round(g) for g in eq_presets.interpolate(*custom, eq_presets.BANDS)]   # the same shape
    assert panel.gains()[:3] == [0, 4, 0]                                # 45 Hz at +6: 62 Hz gets +4
    assert not panel.standard_button.isEnabled() and panel.standard_button.toolTip() == texts.STANDARD_ALREADY
    choose(panel, 'Vocal')
    assert panel.gains() == list(eq_presets.PRESETS['Vocal'])              # the ten bands: exactly as before


def test_turning_the_limiter_off_asks_first_and_keep_it_on_changes_nothing(panel):
    asked = []
    panel.ask_limiter_off = asked.append                                  # stands in for the question
    panel.limiter_switch.click()                                          # untick
    assert len(asked) == 1 and panel.limiter() and panel.limiter_switch.isChecked()
    assert panel.limiter_switch.thumb_position() == 1.0                  # the switch is drawn on, too
    assert panel.heard == [] and not panel.limiter_note.isVisibleTo(panel)        # "Keep it on": nothing happened
    asked[0]()                                                            # "Turn limiter off"
    assert not panel.limiter() and not panel.limiter_switch.isChecked()
    assert panel.limiter_switch.thumb_position() == 0.0
    assert panel.heard == [([0] * 10, True)] and panel.limiter_note.isVisibleTo(panel)
    assert panel.limiter_note.text() == 'Limiter off: loud parts can distort'
    assert panel.limiter_note.property('role') == 'warning'
    panel.limiter_switch.click()                                          # turning it on: no question
    assert len(asked) == 1 and panel.limiter() and not panel.limiter_note.isVisibleTo(panel)


def test_the_limiter_works_only_while_the_eq_is_on_and_loading_it_asks_nothing(panel):
    panel.ask_limiter_off = lambda yes: pytest.fail('no question when loading the remembered setting')
    panel.set_state([0] * 10, True, limiter=False)
    assert not panel.limiter() and panel.limiter_note.isVisibleTo(panel) and panel.limiter_switch.isEnabled()
    panel.eq_switch.click()
    assert not panel.limiter_switch.isEnabled() and not panel.limiter_note.isVisibleTo(panel)
    panel.eq_switch.click()
    assert panel.limiter_switch.isEnabled() and panel.limiter_note.isVisibleTo(panel)


def test_the_limiter_question_has_plain_buttons_and_keep_it_on_is_focused(qtbot, panel):
    panel.show()
    agreed = []
    box = panel.ask_limiter_off(lambda: agreed.append(True))
    qtbot.waitUntil(box.isVisible, timeout=2000)
    names = [b.text() for b in box.buttons()]
    assert sorted(names) == ['Keep it on', 'Turn limiter off'] and box.defaultButton().text() == 'Keep it on'
    assert 'harshly distorted' in box.informativeText() and 'room to spare' in box.informativeText()
    assert box.focusWidget() is box.defaultButton()                     # Keep it on has the focus
    next(b for b in box.buttons() if b.text() == 'Turn limiter off').click()
    assert agreed == [True]


def test_a_band_too_high_for_the_sound_output_is_said(qtbot, open_panel):
    panel = open_panel
    type_in(qtbot, panel.columns[9].box, '20k')
    panel.set_output_rate(44100)
    assert panel.rate_note.isVisible()
    assert panel.rate_note.text() == 'The 20 kHz band is too high for this sound output (44.1 kHz) and is switched off.'
    panel.set_output_rate(48000)
    assert not panel.rate_note.isVisible()


def test_twenty_bands_scroll_sideways_inside_the_panel(qtbot, open_panel):
    panel = open_panel
    for _ in range(10):                          # up to twenty (bounded: a broken button must fail, not hang)
        panel.add_button.click()
    qtbot.wait(20)
    assert panel.bands_scroll.horizontalScrollBar().maximum() > 0
    assert panel.width() <= 700


def test_bands_and_the_limiter_reach_the_sound_engine_and_are_remembered(qtbot, make_tab):      # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.eq_panel.ask_limiter_off = lambda yes: yes()
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    feeder = tab.audio._feeder
    tab.resize(900, 900)
    tab.show()
    qtbot.waitExposed(tab)
    tab.eq_panel.toggle_button.click()
    first = tab.eq_panel.sliders[0]
    QTest.mouseClick(first, Qt.MouseButton.LeftButton, pos=first.rect().center())     # pick the 31 Hz band
    tab.eq_panel.remove_button.click()                                   # 31 Hz goes
    tab.eq_panel.limiter_switch.click()
    qtbot.waitUntil(lambda: len(feeder._eq_freqs) == 9 and not feeder._eq_limiter, timeout=3000)
    assert feeder._eq.freqs == tuple(float(f) for f in eq_presets.BANDS[1:]) and not feeder._eq.limiter
    tab.shutdown()
    again = make_tab()
    assert again.eq_panel.freqs() == list(eq_presets.BANDS[1:]) and not again.eq_panel.limiter()


def test_the_page_tells_the_panel_the_outputs_sample_rate(qtbot, make_tab):     # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    qtbot.waitUntil(lambda: tab.eq_panel._rate == 44100, timeout=3000)


def test_the_page_only_scrolls_when_its_parts_do_not_fit_at_their_smallest(qtbot, make_tab):     # noqa: F811
    """GitHub's Windows run (V5.0): with the header row able to wrap, the page was sized by the list's preferred height
    (192 px) instead of its minimum, so it scrolled by 2 px at 960×600 on Windows' taller controls. A height between
    the two shows the same thing on any computer."""
    tab = make_tab()
    tab.resize(720, 504)
    tab.show()
    qtbot.waitExposed(tab)
    content = tab.scroll.widget()
    smallest = content.heightForWidth(content.width())
    preferred = content.layout().totalHeightForWidth(content.width())
    assert smallest < preferred
    tab.resize(720, smallest + 4)
    qtbot.wait(50)
    assert tab.scroll.verticalScrollBar().maximum() == 0 and tab.table.height() >= ui.LIST_LOW_HEIGHT


def test_edit_tags_big_view_and_mini_player_are_quiet_and_level_with_the_add_buttons(tab):
    """v.8.15.0: the three buttons sit at the right end of the add row (before, on the song title's line)."""
    row = tab.add_files_button.mapTo(tab, QPoint(0, 0)).y()
    for widget in (tab.edit_button, tab.view_button, tab.mini_button):
        assert widget.property('role') == 'ghost'
        assert abs(widget.mapTo(tab, QPoint(0, 0)).y() - row) <= 8, widget.accessibleName()


@pytest.fixture
def look(qapp):
    """The app's own style and style sheet: without them every button has another width."""
    before = qapp.style().name()
    fonts.load()
    qapp.setStyle(AppStyle())
    theme.apply('light', skin='silver')
    yield
    theme.plain()
    qapp.setStyle(before)


def test_the_band_tools_sit_beside_the_bands_or_under_them_when_narrow(look, panel):
    panel.ensurePolished()
    panel.resize(900, 300)
    assert panel._arrange() and not panel.divider.isHidden()
    row = sum(panel._tool_widths()) + 4 * panel._tools.spacing() + 2 * eq_ui.PANEL_MARGIN
    panel.resize(row + 10, 300)                                  # too narrow for both, wide enough for the row
    assert not panel._arrange() and panel.divider.isHidden()
    panel.resize(row - 10, 300)                                  # not even the row fits: beside (bands scroll)
    assert panel._arrange()


# --- the owner's own presets (v.8.8.0) -------------------------------------------------------------------------------

@pytest.fixture
def asking(panel, monkeypatch):
    """The name and delete questions, answered by the test: ``asking.answers`` are typed in turn; each question asked is
    kept in ``asking.asked`` (title, prompt, text). Delete is answered ``asking.delete``."""
    state = type('Asking', (), {'answers': [], 'asked': [], 'delete': True})()

    def ask_name(title, prompt, text, ok, done):
        state.asked.append((title, prompt, text))
        if state.answers:
            done(state.answers.pop(0))
    monkeypatch.setattr(panel, 'ask_name', ask_name)
    monkeypatch.setattr(panel, 'ask_delete', lambda name, yes: state.delete and yes())
    panel.saved = []
    panel.presets_changed.connect(lambda presets: panel.saved.append(presets))
    return state


def menu_data(panel):
    """The "⋯" menu's commands that can be used now."""
    panel._fill_preset_menu()
    return [action.data() for action in panel.preset_menu.actions() if action.data() and action.isEnabled()]


def test_save_as_preset_keeps_the_bands_and_levels_and_shows_it_as_the_owners(panel, asking):
    panel.add_band()                                             # 11 bands: not the standard ones
    panel.sliders[0].setValue(4)
    freqs, gains = panel.freqs(), panel.gains()
    asking.answers = ['  Late   night ']
    panel.preset_command(eq_ui.SAVE)
    assert panel.saved[-1] == [{'name': 'Late night', 'freqs': freqs, 'gains': gains}]
    assert panel.preset_box.currentText() == 'Late night'
    heading = panel.preset_box.findText(texts.OWN_PRESETS)
    assert heading > panel.preset_box.findText('Loudness')        # after the built-in ones, under its heading
    assert not panel.preset_box.model().item(heading).isEnabled()
    assert eq_ui.RENAME in menu_data(panel) and eq_ui.DELETE in menu_data(panel)


def test_choosing_an_own_preset_brings_back_its_bands_and_levels(panel, asking):
    panel.add_band()
    panel.sliders[2].setValue(-6)
    freqs, gains = panel.freqs(), panel.gains()
    asking.answers = ['Mine']
    panel.preset_command(eq_ui.SAVE)
    panel.standard_bands()
    choose(panel, 'Flat')
    assert panel.freqs() == list(eq_presets.BANDS) and panel.preset_box.currentText() == 'Flat'
    panel.heard.clear()
    choose(panel, 'Mine')
    assert panel.freqs() == freqs and panel.gains() == gains
    assert panel.heard == [(gains, True)]                          # the page is told once
    assert eq_ui.DELETE in menu_data(panel)


@pytest.mark.parametrize('name', ['', '   ', 'Flat', 'bass BOOST', 'Custom', 'x' * 41])
def test_a_name_that_cannot_be_used_asks_again_saying_why(panel, asking, name):
    asking.answers = [name]
    panel.preset_command(eq_ui.SAVE)
    assert panel.saved == [] and len(asking.asked) == 2            # asked again
    assert asking.asked[1][2] == name                             # with what was typed still in the box


def test_saving_under_one_of_your_names_replaces_that_preset(panel, asking):
    asking.answers = ['Mine']
    panel.preset_command(eq_ui.SAVE)
    panel.sliders[0].setValue(3)
    asking.answers = ['MINE']
    panel.preset_command(eq_ui.SAVE)
    assert [p['name'] for p in panel.own_presets()] == ['MINE'] and panel.own_presets()[0]['gains'][0] == 3


def test_rename_and_delete_only_the_owners_presets(panel, asking):
    panel.sliders[1].setValue(1)
    asking.answers = ['One']
    panel.preset_command(eq_ui.SAVE)
    panel.sliders[0].setValue(2)
    asking.answers = ['Two']
    panel.preset_command(eq_ui.SAVE)
    asking.answers = ['One']                                        # taken by the other one: asked again
    panel.preset_command(eq_ui.RENAME)
    assert [p['name'] for p in panel.own_presets()] == ['One', 'Two'] and asking.asked[-1][2] == 'One'
    asking.answers = ['Three']
    panel.preset_command(eq_ui.RENAME)
    assert [p['name'] for p in panel.own_presets()] == ['One', 'Three']
    assert panel.preset_box.currentText() == 'Three'
    asking.delete = False                                           # "Keep it"
    panel.preset_command(eq_ui.DELETE)
    assert len(panel.own_presets()) == 2
    asking.delete = True
    panel.preset_command(eq_ui.DELETE)
    assert [p['name'] for p in panel.own_presets()] == ['One'] and panel.saved[-1][0]['name'] == 'One'
    assert panel.gains()[0] == 2                                    # the sliders stay as they were
    choose(panel, 'Flat')
    assert menu_data(panel) == [eq_ui.SAVE]                                  # built-ins: never renamed or deleted


def test_an_own_preset_with_a_built_ins_levels_can_still_be_chosen_renamed_and_deleted(panel, asking):
    """Review of v.8.8.0: 15 flat bands saved as "My layout" showed as Flat, so Rename and Delete never appeared."""
    while len(panel.freqs()) < 15:
        panel.add_band()
    asking.answers = ['My layout']
    panel.preset_command(eq_ui.SAVE)
    assert panel.preset_box.currentText() == 'My layout' and eq_ui.DELETE in menu_data(panel)
    choose(panel, 'Flat')
    assert panel.preset_box.currentText() == 'Flat' and eq_ui.DELETE not in menu_data(panel)
    choose(panel, 'My layout')
    assert panel.preset_box.currentText() == 'My layout' and eq_ui.DELETE in menu_data(panel)
    panel.standard_bands()
    choose(panel, 'Vocal')
    asking.answers = ['Mine']
    panel.preset_command(eq_ui.SAVE)
    assert panel.preset_box.currentText() == 'Mine'
    panel.preset_command(eq_ui.DELETE)
    assert [p['name'] for p in panel.own_presets()] == ['My layout'] and panel.preset_box.currentText() == 'Vocal'


def test_the_wheel_and_arrow_keys_on_the_list_never_open_a_question(qtbot, panel, asking):
    """Review of v.8.8.0: Down on the closed list walked onto "Save as preset…" and opened the dialog."""
    asking.answers = ['Mine']
    panel.preset_command(eq_ui.SAVE)
    asked = len(asking.asked)
    panel.preset_box.setFocus()
    for _ in range(panel.preset_box.count() + 2):
        QTest.keyClick(panel.preset_box, Qt.Key.Key_Down)
    for _ in range(panel.preset_box.count() + 2):
        QTest.keyClick(panel.preset_box, Qt.Key.Key_Up)
    assert len(asking.asked) == asked
    assert all(panel.preset_box.itemData(i) in (*eq_presets.PRESETS, eq_presets.CUSTOM, None)
               or str(panel.preset_box.itemData(i)).startswith(eq_ui.OWN) for i in range(panel.preset_box.count()))


@pytest.mark.parametrize('name', ['Plano', 'voz', 'Personalizado', 'Más graves'])
def test_built_in_names_in_every_language_are_kept_for_the_built_ins(panel, asking, name):
    asking.answers = [name]
    panel.preset_command(eq_ui.SAVE)
    assert panel.saved == []


def test_names_are_shown_as_typed_in_the_menu_and_questions(qtbot, panel):
    panel._own = [{'name': '<b>R&B</b>', 'freqs': panel.freqs(), 'gains': [1] + [0] * 9}]
    panel._sync_preset(refill=True)
    choose(panel, '<b>R&B</b>')
    panel._fill_preset_menu()
    [delete] = [a for a in panel.preset_menu.actions() if a.data() == eq_ui.DELETE]
    assert delete.text() == texts.DELETE_PRESET.format(name='<b>R&&B</b>')    # "&&" shows one "&"
    box = panel.ask_delete('<b>R&B</b>', lambda: None)
    assert box.textFormat() == Qt.TextFormat.PlainText
    box.close()
    dialog = panel.ask_name('t', texts.RENAME_PRESET_LABEL.format(name='<b>R&B</b>'), '', 'OK', lambda name: None)
    assert all(words.textFormat() == Qt.TextFormat.PlainText for words in dialog.findChildren(eq_ui.QLabel))
    dialog.close()


def test_own_presets_are_stored_and_damaged_entries_are_left_out():
    logic.save_custom_presets([{'name': 'Mine', 'freqs': [40, 400, 4000], 'gains': [3, 0, -3]}])
    assert logic.custom_presets() == [{'name': 'Mine', 'freqs': [40, 400, 4000], 'gains': [3, 0, -3]}]
    good = {'name': 'Good', 'bands': [[100, 1], [1000, 2], [10000, 3]]}
    settings.current().update_section('player', eq_custom=[
        'junk', {'name': 5, 'bands': good['bands']}, {'name': 'Flat', 'bands': good['bands']},
        {'name': '', 'bands': good['bands']}, {'name': 'No bands', 'bands': [[1, 2]]}, good,
        {'name': 'good', 'bands': good['bands']}, {'name': 'Plano', 'bands': [[5000, 20], [50, -20], [500, 0]]}])
    assert logic.custom_presets() == [{'name': 'Good', 'freqs': [100, 1000, 10000], 'gains': [1, 2, 3]},
                                      {'name': 'Plano', 'freqs': [50, 500, 5000], 'gains': [-12, 0, 12]}]
    settings.current().update_section('player', eq_custom={'not': 'a list'})
    assert logic.custom_presets() == []


def test_own_presets_are_remembered_between_runs(qtbot, make_tab, monkeypatch):       # noqa: F811
    tab = make_tab()
    monkeypatch.setattr(tab.eq_panel, 'ask_name', lambda title, prompt, text, ok, done: done('Evening'))
    tab.eq_panel.sliders[0].setValue(6)
    tab.eq_panel.preset_command(eq_ui.SAVE)
    other = make_tab()
    assert [p['name'] for p in other.eq_panel.own_presets()] == ['Evening']
    assert other.eq_panel.preset_box.findText('Evening') >= 0


# ----- v.8.24.0: a slider moved while the equalizer is off is heard; the page says when a boost has no room -----

def test_moving_a_slider_turns_the_equalizer_on(panel):
    panel.set_state([0] * 10, False)
    panel.sliders[1].setValue(6)
    assert panel.on() and panel.heard == [([0, 6, 0, 0, 0, 0, 0, 0, 0, 0], True)]       # told once, already on
    assert panel.limiter_switch.isEnabled()


def test_choosing_a_preset_turns_it_on_but_flat_and_reset_do_not(panel):
    panel.set_state(BASS_BOOST, False)
    panel.reset()
    assert not panel.on()
    choose(panel, 'Flat')
    assert not panel.on()
    choose(panel, 'Vocal')
    assert panel.on() and panel.heard[-1][1] is True


def test_loading_remembered_sliders_leaves_the_switch_off(panel):
    panel.set_state(BASS_BOOST, False)
    assert not panel.on() and panel.heard == []


def test_the_note_about_a_boost_without_room(panel):
    panel.set_state(BASS_BOOST, True)
    assert not panel.room_note.isVisibleTo(panel)
    panel.show_held_back(2.0)
    assert not panel.room_note.isVisibleTo(panel)                       # hardly heard: not worth a word
    panel.show_held_back(9.04)
    assert panel.room_note.isVisibleTo(panel) and '9 dB' in panel.room_note.text()
    panel.eq_switch.click()
    assert not panel.room_note.isVisibleTo(panel)
