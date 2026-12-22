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
from core.errors import Cancelled, FileProblem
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
        if Path(handle.name).name == 'x':                           # the song itself is written already
            return real(handle)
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


def test_a_copy_that_holds_the_lock_delays_a_save_only_for_a_moment(tmp_path, monkeypatch, notes):
    monkeypatch.setattr(safety, 'LIST_WAIT', 2)
    guard, other = OutputGuard(tmp_path / 'Out'), OutputGuard(tmp_path / 'Out')
    make(guard, 'first.mp3')
    with other._between_copies(0.3):
        started = time.monotonic()
        made = [make(guard, f'{n}.mp3') for n in range(5)]
        assert time.monotonic() - started < 9                       # one short wait, not one for every file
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


# ---------- the app (or the computer) stops in the middle of "Save to original" ----------

STOPS = '''
import os, sys
from pathlib import Path
from core import safety
from core.safety import OutputGuard
out, song, point = sys.argv[1:]
song = Path(song)

def stop(*_):
    os._exit(9)                 # no clean-up code runs, as in a crash or a power cut

def stops_after(where, name):
    real = getattr(where, name)
    def wrapped(*args, **kwargs):
        real(*args, **kwargs)
        stop()
    setattr(where, name, wrapped)

def trash(path):
    where = path.parent.parent / ('bin-' + path.name)
    os.replace(path, where)
    if point == 'in the bin':
        stop()
    return where

guard = OutputGuard(out)
if point == 'half a new version':
    real = OutputGuard._exclusive_copy
    def half(temp, target, cancel):
        if Path(target).parent == song.parent:
            Path(target).write_bytes(b'new ver')
            stop()
        return real(temp, target, cancel)
    OutputGuard._exclusive_copy = staticmethod(half)
elif point == 'backup made':
    stops_after(OutputGuard, '_publish_backup')
elif point == 'new version beside it':
    stops_after(OutputGuard, '_stage_beside')
elif point == 'started':
    real_log = OutputGuard._log_change
    def log(self, entry):
        real_log(self, entry)
        if entry['step'] == 'started':
            stop()
    OutputGuard._log_change = log
elif point == 'in its place':
    stops_after(safety, '_move_into_place')
elif point == 'two names':      # the way without a rename: linked, the hidden name not removed yet
    def no_rename(*args):
        raise PermissionError(13, 'in use')
    safety.os.rename = no_rename
    real_link = os.link
    def link(source, target):
        real_link(source, target)
        if Path(target) == song:
            stop()
    safety.os.link = link
elif point == 'backup removed':
    stops_after(OutputGuard, '_drop_backup')
with guard.workspace(safety.TAGGED) as work:
    temp, stamp = guard.copy_original_in(song, work)
    temp.write_bytes(b'new version')
    guard.replace_original(temp, stamp, kind='tag', trash=trash)
'''


@pytest.mark.parametrize('point, place', [
    ('backup made', b'old version'), ('half a new version', b'old version'), ('new version beside it', b'old version'),
    ('started', b'old version'), ('in the bin', None), ('in its place', b'new version'), ('two names', b'new version'),
    ('backup removed', b'new version')])
def test_a_crash_between_any_two_steps_never_loses_a_song(tmp_path, song, point, place):
    ended = subprocess.run([sys.executable, '-c', STOPS, str(tmp_path / 'Out'), str(song), point], cwd=ROOT,
                           capture_output=True, timeout=60, creationflags=NO_WINDOW)
    assert ended.returncode == 9, ended.stderr.decode('utf-8', 'replace')
    guard = OutputGuard(tmp_path / 'Out')
    # whole, never half: the song in its place is the old or the new version
    assert (song.read_bytes() if song.exists() else None) == place
    # and the old version is somewhere in full
    backups = list((guard.root / safety.ORIGINALS).glob('*.flac'))
    in_bin = tmp_path / 'bin-song.flac'
    assert b'old version' in [p.read_bytes() for p in (song, in_bin, *backups) if p.exists()]
    unfinished = [entry for entry in guard.changes() if entry['step'] == 'started']
    hidden = [p for p in song.parent.iterdir() if p.name.startswith('.multitool-')]
    if place is None:                                   # the one moment the song has no file: all is written down
        [entry] = unfinished
        assert entry['path'] == str(song) and hidden == [Path(entry['new_version'])]
        assert safety.file_sha256(entry['new_version']) == entry['sha256_after']
        assert safety.file_sha256(entry['backup']) == entry['sha256_before']

    # the next start: nothing at first (another copy may be at work), and a day later the hidden files go, but only
    # where the song is in its place
    guard.sweep_workspaces()
    assert sorted(hidden) == sorted(p for p in song.parent.iterdir() if p.name.startswith('.multitool-'))
    guard.sweep_workspaces(now=time.time() + 2 * safety.STALE_AFTER)
    assert (song.read_bytes() if song.exists() else None) == place
    left = [p for p in song.parent.iterdir() if p.name.startswith('.multitool-')]
    assert left == (hidden if place is None else [])
    assert [e['step'] for e in guard.changes()] == ({None: ['started'], b'new version': ['done']}.get(place, []))
    if backups:
        assert any(b.exists() for b in backups)         # the backups are never tidied away


def test_tidying_up_leaves_anything_it_does_not_recognise(tmp_path, song):
    guard = OutputGuard(tmp_path / 'Out')
    guard.root.mkdir()
    old = safety.file_sha256(song)
    mine = song.parent / 'other song.flac'
    mine.write_bytes(b'mine')
    changed = song.parent / '.multitool-0a1b2c3d.flac'
    changed.write_bytes(b'not what the app wrote')
    elsewhere = tmp_path / '.multitool-0a1b2c3d.flac'
    elsewhere.write_bytes(b'x')
    base = {'time': '2026-01-01T00:00:00', 'step': 'started', 'path': str(song), 'sha256_before': old, 'sha256_after': 'f'}
    lines = [dict(base, id=str(n), new_version=str(path)) for n, path in enumerate((mine, changed, elsewhere))]
    lines += [dict(base, id='x', new_version=None), dict(base, id='y', time='yesterday'), {'id': 'z', 'step': 'staging'},
              dict(base, id=['odd']), dict(base, id='w', time='0001-01-01T00:00:00', new_version=str(changed))]
    (guard.root / safety.CHANGES_LOG).write_bytes(b''.join(json.dumps(line).encode() + b'\n' for line in lines))
    guard.sweep_workspaces()
    assert mine.exists() and changed.exists() and elsewhere.exists() and song.read_bytes() == b'old version'


def test_a_full_drive_while_putting_back_leaves_no_half_song(tmp_path, monkeypatch, notes, song):
    guard = OutputGuard(tmp_path / 'Out')
    monkeypatch.setattr(safety, '_move_into_place',
                        lambda *a: (_ for _ in ()).throw(PermissionError(errno.EACCES, 'denied')))
    real = safety._to_disk

    def full(handle):
        if Path(handle.name) == song:
            raise OSError(errno.ENOSPC, 'No space left on device')
        real(handle)

    monkeypatch.setattr(safety, '_to_disk', full)
    with pytest.raises(FileProblem, match='old version is safe at'):
        save_to_original(guard, song)
    assert not song.exists()                            # not a cut-off one that looks fine
    [backup] = (guard.root / safety.ORIGINALS).glob('*.flac')
    assert backup.read_bytes() == b'old version'


def test_a_copy_that_cannot_be_read_or_finished_leaves_nothing(tmp_path, monkeypatch):
    guard = OutputGuard(tmp_path / 'Out')
    folder = guard.folder(safety.TAGGED)
    with pytest.raises(FileNotFoundError):
        guard._exclusive_copy(folder / 'missing', folder / 'song.mp3', None)
    (folder / 'x').write_bytes(b'x')
    monkeypatch.setattr(safety, '_to_disk', lambda handle: (_ for _ in ()).throw(OSError(errno.ENOSPC, 'full')))
    with pytest.raises(OSError):
        guard._exclusive_copy(folder / 'x', folder / 'song.mp3', None)
    assert not (folder / 'song.mp3').exists()


def test_the_hidden_files_beside_originals_are_never_listed_as_songs(tmp_path, song):
    from core import media
    (song.parent / '.multitool-0a1b2c3d.flac').write_bytes(b'x')
    (song.parent / '.multitool-abc').mkdir()
    (song.parent / '.multitool-abc' / 'temp.flac').write_bytes(b'x')
    assert media.collect([song.parent])[0] == [song]


# ---------- "Convert next to originals", and the temporary folder ----------

def test_cancel_during_the_last_step_leaves_no_unlisted_file_beside_the_song(tmp_path, song):
    guard = OutputGuard(tmp_path / 'Out')
    target = song.parent / 'song.mp3'

    class PressedOnceItIsThere:
        @property
        def cancelled(self):
            return target.exists()

    class Pressed:
        cancelled = True

    with guard.workspace(safety.CONVERTED) as work:
        (work / 'x').write_bytes(b'converted')
        with pytest.raises(Cancelled):
            guard.publish_beside(work / 'x', song, 'song.mp3', cancel=Pressed())
        assert not target.exists() and guard.changes() == []
        made = guard.publish_beside(work / 'x', song, 'song.mp3', cancel=PressedOnceItIsThere())
    assert made == target and target.read_bytes() == b'converted'
    [entry] = guard.changes()
    assert entry['path'] == str(target) and entry['sha256_after'] == safety.file_sha256(target)


def test_a_new_file_beside_the_song_is_not_a_failure_when_the_change_log_is_locked(tmp_path, monkeypatch, notes, song):
    guard = OutputGuard(tmp_path / 'Out')
    monkeypatch.setattr(guard, '_log_change', lambda entry: (_ for _ in ()).throw(disk_error(errno.ENOSPC)))
    with guard.workspace(safety.CONVERTED) as work:
        (work / 'x').write_bytes(b'converted')
        assert guard.publish_beside(work / 'x', song, 'song.mp3').read_bytes() == b'converted'
    assert any('song.mp3' in note for note in notes)


def disk_error(code):
    return OSError(code, 'x')


@pytest.mark.skipif(os.name != 'nt', reason='only Windows refuses to delete a file that is open')
def test_a_temporary_file_that_stays_open_is_not_a_failure(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    with guard.workspace(safety.TAGGED) as work:
        (work / 'x').write_bytes(b'x')
        left = open(work / 'left.tmp', 'wb')
        made = guard.finalize(work / 'x', guard.folder(safety.TAGGED), 'song.mp3')
    assert made.exists()
    with pytest.raises(Cancelled):                      # and Cancel stays Cancel
        with guard.workspace(safety.TAGGED) as second:
            other = open(second / 'left.tmp', 'wb')
            raise Cancelled()
    left.close()
    other.close()
    assert len(guard.sweep_workspaces(now=time.time() + 2 * safety.STALE_AFTER)) == 2       # cleaned up later
    assert [p.name for p in (guard.root / safety.TAGGED).iterdir()] == ['song.mp3']


# ---------- renaming one of the app's own files ----------

def test_a_new_name_that_differs_only_in_capitals_is_a_real_rename(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    made = make(guard, 'song.jpg')
    renamed = guard.rename_own(made, 'Song.jpg')
    assert renamed.name == 'Song.jpg' and [p.name for p in made.parent.iterdir()] == ['Song.jpg']
    assert guard.is_own(renamed) and guard.unchanged_since_recorded(renamed)
    if os.name == 'nt':
        assert [Path(e['path']).name for e in guard.entries()] == ['Song.jpg']


def test_a_file_in_use_keeps_its_old_name_too_and_is_not_a_failure(tmp_path, monkeypatch, notes):
    guard = OutputGuard(tmp_path / 'Out')
    made = make(guard, 'old.jpg')
    real = safety.Path.unlink

    def in_use(path, *args, **kwargs):
        if path.name == 'old.jpg':
            raise PermissionError(errno.EACCES, 'in use', str(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(safety.Path, 'unlink', in_use)
    renamed = guard.rename_own(made, 'fresh.jpg')
    assert renamed.name == 'fresh.jpg' and renamed.exists()
    assert guard.is_own(renamed) and guard.is_own(made)             # both are there, both are the app's
    assert any('old.jpg' in note for note in notes)
    monkeypatch.setattr(safety.os, 'rename', lambda *a: (_ for _ in ()).throw(PermissionError(errno.EACCES, 'in use')))
    assert guard.rename_own(renamed, 'Fresh.jpg') == renamed and renamed.exists()
