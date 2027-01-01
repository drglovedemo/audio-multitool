"""What is over is really gone, also in an app that runs for days (found by ``perf/long_session.py``):

- a window that was closed. The export and the album window stayed in memory, one more with every opening: some 40 widgets and 2.5 MB each time, and every
  other skin styled all of them again;
- a finished job that left the list. Each stayed with its thread's handle (Windows) and its log lines."""
from __future__ import annotations

import functools

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialog

from app.window import MainWindow

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, isolated_settings):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    return window


def open_and_close(qtbot, window, open_it, times=3):
    """How many windows of its own ``window`` still has afterwards."""
    seen = []

    def shut():
        dialog = QApplication.activeModalWidget()
        if dialog is not None:
            seen.append(type(dialog).__name__)
            dialog.reject()
    for _ in range(times):
        QTimer.singleShot(50, shut)
        open_it()
        qtbot.waitUntil(lambda: not window.ctx.jobs.active(), timeout=10000)
        qtbot.wait(20)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert len(seen) == times
    return [type(one).__name__ for one in window.findChildren(QDialog) if type(one).__name__ == seen[0]]


def test_the_export_window(qtbot, window, sources):
    from tools.library import logic
    page = window.tool_widgets['library']
    page.load([sources / 'tone.mp3'])
    qtbot.waitUntil(lambda: bool(page.model.tracks) and not page.busy(), timeout=10000)
    assert open_and_close(qtbot, window, lambda: page.export(logic.APPLE)) == []
    assert page.status.text()                   # it still says that nothing was exported


def test_the_album_window(qtbot, window, monkeypatch):
    from tools.downloader import logic, ui
    listing = logic.Listing('https://site/set', 'Set', [logic.AlbumTrack('https://site/1', 'one')])
    monkeypatch.setattr(ui, 'AlbumDialog', functools.partial(ui.AlbumDialog, lister=lambda *_a, **_k: [listing]))
    page = window.tool_widgets['downloader']
    page.urls.setPlainText('https://site/set')
    assert open_and_close(qtbot, window, page.start_album) == []


def test_progress_that_comes_after_the_album_window_closed_disturbs_nothing(qtbot, window, monkeypatch):
    """The links are still being read when it closes: what that thread says last arrives when the window is gone."""
    import threading

    from tools.downloader import logic, ui
    closed, said, problems = threading.Event(), threading.Event(), []

    def slow(*_args, report, **_more):
        closed.wait(10)
        report(1, 2)
        said.set()
        return [logic.Listing('https://site/set', 'Set', [])]
    monkeypatch.setattr('sys.excepthook', lambda *error: problems.append(error))
    monkeypatch.setattr(ui, 'AlbumDialog', functools.partial(ui.AlbumDialog, lister=slow))
    page = window.tool_widgets['downloader']
    page.urls.setPlainText('https://site/set')
    QTimer.singleShot(50, lambda: QApplication.activeModalWidget().reject())
    page.start_album()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    closed.set()
    assert said.wait(10)
    qtbot.waitUntil(lambda: not window.ctx.jobs.active(), timeout=10000)
    qtbot.wait(50)
    assert problems == [] and [one for one in window.findChildren(QDialog) if type(one).__name__ == 'AlbumDialog'] == []


def test_a_job_that_left_the_list_is_gone(qtbot, monkeypatch):
    from core import jobs
    monkeypatch.setattr(jobs, 'KEPT_JOBS', 3)
    manager, answers, left = jobs.JobManager(), [], []
    manager.removed.connect(lambda job: left.append(job.title))
    for number in range(8):
        manager.submit(f'job {number}', 'Library', lambda job: job.title, on_done=answers.append)
        qtbot.waitUntil(lambda: not manager.active(), timeout=10000)
        qtbot.waitUntil(lambda number=number: len(answers) == number + 1, timeout=10000)
    qtbot.waitUntil(lambda: len(left) == 5, timeout=10000)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert [job.title for job in manager.findChildren(jobs.Job)] == [job.title for job in manager.jobs] == ['job 5', 'job 6', 'job 7']
    assert answers == [f'job {number}' for number in range(8)]


def test_a_long_job_is_not_taken_away_before_it_gave_its_answer(qtbot, monkeypatch):
    """It began before many short ones and ends after them: it is over and the oldest of all, but its thread is still telling everyone so. Deleted in that
    moment, its answer was lost, and the thread used what was gone."""
    import threading

    from PySide6.QtCore import Qt

    from core import jobs
    monkeypatch.setattr(jobs, 'KEPT_JOBS', 2)
    manager, answers, go, over, on = jobs.JobManager(), [], threading.Event(), threading.Event(), threading.Event()
    long = manager.submit('long', 'Library', lambda job: go.wait(10) and 'the answer', on_done=answers.append, start=False)

    def just_over():                            # in its own thread: the state is "done", the answer was not sent yet
        if long.state == jobs.DONE and not over.is_set():
            over.set()
            on.wait(10)
    long.changed.connect(just_over, Qt.ConnectionType.DirectConnection)
    long.start()
    for number in range(4):
        manager.submit(f'short {number}', 'Library', lambda job: None)
    qtbot.waitUntil(lambda: manager.active() == [long], timeout=10000)
    go.set()
    assert over.wait(10)
    manager.submit('one more', 'Library', lambda job: None, on_done=lambda _result: answers.append('more'))
    qtbot.waitUntil(lambda: bool(answers), timeout=10000)
    qtbot.wait(50)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    on.set()
    qtbot.waitUntil(lambda: 'the answer' in answers, timeout=3000)
    long.thread.join(5)
    manager.submit('the last', 'Library', lambda job: None)
    qtbot.waitUntil(lambda: not manager.active(), timeout=10000)
    qtbot.wait(50)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert 'long' not in [job.title for job in manager.findChildren(jobs.Job)]          # … and then it goes too


def test_the_maths_sets_no_memory_aside_for_every_processor_thread(monkeypatch):
    """numpy and scipy each bring their own OpenBLAS: it took 32 MB per processor thread as soon as it was loaded, 1.5 GB on a computer with 24."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    from app import handover, main
    monkeypatch.setenv('OPENBLAS_NUM_THREADS', '')          # (so that it is as before afterwards)
    monkeypatch.delenv('OPENBLAS_NUM_THREADS')
    monkeypatch.setattr(handover, 'send', lambda *_args, **_more: True)          # as if a running copy took it: nothing else is started
    assert main.main(['run.pyw']) == 0
    if sys.platform != 'win32':
        return                                  # (on a Mac the packages use the system's own maths)
    look = 'import memory, numpy, scipy.signal; print(memory.now()["MB"])'
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parent.parent / 'perf'))
    done = subprocess.run([sys.executable, '-c', look], env=env, capture_output=True, text=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    assert float(done.stdout) < 250, done.stderr
