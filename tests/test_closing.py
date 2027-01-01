"""Closing the app (v.8.10.0): work on the owner's files is never cut off halfway, and nothing keeps the app open for ever."""
import json
import os
import sys
import threading
import time

import pytest

from app import main as app_main
from app import window as window_module
from app.window import MainWindow
from core import safety
from core.errors import Cancelled
from core.jobs import CANCELLED, JobManager

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(window_module, 'confirm', lambda *a, **k: True)       # "Cancel it and close?" → Yes
    win = MainWindow()
    qtbot.addWidget(win)
    return win


@pytest.fixture
def song(tmp_path):
    music = tmp_path / 'Music'
    music.mkdir()
    path = music / 'song.mp3'
    path.write_bytes(b'old version')
    return path


def save_job(window, song, trash):
    """A job that replaces ``song`` as "Save to original" does."""
    guard = safety.current_guard()

    def work(job):
        with guard.workspace(safety.TAGGED) as workspace:
            temp, stamp = guard.copy_original_in(song, workspace, job.token)
            temp.write_bytes(b'new version')
            return guard.replace_original(temp, stamp, cancel=job.token, trash=trash)
    return window.jobs.submit('Save', 'Library', work)


def slow_bin(folder, reached, seconds=0.4):
    """A stand-in Recycle Bin: the song has left its place, and the bin takes its time to say so."""
    folder.mkdir()

    def trash(path):
        where = folder / path.name
        os.replace(path, where)
        reached.set()
        time.sleep(seconds)
        return where
    return trash


def test_closing_waits_until_a_song_being_replaced_is_back_in_its_place(qtbot, window, song, tmp_path):
    reached = threading.Event()
    save_job(window, song, slow_bin(tmp_path / 'Bin', reached))
    assert reached.wait(5) and not song.exists()            # the moment the app used to be able to end in
    window.show()
    assert window.close()
    assert not window.isVisible()
    assert song.read_bytes() == b'new version'
    assert sorted(p.name for p in song.parent.iterdir()) == ['song.mp3']        # no hidden half-file
    assert [entry['step'] for entry in safety.current_guard().changes()] == ['done']


def test_closing_keeps_the_windows_place_and_still_waits_for_the_jobs(qtbot, window, isolated_settings):
    window.setGeometry(40, 50, 1000, 650)
    window.show()
    begun, ended = threading.Event(), []

    def work(job):
        begun.set()
        time.sleep(0.4)                                     # a step that cannot be interrupted
        ended.append(True)
    job = window.jobs.submit('Busy', 'test', work)
    assert begun.wait(5)
    assert window.close()
    assert ended and not job.thread.is_alive()
    saved = json.loads(isolated_settings.path.read_bytes())['window']       # on disk, not only in memory
    assert (saved['width'], saved['height']) == (1000, 650)


def test_closing_waits_for_every_song_worked_on_at_the_same_time(window):
    from core import parallel
    begun, ended = threading.Barrier(3), []

    def one(index, item):
        begun.wait(5)
        time.sleep(0.3 + index * 0.2)                       # a step Cancel does not cut short
        ended.append(index)
    job = window.jobs.submit('Busy', 'test', lambda job: parallel.run_all(one, 'abcd', workers=2, cancel=job.token))
    begun.wait(5)
    assert window.close()
    assert sorted(ended) == [0, 1] and not job.thread.is_alive()        # both ended, the other two never began


def test_a_program_a_job_started_has_ended_before_the_app_does(window):
    from core import proc
    begun, codes = threading.Event(), []

    def work(job):
        try:
            proc.stream([sys.executable, '-c', 'import time; print(1, flush=True); time.sleep(60)'],
                        on_stdout=lambda line: begun.set(), cancel=job.token)
        except Cancelled:
            codes.append('cancelled')
            raise
    job = window.jobs.submit('Busy', 'test', work)
    assert begun.wait(20)
    began = time.monotonic()
    assert window.close()
    assert codes == ['cancelled'] and not job.thread.is_alive() and time.monotonic() - began < 10


def test_a_song_waiting_for_its_turn_when_cancel_comes_is_not_touched(window, song, tmp_path):
    guard, calls = safety.current_guard(), []
    with guard._swap_lock:                                  # another song is just being replaced
        job = save_job(window, song, lambda path: calls.append(path))
        deadline = time.monotonic() + 5
        while not list(song.parent.glob('.multitool-*')) and time.monotonic() < deadline:
            time.sleep(0.01)                                # its new version is ready beside it
        time.sleep(0.05)
        job.cancel()
    job.thread.join(5)
    assert job.state == CANCELLED and calls == [] and song.read_bytes() == b'old version'
    assert [p.name for p in song.parent.iterdir()] == ['song.mp3'] and guard.changes() == []


def test_a_job_that_hangs_does_not_keep_the_app_open(window, monkeypatch):
    monkeypatch.setattr(window_module, 'CLOSE_WAIT_S', 0.2)
    release, exits = threading.Event(), []
    job = window.jobs.submit('Stuck', 'Convert', lambda job: release.wait(60))
    begun = time.monotonic()
    assert window.close()
    assert 0.2 <= time.monotonic() - begun and job.thread.is_alive()        # waited a little, and left before it ended
    monkeypatch.setattr(os, '_exit', exits.append)
    app_main.leave(0, window)                               # Python itself would wait for the hanging thread
    assert exits == [0]
    release.set()
    window.jobs.jobs[-1].thread.join(5)
    assert app_main.leave(7, window) == 7 and exits == [0]


def test_a_song_being_replaced_gets_more_time_than_a_job_that_hangs(qtbot):
    jobs, release = JobManager(), threading.Event()
    jobs.submit('Save', 'Library', lambda job: release.wait(20))
    threading.Timer(0.5, release.set).start()
    assert jobs.stop(0.1, 10, busy=lambda: True)            # past the ordinary limit, but it ended
    assert safety.swap_running() is False


def test_nothing_starts_and_no_answer_arrives_once_the_app_is_closing(qtbot):
    jobs, ran, answers = JobManager(), [], []
    jobs.submit('Read', 'Library', lambda job: time.sleep(0.1), on_done=answers.append)
    assert jobs.stop(5)
    late = jobs.submit('Next', 'Library', lambda job: ran.append(1))
    late.thread.join(5)
    qtbot.wait(20)
    assert late.state == CANCELLED and ran == [] and answers == []


def test_a_job_cancelled_before_it_begins_does_nothing(qtbot):
    jobs, ran = JobManager(), []
    job = jobs.submit('Read', 'Library', lambda job: ran.append(1), start=False)
    job.cancel()
    job.start()
    job.thread.join(5)
    assert job.state == CANCELLED and ran == []
    with pytest.raises(Cancelled):
        job.token.check()


# ----- "No, don't close" while the window is hidden in the tray -----
@pytest.fixture
def hidden_window(window, monkeypatch):
    """In the tray, with tag edits not saved yet; the owner answers No."""
    from types import SimpleNamespace
    library = window.tool_widget('library')
    monkeypatch.setattr(type(library.model), 'tracks', [SimpleNamespace(changed=True)])
    window.asked = []
    monkeypatch.setattr(library, 'can_close', lambda: window.asked.append(window.isVisible()) or False)
    window.show()
    window.hide()
    window.ended = []
    monkeypatch.setattr(window, '_quit_application', lambda: window.ended.append('quit'))
    monkeypatch.setattr(window_module.launch, 'start_new_copy', lambda: window.ended.append('new copy'))
    return window


def test_no_keeps_the_app_open_when_it_restarts_from_the_tray(hidden_window):
    window = hidden_window
    assert window.restart_app() is False
    assert window.ended == [] and window.asked == [True]        # and the question was asked in a window that is seen


def test_no_stops_the_update_when_the_app_is_in_the_tray(hidden_window, monkeypatch):
    window, stopped = hidden_window, []
    updates = window.settings_page.updates
    monkeypatch.setattr(updates, 'finish', lambda: 'helper')
    monkeypatch.setattr(updates, 'abort_finish', stopped.append)
    assert window.restart_for_update() is False
    assert stopped == ['helper'] and window.ended == []


def test_a_job_in_the_tray_and_no_keeps_the_app_open(window, monkeypatch):
    monkeypatch.setattr(window_module, 'confirm', lambda *a, **k: False)
    release = threading.Event()
    window.show()
    window.hide()
    window.jobs.submit('Convert', 'Convert', lambda job: release.wait(20))
    try:
        assert window.quit_app() is False and window.isVisible()
    finally:
        monkeypatch.setattr(window_module, 'confirm', lambda *a, **k: True)
        release.set()


def test_a_restart_goes_on_after_the_page_saved_its_edits(hidden_window, monkeypatch):
    """"Save all changes" answers the question; the page closes the window again when saving is done (v.8.10.0)."""
    window = hidden_window
    assert window.restart_app() is False                        # the page is saving
    monkeypatch.setattr(window.tool_widget('library'), 'can_close', lambda: True)
    window.close_again()
    assert window.ended == ['new copy', 'quit']


def test_an_ordinary_close_forgets_an_earlier_restart(hidden_window, monkeypatch):
    window = hidden_window
    window.restart_app()
    window.close()                                              # asked again, now only to close
    monkeypatch.setattr(window.tool_widget('library'), 'can_close', lambda: True)
    window.close_again()
    assert window.ended == [] and not window.isVisible()
