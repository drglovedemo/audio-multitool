"""Start-up timing log (V6.9). When the app is started to open songs, it notes how long each step took after the
program started, up to the first sound, and adds one line to ``startup-times.log`` next to settings.json (the last
30 starts are kept). After a slow start, that line says which step was slow. Nothing is noted on other starts.
Thread-safe: the sound thread and the FFmpeg wake-up note steps too. Never raises: a log that cannot be written is skipped."""
from __future__ import annotations

import threading
import time

from . import system

KEEP = 30                   # lines kept in the log
FILE_NAME = 'startup-times.log'

_lock = threading.Lock()
_started: float | None = None
_steps: list[tuple[str, float]] = []
_done = False
_when_finished: list = []


def begin():
    """Start noting steps (only ``app.main`` calls this, when songs were on the command line)."""
    global _started
    _started = system.process_started()
    note('Python running')


def note(step: str):
    with _lock:
        if _started is not None and not _done and all(name != step for name, _ in _steps):
            _steps.append((step, time.time() - _started))


def line() -> str:
    with _lock:
        steps = sorted(_steps, key=lambda s: s[1])
    return time.strftime('%Y-%m-%d %H:%M') + '  ' + ' | '.join(f'{name} {seconds:.2f} s' for name, seconds in steps)


def when_finished(callback):
    """Call ``callback()`` once, at ``finish()`` (v.8.6.2: the window builds its other pages after the first sound).
    Never called when nothing is being noted; the caller keeps its own time limit."""
    with _lock:
        _when_finished.append(callback)


def finish(step: str):
    """Note the last step and write the line. Only the first call does anything."""
    global _done
    if _started is None or _done:
        return
    note(step)
    with _lock:
        _done = True
        waiting = list(_when_finished)
        _when_finished.clear()
    for callback in waiting:
        try:
            callback()
        except Exception:
            pass
    try:
        from .settings import config_path
        path = config_path().parent / FILE_NAME
        old = path.read_bytes().decode('utf-8', 'replace').splitlines() if path.is_file() else []
        lines = (old + [line()])[-KEEP:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
    except OSError:
        pass
