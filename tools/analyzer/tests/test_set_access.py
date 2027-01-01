"""The DJ sets page without a mouse and with a screen reader: what each part says it is, every action by key, and where the keyboard is
after something closes. Keys go to the widget that has the focus, never to the real keyboard."""
from __future__ import annotations

from datetime import date

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QWidget

from core import widgets
from tools.analyzer import savewindow, setlist, texts
from tools.analyzer.live import deck, knobs, plan
from tools.analyzer.live.knobs import How
from tools.analyzer.tests.test_setview import fill, found, pick, tab, view    # noqa: F401  (fixtures)
from tools.analyzer.tests.test_transitions import page    # noqa: F401  (fixture)

pytestmark = pytest.mark.gui
Role, Text = QAccessible.Role, QAccessible.Text


def says(widget) -> QAccessible:
    return QAccessible.queryAccessibleInterface(widget)


def press(key, modifiers=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(QApplication.focusWidget(), key, modifiers)
    QApplication.processEvents()


def focus(widget):
    widget.window().activateWindow()
    widget.setFocus(Qt.FocusReason.TabFocusReason)
    assert QApplication.focusWidget() is widget


def playing(page, number=1):    # noqa: F811
    """As while song ``number`` plays; nothing is heard."""
    player, songs = page.player, page.set.songs
    player.songs, player.current, player.state = songs, songs[number].id, deck.PLAYING
    player._last_song, player._last_number = songs[number], number
    player.mix, player._mix_for = plan.Mix(plan.BLEND, 100.0, 0.0, 16.0, on_beat=True, beats=32), (songs[number].id, songs[number + 1].id)
    player.plan_again = lambda: None
    player.changed.emit()
    QApplication.processEvents()
    return player


def tab_order(window: QWidget) -> list[QWidget]:
    order, widget = [], window.nextInFocusChain()
    while widget is not window:
        if widget.isVisible() and widget.isEnabled() and widget.focusPolicy() & Qt.FocusPolicy.TabFocus and widget.focusProxy() is None:
            order.append(widget)
        widget = widget.nextInFocusChain()
    return order


# ----- what each part says it is -----

def test_the_presets_are_choices_with_names_and_the_chosen_one_has_the_keyboard(page):    # noqa: F811
    page.transition.show(1)
    tiles = page.transition.card.tiles
    found_ = [says(one) for one in tiles.findChildren(QAbstractButton)]
    assert [one.role() for one in found_] == [Role.RadioButton] * len(knobs.KINDS)
    assert [one.text(Text.Name) for one in found_] == [texts.MIX_KINDS[kind] for kind in knobs.KINDS]
    assert [one.state().checked for one in found_] == [kind == '' for kind in knobs.KINDS]
    drop = found_[knobs.KINDS.index(knobs.DROP)]
    assert drop.state().disabled and texts.MIX_NOT[plan.NO_BEAT] in drop.text(Text.Description)        # and why not
    page.window().activateWindow()
    tiles.setFocus()
    press(Qt.Key.Key_Right)
    here = says(QApplication.focusWidget())
    assert page.transition.card.how == How(knobs.BLEND)
    assert (here.role(), here.text(Text.Name), here.state().checked) == (Role.RadioButton, texts.MIX_KINDS[knobs.BLEND], True)
    assert sum(one.state().checked for one in found_) == 1


def test_a_screen_reader_can_press_a_preset(page):    # noqa: F811
    page.transition.show(1)
    tiles = page.transition.card.tiles
    tiles.findChildren(QAbstractButton)[knobs.KINDS.index(knobs.LAYERS)].click()
    assert page.transition.card.how == How(knobs.LAYERS)


def test_the_length_and_the_place_in_the_song_are_sliders_with_a_value(page):    # noqa: F811
    page.transition.show(1)
    length = says(page.transition.card.length)
    assert length.role() == Role.Slider and length.text(Text.Name) == texts.MIX_LENGTH
    assert length.valueInterface().currentValue() == 32 and '32' in length.text(Text.Description)
    length.valueInterface().setCurrentValue(16)                                 # as a screen reader sets it
    assert page.transition.card.how.beats == 16
    wave, sought = page.deck.wave, []
    wave.sought.connect(sought.append)
    wave.show_song(None, 200.0, None)
    wave.go_to(65.0)
    place = says(wave)
    assert place.role() == Role.Slider and place.valueInterface().currentValue() == 65 and place.valueInterface().maximumValue() == 200
    assert place.text(Text.Description) == '1:05 / 3:20' and not sought         # (what is only shown is not asked for)
    place.valueInterface().setCurrentValue(90)
    assert sought == [90.0]


def test_the_big_picture_says_what_it_shows(page):    # noqa: F811
    page.transition.show(1)
    assert texts.MIX_KINDS[knobs.FILTER] in page.transition.card.picture.accessibleName()


def test_the_name_of_a_row_of_choices_is_heard_on_each_of_them(page, tmp_path):    # noqa: F811
    window = savewindow.SaveWindow(page, page.set.songs, 0, tmp_path)
    try:
        for row in window.findChildren(widgets.Segmented):
            assert row.accessibleName(), 'a row of choices without a name'
            for one in row.buttons.values():
                assert says(one).role() == Role.RadioButton and says(one).text(Text.Description) == row.accessibleName()
        assert window.size_box.accessibleName() != window.what_box.accessibleName()
        assert window.name_box.text() and str(date.today().year) in window.name_box.text()
    finally:
        window.deleteLater()


def test_what_just_happened_is_said(page, monkeypatch):    # noqa: F811
    said = []
    monkeypatch.setattr(widgets, 'tell_reader', lambda _widget, words, **_more: said.append(words))
    pick(page, 'e')
    page.undo()
    assert said == [page.status.text()] and said[0]
    page.refresh('')
    page.say('')
    assert len(said) == 1                                                       # nothing to say


# ----- every action has a key -----

def test_a_key_opens_the_transition_of_the_chosen_song(page):    # noqa: F811
    page.window().activateWindow()
    pick(page, 'b')
    press(Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
    assert page.transition.open and page.asked[-1][:2] == ('b', 'c')
    press(Qt.Key.Key_Escape)
    assert not page.transition.open and QApplication.focusWidget() is page.table
    pick(page, 'e')
    press(Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)                    # nothing comes after the last one
    assert not page.transition.open and page.status.text() == texts.LISTEN_NEEDS


# ----- where the keyboard is -----

def test_closing_the_card_gives_the_keyboard_back_to_the_key_that_opened_it(page):    # noqa: F811
    playing(page)
    focus(page.deck.mix_key)
    press(Qt.Key.Key_Space)
    assert page.transition.open and page.transition.card.isAncestorOf(QApplication.focusWidget()) or QApplication.focusWidget() is page.transition.card
    press(Qt.Key.Key_Escape)
    assert not page.transition.open and QApplication.focusWidget() is page.deck.mix_key


def test_a_card_that_closes_by_itself_leaves_the_keyboard_where_it_is(page):    # noqa: F811
    playing(page)
    page.transition.show(1)
    focus(page.deck.volume)
    page.transition.close()
    assert QApplication.focusWidget() is page.deck.volume


def test_closing_the_better_songs_gives_the_keyboard_back(page):    # noqa: F811
    page.window().activateWindow()
    pick(page, 'b')
    focus(page.swap_button)
    press(Qt.Key.Key_Space)
    assert page.panel.isAncestorOf(QApplication.focusWidget())
    press(Qt.Key.Key_Escape)
    assert not page.panel.isVisible() and QApplication.focusWidget() is page.swap_button


def test_choosing_the_right_speed_keeps_the_keyboard_there(page):    # noqa: F811
    unsure = setlist.song('u', found('u', 90, '3A', sure=False), title='u')
    page.set.add([unsure])
    page.refresh()
    page.window().activateWindow()
    pick(page, 'u')
    before = page.song.speed.value()
    focus(next(one for one in page.song.speed.buttons.values() if one.isChecked()))
    press(Qt.Key.Key_Right if before < 100 else Qt.Key.Key_Left)
    here = QApplication.focusWidget()
    assert page.song.speed.value() != before
    assert here in page.song.speed.buttons.values() and here.isVisible() and here.isChecked()


def test_playing_and_stopping_by_key_does_not_lose_the_keyboard(page):    # noqa: F811
    focus(page.play_button)
    player = playing(page)
    assert QApplication.focusWidget() is page.deck.play_button
    focus(page.deck.close_button)
    player._stopped()
    assert QApplication.focusWidget() is page.play_button


def test_a_key_that_waits_for_a_song_has_the_keyboard_again_afterwards(page):    # noqa: F811
    player = playing(page)
    focus(page.deck.next_button)
    player._set_state(deck.GETTING)
    player.changed.emit()
    assert not page.deck.next_button.isEnabled()
    for knob in (page.deck.low, page.deck.mid, page.deck.high, page.deck.filter):
        assert not knob.hasFocus()                                              # an arrow key meanwhile turns nothing
    player._set_state(deck.PLAYING)
    player.changed.emit()
    assert QApplication.focusWidget() is page.deck.next_button


def test_at_the_last_song_next_hands_the_keyboard_to_pause(page):    # noqa: F811
    player = playing(page, 3)
    focus(page.deck.next_button)
    player.current = page.set.songs[4].id
    player.changed.emit()
    assert not page.deck.next_button.isEnabled() and QApplication.focusWidget() is page.deck.play_button


def test_the_card_keeps_the_keyboard_when_it_goes_on_to_other_songs(page):    # noqa: F811
    place, study, waiting = page.transition, page.player.study, []
    place.show(1)
    page.window().activateWindow()
    place.card.tiles.setFocus()
    page.player.study = lambda *a: waiting.append(a)
    place.show(2)
    assert not place.card.tiles.isEnabled() and QApplication.focusWidget() is place.card
    study(*waiting[-1])
    assert place.card.tiles.isAncestorOf(QApplication.focusWidget())
    place.card.tiles.setFocus()
    place.follows, place.pair = True, tuple(one.id for one in page.set.songs[1:3])      # … also when it follows the player there
    player = playing(page, 2)
    player.study = page.player.study
    place._player_changed()
    assert place.card.isAncestorOf(QApplication.focusWidget()) or QApplication.focusWidget() is place.card


def test_tab_goes_through_the_panels_as_they_are_read(page):    # noqa: F811
    window = page.window()
    extra = [setlist.song(f'x{n}', found(f'x{n}', 121 + n, '2A'), title=f'x{n}') for n in range(3)]
    page.others = lambda: extra
    page.move([page.set.songs[4].id], 1)                                        # a song where it does not fit
    page.swap()
    assert page.panel.buttons
    order = tab_order(window)
    at = order.index(page.panel.close_button)
    assert order[at + 1:at + 1 + len(page.panel.buttons)] == page.panel.buttons
    page.close_swap()
    page.transition.show(1)
    order, card = tab_order(window), page.transition.card
    inside = [one for one in order if card.isAncestorOf(one)]
    at = order.index(inside[0])
    assert order[at:at + len(inside)] == inside and order[at - 1] is page.table
    assert [inside.index(one) for one in (card.length, card.listen_key, card.size_key, card.close_key)] == [1, 2, 3, 4]
    assert all(says(one).text(Text.Name) for one in order)                      # no stop that says nothing
