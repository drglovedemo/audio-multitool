"""'Send to' between tools. Tools never import each other; they exchange file lists here."""
from __future__ import annotations

import os

from PySide6.QtCore import QObject, Signal


class Bus(QObject):
    files = Signal(str, list)      # (target tool id, [paths])
    show_tool = Signal(str)        # ask the window to switch to a tool's tab
    play = Signal(list, bool)      # ([paths], start now?): ask the Player to play or queue songs

    def send(self, target: str, paths, *, show: bool = True):
        paths = [str(p) for p in paths]
        if not paths:
            return
        self.files.emit(target, paths)
        if show:
            self.show_tool.emit(target)

    def play_files(self, paths, *, now: bool = True) -> list[str]:
        """Ask the Player to play these songs now (``now``: right after the one playing, and start
        the first) or only add them to the end of its list. Files and folders that no longer exist are
        left out; those are returned so the tool can say so in plain words."""
        paths = [str(p) for p in paths]
        missing = [p for p in paths if not os.path.exists(p)]
        found = [p for p in paths if p not in missing]
        if found:
            self.play.emit(found, now)
        return missing


def play_note(paths, missing, *, now: bool = True) -> str:
    """The plain sentence a tool shows after Play / Add to queue: what was sent, and which files
    could not be (moved or deleted)."""
    count = len(paths) - len(missing)
    names = ', '.join(os.path.basename(str(p).rstrip('/\\')) for p in missing[:3])
    lost = (f'{names}{" and more" if len(missing) > 3 else ""} could not be found '
            f'(moved or deleted).') if missing else ''
    if count <= 0:
        return lost or 'Nothing to play.'
    what = f'{count} song{"" if count == 1 else "s"}'
    sent = f'Sent {what} to the Player to play.' if now else f'Added {what} to the Player’s list.'
    return f'{sent} {lost}'.strip()
