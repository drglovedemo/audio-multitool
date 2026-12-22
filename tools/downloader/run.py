"""The links that are downloading now, a list that can grow (v.8.10.0). No window code here.

One background job works through it, at most ``workers()`` links at a time, until none is left. Links added meanwhile
simply join: they start as soon as there is room, so one long playlist never holds up the others.
"""
from __future__ import annotations

import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from core import parallel
from core.proc import CancelToken


class LinkToken(CancelToken):
    """Cancels one link; cancelling its whole run (``run``: the job's own token, set once it starts) stops it too."""

    run = CancelToken()

    @property
    def cancelled(self) -> bool:
        return super().cancelled or self.run.cancelled

    def check(self):
        super().check()
        self.run.check()

    def attach(self, process):
        super().attach(process)
        self.run.attach(process)

    def detach(self, process):
        super().detach(process)
        self.run.detach(process)


class Run:
    def __init__(self, workers=parallel.download_workers):
        self.workers = workers          # asked before every start, so a change in Settings counts at once
        self._changed = threading.Condition()
        self._waiting: deque = deque()
        self._busy = 0
        self._ended = False
        self._failure: BaseException | None = None
        self._parts: dict = {}          # link -> 0-100

    # ----- the window's thread -----
    def add(self, links) -> bool:
        """More links. False when the last one has just ended: these then need a run of their own."""
        with self._changed:
            if self._ended:
                return False
            links = list(links)
            self._waiting.extend(links)
            self._parts.update(dict.fromkeys(links, 0.0))
            self._changed.notify_all()
            return True

    def drop(self, link) -> bool:
        """Take a link off that has not started; False when it has."""
        with self._changed:
            if link not in self._waiting:
                return False
            self._waiting.remove(link)
            del self._parts[link]
            return True

    # ----- the job's threads -----
    def work(self, download, cancel):
        """``download(link)`` for every link, until none is left (Cancel: until those that run have stopped). It sees to
        its own problems; one it did not expect ends the run, after the others have finished."""
        with ThreadPoolExecutor(parallel.MAX_WORKERS, thread_name_prefix='multitool-download') as pool:
            with self._changed:
                while True:
                    stopping = cancel.cancelled or self._failure is not None
                    while self._waiting and not stopping and self._busy < self.workers():
                        self._busy += 1
                        pool.submit(self._one, download, self._waiting.popleft())
                    if not self._busy and (stopping or not self._waiting):
                        self._ended = True
                        break
                    self._changed.wait()
        if self._failure is not None:
            raise self._failure

    def _one(self, download, link):
        try:
            download(link)
        except BaseException as error:
            self._failure = self._failure or error
        with self._changed:
            self._busy -= 1
            self._changed.notify_all()

    def progress(self, link, percent: float) -> float:
        """A link's percentage; returns that of the whole run."""
        with self._changed:
            self._parts[link] = max(0.0, min(100.0, float(percent)))
            return sum(self._parts.values()) / len(self._parts)

    def finished(self) -> tuple[int, int]:
        """How many links have ended, and of how many."""
        with self._changed:
            return len(self._parts) - len(self._waiting) - self._busy + 1, len(self._parts)
