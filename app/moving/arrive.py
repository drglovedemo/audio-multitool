"""What the copy does that was put in its place and started there: say that it runs, wait for the old one to end, let the entries follow, and take
the old folder away. That goes to the Recycle Bin / Trash, and only when every file in it is one of the app's own and unchanged. No Qt but for the bin."""
from __future__ import annotations

import contextlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from core import applog, system

from .. import trial
from ..update import prepare as updating
from ..update.where import Copy, program_in
from . import entries, files, note, place

ENDS_S = 120                    # waiting for the old copy to end
TRIES, BETWEEN_S = 6, 1.0       # something may still look at a file of it
FILE_NAME = 'Audio-Multitool'        # how the folder a download was unpacked into begins
GONE, KEPT, UNKNOWN, NOTHING = 'gone', 'kept', 'unknown', 'nothing'


@dataclass(frozen=True)
class Result:
    old: str                    # GONE, KEPT (``why``), UNKNOWN (macOS does not say where it is) or NOTHING
    folder: str = ''
    why: str = ''               # 'others' (``names``), 'in use' or 'bin'
    names: tuple[str, ...] = ()


def confirm(said: note.Note) -> None:
    """The copy that moved waits for this file."""
    said.marker.write_bytes(b'')


def settle(said: note.Note, copy: Copy) -> Result:
    """In a job, after ``confirm``. It can be done again from the start: the note goes last."""
    ended = note.ended(said.pid, ENDS_S)
    old = Path(said.source) if said.source else None
    entries.follow(str(program_in(old)) if old else '')
    if said.step == note.OPENED:
        result = Result(NOTHING)                        # asked first: that one was not just copied from here
    elif old is None:
        result = Result(UNKNOWN)
    elif not ended:
        result = Result(KEPT, str(old), 'in use')
    else:
        result = remove(old, copy)
    if said.step != note.OPENED and said.work:
        _older_one(Path(said.work), copy)
    note.clear()
    return result


def _older_one(folder: Path, copy: Copy) -> None:
    """The copy that was in this place before."""
    from . import work
    if work._is_ours(folder, copy.folder):
        try:
            work.finish(folder)
        except OSError as error:
            applog.write(f'The older copy could not be taken away: {type(error).__name__}')


def may_go(old: Path, copy: Copy) -> bool:
    """Only another copy of this app, never this one or a folder this one is in."""
    return old.is_dir() and program_in(old).is_file() and not place.same(old, copy.folder) and not place.inside(copy.folder, old)


def remove(old: Path, copy: Copy, tries: int = TRIES) -> Result:
    if not may_go(old, copy):
        return Result(NOTHING)
    where = str(old)
    if not files.whole(copy.folder):                    # the one that stays must be whole before the other goes
        applog.write('The old copy stays: this one is not whole.')
        return Result(KEPT, where, 'bin')
    for number in range(tries):
        try:
            if names := files.others(old):
                return Result(KEPT, where, 'others', tuple(names))
            if to_the_bin(old):
                _tidy(old, copy)
                return Result(GONE, where)
            why = 'bin'
        except OSError as error:
            applog.write(f'The old copy could not be taken away: {type(error).__name__}')
            why = 'in use'
        if number + 1 < tries:
            time.sleep(BETWEEN_S)
    return Result(KEPT, where, why)


def to_the_bin(folder: Path) -> bool:
    """False: the system refused (no Recycle Bin on that drive, a file in use). Never deletes for good."""
    if (stand_in := trial.folder('Recycle Bin')) is not None:
        stand_in.mkdir(parents=True, exist_ok=True)
        os.rename(folder, stand_in / f'{folder.name} {time.time_ns()}')
        return True
    from PySide6.QtCore import QFile
    return QFile(str(folder)).moveToTrash() and not os.path.lexists(folder)


def _tidy(old: Path, copy: Copy) -> None:
    """What else of the app's lay beside it: an update made ready for the old copy, and the empty folder the zip was unpacked into."""
    with contextlib.suppress(OSError):
        for work in [path for path in old.parent.iterdir() if path.name.startswith(updating.WORK_PREFIX) and not path.is_symlink()]:
            if _made_for(work, old):
                updating.remove_tree(work)
    if old.parent.name.casefold().startswith(FILE_NAME.casefold()):
        with contextlib.suppress(OSError):
            if system.IS_MAC and [path.name for path in old.parent.iterdir()] == ['.DS_Store']:
                (old.parent / '.DS_Store').unlink()
            os.rmdir(old.parent)                        # only an empty folder goes this way


def _made_for(work: Path, old: Path) -> bool:
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError, RecursionError):
        return json.loads((work / updating.READY_FILE).read_bytes())['install'] == str(old)
    return False
