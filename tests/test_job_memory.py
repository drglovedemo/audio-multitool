"""Finished jobs do not pile up in memory in a long session (v.8.10.0)."""
import gc
import weakref
from types import SimpleNamespace

import pytest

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


def test_a_result_is_kept_while_the_job_still_tells_others_that_it_finished(qtbot):
    """On a busy computer the first listener was served, and the result forgotten, before the last one was told."""
    manager, telling = JobManager(), [True]
    job = manager.submit('Read', 'Library', lambda job: None, start=False)
    job.state, job.result, job.thread = DONE, 'songs', SimpleNamespace(is_alive=lambda: telling[0])
    manager._let_go(job)
    assert job.result == 'songs'
    telling[0] = False
    qtbot.waitUntil(lambda: job.result is None and job.fn is None, timeout=5000)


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
