"""OutputGuard when things go wrong (v.8.10.0): a locked list, a full disk, two copies of the app, a crash halfway.

The rules these tests hold: the app's list of its own files never loses an entry, a finished file is never reported as
failed because of the list, and a song of the owner's is always there in full, either in its place or where the change
log says. Everything happens in the test's own temporary folder; locks and crashes are made on purpose."""
import errno
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from core import safety
from core.errors import FileProblem
from core.safety import MANIFEST, OutputGuard

ROOT = Path(__file__).resolve().parent.parent
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0


@pytest.fixture(autouse=True)
def short_waits(monkeypatch):
    """The waits for another program are shortened: these tests make them run out on purpose."""
    monkeypatch.setattr(safety, 'LIST_WAIT', 0.3)


@pytest.fixture
def notes(monkeypatch):
    found = []
    monkeypatch.setattr(safety, '_log', found.append)
    return found


def make(guard, name, data=b'x', kind='test'):
    with guard.workspace(safety.TAGGED) as work:
        (work / 'x').write_bytes(data)
        return guard.finalize(work / 'x', guard.folder(safety.TAGGED), name, kind=kind)


class Locked:
    """While ``on``, the app's list cannot be opened (another program holds it), as Windows reports it."""

    def __init__(self, monkeypatch, *, reads=0, saves=0):
        self.reads, self.saves = reads, saves       # how many more tries are refused (-1: every one)
        real_read, real_replace = safety.Path.read_text, os.replace

        def read_text(path, *args, **kwargs):
            if path.name == MANIFEST and self._refuse('reads'):
                raise PermissionError(errno.EACCES, 'in use', str(path))
            return real_read(path, *args, **kwargs)

        def replace(source, target, **kwargs):
            if os.path.basename(target) == MANIFEST and self._refuse('saves'):
                raise PermissionError(errno.EACCES, 'in use', str(target))
            return real_replace(source, target, **kwargs)

        monkeypatch.setattr(safety.Path, 'read_text', read_text)
        monkeypatch.setattr(safety.os, 'replace', replace)

    def _refuse(self, what):
        left = getattr(self, what)
        if left > 0:
            setattr(self, what, left - 1)
        return left != 0


# ---------- the list cannot be read ----------

def test_a_list_locked_for_a_moment_is_read_a_moment_later(tmp_path, monkeypatch):
    first = OutputGuard(tmp_path / 'Out')
    made = [make(first, f'{n}.mp3') for n in range(5)]
    Locked(monkeypatch, reads=2)
    again = OutputGuard(tmp_path / 'Out')                   # the app is started again
    assert all(again.is_own(path) for path in made)


def test_a_list_that_cannot_be_read_is_never_taken_for_empty(tmp_path, monkeypatch, notes):
    first = OutputGuard(tmp_path / 'Out')
    made = [make(first, f'{n}.mp3') for n in range(5)]
    lock = Locked(monkeypatch, reads=-1)
    again = OutputGuard(tmp_path / 'Out')
    with pytest.raises(FileProblem):                        # not "False": that would make a copy in Tagged
        again.is_own(made[0])
    with pytest.raises(FileProblem):
        again.unchanged_since_recorded(made[0])
    lock.reads = 0
    assert all(again.is_own(path) for path in made)         # the failed read was not remembered
    make(again, 'new.mp3')
    assert len(again.entries()) == 6 and len(json.loads((again.root / MANIFEST).read_text('utf-8'))) == 6


def test_the_settings_page_shows_the_last_known_list_while_it_is_locked(tmp_path, monkeypatch, notes):
    guard = OutputGuard(tmp_path / 'Out')
    make(guard, 'a.mp3')
    assert len(guard.entries()) == 1
    os.utime(guard.root / MANIFEST, (1, 1))                 # looks changed, so it has to be read again
    Locked(monkeypatch, reads=-1)
    assert len(guard.entries()) == 1
    assert OutputGuard(tmp_path / 'Out').entries() == [] and any('could not be read' in note for note in notes)


# ---------- the list cannot be saved: the file is there, so it is not a failure ----------

def test_a_list_locked_while_saving_does_not_fail_the_finished_file(tmp_path, monkeypatch, notes):
    guard = OutputGuard(tmp_path / 'Out')
    make(guard, 'first.mp3')
    lock = Locked(monkeypatch, saves=-1)
    made = [make(guard, f'{n}.mp3') for n in range(3)]              # no error
    assert all(path.is_file() and guard.is_own(path) and guard.unchanged_since_recorded(path) for path in made)
    assert len(notes) == 1 and 'added to it later' in notes[0]      # said once, not for every file
    assert len(json.loads((guard.root / MANIFEST).read_text('utf-8'))) == 1
    lock.saves = 0
    make(guard, 'last.mp3')                                         # the next save adds them all
    assert len(json.loads((guard.root / MANIFEST).read_text('utf-8'))) == 5
    assert {p.name for p in guard.root.iterdir()} == {safety.LIST_LOCK, MANIFEST, safety.TAGGED}      # nothing left over


def test_entries_that_could_not_be_saved_survive_closing_the_app(tmp_path, monkeypatch, notes):
    guard = OutputGuard(tmp_path / 'Out')
    lock = Locked(monkeypatch, saves=-1)
    made = [make(guard, f'{n}.mp3') for n in range(3)]
    lock.saves = 0
    again = OutputGuard(tmp_path / 'Out')                           # closed and opened before anything else was saved
    assert all(again.is_own(path) for path in made) and len(again.entries()) == 3
    make(again, 'last.mp3')
    third = OutputGuard(tmp_path / 'Out')
    assert len(third.entries()) == 4 and not list(third.root.glob(safety.SET_ASIDE + '*'))


def test_a_full_drive_does_not_fail_a_file_that_is_already_there(tmp_path, monkeypatch, notes):
    guard = OutputGuard(tmp_path / 'Out')
    make(guard, 'first.mp3')
    before = (guard.root / MANIFEST).read_bytes()
    real = safety._to_disk

    def full(handle):
        raise OSError(errno.ENOSPC, 'No space left on device')

    monkeypatch.setattr(safety, '_to_disk', full)
    made = make(guard, 'second.mp3')                                # published as a hard link: needs no space
    assert made.read_bytes() == b'x' and guard.is_own(made)
    assert (guard.root / MANIFEST).read_bytes() == before           # the old list is whole
    monkeypatch.setattr(safety, '_to_disk', real)
    make(guard, 'third.mp3')
    assert len(OutputGuard(tmp_path / 'Out').entries()) == 3


def test_an_old_set_aside_entry_never_replaces_a_newer_one(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    made = make(guard, 'song.mp3', b'new contents')
    key = guard._key(made)
    old = dict(guard.entries()[0], sha256='old', time='2001-01-01T00:00:00')
    # what a crash right after a save leaves behind: entries that are in the list already, or no longer true
    (guard.root / f'{safety.SET_ASIDE}1.json').write_text(json.dumps({key: old}), 'utf-8')
    (guard.root / f'{safety.SET_ASIDE}2.json').write_text(json.dumps({key: None}), 'utf-8')     # "it was deleted"
    (guard.root / f'{safety.SET_ASIDE}3.json').write_text('{"cut of', 'utf-8')
    again = OutputGuard(tmp_path / 'Out')
    assert again.unchanged_since_recorded(made)
    make(again, 'other.mp3')
    assert OutputGuard(tmp_path / 'Out').unchanged_since_recorded(made)


def test_a_replaced_file_counts_as_saved_when_the_list_is_locked(tmp_path, monkeypatch, notes):
    guard = OutputGuard(tmp_path / 'Out')
    made = make(guard, 'song.mp3', b'one')
    Locked(monkeypatch, saves=-1)
    with guard.workspace(safety.TAGGED) as work:
        (work / 'x').write_bytes(b'two')
        assert guard.replace_own(work / 'x', made) == made
    assert made.read_bytes() == b'two' and guard.unchanged_since_recorded(made)


def test_a_name_that_is_not_plain_text_can_still_be_listed(tmp_path):
    if os.name != 'nt':
        pytest.skip('only Windows has such names')
    guard = OutputGuard(tmp_path / 'Out')
    made = make(guard, 'a\ud800b.mp3')
    assert OutputGuard(tmp_path / 'Out').is_own(made)


# ---------- two copies of the app ----------

SECOND_COPY = '''
import sys
from pathlib import Path
from core import safety
guard = safety.OutputGuard(sys.argv[1])
for number in range(int(sys.argv[3])):
    with guard.workspace(safety.TAGGED) as work:
        (work / 'x').write_bytes(b'x')
        guard.finalize(work / 'x', guard.folder(safety.TAGGED), f'{sys.argv[2]}-{number}.mp3')
'''


def test_two_copies_of_the_app_keep_every_entry(tmp_path):
    copies = [subprocess.Popen([sys.executable, '-c', SECOND_COPY, str(tmp_path / 'Out'), name, '40'], cwd=ROOT,
                               stderr=subprocess.PIPE, creationflags=NO_WINDOW) for name in ('a', 'b')]
    for copy in copies:
        _, problem = copy.communicate(timeout=60)
        assert copy.returncode == 0, problem.decode('utf-8', 'replace')
    guard = OutputGuard(tmp_path / 'Out')
    assert len(guard.entries()) == 80 and all(guard.is_own(p) for p in (guard.root / safety.TAGGED).glob('*.mp3'))


def test_the_list_changing_between_reading_and_saving_is_read_again(tmp_path, monkeypatch):
    """An older copy of the app knows nothing of the lock."""
    guard, other = OutputGuard(tmp_path / 'Out'), OutputGuard(tmp_path / 'Out')
    make(guard, 'first.mp3')
    real, done = safety._to_disk, []

    def the_other_copy_saves(handle):
        real(handle)
        if not done:
            done.append(True)
            data = json.loads((guard.root / MANIFEST).read_text('utf-8'))
            data['theirs'] = {'path': 'theirs', 'time': '2026-01-01T00:00:00'}
            (guard.root / MANIFEST).write_text(json.dumps(data), 'utf-8')

    monkeypatch.setattr(safety, '_to_disk', the_other_copy_saves)
    make(guard, 'second.mp3')
    assert len(other.entries()) == 3


def test_a_copy_that_holds_the_lock_delays_a_save_only_for_a_moment(tmp_path, notes):
    guard, other = OutputGuard(tmp_path / 'Out'), OutputGuard(tmp_path / 'Out')
    make(guard, 'first.mp3')
    with other._between_copies(0.3):
        started = time.monotonic()
        made = [make(guard, f'{n}.mp3') for n in range(5)]
        assert time.monotonic() - started < 2                       # one short wait, not one for every file
        assert all(guard.is_own(path) for path in made)
    make(guard, 'last.mp3')
    assert len(OutputGuard(tmp_path / 'Out').entries()) == 7


# ---------- "Save to original" while the list is locked ----------

@pytest.fixture
def song(tmp_path):
    folder = tmp_path / 'Music'
    folder.mkdir()
    path = folder / 'song.flac'
    path.write_bytes(b'old version')
    return path


def to_bin(path):
    where = path.parent.parent / f'bin-{path.name}'
    os.replace(path, where)
    return where


def save_to_original(guard, song, trash=to_bin):
    with guard.workspace(safety.TAGGED) as work:
        temp, stamp = guard.copy_original_in(song, work)
        temp.write_bytes(b'new version')
        return guard.replace_original(temp, stamp, kind='tag', trash=trash)


def test_a_replaced_original_counts_as_saved_when_the_list_is_locked(tmp_path, monkeypatch, notes, song):
    guard = OutputGuard(tmp_path / 'Out')
    make(guard, 'first.mp3')
    lock = Locked(monkeypatch)

    def then_locked(path):
        lock.reads = lock.saves = -1
        return to_bin(path)

    done = save_to_original(guard, song, then_locked)
    assert song.read_bytes() == b'new version' and done.old_version.read_bytes() == b'old version'
    assert guard.changes()[0]['step'] == 'done'


def test_a_backup_that_cannot_be_removed_is_kept_and_is_not_a_failure(tmp_path, monkeypatch, notes, song):
    guard = OutputGuard(tmp_path / 'Out')
    real = safety.Path.unlink

    def in_use(path, *args, **kwargs):
        if path.parent.name == safety.ORIGINALS:
            raise PermissionError(errno.EACCES, 'in use', str(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(safety.Path, 'unlink', in_use)
    done = save_to_original(guard, song)
    assert song.read_bytes() == b'new version' and done.in_recycle_bin
    [backup] = (guard.root / safety.ORIGINALS).glob('*.flac')
    assert guard.is_own(backup) and any('backup copy' in note for note in notes)


def test_a_broken_line_in_the_change_log_spoils_only_itself(tmp_path, song):
    guard = OutputGuard(tmp_path / 'Out')
    guard.root.mkdir()
    (guard.root / safety.CHANGES_LOG).write_bytes(b'{"time": "2026-01-01T00:00:00", "path": "\xff cut of')
    save_to_original(guard, song)
    assert [entry.get('step') for entry in guard.changes()] == ['done']
