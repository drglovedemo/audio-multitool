"""Background jobs with progress and cancel, shown in the Activity panel.

A job runs ``fn(job)`` on a worker thread. Inside, call ``job.report(...)``,
``job.log(...)`` and check ``job.token`` (a core.proc.CancelToken; pass it to
proc/encode calls so Cancel stops running programs immediately).
"""
from __future__ import annotations

import threading
import time
import traceback
from collections import deque

from PySide6.QtCore import QObject, Signal

from . import applog, texts
from .errors import Cancelled, MultitoolError, file_problem
from .proc import CancelToken

QUEUED, RUNNING, DONE, FAILED, CANCELLED = 'Queued', 'Running', 'Done', 'Failed', 'Cancelled'
KEPT_LINES = 500         # a job keeps its last log lines for its Details window (the whole log is in Activity → Log)
KEPT_JOBS = 200          # finished jobs kept in the list; older ones leave it by themselves (v.8.10.0)
_UNSET = object()


class Job(QObject):
    changed = Signal()
    logged = Signal(str)
    finished = Signal(object)      # result (None if failed or cancelled)
    failed = Signal(str)
    told = Signal(object)          # the job itself, after everyone was told that it finished

    def __init__(self, title: str, tool: str, fn, parent=None, ask_before_close: bool = True):
        super().__init__(parent)
        self.title = title
        # False for quick background checks that can simply be stopped when the window closes.
        self.ask_before_close = ask_before_close
        self.quiet = False              # True: the app does it by itself; Activity lists it, the bottom bar says nothing about it
        self.tool = tool
        self.fn = fn
        self.token = CancelToken()
        self.state = QUEUED
        self.progress: float | None = 0.0
        self.message = ''
        self.result = None
        self.error = ''
        self.problem: Exception | None = None    # what made it fail (e.g. ToolMissing), for a fix button
        self._lines: deque[str] = deque(maxlen=KEPT_LINES)
        self._lines_lock = threading.Lock()
        self.thread: threading.Thread | None = None

    @property
    def active(self) -> bool:
        return self.state in (QUEUED, RUNNING)

    def report(self, progress=_UNSET, message: str | None = None):
        """Thread-safe progress update. progress: 0-100, or None for 'busy'."""
        if progress is not _UNSET:
            self.progress = progress
        if message is not None:
            self.message = message
        self.changed.emit()

    def log(self, text: str):
        with self._lines_lock:
            self._lines.append(text)
        line = f'[{self.title}] {text}'
        applog.write(line)                  # from here, not from the window: it is in the file even if the app dies now
        self.logged.emit(line)

    def lines(self) -> list[str]:
        """What this job wrote to the log (its last ``KEPT_LINES`` lines), oldest first. Safe from any thread."""
        with self._lines_lock:
            return list(self._lines)

    def cancel(self):
        if self.active:
            self.token.cancel()
            self.message = texts.JOB_CANCELLING
            self.changed.emit()

    def start(self):
        thread = threading.Thread(target=self._run, name=f'job:{self.title}', daemon=True)
        thread.job = self                       # so the tests can wait for it (conftest.py)
        self.thread = thread
        thread.start()

    def _run(self):
        self.state = RUNNING
        self.changed.emit()
        try:
            self.token.check()                  # cancelled before it began: nothing is started
            self.result = self.fn(self)
            self.state = CANCELLED if self.token.cancelled else DONE
            if self.state == DONE:
                self.progress = 100.0
            elif self.message == texts.JOB_CANCELLING:      # it ended with what it had, and said nothing itself
                self.message = texts.CANCELLED
        except Cancelled:
            self.state = CANCELLED
            self.message = texts.CANCELLED
        except MultitoolError as error:
            self._fail(error)
        except Exception as error:
            problem = file_problem(error) if isinstance(error, OSError) else None
            if problem is not None:      # disk full, access denied…: a message the user can act on
                self._fail(problem)
            else:                        # unexpected: keep the app alive and log the details
                self.state = FAILED
                self.error = f'{type(error).__name__}: {error}'
                self.message = self.error
                self.log(traceback.format_exc())
        self.changed.emit()
        if self.state == FAILED:
            self.failed.emit(self.error)
        self.finished.emit(self.result if self.state == DONE else None)
        self.told.emit(self)


    def _fail(self, error: MultitoolError):
        self.state = FAILED
        self.problem = error
        self.error = str(error)
        self.message = str(error).splitlines()[0] if str(error) else texts.JOB_FAILED
        self.log(str(error))


class JobManager(QObject):
    added = Signal(object)
    removed = Signal(object)        # an old finished job left the list by itself (KEPT_JOBS)

    def __init__(self, log=None, parent=None):
        super().__init__(parent)
        self.jobs: list[Job] = []
        self._leaving: list[Job] = []           # taken off the list, not deleted yet (``_let_go``)
        self.stopping = False                   # stop() was called: the app is closing
        self._log = log

    def submit(self, title: str, tool: str, fn, *, on_done=None, on_failed=None, start=True,
               ask_before_close: bool = True) -> Job:
        """Create and start a job. Call from the GUI thread.

        ask_before_close=False: closing the window stops this job without asking (for quick checks).
        """
        job = Job(title, tool, fn, parent=self, ask_before_close=ask_before_close)
        if self._log:
            job.logged.connect(self._log)
        if on_done:
            job.finished.connect(on_done)
        if on_failed:
            job.failed.connect(on_failed)
        if self.stopping:
            job.token.cancel()
        job.told.connect(self._let_go)
        self.jobs.append(job)
        self.added.emit(job)
        if start:
            job.start()
        return job

    def _let_go(self, job: Job):
        """After everyone has had a finished job's answer (v.8.10.0): forget its work and its result, which can hold a
        whole library, and take the oldest finished jobs off a long list. Its title, state and log lines stay.

        Asked for with a signal of its own, sent last (v.8.13.3): signals arrive in the order they were sent, so every
        ``finished`` handler ran before this, also one that was added later."""
        job.fn = job.result = None
        finished = [j for j in self.jobs if not j.active]
        for old in finished[:-KEPT_JOBS]:
            self.jobs.remove(old)
            self.removed.emit(old)
            self._leaving.append(old)
        # This manager is their parent and would keep them, with their threads and log lines, as long as the app runs. One whose thread has not ended is
        # still telling everyone that it is over, and one that was not let go of has an answer on its way: they wait for the next time.
        gone = [old for old in self._leaving if old.fn is None and (old.thread is None or not old.thread.is_alive())]
        self._leaving = [old for old in self._leaving if old not in gone]
        for old in gone:
            old.deleteLater()

    def active(self, tool: str | None = None) -> list[Job]:
        return [j for j in self.jobs if j.active and (tool is None or j.tool == tool)]

    def cancel_all(self):
        for job in self.active():
            job.cancel()

    def stop(self, seconds: float, longer: float = 0.0, busy=lambda: False) -> bool:
        """The app is closing: cancel every job, start nothing new, and wait for the job threads to end, so none is cut
        off in the middle of a file (v.8.10.0). Waits ``seconds`` at most, or ``longer`` while ``busy()`` says something
        must not be interrupted. False: a job is still running after that.

        The jobs' signals are off from here on: an answer arriving now would open its message box in a window that is
        gone, and the app would wait for that box."""
        if self.stopping:                       # already waited for them
            return not self._threads()
        self.stopping = True
        self.cancel_all()
        for job in self.jobs:
            job.blockSignals(True)
        begun = time.monotonic()
        while threads := self._threads():
            if time.monotonic() - begun >= (max(seconds, longer) if busy() else seconds):
                return False
            threads[0].join(0.05)
        return True

    def _threads(self) -> list[threading.Thread]:
        return [job.thread for job in self.jobs if job.thread is not None and job.thread.is_alive()]

    def clear_finished(self):
        self._leaving += [j for j in self.jobs if not j.active]
        self.jobs = [j for j in self.jobs if j.active]
