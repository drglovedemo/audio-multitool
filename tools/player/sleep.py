"""The sleep timer (v.8.10.0; the ⋯ menu): the music stops after a number of minutes, or after the song that plays.

After minutes the sound gets softer over the last seconds, then the Player pauses, so Play goes on at the same place. The
volume slider and the saved volume never change: ``factor`` is an extra step between the slider and the sound engine
(``PlayerTab.send_volume``). The timer is not kept when the app closes.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu

from core.widgets import button, set_icon, set_words

from . import texts

MINUTES = (15, 30, 45, 60)
FADE = 20.0                             # s: the sound gets softer this long before it pauses
TICK_MS, FADE_TICK_MS = 1000, 200


class SleepTimer(QObject):
    def __init__(self, tab, clock=time.monotonic):
        super().__init__(tab)
        self.tab = tab
        self.clock = clock              # (tests turn it by hand)
        self.minutes: int | None = None
        self.after_song = False
        self.factor = 1.0
        self._ends = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)
        self.menu = QMenu(texts.SLEEP, tab)
        group = QActionGroup(self.menu)
        self._actions = {}
        for choice in (None, *MINUTES, 'song'):
            words = (texts.SLEEP_OFF if choice is None else texts.SLEEP_AFTER_SONG if choice == 'song'
                     else texts.SLEEP_MINUTES.format(count=choice))
            action = self.menu.addAction(words)
            action.setCheckable(True)
            group.addAction(action)
            action.triggered.connect(lambda _checked=False, choice=choice: self.choose(choice))
            self._actions[choice] = action
        # what is set, in the status line; a click turns it off
        self.button = button('', lambda: self.choose(None), 'ghost', texts.SLEEP_CANCEL_TIP)
        self.button.setProperty('inline', True)
        set_icon(self.button, 'moon', 14)
        self._show()

    @property
    def on(self) -> bool:
        return self.after_song or self.minutes is not None

    def choose(self, choice):
        """None: off; a number of minutes; or 'song': after the song that plays."""
        self._set(choice)
        if choice is None:
            self.tab._say(texts.SLEEP_IS_OFF)

    def _set(self, choice):
        was_song = self.after_song
        self.after_song = choice == 'song'
        self.minutes = choice if isinstance(choice, int) else None
        if self.minutes is not None:
            self._ends = self.clock() + self.minutes * 60
            self._timer.start(TICK_MS)
        else:
            self._timer.stop()
        self._fade_to(1.0)
        if self.after_song != was_song:
            self.tab._look_ahead()              # the engine must (not) go straight on to the next song
        self._show()

    def tick(self):
        if self.minutes is None:
            return
        left = self._ends - self.clock()
        if left <= 0:
            playing = self.tab.state in ('playing', 'connecting')
            if playing:
                self.tab.audio.pause()          # before the volume comes back: the engine takes its orders in turn
            self._set(None)
            if playing:
                self.tab._say(texts.SLEEP_PAUSED)
            return
        if left <= FADE:
            self._fade_to(left / FADE)
            self._timer.setInterval(FADE_TICK_MS)
        self._show()

    def _fade_to(self, factor: float):
        if factor != self.factor:
            self.factor = factor
            self.tab.send_volume()

    def song_over(self) -> bool:
        """A song played to its end. True: the music was to stop now (and the timer is done)."""
        if not self.after_song:
            return False
        self._set(None)
        return True

    def close(self):
        self._timer.stop()

    def _show(self):
        self._actions['song' if self.after_song else self.minutes].setChecked(True)
        self.button.setVisible(self.on)
        if self.on:
            words = (texts.SLEEP_SHOWN_SONG if self.after_song
                     else texts.SLEEP_SHOWN.format(count=max(1, math.ceil((self._ends - self.clock()) / 60))))
            if words != self.button.text():
                set_words(self.button, words)
                self.button.setAccessibleName(f'{words}. {texts.SLEEP_CANCEL_TIP}')
