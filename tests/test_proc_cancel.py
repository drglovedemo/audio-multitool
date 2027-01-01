"""core.proc: Cancel is quick and certain, and nothing the app started outlives it (v.8.10.0)."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from core import proc
from core.errors import Cancelled, ProcessFailed

PY = sys.executable
ROOT = Path(__file__).resolve().parent.parent
windows_only = pytest.mark.skipif(os.name != 'nt', reason='Windows only')
# A program that starts another one (as yt-dlp starts ffmpeg), writes that one's number to a file and goes on.
PARENT = ('import subprocess, sys, time; from pathlib import Path; '
          'child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL, '
          'stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000); '
          'part = Path(sys.argv[1] + ".part"); part.write_text(str(child.pid)); part.rename(sys.argv[1]); '
          'time.sleep(float(sys.argv[2]))')


def wait_for(check, seconds=20):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.05)
    return False


def running(pid: int) -> bool:
    import ctypes
    kernel = ctypes.WinDLL('kernel32')
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x00100000, False, pid)             # SYNCHRONIZE
    if not handle:
        return False
    try:
        return kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 0x102      # WAIT_TIMEOUT: not ended
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def end(pid: int):
    subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True, creationflags=proc.NO_WINDOW)


@windows_only
def test_cancel_stops_the_program_and_what_it_started(tmp_path):
    marker, token = tmp_path / 'pid', proc.CancelToken()
    threading.Thread(target=lambda: wait_for(marker.exists) and token.cancel(), daemon=True).start()
    with pytest.raises(Cancelled):
        proc.stream([PY, '-c', PARENT, marker, '60'], cancel=token)
    pid = int(marker.read_text())
    assert wait_for(lambda: not running(pid), 5)


@windows_only
def test_programs_end_when_the_app_is_ended_by_force(tmp_path):
    marker = tmp_path / 'pid'
    app = subprocess.Popen([getattr(sys, '_base_executable', PY), '-c',        # the real Python, not the .venv's starter
                            'import sys; from core import proc; proc.stream(sys.argv[1:])', PY, '-c', PARENT, str(marker), '60'],
                           cwd=ROOT, creationflags=proc.NO_WINDOW, env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)))
    try:
        assert wait_for(marker.exists)
        pid = int(marker.read_text())
        assert running(pid)
    finally:
        app.kill()                      # what Task Manager's "End task" does: no code of the app runs any more
        app.wait()
    assert wait_for(lambda: not running(pid), 5)


@windows_only
def test_something_a_finished_program_leaves_running_is_left_alone(tmp_path):
    """yt-dlp's own update ends and leaves a small command behind that deletes the old copy a few seconds later."""
    marker = tmp_path / 'pid'
    assert proc.stream([PY, '-c', PARENT, marker, '0']) == 0
    pid = int(marker.read_text())
    try:
        time.sleep(0.3)
        assert running(pid)
    finally:
        end(pid)


@windows_only
@pytest.mark.parametrize('refused', ['new', 'add', 'resume'])
def test_without_a_job_object_programs_still_run_and_cancel(monkeypatch, refused):
    from core import winjob
    if refused == 'new':
        monkeypatch.setattr(winjob.Job, 'new', classmethod(lambda cls: None))
    elif refused == 'add':
        monkeypatch.setattr(winjob.Job, 'add', lambda self, process: False)
    else:
        monkeypatch.setattr(winjob, 'resume', lambda process: False)
    assert proc.run([PY, '-c', 'print("hello")']).stdout.strip() == 'hello'
    token = proc.CancelToken()
    threading.Timer(0.5, token.cancel).start()
    with pytest.raises(Cancelled):
        proc.run([PY, '-c', 'import time; time.sleep(60)'], cancel=token)


def test_too_slow_a_program_is_stopped():
    started = time.monotonic()
    with pytest.raises(ProcessFailed):
        proc.run([PY, '-c', 'import time; time.sleep(60)'], timeout=0.5)
    assert time.monotonic() - started < 20


# ---------- Cancel itself: on the window's thread, so it may not wait (v.8.10.0) ----------

def test_cancel_does_not_wait_for_a_program_that_is_slow_to_end(monkeypatch):
    """Programs without a job object (the updater's test start, or Windows refused one) need ``taskkill``."""
    monkeypatch.setattr(proc, 'KILL_IS_SLOW', True)
    ended, main, together, go = [], threading.current_thread(), threading.Barrier(4), threading.Event()

    def slow(process):
        together.wait(10)                                   # all four at the same time: one after the other, none gets past this
        go.wait(10)
        ended.append((process, threading.current_thread() is main))

    monkeypatch.setattr(proc, 'kill_tree', slow)
    token, programs = proc.CancelToken(), [object() for _ in range(4)]
    for program in programs:
        token.attach(program)
    token.cancel()
    assert token.cancelled and not ended                    # back before one of them has ended
    go.set()
    assert wait_for(lambda: len(ended) == 4, 10)
    assert {program for program, _ in ended} == set(programs) and not any(on_main for _, on_main in ended)


def test_the_app_stays_until_every_program_is_ended(monkeypatch):
    """Closing the window cancels and leaves: the interpreter waits for these threads, whatever closes it."""
    monkeypatch.setattr(proc, 'KILL_IS_SLOW', True)
    seen = []
    monkeypatch.setattr(proc, 'kill_tree', lambda process: seen.append(threading.current_thread().daemon))
    token = proc.CancelToken()
    token.attach(object())
    token.cancel()
    assert wait_for(lambda: seen, 5) and seen == [False]


def test_a_program_that_starts_during_the_cancel_is_stopped_too():
    """At any moment: before, between setting the mark and looking for programs, or after."""
    token, ended = proc.CancelToken(), []

    class Program:
        job = type('Job', (), {'kill': lambda self: ended.append(True) or True})()

    class AttachedAsTheMarkIsSet(threading.Event):
        def set(self):
            super().set()
            threading.Thread(target=token.attach, args=(Program(),)).start()
            time.sleep(0.05)

    token._event = AttachedAsTheMarkIsSet()
    token.attach(Program())
    token.cancel()
    token.attach(Program())
    assert wait_for(lambda: len(ended) >= 3, 5)


@windows_only
def test_cancelling_many_programs_is_instant():
    token, over = proc.CancelToken(), []

    def work():
        try:
            proc.stream([PY, '-c', 'import time; time.sleep(60)'], cancel=token)
        except Cancelled:
            over.append(True)

    threads = [threading.Thread(target=work) for _ in range(4)]
    for thread in threads:
        thread.start()
    assert wait_for(lambda: len(token._processes) == 4)
    started = time.monotonic()
    token.cancel()
    assert time.monotonic() - started < 0.2                 # it was 0.3 s for each
    for thread in threads:
        thread.join(10)
    assert len(over) == 4 and not token._processes
