"""Reliability (V3.1): disk and permission problems, the temp-folder clean-up, the manifest backup.

Problems are injected (an OSError raised on purpose); no real disk is filled and nothing outside
the test's own temporary folder is touched.
"""
import errno
import json
import os
import time

import pytest

from core import parallel, safety
from core.errors import FileProblem, MultitoolError, explain, file_problem
from core.jobs import FAILED, JobManager
from core.safety import OutputGuard


class FakeWindowsError(OSError):
    """An OSError carrying a Windows error code, on any system (real ones only exist on Windows)."""
    winerror = 32       # ERROR_SHARING_VIOLATION: the file is open in another program


def windows_error(code, name='song.flac'):
    error = FakeWindowsError(None, 'x', name)
    error.winerror = code
    return error


def disk_full(name='song.flac'):
    return OSError(errno.ENOSPC, 'No space left on device', name)


# ---------- turning OS errors into messages ----------

@pytest.mark.parametrize('error, words', [
    (disk_full(), 'drive is full'),
    (PermissionError(errno.EACCES, 'Permission denied', 'song.flac'), 'not allowed'),
    (OSError(errno.EROFS, 'Read-only file system', 'song.flac'), 'read-only'),
    (OSError(errno.ENAMETOOLONG, 'File name too long', 'song.flac'), 'too long'),
    (OSError(errno.EBUSY, 'Device or resource busy', 'song.flac'), 'open in another program'),
])
def test_expected_os_errors_become_plain_messages(error, words):
    problem = file_problem(error)
    assert isinstance(problem, FileProblem) and isinstance(problem, MultitoolError)
    assert words in str(problem) and '“song.flac”' in str(problem)
    assert 'Errno' not in str(problem)


def test_windows_codes_win_over_errno():
    # Windows reports a file in use with errno EACCES; its winerror (32) says what really happened.
    error = FakeWindowsError(errno.EACCES, 'The process cannot access the file', 'song.flac')
    assert 'open in another program' in str(file_problem(error))
    for code, words in ((112, 'drive is full'), (5, 'not allowed'), (206, 'too long')):
        error = FakeWindowsError(None, 'x', 'song.flac')
        error.winerror = code
        assert words in str(file_problem(error))


@pytest.mark.parametrize('words, codes', [
    ('could not be found', (2, 3, 21, 53, 67, 1167)), ('connection was lost', (59, 64, 121, 1231)),
    ('drive reported an error', (23, 1117, 1392)), ('does not accept the name', (123,))])
def test_unplugged_and_network_drives_get_plain_messages(words, codes):
    for code in codes:
        assert words in str(file_problem(windows_error(code)))


def test_a_missing_drive_is_named():
    assert '“Q:' in str(file_problem(FileNotFoundError(errno.ENOENT, 'No such file', 'Q:\\'))).replace('\\', '')
    assert 'could not be found' in str(file_problem(FileNotFoundError(errno.ENOENT, 'No such file', 'a.mp3')))


@pytest.mark.skipif(os.name != 'nt', reason='Windows names')
def test_a_name_windows_does_not_accept_gets_a_plain_message(tmp_path):
    for name in ('a?b.mp3', '\U0001F3B5' * 180 + '.mp3'):
        with pytest.raises(OSError) as caught:
            open(tmp_path / name, 'xb')
        assert file_problem(caught.value) is not None, (caught.value, name)


def test_file_names_and_unexpected_errors():
    temp = os.path.join('Out', 'Tagged', '.multitool-abc123', 'song.flac')
    assert 'a temporary file in Tagged' in str(file_problem(disk_full(temp)))
    assert 'a file' in str(file_problem(OSError(errno.ENOSPC, 'No space left on device')))
    assert file_problem(OSError(errno.EINVAL, 'Invalid argument')) is None       # a bug, not a disk problem
    assert explain(ValueError('bug')) is None
    error = MultitoolError('already plain')
    assert explain(error) is error


# ---------- batches and jobs ----------

@pytest.mark.parametrize('workers', [1, 4])
def test_disk_full_fails_only_that_item(workers):
    def work(index, item):
        if item == 'b':
            raise disk_full('b.flac')
        return item.upper()

    outcomes = parallel.run_all(work, ['a', 'b', 'c', 'd'], workers=workers)
    assert outcomes[0] == 'A' and outcomes[2:] == ['C', 'D']
    assert isinstance(outcomes[1], FileProblem) and '“b.flac”' in str(outcomes[1])


@pytest.mark.parametrize('workers', [1, 4])
def test_other_errors_are_still_bugs(workers):
    def broken(index, item):
        raise ValueError('a real bug')

    with pytest.raises(ValueError):
        parallel.run_all(broken, [1, 2], workers=workers)


@pytest.mark.parametrize('workers', [1, 4])
def test_a_file_error_the_app_has_no_words_for_fails_only_that_item(workers, monkeypatch):
    """v.8.10.0: before, one odd error of a network drive ended the whole batch and lost what was already done."""
    logged = []
    monkeypatch.setattr(safety, '_log', logged.append)

    def work(index, item):
        if item == 2:
            raise OSError(errno.EINVAL, 'Invalid argument')
        if item == 3:
            raise windows_error(64, 'Z:/a.mp3')
        return item

    outcomes = parallel.run_all(work, [1, 2, 3, 4], workers=workers)
    assert outcomes[0] == 1 and outcomes[3] == 4
    assert isinstance(outcomes[1], FileProblem) and 'Invalid argument' in str(outcomes[1])
    assert isinstance(outcomes[2], FileProblem) and 'connection was lost' in str(outcomes[2])
    assert len(logged) == 1 and 'Traceback' in logged[0]            # only the unknown one needs its details


@pytest.mark.gui
def test_job_shows_a_plain_message_for_disk_full(qtbot):
    manager = JobManager()
    logged = []

    def fills_the_disk(job):
        raise disk_full('export.m4a')

    job = manager.submit('Export', 'tests', fills_the_disk, start=False)
    job.logged.connect(logged.append)
    job.start()
    qtbot.waitUntil(lambda: job.state == FAILED, timeout=5000)
    assert job.message.startswith('The drive is full') and '“export.m4a”' in job.error
    assert not any('Traceback' in line for line in logged)

    def bug(job):
        raise ValueError('a real bug')

    job = manager.submit('Bug', 'tests', bug, start=False)
    job.logged.connect(logged.append)
    job.start()
    qtbot.waitUntil(lambda: any('Traceback' in line for line in logged), timeout=5000)
    assert job.state == FAILED and job.error == 'ValueError: a real bug'


# ---------- leftover temp folders ----------

def age(path, days):
    """Make a folder and everything in it look ``days`` old."""
    stamp = time.time() - days * 24 * 3600
    for parent, dirs, files in os.walk(path):
        for name in dirs + files:
            os.utime(os.path.join(parent, name), (stamp, stamp))
    os.utime(path, (stamp, stamp))


def test_sweep_removes_only_old_unused_temp_folders(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    downloads = guard.folder(safety.DOWNLOADS)
    stale = downloads / '.multitool-crashed'
    (stale / 'part').mkdir(parents=True)
    (stale / 'part' / 'song.m4a.part').write_bytes(b'x')
    recent = guard.folder(safety.TAGGED) / '.multitool-other-copy'      # maybe another copy of the app
    recent.mkdir()
    touched = downloads / '.multitool-old-but-touched'                   # old folder, new file inside
    touched.mkdir()
    nested = guard.folder(safety.DOWNLOADS, 'Playlist') / '.multitool-nested'
    nested.mkdir()
    lookalike_file = downloads / '.multitool-file'
    lookalike_file.write_bytes(b'not a folder')
    mine = downloads / 'mine'
    mine.mkdir()
    for path in (stale, recent, touched, nested, lookalike_file, mine):
        age(path, 3)
    os.utime(recent, None)
    (touched / 'new.tmp').write_bytes(b'just written')

    with guard.workspace(safety.CONVERTED) as busy:
        (busy / 'converting.flac').write_bytes(b'x')
        age(busy, 3)                                    # old, but a job of this app is using it
        removed = guard.sweep_workspaces()
        assert busy.is_dir()

    assert removed == [stale] and not stale.exists()
    for path in (recent, touched, nested, lookalike_file, mine):
        assert path.exists(), path


@pytest.mark.gui
def test_window_sweeps_in_the_background_after_start(qtbot, isolated_settings):
    from app.window import MainWindow
    guard = safety.current_guard()
    stale = guard.folder(safety.CONVERTED) / '.multitool-left-over'
    stale.mkdir()
    age(stale, 2)
    window = MainWindow()
    qtbot.addWidget(window)
    assert stale.is_dir()                       # not while the window is being built
    lines = []
    window.sink.line.connect(lines.append)
    qtbot.waitUntil(lambda: not stale.exists(), timeout=10000)
    qtbot.waitUntil(lambda: any('Removed 1 temporary folder' in line for line in lines), timeout=5000)


# ---------- the manifest ----------

def test_damaged_manifest_is_backed_up_before_it_is_replaced(tmp_path, monkeypatch):
    notes = []
    monkeypatch.setattr(safety, '_log', notes.append)
    guard = OutputGuard(tmp_path / 'Out')
    damaged = b'{"Tagged/song.mp3": {"path": "Tagged/so'
    (guard.root / safety.MANIFEST).parent.mkdir(parents=True)
    (guard.root / safety.MANIFEST).write_bytes(damaged)
    assert guard.entries() == []
    folder = guard.folder(safety.TAGGED)
    with guard.workspace(safety.TAGGED) as work:
        (work / 'x').write_bytes(b'new')
        made = guard.finalize(work / 'x', folder, 'new.mp3')
    backups = list(guard.root.glob('.multitool-manifest.broken-*.json'))
    assert len(backups) == 1 and backups[0].read_bytes() == damaged
    assert json.loads((guard.root / safety.MANIFEST).read_text('utf-8'))   # a valid new list
    assert guard.is_own(made)
    assert len(notes) == 1 and 'damaged' in notes[0] and backups[0].name in notes[0]


def test_damaged_manifest_that_cannot_be_backed_up_is_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(safety, '_log', lambda text: None)

    def no_copy(origin, out):
        raise disk_full(out.name)

    monkeypatch.setattr(safety.shutil, 'copyfileobj', no_copy)
    guard = OutputGuard(tmp_path / 'Out')
    guard.root.mkdir(parents=True)
    (guard.root / safety.MANIFEST).write_bytes(b'not json')
    folder = guard.folder(safety.TAGGED)
    with guard.workspace(safety.TAGGED) as work:
        (work / 'x').write_bytes(b'new')
        with pytest.raises(MultitoolError, match='damaged'):
            guard.finalize(work / 'x', folder, 'new.mp3')
    assert (guard.root / safety.MANIFEST).read_bytes() == b'not json'


def test_unchanged_since_recorded(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    folder = guard.folder(safety.TAGGED)
    with guard.workspace(safety.TAGGED) as work:
        (work / 'x').write_bytes(b'made by the app')
        made = guard.finalize(work / 'x', folder, 'song.mp3')
    assert guard.unchanged_since_recorded(made)
    made.write_bytes(b'changed by another program')
    assert guard.is_own(made) and not guard.unchanged_since_recorded(made)
