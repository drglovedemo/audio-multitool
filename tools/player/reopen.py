"""The Player goes on where it stopped (v.8.10.0): the last list, its song and its place come back at the start, paused.

Nothing of it is on the way of a start: the file is read on a small thread once the window is up (``PlayerTab.warm_up``),
no song file is opened, and the sound output stays closed until Play. Songs that are not there now (a drive that is not
connected) stay in the list; they say so when they are played.

**Started by opening songs from Explorer or Finder:** those songs play at once, alone, and the last list stays as it is in
its file (``aside``); "Bring back the last list" in the Player's menu adds it after them. Only when the owner adds songs of
his own does the new list take its place in the file; the old one is then kept as the earlier list, which the same menu
entry brings back.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QTimer, Signal

from core.settings import REOPEN_LIST

from . import remember, texts
from .remember import SavedList

SAVE_MS = 2000              # the list is saved this long after its last change
OFFER_MS = 3000             # after a start with songs: the last list is offered once the first messages are gone


class LastList(QObject):
    _arrived = Signal(str, object)          # why it was read, and the SavedList, None or the ValueError

    def __init__(self, tab):
        super().__init__(tab)
        self.tab = tab
        self.keeper = remember.Keeper(tab._engine_log)
        self.ready = False                  # nothing is written before the last list was read: it would be lost
        self.aside = False                  # songs were opened instead: the last list stays in its file
        self.own = False                    # the owner put songs in the list himself (not only from Explorer or Finder)
        self.kept: SavedList | None = None  # the last list while it is aside, once read
        self._closed = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SAVE_MS)
        self._timer.timeout.connect(self.save)
        self._arrived.connect(self._show)
        tab.ctx.settings.on_change(self._setting_changed)

    def on(self) -> bool:
        return self.tab.ctx.settings.get(REOPEN_LIST) is not False

    # ----- reading -----
    def start(self):
        """The window is up: read the last list."""
        if self.ready:
            return
        if self.on():
            self._read('start', remember.list_file())
        else:
            self.ready = True

    def opened(self):
        """Songs arrive from Explorer or Finder. Before the last list is back they are what this start is for."""
        if not self.ready:
            self.aside = True

    def _read(self, why: str, path):
        def work():
            try:
                found = remember.read(path)
            except (ValueError, OSError) as problem:
                found = problem
            try:
                self._arrived.emit(why, found)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=work, name='player-list', daemon=True).start()

    def _show(self, why: str, found):
        if self._closed:
            return
        if isinstance(found, Exception):
            self.tab._engine_log(f'The last list could not be read: {found}')
            self.tab._say(texts.LIST_DAMAGED, error=True)
            if why == 'start' and isinstance(found, OSError):
                self.keeper.keep_old = True     # it may be fine, only busy or locked now: put aside, not written over
            found = None
        if why == 'back':
            if found is not None:
                self._add_back(found, drop_earlier=True)
            return
        self.ready = True
        if found is None or (self.aside and not found.own):     # nothing to keep: songs opened one day, others today
            self.aside = False
            self.changed()
        elif self.aside:
            self.kept = found
            QTimer.singleShot(OFFER_MS, self, self._offer)
            self.changed()                      # songs of the owner's may have come in meanwhile
        else:
            self.own = self.own or found.own
            self.tab.reopen(found)
            self.tab._say(texts.REOPENED.format(count=len(found.tracks)))

    # ----- bringing it back -----
    def can_bring_back(self) -> bool:
        return self.on() and (self.kept is not None or remember.earlier_file().is_file())

    def _offer(self):
        if self.kept is not None and not self._closed and not self.tab.status.property('role') == 'error':
            self.tab._say(texts.LIST_KEPT.format(count=len(self.kept.tracks)), action=(texts.LIST_ADD, self.bring_back))

    def bring_back(self):
        """Add the list that was put aside after the songs there are."""
        if self.kept is not None:
            self._add_back(self.kept, drop_earlier=not self.aside)
        else:
            self._read('back', remember.earlier_file())

    def _add_back(self, saved: SavedList, drop_earlier: bool):
        self.kept, self.aside, self.own = None, False, True
        self.keeper.drop_earlier = drop_earlier
        self.tab.add_tracks(saved.tracks)
        self.tab._say(texts.BROUGHT_BACK.format(count=len(saved.tracks)))

    # ----- saving -----
    def added(self):
        """The owner put songs in the list himself."""
        self.own = True

    def changed(self):
        """The list, the current song or its place changed: save it in a moment."""
        if self.ready and not self._closed and self.on():
            self._timer.start()

    def save(self, wait: bool = False):
        self._timer.stop()
        if not self.ready or self._closed or not self.on():
            return
        if self.aside:
            if not self.own:
                return                          # only opened songs: the last list stays the one that comes back
            self.aside, self.keeper.keep_old = False, True
        queue = self.tab.queue
        self.keeper.save(SavedList(list(queue.tracks), queue.current_index, self.tab.place_to_remember(), queue.finished,
                                   self.own, queue.detour()), wait)

    def _setting_changed(self, key: str):
        if key != REOPEN_LIST or self._closed:
            return
        if self.on():
            self.ready = True
            self.save()
        else:
            self._timer.stop()
            self.kept, self.aside = None, False
            self.keeper.forget()

    def close(self):
        self.save(wait=True)
        self._closed = True
