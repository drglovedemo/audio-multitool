"""The log on disk (v.8.10.0): every line of Activity → Log also goes, with its date and time, into ``activity.log`` next
to settings.json, so there is something to look at after a crash or a closed window. No Qt.

Only ``app.main`` starts it; until then (the tests, the command-line tools) ``write`` does nothing. A thread of its own
does the writing, so a slow or locked file never holds up the window or a job: lines wait and are written later, and a
log that cannot be written at all loses its oldest lines, but is never an error. When the file reaches ``MAX_BYTES`` it
becomes ``activity.old.log`` (replacing the one before), so the two never take more than about twice that.

Python's crash reporter (``faulthandler``) writes into ``crash.log`` beside it, which stays empty as long as all is well;
what a run left there is copied into the log at the next start.
"""
from __future__ import annotations

import faulthandler
import os
import threading
from collections import deque
from datetime import datetime
from pathlib import Path

LOG, OLD, CRASH = 'activity.log', 'activity.old.log', 'crash.log'
MAX_BYTES = 1024 * 1024
MAX_WAITING = 5000              # lines kept while the file cannot be written; the oldest go first
GATHER_S = 0.2                  # lines that come close together are written in one go
CRASH_NOTE = 'Python\'s crash reporter left this during an earlier run:'


class AppLog:
    def __init__(self, folder: Path):
        self.path = Path(folder) / LOG
        self._waiting: deque[str] = deque(maxlen=MAX_WAITING)
        self._wake = threading.Condition()
        self._stopping = False
        self._writing = False
        self._crash_file = None
        self._thread = threading.Thread(target=self._work, name='activity-log', daemon=True)

    def start(self):
        self._watch_crashes()
        self._thread.start()

    def write(self, text: str):
        """Any thread; returns at once."""
        line = f'{datetime.now():%Y-%m-%d %H:%M:%S}  {text}'
        with self._wake:
            self._waiting.append(line)
            self._wake.notify_all()

    def flush(self, seconds: float = 2.0) -> bool:
        """Wait until everything written so far is in the file (at most ``seconds``)."""
        with self._wake:
            return self._wake.wait_for(lambda: not self._waiting and not self._writing, seconds)

    def stop(self, seconds: float = 2.0):
        """The last lines go into the file and the thread ends; a file that stays locked is given up."""
        with self._wake:
            self._stopping = True
            self._wake.notify_all()
        self._thread.join(seconds)
        if self._crash_file is not None:
            faulthandler.disable()
            self._crash_file.close()
            self._crash_file = None

    def _work(self):
        while True:
            with self._wake:
                self._wake.wait_for(lambda: self._waiting or self._stopping)
                if not self._stopping:
                    self._wake.wait_for(lambda: self._stopping, GATHER_S)
                lines = list(self._waiting)
                self._waiting.clear()
                self._writing = bool(lines)
            written = not lines or self._append(lines)
            with self._wake:
                self._writing = False
                if not written:                         # keep them, in order, for the next try
                    room = MAX_WAITING - len(self._waiting)
                    self._waiting.extendleft(reversed(lines[-room:] if room else []))
                self._wake.notify_all()
                if self._stopping and not self._waiting:
                    return
                if not written:
                    self._wake.wait(GATHER_S)

    def _append(self, lines: list[str]) -> bool:
        data = ('\n'.join(lines) + '\n').encode('utf-8', 'replace')
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._make_room(len(data))
            with open(self.path, 'ab') as log:
                log.write(data)
        except OSError:
            return False
        return True

    def _make_room(self, coming: int):
        try:
            if self.path.stat().st_size + coming > MAX_BYTES:
                os.replace(self.path, self.path.with_name(OLD))
        except OSError:                     # no file yet, or someone has it open: go on in the same file
            pass

    def _watch_crashes(self):
        path = self.path.with_name(CRASH)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            left = path.read_text('utf-8', 'replace').strip() if path.exists() else ''
            self._crash_file = open(path, 'wb', buffering=0)     # stays open: a crash has no time to open it
            faulthandler.enable(self._crash_file)
        except (OSError, ValueError):       # a second copy of the app has it, or the folder is read-only
            return
        if left:
            self.write(f'{CRASH_NOTE}\n{left}')


_current: AppLog | None = None


def start(folder: Path):
    global _current
    if _current is None:
        _current = AppLog(folder)
        _current.start()


def write(text: str):
    if _current is not None:
        _current.write(text)


def stop():
    global _current
    if _current is not None:
        _current.stop()
        _current = None


def file() -> Path | None:
    """The log file with everything written so far in it; None when nothing is logged on disk."""
    if _current is None:
        return None
    _current.flush(1.0)
    return _current.path if _current.path.is_file() else None
