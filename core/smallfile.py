"""The app's own small files (settings, lists, results it remembers): written beside the old one, then put in its place in one
step, so a file is always whole. No Qt. What a file holds, and what is done with a damaged one, is for the code that owns it.

Never for songs, pictures or reports: those go through ``core.safety.OutputGuard``.
"""
from __future__ import annotations

import contextlib
import json
import os
import threading
import time
from pathlib import Path

TRY_AGAIN_S = 0.02
LEFT_BEHIND_S = 24 * 3600       # a new file this old was being written when the app was ended: nobody finishes it
_looked: set[str] = set()       # the files whose left-behind ones were looked for in this run


def to_json(data, **options) -> bytes:
    """Readable UTF-8; plain letters with \\ud83d and the like when a name holds half a character (Windows allows that in a file
    name, UTF-8 has no form for it). ``json.loads`` gives the same back from either, also in older
    versions of the app (but v.9.1.2 and before cannot save such a name again)."""
    try:
        return json.dumps(data, ensure_ascii=False, **options).encode('utf-8')
    except UnicodeEncodeError:
        return json.dumps(data, **options).encode('ascii')


def patiently(action, seconds: float):
    """``action()``, tried again for so long while the file is in use (a virus scanner, a backup, a read and a write that meet)."""
    end = time.monotonic() + seconds
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() >= end:
                raise
        time.sleep(TRY_AGAIN_S)


def write(path: Path, data: bytes, *, patience: float = 0.0, to_disk: bool = False):
    """Replace ``path`` in one step. OSError: it is still what it was, and nothing is left beside it.

    ``patience``: seconds to go on trying while another program holds the file. ``to_disk``: on the drive before this returns, so
    a power cut a moment later cannot leave an empty file (about 4 ms, now and then 100: not for the window's thread).
    The new file has a name of its own each time: two threads, or two copies of the app, may write the same file at once."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _clear_left_behind(path)
    fresh = path.with_name(f'{path.name}.{os.urandom(4).hex()}.tmp')
    try:
        with open(fresh, 'wb') as out:
            out.write(data)
            if to_disk:
                out.flush()
                os.fsync(out.fileno())
        patiently(lambda: os.replace(fresh, path), patience)
    except BaseException:
        with contextlib.suppress(OSError):
            fresh.unlink(missing_ok=True)
        raise


def _clear_left_behind(path: Path):
    """Once a run for each file: new ones that never took its place, because the app was ended just then."""
    if str(path) in _looked:
        return
    _looked.add(str(path))
    with contextlib.suppress(OSError):
        for name in os.listdir(path.parent):
            if name.startswith(path.name + '.') and name.endswith('.tmp'):
                left = path.with_name(name)
                with contextlib.suppress(OSError):
                    if time.time() - left.stat().st_mtime > LEFT_BEHIND_S:
                        left.unlink()


class ListFile:
    """A list kept for the next start, in a file that is there only while the list has something in it. The newest call wins,
    also over a write that is still on its way (call from one thread)."""
    READ_WAIT, WRITE_WAIT = 0.2, 1.0        # s, while another program has it open (a read holds up the window)

    def __init__(self, path: Path, usable, thread_name: str):
        """``usable(entry)``: whether an entry of the file makes sense; the others are left out."""
        self.path = Path(path)
        self._usable, self._thread_name = usable, thread_name
        self._lock = threading.Lock()
        self._newest = 0

    def read(self) -> list[dict]:
        """What an earlier run left ([] when there is nothing, or the file is damaged). OSError when the file is there and cannot
        be read just now: nothing may be written over it then."""
        try:
            found = json.loads(patiently(lambda: self.path.read_text('utf-8'), self.READ_WAIT))
        except (FileNotFoundError, ValueError, RecursionError):
            return []
        return [entry for entry in found if self._usable(entry)] if isinstance(found, list) else []

    def write(self, entries: list[dict]):
        self._newest += 1
        self._write(entries, self._newest)

    def write_later(self, entries: list[dict], failed=lambda error: None):
        """On a helper thread, which calls ``failed(error)`` when it cannot be written."""
        self._newest += 1
        number = self._newest

        def run():
            try:
                self._write(entries, number)
            except OSError as error:
                failed(error)
        threading.Thread(target=run, name=self._thread_name, daemon=True).start()

    def _write(self, entries: list[dict], number: int):
        with self._lock:
            if number != self._newest:
                return
            if entries:
                write(self.path, to_json(entries), patience=self.WRITE_WAIT, to_disk=True)
            else:
                patiently(lambda: self.path.unlink(missing_ok=True), self.WRITE_WAIT)
