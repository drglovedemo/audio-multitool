"""Changing the owner's own files on request (v.8.8.0): OutputGuard.copy_original_in / replace_original / publish_beside.

The rule these tests hold: whatever goes wrong, the original is either unchanged or its old version is safe (in the
Recycle Bin, or in the output folder's Originals backup), and no hidden half-file is left next to it."""
import json
import os
import stat
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import pytest

from core import safety
from core.errors import Cancelled, FileProblem, UnsafePath
from core.safety import OutputGuard


class Bin:
    """A stand-in Recycle Bin: moves the file into a folder and says where (or refuses / deletes, as told)."""

    def __init__(self, folder, mode='ok'):
        self.folder, self.mode, self.calls = folder, mode, []
        folder.mkdir(exist_ok=True)

    def __call__(self, path):
        self.calls.append(path)
        if self.mode == 'refuse':
            return None
        if self.mode == 'raise':
            raise RuntimeError('no')
        if self.mode == 'delete':           # a drive whose "Recycle Bin" deletes for good
            os.remove(path)
            return None
        where = self.folder / f'{len(self.calls)}-{path.name}'
        os.replace(path, where)
        return where


@pytest.fixture
def setup(tmp_path):
    guard = OutputGuard(tmp_path / 'Out')
    music = tmp_path / 'Music'
    music.mkdir()
    song = music / 'song.flac'
    song.write_bytes(b'old version')
    return guard, song, Bin(tmp_path / 'Bin')


def edit(guard, song, new=b'new version'):
    """What a tool does: copy in, change the copy, hand it back."""
    workspace_cm = ExitStack()                      # the caller's ``with`` closes the workspace
    workspace = workspace_cm.enter_context(guard.workspace(safety.TAGGED))
    temp, stamp = guard.copy_original_in(song, workspace)
    assert temp.read_bytes() == song.read_bytes()
    temp.write_bytes(new)
    return workspace_cm, temp, stamp


def leftovers(folder):
    return sorted(p.name for p in folder.iterdir() if p.name.startswith(safety.WORKSPACE_PREFIX))


def test_the_new_version_takes_the_originals_place_and_the_old_one_goes_to_the_bin(setup):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    with cm:
        done = guard.replace_original(temp, stamp, kind='tag', trash=bin_)
    assert song.read_bytes() == b'new version'
    assert done.in_recycle_bin and done.old_version.read_bytes() == b'old version'
    assert done.path == safety.resolve(song)
    assert leftovers(song.parent) == [] and sorted(p.name for p in song.parent.iterdir()) == ['song.flac']
    [entry] = guard.changes()
    assert entry['kind'] == 'tag' and entry['path'] == str(safety.resolve(song)) and entry['in_recycle_bin'] is True
    assert entry['sha256_before'] == stamp.sha256 and entry['sha256_after'] == safety.file_sha256(song)
    assert not (guard.root / safety.ORIGINALS).exists() or not any((guard.root / safety.ORIGINALS).iterdir())


def test_an_original_changed_by_another_program_is_not_replaced(setup):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    song.write_bytes(b'someone else edited this')
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'someone else edited this' and bin_.calls == [] and leftovers(song.parent) == []


def test_a_change_that_keeps_size_and_time_is_still_caught(setup):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    song.write_bytes(b'OLD VERSION')                # same length
    os.utime(song, ns=(stamp.mtime_ns, stamp.mtime_ns))
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'OLD VERSION' and bin_.calls == []


@pytest.mark.parametrize('mode', ['refuse', 'raise'])
def test_when_the_bin_refuses_nothing_changes(setup, mode):
    guard, song, bin_ = setup
    bin_.mode = mode
    cm, temp, stamp = edit(guard, song)
    with cm, pytest.raises(FileProblem, match='Recycle Bin'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'old version' and leftovers(song.parent) == [] and guard.changes() == []


def test_when_the_bin_deletes_for_good_the_old_version_is_kept_in_the_output_folder(setup):
    guard, song, bin_ = setup
    bin_.mode = 'delete'
    cm, temp, stamp = edit(guard, song)
    with cm:
        done = guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'new version'
    assert not done.in_recycle_bin
    assert done.old_version.parent == guard.root / safety.ORIGINALS and done.old_version.read_bytes() == b'old version'
    assert guard.is_own(done.old_version)
    assert guard.changes()[0]['in_recycle_bin'] is False


def test_when_the_last_rename_fails_the_old_version_is_put_back(setup, monkeypatch):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    real = safety._move_into_place

    def failing(src, dst):
        if os.path.basename(str(src)).startswith(safety.WORKSPACE_PREFIX) and str(dst) == str(safety.resolve(song)):
            raise PermissionError(13, 'denied', str(dst))
        return real(src, dst)

    monkeypatch.setattr(safety, '_move_into_place', failing)
    with cm, pytest.raises(FileProblem, match='old version was put back'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'old version' and leftovers(song.parent) == [] and guard.changes() == []


def test_put_back_uses_the_backup_copy_when_the_bin_copy_is_gone(setup, monkeypatch, tmp_path):
    guard, song, bin_ = setup
    bin_.mode = 'delete'
    cm, temp, stamp = edit(guard, song)
    real = safety._move_into_place

    def failing(src, dst):
        if Path(src).parent == song.parent:        # only the swap fails, not the app's own list
            raise PermissionError(13, 'denied', str(dst))
        return real(src, dst)

    monkeypatch.setattr(safety, '_move_into_place', failing)
    with cm, pytest.raises(FileProblem, match='old version was put back'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'old version' and leftovers(song.parent) == []
    assert guard.changes() == [] and not any((guard.root / safety.ORIGINALS).glob('*.flac'))


def test_a_read_only_original_is_not_touched(setup):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    os.chmod(song, stat.S_IREAD)
    try:
        with cm, pytest.raises(FileProblem, match='read-only'):
            guard.replace_original(temp, stamp, trash=bin_)
        assert song.read_bytes() == b'old version' and bin_.calls == []
    finally:
        os.chmod(song, stat.S_IREAD | stat.S_IWRITE)


def test_cancel_before_the_swap_leaves_the_original(setup):
    guard, song, bin_ = setup

    class Token:
        cancelled = False
    token = Token()
    cm, temp, stamp = edit(guard, song)
    token.cancelled = True
    with cm, pytest.raises(Cancelled):
        guard.replace_original(temp, stamp, trash=bin_, cancel=token)
    assert song.read_bytes() == b'old version' and bin_.calls == [] and leftovers(song.parent) == []


def test_the_edited_copy_must_come_from_the_output_folder(setup, tmp_path):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    outside = tmp_path / 'outside.flac'
    outside.write_bytes(b'x')
    with cm, pytest.raises(UnsafePath):
        guard.replace_original(outside, stamp, trash=bin_)
    assert song.read_bytes() == b'old version'


def test_the_apps_own_lists_and_temp_folders_are_never_originals(setup):
    guard, song, bin_ = setup
    guard.folder(safety.TAGGED)
    (guard.root / safety.MANIFEST).write_text('{}', 'utf-8')
    with guard.workspace(safety.TAGGED) as workspace:
        inner = workspace / 'x.flac'
        inner.write_bytes(b'x')
        for bad in (guard.root / safety.MANIFEST, inner):
            with pytest.raises(UnsafePath):
                guard.copy_original_in(bad, workspace)
    with guard.workspace(safety.TAGGED) as workspace, pytest.raises(FileProblem, match='no longer there'):
        guard.copy_original_in(song.parent / 'missing.flac', workspace)


def test_publish_beside_puts_a_new_file_next_to_the_original_and_never_replaces(setup):
    guard, song, _ = setup
    (song.parent / 'song.mp3').write_bytes(b'already here')
    with guard.workspace(safety.CONVERTED) as workspace:
        temp = workspace / 'song.mp3'
        temp.write_bytes(b'converted')
        first = guard.publish_beside(temp, song, 'song.mp3', kind='convert')
        second = guard.publish_beside(temp, song, 'song.mp3', kind='convert')
    assert first.name == 'song (1).mp3' and second.name == 'song (2).mp3'
    assert first.read_bytes() == b'converted' and (song.parent / 'song.mp3').read_bytes() == b'already here'
    assert song.read_bytes() == b'old version'
    assert sorted(e['path'] for e in guard.changes()) == sorted([str(first), str(second)])
    assert not guard.is_own(first)                  # outside the output folder: not in the manifest


def test_publish_beside_inside_the_output_folder_is_listed_as_the_apps(setup):
    guard, _, _ = setup
    folder = guard.folder(safety.CONVERTED)
    source = folder / 'a.wav'
    source.write_bytes(b'wav')
    with guard.workspace(safety.CONVERTED) as workspace:
        temp = workspace / 'a.mp3'
        temp.write_bytes(b'mp3')
        target = guard.publish_beside(temp, source, 'a.mp3', kind='convert')
    assert target == folder / 'a.mp3' and guard.is_own(target)


def test_the_change_list_skips_damaged_lines(setup):
    guard, _, _ = setup
    guard.root.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({'time': '2026-01-01T00:00:00', 'path': 'a'}), 'not json', '[1, 2]',
             json.dumps({'time': '2026-02-01T00:00:00', 'path': 'b'})]
    (guard.root / safety.CHANGES_LOG).write_bytes(('\n'.join(lines) + '\n').encode('utf-8'))
    assert [e['path'] for e in guard.changes()] == ['b', 'a']
    assert OutputGuard(guard.root / 'empty').changes() == []


def test_copy_in_refuses_a_file_that_changes_while_it_is_copied(setup, monkeypatch):
    guard, song, _ = setup
    real = os.stat
    calls = []

    def moving_stat(path, *args, **kwargs):
        result = real(path, *args, **kwargs)
        if str(path) == str(safety.resolve(song)):
            calls.append(1)
            if len(calls) == 2:
                os.utime(song, ns=(time.time_ns(), time.time_ns() + 10**9))
                return real(path, *args, **kwargs)
        return result

    monkeypatch.setattr(safety.os, 'stat', moving_stat)
    with guard.workspace(safety.TAGGED) as workspace, pytest.raises(FileProblem, match='changed by another program'):
        guard.copy_original_in(song, workspace)


@pytest.mark.skipif(not os.environ.get('CI'), reason="uses the real Recycle Bin: only on GitHub's test computers")
def test_the_real_recycle_bin(setup):
    guard, song, _ = setup
    cm, temp, stamp = edit(guard, song)
    with cm:
        done = guard.replace_original(temp, stamp, kind='tag')
    assert song.read_bytes() == b'new version'
    assert done.old_version.read_bytes() == b'old version'      # in the bin, or (no bin on this computer) in the backup
    if sys.platform == 'win32':
        assert done.in_recycle_bin                  # Windows' Recycle Bin can be read back: the backup copy is removed
        assert not any((guard.root / safety.ORIGINALS).glob('*.flac'))


def test_when_even_the_put_back_fails_the_backup_stays_and_the_message_says_where(setup, monkeypatch):
    guard, song, bin_ = setup
    bin_.mode = 'delete'                            # no Recycle Bin copy to put back
    cm, temp, stamp = edit(guard, song)
    real = safety._move_into_place
    monkeypatch.setattr(safety, '_move_into_place', lambda src, dst: (_ for _ in ()).throw(PermissionError(13, 'denied'))
                        if Path(src).parent == song.parent else real(src, dst))
    monkeypatch.setattr(safety, '_restore_copy', lambda *a: (_ for _ in ()).throw(PermissionError(13, 'denied')))
    with cm, pytest.raises(FileProblem, match='old version is safe at') as caught:
        guard.replace_original(temp, stamp, trash=bin_)
    [backup] = list((guard.root / safety.ORIGINALS).glob('*.flac'))
    assert str(backup) in str(caught.value) and backup.read_bytes() == b'old version' and guard.is_own(backup)
    [entry] = guard.changes()                       # the unfinished change is listed, with where things are
    assert entry['step'] == 'started' and entry['backup'] == str(backup)
    assert leftovers(song.parent) == []


def test_cancel_while_the_new_version_is_checked_leaves_no_hidden_file(setup, monkeypatch):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    real = safety.file_sha256

    def cancelling(path, cancel=None):
        if os.path.basename(str(path)).startswith(safety.WORKSPACE_PREFIX) and Path(path).parent == song.parent:
            raise Cancelled()
        return real(path, cancel)

    monkeypatch.setattr(safety, 'file_sha256', cancelling)
    with cm, pytest.raises(Cancelled):
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'old version' and leftovers(song.parent) == [] and bin_.calls == []
    assert not any((guard.root / safety.ORIGINALS).glob('*.flac'))


def test_a_change_just_before_the_swap_is_caught(setup, monkeypatch):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    real = OutputGuard._stage_beside

    def then_someone_saves(self, *args):
        staged = real(self, *args)
        song.write_bytes(b'another save finished first')
        os.utime(song, ns=(stamp.mtime_ns + 10**9, stamp.mtime_ns + 10**9))
        return staged

    monkeypatch.setattr(OutputGuard, '_stage_beside', then_someone_saves)
    with cm, pytest.raises(FileProblem, match='changed by another program'):
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'another save finished first' and bin_.calls == [] and leftovers(song.parent) == []
    assert guard.changes() == [] and not any((guard.root / safety.ORIGINALS).glob('*.flac'))


def test_two_originals_with_one_name_can_share_a_workspace(setup, tmp_path):
    guard, song, _ = setup
    other = tmp_path / 'Other'
    other.mkdir()
    twin = other / 'song.flac'
    twin.write_bytes(b'twin')
    with guard.workspace(safety.TAGGED) as workspace:
        first, _ = guard.copy_original_in(song, workspace)
        second, stamp = guard.copy_original_in(twin, workspace)
    assert (first.name, second.name) == ('song.flac', 'song (1).flac') and stamp.path == safety.resolve(twin)


def test_a_file_that_appears_at_the_name_mid_swap_is_never_replaced(setup, monkeypatch):
    guard, song, bin_ = setup
    cm, temp, stamp = edit(guard, song)
    real = safety._move_into_place

    def sync_client_first(src, dst):        # e.g. OneDrive puts a file there just before the rename
        Path(dst).write_bytes(b'from the sync client')
        return real(src, dst)

    monkeypatch.setattr(safety, '_move_into_place', sync_client_first)
    with cm, pytest.raises(FileProblem, match='Another program put a new file') as caught:
        guard.replace_original(temp, stamp, trash=bin_)
    assert song.read_bytes() == b'from the sync client' and leftovers(song.parent) == []
    [backup] = list((guard.root / safety.ORIGINALS).glob('*.flac'))
    assert backup.read_bytes() == b'old version' and str(backup) in str(caught.value)


def test_move_into_place_never_replaces(tmp_path):
    staged, target = tmp_path / 'staged', tmp_path / 'target'
    staged.write_bytes(b'new')
    target.write_bytes(b'someone else')
    with pytest.raises(FileExistsError):
        safety._move_into_place(staged, target)
    assert target.read_bytes() == b'someone else' and staged.exists()
    target.unlink()
    safety._move_into_place(staged, target)
    assert target.read_bytes() == b'new' and not staged.exists()


def test_an_earlier_unfinished_change_stays_listed_after_a_later_save_of_the_same_file(setup):
    guard, song, bin_ = setup
    guard.root.mkdir(parents=True, exist_ok=True)
    crashed = {'id': 'abc', 'time': '2026-01-01T00:00:00', 'step': 'started', 'path': str(safety.resolve(song))}
    (guard.root / safety.CHANGES_LOG).write_bytes((json.dumps(crashed) + '\n').encode())
    cm, temp, stamp = edit(guard, song)
    with cm:
        guard.replace_original(temp, stamp, trash=bin_)
    assert [e.get('step') for e in guard.changes()] == ['done', 'started']
