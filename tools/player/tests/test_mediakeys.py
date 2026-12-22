"""The keyboard's media keys (v.8.10.0). Always a fake: the real registration would take the owner's keys."""
from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from core.settings import MEDIA_KEYS
from tools.player import mediakeys, remember

from .test_list_speed import loose
from .test_ui import make_tab, playing_title, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


class FakeKeys:
    def __init__(self, refused=()):
        self.refused, self.held = set(refused), set()

    def take(self, hwnd, number, key):
        assert (hwnd, number) not in self.held, 'taken twice'
        if key in self.refused:
            return 1409
        self.held.add((hwnd, number))
        return 0

    def give_back(self, hwnd, number):
        self.held.remove((hwnd, number))


@pytest.fixture
def tab(make_tab):    # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.log = []
    tab.ctx.log = tab.log.append
    tab._loaded((loose('a.mp3', 'b.mp3', 'c.mp3'), []))
    tab.media_keys = mediakeys.MediaKeys(tab, FakeKeys())
    return tab


def held(tab):
    return len(tab.media_keys.keys.held)


def test_the_keys_are_only_held_while_a_song_is_loaded(qtbot, tab):
    assert held(tab) == 0
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    assert held(tab) == 3
    tab.toggle_play()
    wait_state(qtbot, tab, 'paused')
    assert held(tab) == 3                                       # so the key can go on again
    tab.next()
    wait_state(qtbot, tab, 'playing')
    assert held(tab) == 3
    tab.clear_list()
    assert held(tab) == 0
    keys = tab.media_keys.keys
    tab.list_menu.undo()                                        # shown, but not loaded
    assert tab.state == 'paused' and not keys.held
    tab.toggle_play()
    wait_state(qtbot, tab, 'playing')
    assert len(keys.held) == 3
    tab.shutdown()
    assert not keys.held
    tab._update_buttons()
    assert not keys.held


def test_what_the_keys_do(qtbot, tab):
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    play, forward, back = mediakeys.KEYS
    assert tab.hot_key(forward) and playing_title(tab) == 'a'   # not inside Windows' call …
    qtbot.waitUntil(lambda: playing_title(tab) == 'b', timeout=3000)    # … but right after
    wait_state(qtbot, tab, 'playing')
    assert tab.hot_key(play)
    wait_state(qtbot, tab, 'paused')
    assert tab.hot_key(back)
    qtbot.waitUntil(lambda: playing_title(tab) == 'a', timeout=3000)
    assert not tab.hot_key(5)                                   # somebody else's


def test_a_key_another_program_has_is_only_written_to_the_log(qtbot, tab):
    tab.media_keys.keys.refused = {0xB3}
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab._update_buttons()
    assert held(tab) == 2
    said = [line for line in tab.log if 'media key' in line]
    assert len(said) == 1 and 'Play/Pause' in said[0] and '1409' in said[0]
    assert 'key' not in tab.status.text()


def test_the_switch_in_settings_works_at_once(qtbot, tab):
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.ctx.settings.set(MEDIA_KEYS, False)
    assert held(tab) == 0
    tab.ctx.settings.set(MEDIA_KEYS, True)
    assert held(tab) == 3


def test_a_list_that_came_back_does_not_take_the_keys_from_other_programs(qtbot, make_tab):    # noqa: F811
    remember.write(remember.SavedList(loose('a.mp3'), 0, 5.0))
    tab = make_tab()
    tab.media_keys = mediakeys.MediaKeys(tab, FakeKeys())
    tab.last_list.start()
    qtbot.waitUntil(lambda: tab.state == 'paused', timeout=5000)
    assert held(tab) == 0


def test_the_tests_never_take_the_real_keys(make_tab, monkeypatch):    # noqa: F811
    monkeypatch.setattr(mediakeys.WindowsKeys, 'take', lambda *_args: pytest.fail('the real keys'))
    assert not mediakeys.available()
    tab = make_tab()
    tab.warm_up()
    assert tab.media_keys is None and not tab.hot_key(0x0A01)


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows only')
def test_the_window_hands_the_key_to_the_player():
    import ctypes
    from ctypes import wintypes
    from app import titlebar
    got = []
    window = SimpleNamespace(hot_key=lambda number: got.append(number) or True)
    message = wintypes.MSG(message=0x0312, wParam=0x0A01)
    assert titlebar.native_event(window, b'windows_generic_MSG', ctypes.addressof(message)) == (True, 0)
    assert got == [0x0A01]
