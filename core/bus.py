"""'Send to' between tools. Tools never import each other; they exchange file lists here."""
from __future__ import annotations

import os

from PySide6.QtCore import QObject, Signal

from . import texts


class Bus(QObject):
    files = Signal(str, list)      # (target tool id, [paths]): files a tool has taken (for observers and tests)
    show_tool = Signal(str)        # ask the window to switch to a tool's tab
    play = Signal(list, bool)      # ([paths], start now?): ask the Player to play or queue songs
    play_set = Signal(list)        # [paths]: ask the Player to play a DJ set, in this order also with shuffle on

    hush = Signal()                # something else makes sound now: the Player pauses
    playing = Signal(str, bool)    # (the song in the Player, '' for none; is it running?): lists elsewhere mark it (v.8.44.0)

    deck_changed = Signal()        # the set's player started or stopped: the media keys are its while it plays (v.8.44.0)

    def __init__(self, parent=None):
        super().__init__(parent)
        # The window's ``route_files(target, paths)``: hands the files to the tool and returns None when it took them,
        # or the tool's plain reason why not (it is busy). Without a window (tests) every send counts as taken.
        self.receiver = None
        # The window's answer to "is this tool there to send files to?" (it does not build a page that waits).
        self.offers = lambda target: True
        self.deck = None
        self.playing_now = ('', False)          # as ``playing`` said it last, for a page that is built later

    def set_deck(self, deck):
        """The player of a DJ set while one plays (``toggle``, ``next``, ``previous``), else None."""
        if deck is not self.deck:
            self.deck = deck
            self.deck_changed.emit()

    def say_playing(self, path: str, running: bool):
        if (path, running) != self.playing_now:
            self.playing_now = path, running
            self.playing.emit(path, running)

    def send(self, target: str, paths, *, show: bool = True) -> str | None:
        """Hand files to another tool ("Send to …"). Returns None when the tool took them (and then switches to it if
        ``show``), or a sentence for the person saying why not ("Convert is busy. No files were added…"): the sending
        tool shows it, so a refused transfer never looks like a success (UX-20)."""
        paths = [str(p) for p in paths]
        if not paths:
            return None
        refusal = self.receiver(target, paths) if self.receiver is not None else None
        if refusal:
            return refusal
        self.files.emit(target, paths)
        if show:
            self.show_tool.emit(target)
        return None

    def play_files(self, paths, *, now: bool = True) -> list[str]:
        """Ask the Player to play these songs now (``now``: right after the one playing, and start
        the first) or only add them to the end of its list. Files and folders that no longer exist are
        left out; those are returned so the tool can say so in plain words."""
        found, missing = self._there(paths)
        if found:
            self.play.emit(found, now)
        return missing

    def play_in_order(self, paths) -> list[str]:
        """Like ``play_files`` with ``now``, for a DJ set: its songs play in exactly this order, whatever the Player's
        shuffle says, and take the place of the set that was sent before."""
        found, missing = self._there(paths)
        if found:
            self.play_set.emit(found)
        return missing

    @staticmethod
    def _there(paths) -> tuple[list[str], list[str]]:
        """(the paths that exist, the others)"""
        paths = [str(p) for p in paths]
        missing = [p for p in paths if not os.path.exists(p)]
        return [p for p in paths if p not in missing], missing


def _noun(what: str, count: int) -> str:
    """'file' / 'files' / 'song' / 'songs' (the words callers pass) in the language in use."""
    return (texts.NOUN_SONG if what.startswith('song') else texts.NOUN_FILE).format(count=count)


def busy_note(tool: str, what: str = 'files') -> str:
    """What a busy tool answers when files are handed or dropped to it. Nothing is queued for later."""
    return texts.BUSY.format(tool=tool, what=_noun(what, 2))


def intake_note(added: int, already: int, skipped: int, *, what: str = 'file') -> str:
    """The line after adding files, telling apart: some added, all already in the list, none usable, nothing found.
    ``already``: files that were in the list before; ``skipped``: files that are not media or could not be read."""
    if added:
        text = texts.ADDED.format(count=added, what=_noun(what, added))
        if already:
            text += ' ' + texts.ALREADY_IN_LIST.format(count=already)
        if skipped:
            text += ' ' + texts.SKIPPED_UNUSABLE.format(count=skipped)
        return text
    if already and not skipped:
        return (texts.ALL_ALREADY_SONG if what.startswith('song') else texts.ALL_ALREADY_FILE).format(count=already)
    if skipped:
        return (texts.NOTHING_USABLE.format(count=skipped, what=_noun(what, skipped))
                + (' ' + texts.ALREADY_IN_LIST.format(count=already) if already else ''))
    return texts.NOTHING_FOUND


def missing_note(missing) -> str:
    """Which files could not be found ('' for none)."""
    names = ', '.join(os.path.basename(str(p).rstrip('/\\')) for p in missing[:3])
    return (texts.PLAY_MISSING_MORE if len(missing) > 3 else texts.PLAY_MISSING).format(names=names) if missing else ''


def play_note(paths, missing, *, now: bool = True) -> str:
    """The plain sentence a tool shows after Play / Add to queue: what was sent, and which files
    could not be (moved or deleted)."""
    count = len(paths) - len(missing)
    lost = missing_note(missing)
    if count <= 0:
        return lost or texts.PLAY_NOTHING
    sent = (texts.PLAY_SENT if now else texts.PLAY_ADDED).format(count=count)
    return f'{sent} {lost}'.strip()
