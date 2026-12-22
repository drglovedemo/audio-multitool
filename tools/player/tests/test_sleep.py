"""The sleep timer (v.8.10.0). The clock is turned by hand; fake sound card."""
from __future__ import annotations

import pytest

from tools.player import logic, texts

from .test_list_speed import loose
from .test_ui import make_tab, playing_title, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(make_tab):    # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.now = 1000.0
    tab.sleep.clock = lambda: tab.now
    tab._loaded((loose('a.mp3', 'b.mp3', 'c.mp3'), []))
    return tab


def at(tab, seconds):
    """So many seconds after the timer was set."""
    tab.now = 1000.0 + seconds
    tab.sleep.tick()


def loudness(tab):
    return tab.backends[0].sink.volume


def test_after_the_minutes_the_sound_fades_and_pauses_and_play_goes_on_as_loud_as_before(qtbot, tab):
    tab.volume_slider.setValue(50)
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.sleep.choose(15)
    assert tab.sleep.button.text() == 'Stops in 15 min' and not tab.sleep.button.isHidden()
    at(tab, 14 * 60 - 1)
    assert tab.sleep.button.text() == 'Stops in 2 min' and tab.sleep.factor == 1.0
    at(tab, 15 * 60 - 10)                                       # halfway through the fade
    qtbot.waitUntil(lambda: loudness(tab) == pytest.approx(0.25), timeout=3000)
    assert tab.volume_slider.value() == 50 and tab.state == 'playing'
    at(tab, 15 * 60)
    wait_state(qtbot, tab, 'paused')
    assert tab.status.text() == texts.SLEEP_PAUSED and tab.sleep.button.isHidden() and playing_title(tab) == 'a'
    qtbot.waitUntil(lambda: loudness(tab) == pytest.approx(0.5), timeout=3000)
    tab.toggle_play()
    wait_state(qtbot, tab, 'playing')
    tab.shutdown()
    assert tab.ctx.settings.get('player')['volume'] == 50                 # the fade is never saved


def test_the_pause_is_ordered_before_the_volume_comes_back(tab):
    orders = []

    class Engine:
        def __getattr__(self, name):
            return lambda *args, **_kw: orders.append(name)
    tab.audio, tab.state = Engine(), 'playing'
    tab.sleep.choose(15)
    at(tab, 15 * 60 - 1)
    orders.clear()
    at(tab, 15 * 60)
    assert orders == ['pause', 'set_volume']


def test_a_click_on_what_is_set_turns_it_off_and_the_volume_is_back(qtbot, tab):
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.sleep.choose(30)
    at(tab, 30 * 60 - 5)
    assert tab.sleep.factor == 0.25
    tab.sleep.button.click()
    assert not tab.sleep.on and tab.sleep.factor == 1.0 and tab.sleep.button.isHidden()
    assert tab.status.text() == texts.SLEEP_IS_OFF
    at(tab, 31 * 60)
    assert tab.state == 'playing'


def test_a_timer_that_ends_while_nothing_plays_just_ends(qtbot, tab):
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.sleep.choose(15)
    tab.toggle_play()
    wait_state(qtbot, tab, 'paused')
    tab._say('something')
    at(tab, 20 * 60)
    assert not tab.sleep.on and tab.state == 'paused' and tab.status.text() == 'something'


@pytest.mark.parametrize('repeat, waits', [(logic.REPEAT_OFF, 'b'), (logic.REPEAT_ONE, 'a')])
def test_after_this_song_the_next_one_waits_paused_at_its_start(qtbot, make_tab, fakes, repeat, waits):    # noqa: F811
    tab = make_tab(seconds=0.4)    # noqa: F811
    tab._loaded((loose('a.mp3', 'b.mp3', 'c.mp3'), []))
    tab.queue.repeat = repeat
    tab.play_row(0)
    tab.sleep.choose('song')
    assert tab.sleep.button.text() == 'Stops after this song' and tab._ahead is None
    qtbot.waitUntil(lambda: tab.waiting, timeout=5000)
    qtbot.wait(100)
    assert tab.state == 'paused' and playing_title(tab) == waits and tab._place() == 0.0
    assert not tab.sleep.on and tab.sleep.button.isHidden() and tab.status.text() == texts.SLEEP_PAUSED
    made = len(fakes.FakeDecoder.made)
    qtbot.wait(100)
    assert len(fakes.FakeDecoder.made) == made                  # nothing goes on
    tab.toggle_play()
    qtbot.waitUntil(lambda: len(fakes.FakeDecoder.made) > made, timeout=3000)


def test_after_this_song_at_the_end_of_the_list_is_just_the_end(qtbot, make_tab):    # noqa: F811
    tab = make_tab(seconds=0.4)    # noqa: F811
    tab._loaded((loose('a.mp3'), []))
    tab.play_row(0)
    tab.sleep.choose('song')
    qtbot.waitUntil(lambda: tab.queue.finished, timeout=5000)
    assert not tab.sleep.on and not tab.waiting


def test_turned_off_again_the_songs_join_as_before(tab):
    told = []
    tab.play_row(0)
    tab.audio.set_next = lambda path, token: told.append(path and path.name)
    tab.sleep.choose('song')
    tab.next()
    assert told[-1] is None                                     # another song: still only this one
    tab.sleep.choose(None)
    assert told[-1] == 'c.mp3'


def test_chosen_in_the_last_moment_the_song_that_joined_is_stopped(qtbot, tab):
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    token = tab._ahead_token
    tab.sleep.after_song = True                                 # the engine had joined the next song already
    tab._song_joined(token)
    assert tab.waiting and playing_title(tab) == 'b' and not tab.sleep.on


def test_the_menu_shows_what_is_set(tab):
    tab._fill_more_menu()
    assert tab.sleep.menu.menuAction() in tab.more_menu.actions()
    words = [a.text() for a in tab.sleep.menu.actions()]
    assert words == ['Off', '15 minutes', '30 minutes', '45 minutes', '60 minutes', 'After this song']
    checked = lambda: [a.text() for a in tab.sleep.menu.actions() if a.isChecked()]    # noqa: E731
    assert checked() == ['Off']
    tab.sleep.menu.actions()[2].trigger()
    assert checked() == ['30 minutes'] and tab.sleep.minutes == 30
    tab.sleep.choose('song')
    assert checked() == ['After this song']
