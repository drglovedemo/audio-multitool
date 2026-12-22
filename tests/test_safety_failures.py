"""OutputGuard when things go wrong (v.8.10.0): a locked list, a full disk, two copies of the app, a crash halfway.

The rules these tests hold: the app's list of its own files never loses an entry, a finished file is never reported as
failed because of the list, and a song of the owner's is always there in full, either in its place or where the change
log says. Everything happens in the test's own temporary folder; locks and crashes are made on purpose."""
import errno
import json
import os

import pytest

from core import safety
from core.errors import FileProblem
from core.safety import MANIFEST, OutputGuard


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
