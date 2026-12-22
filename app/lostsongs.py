"""Songs without a file in their place (v.8.10.0): the app was stopped (a crash, a power cut, Task Manager) while it was
replacing one ("Save to original", "Convert next to originals"), between "old version to the Recycle Bin" and "new version
in place". A moment after start-up the window looks for them in the list of changes and tells the owner where both
versions are, at every start until the song is back. Nothing is moved: which version to keep is the owner's decision.
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

from core.details import show_details

from . import texts

SETTLE_S = 60       # a replacement begun less than this ago may still be running (another copy of the app closing)


def _age(entry: dict) -> float:
    """Seconds since the replacement began; a time that cannot be read, or in the future, counts as long ago."""
    try:
        age = (datetime.now() - datetime.fromisoformat(str(entry.get('time')))).total_seconds()
    except (TypeError, ValueError):
        return SETTLE_S
    return age if age >= 0 else SETTLE_S


def find(guard, sleep=time.sleep) -> list[dict]:
    """The songs to tell about (``OutputGuard.lost_originals``). Runs on a background thread: when one began only just
    now, it waits and looks again."""
    lost = guard.lost_originals()
    youngest = min(map(_age, lost), default=SETTLE_S)
    if youngest < SETTLE_S:
        sleep(SETTLE_S - youngest)
        lost = guard.lost_originals()
    return lost


def summary(lost: list[dict]) -> str:
    return texts.LOST_SUMMARY.format(count=len(lost), name=Path(lost[0]['path']).name)


def details(lost: list[dict]) -> str:
    parts = [texts.LOST_WHY]
    for entry in lost:
        song, backup = Path(entry['path']), entry.get('backup')
        old = str(backup) if backup and Path(backup).is_file() else texts.LOST_OLD_IN_BIN
        parts.append(texts.LOST_SONG.format(name=song.name, folder=song.parent, old=old, new=entry['new_version']))
    return '\n\n'.join([*parts, texts.LOST_WHAT_NOW])


def show(parent, lost: list[dict]):
    """The window that says it (it does not wait for an answer); its text can be selected and copied."""
    dialog = show_details(parent, texts.LOST_TITLE, summary(lost), details(lost))
    dialog.resize(680, 440)                 # the whole text of one song without scrolling
    return dialog
