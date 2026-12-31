"""The keyboard's media keys (Play/Pause, Next, Previous) work the Player while another program is in front (v.8.10.0;
Windows only: a Mac has no way to do this without a permission question).

Windows gives a key to one program at a time, so the Player only holds them while a song is playing or paused, and gives
them back when the music stops, when the switch in Settings is turned off and when the app closes. A key another program
holds already is left to it; that is only written to the log.
"""
from __future__ import annotations

import sys
from functools import cache

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

from core.settings import MEDIA_KEYS

# our number for the key -> (its name in the log, Windows' key code, what the Player does, what a DJ set's player does)
KEYS = {0x0A01: ('Play/Pause', 0xB3, 'toggle_play', 'toggle'),
        0x0A02: ('Next', 0xB0, 'next', 'next'),
        0x0A03: ('Previous', 0xB1, 'previous', 'previous')}
MOD_NOREPEAT = 0x4000           # holding the key down counts once


class WindowsKeys:
    """The two Windows calls. Tests use a fake instead: the real ones would take the owner's keys."""

    @staticmethod
    @cache
    def _user32():
        import ctypes
        from ctypes import wintypes
        user = ctypes.WinDLL('user32', use_last_error=True)
        user.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        return user

    def take(self, hwnd: int, number: int, key: int) -> int:
        """0 when the key is ours now, else Windows' error number (1409: another program has it)."""
        import ctypes
        if self._user32().RegisterHotKey(hwnd, number, MOD_NOREPEAT, key):
            return 0
        return ctypes.get_last_error() or -1

    def give_back(self, hwnd: int, number: int):
        self._user32().UnregisterHotKey(hwnd, number)


def available() -> bool:
    """On Windows, in a real window (never in the hidden windows of the tests and the pictures)."""
    return sys.platform == 'win32' and QGuiApplication.platformName() == 'windows'


class MediaKeys:
    def __init__(self, tab, keys=None):
        self.tab = tab
        self.keys = keys or WindowsKeys()
        self._taken: dict[int, int] = {}        # number of a key that is ours -> the window it was taken for
        self._asked = False                     # the keys were asked for since the music started
        self._closed = False
        tab.ctx.settings.on_change(self._setting_changed)
        tab.ctx.bus.deck_changed.connect(self.update)
        self.update()

    def _setting_changed(self, key):
        if key == MEDIA_KEYS:
            self.update()

    def update(self):
        """Take the keys or give them back, whichever fits what the Player does now (called at every change)."""
        tab = self.tab
        plays = tab.state != 'stopped' and not tab.waiting and tab.queue.current is not None
        wanted = (not self._closed and (plays or tab.ctx.bus.deck is not None)
                  and tab.ctx.settings.get(MEDIA_KEYS) is not False)
        if wanted and not self._asked:
            self._asked = True
            hwnd = int(tab.window().winId())
            for number, (name, key, *_what) in KEYS.items():
                error = self.keys.take(hwnd, number, key)
                if error:
                    tab.ctx.log(f'Player: the {name} media key could not be used (Windows error {error}); '
                                'another program may have it.')
                else:
                    self._taken[number] = hwnd
        elif not wanted and self._asked:
            self.release()

    def release(self):
        self._asked = False
        while self._taken:
            number, hwnd = self._taken.popitem()
            self.keys.give_back(hwnd, number)

    def pressed(self, number: int) -> bool:
        """Windows says a key was pressed. False when it is not one of these. The Player (or the DJ set that plays) acts a moment
        later, not inside Windows' call."""
        if number not in KEYS:
            return False
        if number in self._taken:
            deck = self.tab.ctx.bus.deck
            QTimer.singleShot(0, self.tab, getattr(deck, KEYS[number][3]) if deck is not None else getattr(self.tab, KEYS[number][2]))
        return True

    def close(self):
        """The app closes: give the keys back and never take them again."""
        self._closed = True
        self.release()
