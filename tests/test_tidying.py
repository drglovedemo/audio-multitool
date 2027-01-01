"""Unused circles of Qt objects are freed on the window's thread only (core/tidying.py). On another one the whole program could end without a word."""
from __future__ import annotations

import gc
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from PySide6.QtCore import QObject

from core import tidying

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def started(qapp):
    timer = tidying.start(qapp)
    yield timer
    timer.stop()
    timer.deleteLater()
    gc.disable()                                # (as conftest.py has it)


class Circle:
    """Only the collector frees it, and it says where."""

    def __init__(self, freed: list):
        self.me, self.freed, self.held = self, freed, QObject()

    def __del__(self):
        self.freed.append(threading.current_thread())


def test_what_a_job_leaves_behind_is_freed_on_the_windows_thread(qtbot, started):
    freed, kept = [], []

    def job():
        for _ in range(3):
            Circle(freed)
        kept.extend([] for _ in range(gc.get_threshold()[0] * 5))          # Python's own collector would have started here, on this thread
        assert len(kept) and not freed
    assert not gc.isenabled()
    thread = threading.Thread(target=job)
    thread.start()
    thread.join()
    qtbot.waitUntil(lambda: len(freed) == 3, timeout=10000)
    assert set(freed) == {threading.main_thread()}


def test_everything_is_looked_through_only_now_and_then(monkeypatch):
    asked, now = [], [1000.0]
    monkeypatch.setattr(tidying, '_whole_at', 0.0)
    monkeypatch.setattr(tidying.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(tidying, 'gc', type('Fake', (), {'get_count': staticmethod(lambda: count), 'get_threshold': staticmethod(lambda: (2000, 10, 10)),
                                                         'collect': staticmethod(asked.append)}))
    for count in ((100, 0, 0), (2001, 0, 0), (5, 11, 0), (5, 11, 11), (5, 11, 11), (5, 0, 11)):
        tidying.tidy()
    assert asked == [0, 1, 2, 1]                # nothing to do; young ones; the middle; everything; not everything again so soon; nothing
    now[0] += tidying.WHOLE_EVERY_S + 1
    tidying.tidy()
    assert asked[-1] == 2


STRESS = '''
import sys, threading, time
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QCoreApplication, QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget
from core import tidying
app = QApplication([])
timer = tidying.start(app)
timer.setInterval(1)
class Filter(QObject):
    def __init__(self):
        super().__init__()
        self.me = self
    def eventFilter(self, _object, _event):
        return False
stop = False
def job():
    while not stop:
        made = [[] for _ in range(5000)]
        time.sleep(0.0002)
threads = [threading.Thread(target=job) for _ in range(2)]
for thread in threads:
    thread.start()
end = time.monotonic() + 3
while time.monotonic() < end:
    target = QWidget()
    for _ in range(6):
        target.installEventFilter(Filter())
    for _ in range(40):
        QCoreApplication.postEvent(target, QEvent(QEvent.Type.User))
    app.processEvents()
    target.deleteLater()
stop = True
for thread in threads:
    thread.join()
print('alive')
'''


def test_busy_jobs_do_not_end_the_app():
    """With Python's own collector (without ``tidying.start``) this crashes within a second or so, nearly every time."""
    done = subprocess.run([sys.executable, '-c', STRESS, str(ROOT)], capture_output=True, text=True, timeout=90,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert done.returncode == 0 and 'alive' in done.stdout, (done.returncode, done.stderr[-1500:])
