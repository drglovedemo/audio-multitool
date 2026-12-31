"""The note beside the settings that carries a move over the restart, and what a crash or a power cut left of one. No Qt.

``step`` says how far it is: ``PLACING`` (the new copy is just being renamed into its place), ``STARTING`` (it is there and starts; the copy that
moved waits for its ``marker``), ``OPENED`` (there was a copy as new as this one: that one was started instead), ``FAILED`` (this copy went on
where it was: ``why``). What it says about folders is checked again before anything is done with them."""
from __future__ import annotations

import contextlib
import json
import os
import time
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from core import settings, system

from .place import same

NAME, MARKER = 'app-move.json', 'app-move-started'
PLACING, STARTING, OPENED, FAILED = 'placing', 'starting', 'opened', 'failed'
FRESH_S = 180                   # a move that began longer ago is not under way any more, whatever its number of a process says


@dataclass
class Note:
    step: str
    source: str = ''            # the folder it moved out of ('' : macOS did not say where that is)
    target: str = ''            # the folder it belongs in
    work: str = ''              # the temporary folder beside that; an older copy waits in ``old`` in it
    version: str = ''
    pid: int = 0                # the copy that moves
    at: float = 0.0
    why: str = ''               # FAILED: the sentence
    then: dict = field(default_factory=dict)        # what goes on afterwards: {'setup': True, 'open_with': on}

    @property
    def marker(self) -> Path:
        """The copy that was started writes this file: it runs."""
        return _path().with_name(MARKER)


def _path() -> Path:
    return settings.config_path().with_name(NAME)


def read() -> Note | None:
    try:
        saved = json.loads(_path().read_bytes())
        note = Note(**{one.name: saved[one.name] for one in fields(Note) if one.name in saved})
    except (OSError, ValueError, TypeError, RecursionError):
        return None
    good = all(isinstance(getattr(note, name), str) for name in ('step', 'source', 'target', 'work', 'version', 'why')) \
        and type(note.pid) is int and type(note.at) in (int, float) and isinstance(note.then, dict)
    return note if good else None


def write(note: Note) -> Note:
    """On the disk before this returns, whole or not at all."""
    note.at = time.time()
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(NAME + '.tmp')
    with open(fresh, 'wb') as file:
        file.write(json.dumps(asdict(note)).encode())
        file.flush()
        os.fsync(file.fileno())
    os.replace(fresh, path)
    return note


def clear() -> None:
    for path in (_path(), _path().with_name(MARKER)):
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)


def alive(pid: int) -> bool:
    """Whether a program with this number runs."""
    if pid <= 0:
        return False
    if not system.IS_WINDOWS:
        try:
            os.kill(pid, 0)
        except (ProcessLookupError, OverflowError):
            return False
        except OSError:
            pass
        return True
    import _winapi
    try:
        handle = _winapi.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE
    except (OSError, OverflowError):
        return False
    try:
        return _winapi.WaitForSingleObject(handle, 0) == 0x102          # WAIT_TIMEOUT: it has not ended
    finally:
        _winapi.CloseHandle(handle)


def ended(pid: int, seconds: float) -> bool:
    """Wait for it to end."""
    end = time.monotonic() + seconds
    while alive(pid):
        if time.monotonic() > end:
            return False
        time.sleep(0.1)
    return True


def for_copy(folder: Path, version: str) -> Note | None:
    """The note, if it is for the copy in ``folder``: it was put there, or opened there. Not when a power cut came before that and this is still the
    copy that was there before."""
    note = read()
    if note is None or not note.target or not same(note.target, folder):
        return None
    if note.step == OPENED:
        return note
    waits = bool(note.work) and os.path.lexists(Path(note.work) / 'new' / folder.name)
    return note if note.step in (PLACING, STARTING) and note.version == version and not waits else None


def under_way(folder: Path) -> bool:
    """Another copy moves at this moment. A start of the old one now would come between the two: it waits instead (``app.main``)."""
    note = read()
    return note is not None and note.step in (PLACING, STARTING, OPENED) and not same(note.target, folder) \
        and 0 <= time.time() - note.at < FRESH_S and note.pid != os.getpid() and alive(note.pid)
