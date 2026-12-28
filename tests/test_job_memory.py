"""Finished jobs do not pile up in memory in a long session (v.8.10.0)."""
import gc
import threading
import weakref

import pytest
from PySide6.QtCore import Qt, QTimer

from core import jobs as jobs_module
from core.jobs import DONE, JobManager

pytestmark = pytest.mark.gui


class Library:
    """Stands for a big result, and for what a job's function holds on to."""


def test_a_finished_job_lets_go_of_its_result_after_everyone_had_it(qtbot):
    manager, seen = JobManager(), []
    held = Library()

    def work(job, held=held):
        job.log('read it')
        return Library()
    job = manager.submit('Read', 'Library', work, on_done=lambda result: seen.append(weakref.ref(result)), start=False)
    job.finished.connect(lambda _result: seen.append(type(job.result)))         # one that was added later, as Settings does
    kept = weakref.ref(held)
    del work, held
    job.start()
    qtbot.waitUntil(lambda: len(seen) == 2 and job.fn is None, timeout=5000)
    job.thread.join(5)
    assert seen[1] is Library                                   # still there while the handlers ran
    gc.collect()
    assert seen[0]() is None and kept() is None and job.result is None
    assert job.state == DONE and job.lines() == ['read it'] and manager.jobs == [job]      # Details still work


def test_the_last_listener_still_finds_the_result_when_a_clean_up_is_already_due(qtbot, monkeypatch):
    """v.8.13.3: the job is over, but its last listener's turn has not come yet. A timer of the manager that is due by then
    can run first (Qt does not promise an order), so here it always does."""
    manager, seen, served, due, wait = JobManager(), [], threading.Event(), [], QTimer.singleShot
    monkeypatch.setattr(QTimer, 'singleShot', staticmethod(
        lambda ms, *rest: due.append(rest[-1]) if rest[0] is manager else wait(ms, *rest)))
    job = manager.submit('Read', 'Library', lambda job: 'songs', start=False)

    def first(_result):                         # served in the window's thread, after the manager's own listeners
        served.set()
        job.thread.join(5)                      # the last listener was told, and waits for its turn
        for clean_up in due:
            clean_up()
    job.finished.connect(first)
    job.finished.connect(lambda _result: served.wait(5), Qt.ConnectionType.DirectConnection)       # (in the job's thread)
    job.finished.connect(lambda _result: seen.append(job.result))
    job.start()
    qtbot.waitUntil(lambda: len(seen) == 1 and job.fn is None, timeout=8000)
    assert seen == ['songs'] and job.result is None


def test_only_the_newest_finished_jobs_stay_in_activity(qtbot, monkeypatch):
    from app.activity import ActivityDrawer, LogView
    monkeypatch.setattr(jobs_module, 'KEPT_JOBS', 3)
    manager = JobManager()
    drawer = ActivityDrawer(manager, LogView())
    qtbot.addWidget(drawer)
    waiting = manager.submit('waiting', 'Library', lambda job: None, start=False)
    for number in range(6):
        job = manager.submit(f'job {number}', 'Library', lambda job: None)
        qtbot.waitUntil(lambda job=job: job.fn is None, timeout=5000)
    assert [job.title for job in manager.jobs] == ['waiting', 'job 3', 'job 4', 'job 5']
    rows = [drawer.tree.topLevelItem(n).text(0) for n in range(drawer.tree.topLevelItemCount())]
    assert rows == ['job 5', 'job 4', 'job 3', 'waiting'] and len(drawer.panel.items) == 4
    assert waiting.active                                       # a job that has not ended is never taken away
    drawer.panel.clear_finished()
    assert manager.jobs == [waiting] and list(drawer.panel.items) == [waiting]
