"""The gatekeeper for every file the app writes.

Rules enforced here:
  * Nothing is written outside the output folder (``OutputGuard.root``).
  * New files never replace existing ones: a taken name gets " (1)", " (2)" ...
  * A file may only be replaced if the manifest says this app created it.
  * Every created file is recorded in ``.multitool-manifest.json`` with its SHA-256.

Source files are only ever read, with two exceptions the owner asks for file by file (v.8.8.0): "Save to original"
and "Convert next to originals". Those go through ``copy_original_in`` + ``replace_original`` (the edited copy takes the
original's place; the old version goes to the Recycle Bin / Trash, or, if that is not possible, into the output folder's
``Originals backup``) and ``publish_beside`` (a new file in the original's folder, never replacing anything). Both are
written to ``.multitool-changes.jsonl``.

Code that writes files must get its paths from an OutputGuard (``folder``, ``workspace``) and publish results with
``finalize``, ``replace_own``, ``replace_original`` or ``publish_beside``.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import texts
from .errors import Cancelled, FileProblem, MultitoolError, UnsafePath, file_problem

# Standard output subfolders.
DOWNLOADS = 'Downloads'
VIDEOS = 'Videos'
TAGGED = 'Tagged'
CONVERTED = 'Converted'
APPLE = 'Apple Export'
SPOTIFY = 'Spotify Export'
EDITED = 'Edited'
REPORTS = 'Reports'
ARTWORK = 'Artwork'
ALBUMS = 'Albums'
PLAYLISTS = 'Playlists'
DJ_SETS = 'DJ Sets'
ORIGINALS = 'Originals backup'      # old versions of changed originals that could not go to the Recycle Bin
SUBFOLDERS = (DOWNLOADS, VIDEOS, TAGGED, CONVERTED, APPLE, SPOTIFY, EDITED, REPORTS, ARTWORK, ALBUMS, PLAYLISTS, DJ_SETS,
              ORIGINALS)

MANIFEST = '.multitool-manifest.json'
CHANGES_LOG = '.multitool-changes.jsonl'   # every change to a file outside the app's own (one JSON object per line)
LIST_LOCK = '.multitool-manifest.lock'     # held by the copy of the app that is changing the list (always empty)
SWAP_LOCK = '.multitool-swap.lock'         # held by the copy of the app that is putting a new version in place (empty)
SET_ASIDE = '.multitool-manifest.waiting-'      # + a number + .json: entries that could not be added to the list yet
BROKEN_MANIFEST = '.multitool-manifest.broken-{stamp}.json'
WORKSPACE_PREFIX = '.multitool-'
STALE_AFTER = 24 * 3600        # s; a temp folder untouched this long is left over from a crash or force-quit
LIST_TROUBLE = 10             # s; after such a wait was in vain, the next files wait only LIST_WAIT / 10 for this long
LIST_WAIT = 1.5                # s; how long to try again while another program has the app's own list open
SWAP_WAIT = 5                  # s; for another copy of the app that is putting a new version in place (on without it then)
LONG_PREFIX = '\\\\?\\'
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_STAGED_NAME = re.compile(re.escape(WORKSPACE_PREFIX) + '[0-9a-f]{8}')
_RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}


def safe_filename(name: str, fallback: str = 'file') -> str:
    """Make a single valid Windows file name. Valid names are returned unchanged."""
    name = _INVALID.sub('_', str(name)).strip().rstrip('. ')
    if not name or set(name) <= {'.'}:
        name = fallback
    if name.split('.')[0].upper() in _RESERVED:
        name = '_' + name
    if len(name) > 200:
        suffix = Path(name).suffix if len(Path(name).suffix) <= 16 else ''
        name = name[:200 - len(suffix)].rstrip('. ') + suffix
    return name


def resolve(path) -> Path:
    r"""Path.resolve(), always in the normal C:\... form.

    On Windows, resolve() sometimes returns the long-path form \\?\C:\... instead (it happens
    when the folder is busy, e.g. while other files are being written in it). Both name the same
    file, but the second would fail the "inside the output folder" check, so it is turned back.
    """
    resolved = Path(path).resolve()
    text = str(resolved)
    if os.name == 'nt' and text.startswith(LONG_PREFIX):
        text = text[len(LONG_PREFIX):]
        if text[:4].upper() == 'UNC\\':
            text = '\\\\' + text[4:]           # \\?\UNC\server\share -> \\server\share
        resolved = Path(text)
    return resolved


_log = None        # where safety notes go (the window's log); see set_log


def set_log(write) -> None:
    """Send this module's notes (e.g. a damaged manifest was backed up) to ``write(text)``."""
    global _log
    _log = write


def note(text: str) -> None:
    """Write a line to the app's log (nothing on the command line)."""
    if _log is not None:
        try:
            _log(text)
        except RuntimeError:        # the window that showed the log is gone
            pass


def file_sha256(path, cancel=None) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while block := handle.read(1024 * 1024):
            if cancel is not None and cancel.cancelled:
                raise Cancelled()
            digest.update(block)
    return digest.hexdigest()


class ChangedMeanwhile(FileProblem):
    """``replace_own``: the file no longer holds what the new version was made from. Nothing was changed."""


@dataclass(frozen=True)
class OriginalStamp:
    """One of the owner's files exactly as it was copied in for editing."""
    path: Path
    size: int
    mtime_ns: int
    sha256: str


@dataclass(frozen=True)
class Replaced:
    """An original that was changed: where its old version is now."""
    path: Path
    old_version: Path
    in_recycle_bin: bool        # False: the old version is in the output folder's Originals backup


def move_to_trash(path: Path) -> Path | None:
    """Move a file to the Recycle Bin (Mac: the Trash) with Qt. Returns where it is now, or None if that failed or the
    system did not say (the caller checks that the file left its place)."""
    from PySide6.QtCore import QFile        # here, not at the top: start-up and the command line stay Qt-free
    handle = QFile(str(path))
    if not handle.moveToTrash():
        return None
    where = Path(handle.fileName())
    return None if os.path.normcase(str(where)) == os.path.normcase(str(path)) else where


def _restore_copy(backup: Path, target: Path):
    """Copy the backup back to the original's place, never replacing a file that appeared there. All of it or nothing:
    a cut-off song in its place would look fine."""
    OutputGuard._exclusive_copy(backup, target, None)
    try:
        shutil.copystat(backup, target)
    except OSError:
        pass                                # the song is back; only its date is new


def _move_into_place(staged: Path, target: Path):
    """Rename ``staged`` to ``target`` without ever replacing a file there (FileExistsError if one appeared)."""
    if os.name == 'nt':
        try:
            os.rename(staged, target)       # one step, and Windows' rename never replaces an existing file
            return
        except FileExistsError:
            raise
        except OSError:                     # e.g. antivirus is reading the new file: a second name for it still works
            pass
    try:
        os.link(staged, target)             # fails with FileExistsError if the name is taken
    except FileExistsError:
        raise
    except OSError:                         # drives without hard links (FAT, exFAT, some network drives)
        if os.name == 'nt':
            os.rename(staged, target)       # Windows' rename never replaces an existing file
        else:
            if os.path.lexists(target):
                raise FileExistsError(17, 'File exists', str(target))
            os.rename(staged, target)
        return
    try:
        staged.unlink()
    except OSError:                         # the new version is in place; only a hidden leftover stays beside it
        note(f'{target.name} was saved, but a hidden temporary copy could not be removed: {staged}')


def _patiently(action, seconds: float | None = None):
    """``action()``, tried again for a moment while another program (antivirus, backup, sync, a second copy of the
    app) has the file open. A missing file, a taken name and a full drive are not a matter of waiting."""
    deadline = time.monotonic() + (LIST_WAIT if seconds is None else seconds)
    pause = 0.01
    while True:
        try:
            return action()
        except (FileNotFoundError, FileExistsError):
            raise
        except OSError as error:
            if error.errno == errno.ENOSPC or time.monotonic() >= deadline:
                raise
        time.sleep(pause)
        pause = min(pause * 1.5, 0.05)


def _to_disk(handle):
    """Make sure what was written is really on the drive (a power cut could otherwise leave an empty file)."""
    handle.flush()
    try:
        os.fsync(handle.fileno())
    except OSError as error:
        if error.errno not in (errno.EINVAL, errno.ENOTSUP, errno.ENOSYS):      # some network drives cannot do it
            raise


def _file_to_disk(path: Path):
    """The same for a finished file of the app's own, before it takes a name that counts: the drive may write the name
    first, and after a power cut the file would be there and empty (v.8.10.0)."""
    mode = os.stat(path).st_mode
    read_only = not mode & stat.S_IWRITE            # copied from a read-only song
    if read_only:
        os.chmod(path, mode | stat.S_IWRITE)
    try:
        with _patiently(lambda: open(path, 'r+b')) as handle:
            _to_disk(handle)
    finally:
        if read_only:
            os.chmod(path, mode)


def _json(data, **options) -> bytes:
    try:
        return json.dumps(data, ensure_ascii=False, **options).encode('utf-8')
    except UnicodeEncodeError:              # a Windows file name with half a character in it
        return json.dumps(data, **options).encode('ascii')


def _lock_file(handle: int) -> bool:
    """Lock an open file against other copies of the app (BlockingIOError or PermissionError: one of them has it). The
    system drops the lock when a program ends, however it ends. False: this drive has no locks."""
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        if error.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK):
            raise
        return False
    return True


def _unlock_file(handle: int):
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_UN)
    except OSError:
        pass                                # closing the file, which follows, drops the lock too


@contextmanager
def _plain_errors():
    """Expected disk and permission errors as the plain-language FileProblem; anything else as it is."""
    try:
        yield
    except OSError as error:
        raise file_problem(error) or error


def _remove_staged(staged: Path):
    """Remove the app's own hidden file beside an original; if that fails, say so without hiding the real problem."""
    try:
        staged.unlink(missing_ok=True)
    except OSError as error:
        note(f'A hidden temporary copy could not be removed ({error}): {staged}')


def _is_another(where, stamp: OriginalStamp) -> bool:
    """True if the file in the Recycle Bin is certainly not the version that was loaded. (Where the system does not say
    where it is, or it cannot be read, as in the Mac's Trash: not certain.)"""
    if where is None:
        return False
    try:
        info = os.stat(where)
        return (info.st_size, info.st_mtime_ns) != (stamp.size, stamp.mtime_ns) and file_sha256(where) != stamp.sha256
    except OSError:
        return False


def _holds(where, sha: str) -> bool:
    """True if ``where`` is a file with exactly this SHA-256."""
    try:
        return where is not None and Path(where).is_file() and file_sha256(where) == sha
    except OSError:
        return False


class OutputGuard:
    def __init__(self, root):
        self.root = resolve(Path(root).expanduser())
        self._lock = threading.RLock()
        self._cache: tuple[tuple, dict] | None = None   # (manifest file stamp, its contents)
        self._unsaved_damage = False    # a damaged manifest could not be backed up: never overwrite it
        self._pending: dict[str, dict | None] = {}      # list changes that could not be saved yet (None: file gone)
        self._looked_aside = False      # entries set aside by an earlier run were looked for
        self._no_wait_until = 0.0       # waiting for the list was in vain: short waits until this moment
        self._swap_lock = threading.Lock()  # one original at a time between "to the Recycle Bin" and "new in place"

    # ----- path checks -----
    def contains(self, path) -> bool:
        try:
            resolved = resolve(path)
        except OSError:
            return False
        return resolved != self.root and resolved.is_relative_to(self.root)

    def check(self, path) -> Path:
        resolved = resolve(path)
        if resolved == self.root or not resolved.is_relative_to(self.root):
            raise UnsafePath(f'Refusing to write outside the output folder: {resolved}')
        return resolved

    def folder(self, *parts: str) -> Path:
        """A folder inside the output root (created if needed). Each part is one folder name."""
        clean = []
        for part in parts:
            name = safe_filename(part, 'Untitled')
            if name in {'.', '..'}:
                raise UnsafePath(f'Invalid folder name: {part!r}')
            clean.append(name)
        path = self.root.joinpath(*clean)
        if clean:
            path = self.check(path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def free_name(self, parent: Path, name: str) -> str:
        """``name`` (made a valid folder name), or "name (1)", "name (2)"… if a folder or file has it."""
        name = safe_filename(name, 'Untitled')
        number = 0
        while (parent / (f'{name} ({number})' if number else name)).exists():
            number += 1
        return f'{name} ({number})' if number else name

    def new_folder(self, *parts: str) -> Path:
        """A brand-new, empty folder: the last part gets " (1)", " (2)"… if that name is taken.
        Nothing already there is ever reused or changed."""
        parent = self.folder(*parts[:-1])
        name = safe_filename(parts[-1], 'Untitled')
        if name in {'.', '..'}:
            raise UnsafePath(f'Invalid folder name: {parts[-1]!r}')
        number = 0
        while True:
            path = self.check(parent / (f'{name} ({number})' if number else name))
            try:
                path.mkdir()
                return path
            except FileExistsError:
                number += 1

    @contextmanager
    def workspace(self, *parts: str):
        """A temporary folder inside an output folder, deleted afterwards (even on failure). A file in it that another
        program (antivirus, say) still has open is no reason to call the work failed: ``sweep_workspaces`` removes what
        is left of the folder later."""
        folder = self.folder(*parts)
        with tempfile.TemporaryDirectory(prefix=WORKSPACE_PREFIX, dir=folder, ignore_cleanup_errors=True) as temp:
            key = os.path.normcase(str(resolve(temp)))
            with _busy_lock:
                _busy_workspaces.add(key)        # the clean-up sweep never touches it
            try:
                yield Path(temp)
            finally:
                with _busy_lock:
                    _busy_workspaces.discard(key)

    def sweep_workspaces(self, *, max_age: float = STALE_AFTER, now: float | None = None) -> list[Path]:
        """Delete temporary folders left behind by a crash or force-quit. Returns the folders deleted.

        Only folders named ``.multitool-*`` directly inside the standard output subfolders are
        considered, and only if no job of this app is using them and nothing in them changed in the
        last ``max_age`` seconds (another copy of the app may still be working in a newer one). Hidden files that
        old, left beside an original by an interrupted "Save to original", go too (``_tidy_unfinished``).
        """
        now = time.time() if now is None else now
        removed = []
        self._tidy_unfinished(max_age, now)
        for path in self.root.glob(MANIFEST + '*.tmp'):     # a list being saved when the app was ended: never used
            try:
                if now - path.stat().st_mtime >= max_age:
                    path.unlink()
            except OSError:
                continue
        for sub in SUBFOLDERS:
            try:
                candidates = list(os.scandir(self.root / sub))
            except OSError:
                continue
            for entry in candidates:
                if not entry.name.startswith(WORKSPACE_PREFIX) or not entry.is_dir(follow_symlinks=False):
                    continue
                path = self.check(entry.path)
                with _busy_lock:
                    if os.path.normcase(str(path)) in _busy_workspaces:
                        continue
                try:
                    if now - _newest_change(path) < max_age:
                        continue
                except OSError:          # gone or unreadable meanwhile: leave it alone
                    continue
                shutil.rmtree(path, ignore_errors=True)
                if not path.exists():
                    removed.append(path)
        return removed

    # ----- publishing files -----
    def finalize(self, temp, folder, filename: str, *, source=None, kind: str = '', cancel=None) -> Path:
        """Publish a finished temp file under ``filename`` without replacing anything."""
        temp = self.check(temp)
        folder = self.check(folder)
        self._refuse_damaged_list()
        sha = file_sha256(temp, cancel)
        target = self._publish_unique(temp, folder, filename, cancel)
        self._remember(target, sha, source=source, kind=kind)       # the file is there: from here on nothing fails
        return target

    def _publish_unique(self, temp: Path, folder: Path, filename: str, cancel) -> Path:
        """Put a copy (or hard link) of ``temp`` in ``folder`` as ``filename``, or "name (1).ext"… if taken."""
        try:
            _file_to_disk(temp)
        except OSError as error:            # another program reads it: no reason not to save it
            if error.errno == errno.ENOSPC:
                raise
        filename = safe_filename(filename)
        stem, suffix = Path(filename).stem, Path(filename).suffix
        number = 0
        while True:
            target = folder / (f'{stem} ({number}){suffix}' if number else filename)
            try:
                os.link(temp, target)
                break
            except FileExistsError:
                number += 1
            except OSError:
                # Volumes without hard links: exclusive create still never clobbers.
                try:
                    self._exclusive_copy(temp, target, cancel)
                    break
                except FileExistsError:
                    number += 1
        return target

    @staticmethod
    def _exclusive_copy(temp: Path, target: Path, cancel):
        with open(temp, 'rb') as origin, open(target, 'xb') as out:
            try:
                while block := origin.read(1024 * 1024):
                    if cancel is not None and cancel.cancelled:
                        raise Cancelled()
                    out.write(block)
                _to_disk(out)               # a full drive can show only now
            except BaseException:
                try:
                    out.close()             # on a full drive this fails too, and still closes the file
                except OSError:
                    pass
                target.unlink(missing_ok=True)
                raise

    def replace_own(self, temp, target, *, loaded: str | None = None, source=None, kind: str = '') -> Path:
        """Replace a file this app created earlier (never anything else), and only while it holds exactly what the app
        put there: checked right before, because its old contents are gone afterwards. ``loaded``: the SHA-256 of the
        contents ``temp`` was made from (``OriginalStamp.sha256``); a second copy of the app may have changed file and
        list since."""
        temp = self.check(temp)
        target = self.check(target)
        if not self.is_own(target):
            raise UnsafePath(f'Refusing to replace a file this app did not create: {target}')
        self._refuse_damaged_list()
        sha = file_sha256(temp)
        with _plain_errors():
            _file_to_disk(temp)
            with self._swap_turn():
                before = os.stat(target)
                with self._lock:
                    recorded = (self._load().get(self._key(target)) or {}).get('sha256')
                now, after = file_sha256(target), os.stat(target)
                if now != recorded or now != (loaded or recorded) \
                        or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise ChangedMeanwhile(texts.ORIGINAL_CHANGED.format(name=target.name))
                os.replace(temp, target)
        self._remember(target, sha, source=source, kind=kind)       # replaced: from here on nothing fails
        return target

    def rename_own(self, path, filename: str, *, source=None, kind: str = '') -> Path:
        """Give a file this app created a new name in the same folder (never replacing anything). If another program has
        it open, it keeps the old name (as well): said in the log, not a failure."""
        path = self.check(path)
        if not self.is_own(path):
            raise UnsafePath(f'Refusing to rename a file this app did not create: {path}')
        name = safe_filename(filename)
        if name == path.name:
            return path
        renamed = path.with_name(name)
        if name.casefold() == path.name.casefold() and os.path.lexists(renamed) \
                and os.path.samestat(os.lstat(renamed), os.lstat(path)):
            try:                            # only the capitals differ: the name is "taken" by the file itself
                os.rename(path, renamed)
            except OSError as error:
                note(f'{path.name} could not be renamed to {name} ({error}).')
                return path
            self.record(renamed, source=source, kind=kind)
            return renamed
        target = self.finalize(path, path.parent, filename, source=source, kind=kind)
        try:
            if not os.path.samefile(path, target) and file_sha256(path) != file_sha256(target):
                note(f'{path.name} was changed while it was renamed: both {target.name} and {path.name} stay.')
                return target
            path.unlink()
        except OSError as error:
            note(f'{target.name} was made, but its old name {path.name} could not be removed ({error}).')
            return target
        self._change_list({self._key(path): None})
        return target

    def copy_in(self, source, workspace: Path, cancel=None) -> Path:
        """Copy a source file into a workspace (reading the source only)."""
        workspace = self.check(workspace)
        target = workspace / safe_filename(Path(source).name)
        with open(source, 'rb') as origin, open(target, 'xb') as out:
            while block := origin.read(1024 * 1024):
                if cancel is not None and cancel.cancelled:
                    raise Cancelled()
                out.write(block)
        shutil.copystat(source, target, follow_symlinks=True)
        return target


    # ----- the owner's own files ("Save to original", "Convert next to originals", v.8.8.0) -----
    def _check_original(self, path) -> Path:
        """The original as a resolved path, if it may be changed: a file that exists, and not one of the app's own
        bookkeeping files or temporary folders."""
        try:
            resolved = resolve(path)
        except OSError:
            resolved = Path(path)
        if not resolved.is_file():
            raise FileProblem(texts.ORIGINAL_GONE.format(name=resolved.name))
        if resolved.parent == self.root and resolved.name.startswith(WORKSPACE_PREFIX):     # its lists and their lock
            raise UnsafePath(f"Refusing to change the app's own list: {resolved}")
        if any(parent.name.startswith(WORKSPACE_PREFIX) for parent in resolved.parents):
            raise UnsafePath(f"Refusing to change a file in the app's temporary folder: {resolved}")
        return resolved

    def copy_original_in(self, source, workspace: Path, cancel=None) -> tuple[Path, OriginalStamp]:
        """Copy one of the owner's files into a workspace to be edited, and remember exactly what it was (size, time,
        SHA-256), so ``replace_original`` can refuse if anything changed it meanwhile. Reads the source only."""
        workspace = self.check(workspace)
        source = self._check_original(source)
        with _plain_errors():
            before = os.stat(source)
            name = safe_filename(source.name)
            stem, suffix, number = Path(name).stem, Path(name).suffix, 0
            while (target := workspace / (f'{stem} ({number}){suffix}' if number else name)).exists():
                number += 1                 # two originals with one name in the same workspace
            digest = hashlib.sha256()
            with open(source, 'rb') as origin, open(target, 'xb') as out:
                while block := origin.read(1024 * 1024):
                    if cancel is not None and cancel.cancelled:
                        raise Cancelled()
                    digest.update(block)
                    out.write(block)
            shutil.copystat(source, target, follow_symlinks=True)
            after = os.stat(source)
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise FileProblem(texts.ORIGINAL_CHANGED.format(name=source.name))
        return target, OriginalStamp(source, after.st_size, after.st_mtime_ns, digest.hexdigest())

    def stamp_original(self, source, cancel=None) -> OriginalStamp:
        """Remember exactly what one of the owner's files is now (size, time, SHA-256) without copying it: for work
        that reads the file itself (Convert), so ``replace_original`` can refuse if it changed meanwhile."""
        source = self._check_original(source)
        with _plain_errors():
            before = os.stat(source)
            sha = file_sha256(source, cancel)
            after = os.stat(source)
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise FileProblem(texts.ORIGINAL_CHANGED.format(name=source.name))
        return OriginalStamp(source, after.st_size, after.st_mtime_ns, sha)

    def replace_original(self, temp, stamp: OriginalStamp, *, kind: str = '', cancel=None, trash=None) -> Replaced:
        """Put the finished ``temp`` in place of the owner's file ``stamp.path`` (the owner asked for it: "Save to
        original" and the like). The old version is never lost:

        0. the hidden file of step 2 is noted in the change log first, so one left by a crash is found and removed later
           (``sweep_workspaces``);
        1. refused if the original changed since ``copy_original_in`` (size, time or SHA-256) or is read-only; looked at
           again as the very last thing before 3, and once more in the Recycle Bin: a version nobody checked is put back;
        2. a backup copy of the original is published in ``Originals backup`` (a normal, listed file: a crash or a
           failure from here on leaves it there), and the new version is written next to the original under a
           hidden name (same drive, so the last step is one rename) and checked. Both are flushed to the drive, and what
           is about to happen is in the change log, before the original is touched;
        3. the original goes to the Recycle Bin / Trash. If the system refuses (file in use, no Recycle Bin), the
           hidden file and the backup are removed and the original stays as it was;
        4. the new version is renamed into the original's place: nothing else is done between 3 and 4, the only moment the
           song has no file in its folder (a crash there: ``changes()`` shows it, with where both versions are). If that fails, the old version is put back,
           and if even that fails, the new version stays too, so ``lost_originals`` tells the owner at every start;
        5. only when the old version is found in the Recycle Bin, byte for byte, is the backup copy removed.

        ``trash``: moves a file to the Recycle Bin and returns where it is now (or None); tests pass a stand-in."""
        temp = self.check(temp)
        original = self._check_original(stamp.path)
        trash = trash or move_to_trash
        with _plain_errors():
            self._still_as_loaded(original, stamp)
            if not os.access(original, os.W_OK) or not os.access(original.parent, os.W_OK):
                raise FileProblem(texts.ORIGINAL_READ_ONLY.format(name=original.name))
            new_sha = file_sha256(temp, cancel)
            backup = self._publish_backup(original, stamp, cancel)
            staged, started, touched, change_id = None, False, False, os.urandom(6).hex()
            put_back = False
            try:
                staged = self._stage_beside(temp, original, new_sha, cancel, change_id)
                if cancel is not None and cancel.cancelled:
                    raise Cancelled()
                with self._swap_turn():
                    if cancel is not None and cancel.cancelled:     # cancelled while another song had its turn
                        raise Cancelled()
                    self._log_change({'id': change_id, 'kind': kind, 'step': 'started', 'path': str(original),
                                      'backup': str(backup), 'new_version': str(staged),
                                      'sha256_before': stamp.sha256, 'sha256_after': new_sha})
                    started = True
                    self._still_as_loaded(original, stamp)      # after the log, which may have had to wait
                    touched = True
                    try:
                        where = trash(original)
                    except Exception:           # the stand-in or Qt failed: same as a refusal
                        where = None
                    if original.exists():
                        raise FileProblem(texts.NOT_TRASHED.format(name=original.name))
                    if _is_another(where, stamp):       # saved by another program after the last look
                        try:
                            _move_into_place(Path(where), original)
                        except OSError as error:
                            raise FileProblem(texts.OLD_VERSION_AT.format(name=original.name, where=where)) from error
                        put_back = True
                        raise FileProblem(texts.ORIGINAL_CHANGED.format(name=original.name))
                    try:
                        _move_into_place(staged, original)
                    except FileExistsError as error:  # something else took the name meanwhile: never replace it
                        raise FileProblem(texts.TAKEN_MEANWHILE.format(name=original.name, where=backup)) from error
                    except OSError as error:
                        self._put_back(original, where, backup, stamp)
                        raise FileProblem(texts.SWAP_FAILED.format(name=original.name, reason=error)) from error
                    staged = None
            except BaseException:
                if staged is not None and (not touched or os.path.lexists(original)):
                    _remove_staged(staged)
                if not touched or put_back or _holds(original, stamp.sha256):    # the original as it was: no backup needed
                    self._drop_backup(backup)
                    if started:
                        self._note_change({'id': change_id, 'kind': kind, 'step': 'undone', 'path': str(original)})
                raise
            in_bin = _holds(where, stamp.sha256)
            if in_bin:
                self._drop_backup(backup)
            old_version = where if in_bin else backup
        self._note_change({'id': change_id, 'kind': kind, 'step': 'done', 'path': str(original),
                           'sha256_before': stamp.sha256, 'sha256_after': new_sha, 'old_version': str(old_version),
                           'in_recycle_bin': in_bin})
        return Replaced(original, old_version, in_bin)

    @staticmethod
    def _still_as_loaded(original: Path, stamp: OriginalStamp):
        try:
            now = os.stat(original)
        except FileNotFoundError as error:
            raise FileProblem(texts.ORIGINAL_GONE.format(name=original.name)) from error
        if (now.st_size, now.st_mtime_ns) != (stamp.size, stamp.mtime_ns):
            raise FileProblem(texts.ORIGINAL_CHANGED.format(name=original.name))

    def _publish_backup(self, original: Path, stamp: OriginalStamp, cancel) -> Path:
        """A copy of the original in ``Originals backup``, checked against the stamp (a mismatch: the file changed)."""
        with self.workspace(ORIGINALS) as workspace:
            copy = workspace / safe_filename(original.name)
            self._exclusive_copy(original, copy, cancel)
            if file_sha256(copy, cancel) != stamp.sha256:
                raise FileProblem(texts.ORIGINAL_CHANGED.format(name=original.name))
            return self.finalize(copy, self.folder(ORIGINALS), original.name, source=original, kind='original-backup',
                                 cancel=cancel)

    def delete_own(self, path):
        """Delete a file this app has just made, because the work it belongs to failed. Never another one."""
        self._forget_own(path)

    def _forget_own(self, path: Path):
        """Delete a file this app made (here: a backup no longer needed) and its manifest line."""
        path = self.check(path)
        if not self.is_own(path):
            return
        path.unlink(missing_ok=True)
        self._change_list({self._key(path): None})

    def _drop_backup(self, backup: Path):
        """Remove a backup copy that is no longer needed. If that fails, it stays (and stays listed): one copy too many
        is never a reason to call a finished save failed, or to hide what really went wrong."""
        try:
            self._forget_own(backup)
        except (OSError, MultitoolError) as error:
            note(f'The backup copy {backup} is no longer needed but could not be removed ({error}).')

    def _stage_beside(self, temp: Path, original: Path, sha: str, cancel, change_id: str) -> Path:
        """The new version, written next to the original under a hidden name and checked byte for byte."""
        for _ in range(100):
            staged = original.parent / f'{WORKSPACE_PREFIX}{os.urandom(4).hex()}{original.suffix}'
            if os.path.lexists(staged):
                continue
            self._log_change({'id': change_id, 'step': 'staging', 'path': str(original), 'new_version': str(staged)})
            try:
                self._exclusive_copy(temp, staged, cancel)
                break
            except FileExistsError:
                continue
        else:
            raise FileProblem(texts.ORIGINAL_READ_ONLY.format(name=original.name))
        try:
            try:
                shutil.copymode(original, staged)
            except OSError:
                pass                        # the permissions stay the folder's default
            if file_sha256(staged, cancel) != sha:
                raise FileProblem(texts.SWAP_FAILED.format(name=original.name, reason='the copy did not match'))
        except BaseException:
            _remove_staged(staged)
            raise
        return staged

    @staticmethod
    def _put_back(original: Path, where, backup: Path, stamp: OriginalStamp):
        """After a failed swap: the old version back in its place (from the Recycle Bin, or from the backup copy).
        If even that fails, say where the old version is (the backup copy stays)."""
        if original.exists():
            if _holds(original, stamp.sha256):
                return
            raise FileProblem(texts.OLD_VERSION_AT.format(name=original.name, where=backup))
        if _holds(where, stamp.sha256):
            try:
                _move_into_place(Path(where), original)
                return
            except OSError:
                pass
        try:
            _restore_copy(backup, original)
        except OSError as error:
            raise FileProblem(texts.OLD_VERSION_AT.format(name=original.name, where=backup)) from error

    def publish_beside(self, temp, original, filename: str, *, kind: str = '', cancel=None) -> Path:
        """A new file (a conversion, say) in the same folder as the owner's file ``original``: "name.ext", or
        "name (1).ext"… when taken. Nothing there is ever replaced."""
        temp = self.check(temp)
        original = self._check_original(original)
        if self.contains(original):
            self._refuse_damaged_list()
        with _plain_errors():
            sha = file_sha256(temp, cancel)
            target = self._publish_unique(temp, original.parent, filename, cancel)
        # The file is in its place: from here on nothing fails and Cancel comes too late.
        if self.contains(target):           # the original lives inside the output folder: list it as the app's
            self._remember(target, sha, source=original, kind=kind)
        self._note_change({'kind': kind, 'path': str(target), 'source': str(original), 'sha256_after': sha})
        return target

    def _tidy_unfinished(self, max_age: float, now: float):
        """Replacements the app was ended in the middle of (crash, power cut): remove its hidden file beside the original
        and close the change. Only where the original is in its place, holding the old or the new version; if it is
        missing or something else, nothing is touched (``changes()`` keeps showing it)."""
        ends = {}
        for entry in self._change_lines():
            if isinstance(entry.get('id'), str):
                ends[entry['id']] = entry   # the last line of each change
        for change_id, entry in ends.items():
            step = entry.get('step')
            if step not in ('staging', 'started'):
                continue
            try:
                original, staged = Path(entry['path']), Path(entry['new_version'])
                if now - datetime.fromisoformat(entry['time']).timestamp() < max_age:
                    continue
            except (KeyError, TypeError, ValueError, OverflowError, OSError):     # OSError: a date Windows cannot use
                continue
            if staged.parent != original.parent or not _STAGED_NAME.fullmatch(staged.stem):
                continue
            if step == 'staging':           # the original was not touched yet
                if staged.is_file() and original.is_file():
                    _remove_staged(staged)
                continue
            before, after = entry.get('sha256_before'), entry.get('sha256_after')
            if not before or not after or (staged.exists() and not _holds(staged, after)):
                continue
            finished = _holds(original, after)
            if not finished and not _holds(original, before):
                continue
            _remove_staged(staged)
            if staged.exists():
                continue                    # in use: next time
            line = {'id': change_id, 'kind': entry.get('kind', ''), 'step': 'undone', 'path': str(original)}
            if finished:
                backup = str(entry.get('backup') or '')
                kept = bool(backup) and Path(backup).is_file()
                line.update(step='done', sha256_before=before, sha256_after=after, in_recycle_bin=not kept,
                            old_version=backup if kept else '')
            self._note_change(line)

    def _log_change(self, entry: dict):
        """Add a line to the change log. OSError if it cannot be written."""
        line = _json({'time': datetime.now().isoformat(timespec='seconds'), **entry}) + b'\n'
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            with self._between_copies(LIST_WAIT, needed=False):
                with _patiently(lambda: open(self.root / CHANGES_LOG, 'a+b')) as log:
                    if log.seek(0, os.SEEK_END):
                        log.seek(-1, os.SEEK_END)
                        if log.read(1) != b'\n':        # the last line was cut off: it must not spoil this one
                            line = b'\n' + line
                    log.write(line)
                    _to_disk(log)

    def _note_change(self, entry: dict):
        """The same once the file itself is in its place: a change log that cannot be written is only said in the log."""
        try:
            self._log_change(entry)
        except OSError as error:
            note(f'{Path(entry["path"]).name} is in its place, but the list of changes could not be written: {error}')

    def _change_lines(self) -> list[dict]:
        """Every line of the change log, oldest first (lines that cannot be read are skipped)."""
        try:
            lines = _patiently(lambda: (self.root / CHANGES_LOG).read_text('utf-8', 'replace')).split('\n')
        except OSError:
            return []
        found = []
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                found.append(entry)
        return found

    def lost_originals(self) -> list[dict]:
        """The owner's files that a stopped app left without a file in their place (v.8.10.0): a "started" line, nothing
        about that file finished since, the file missing, and its new version still under the hidden name beside it. (With
        the new version gone from there it was moved into place, and the owner moved the file later.) Files on a drive
        that is not connected are left out: nothing can be said about them. Only reads."""
        started = {}
        for entry in self._change_lines():
            path = entry.get('path')
            if not isinstance(path, str):
                continue
            if entry.get('step') == 'started' and isinstance(entry.get('new_version'), str):
                started[path] = entry
            elif entry.get('step') in ('done', 'undone'):
                started.pop(path, None)
        return [entry for path, entry in started.items()
                if os.path.isdir(os.path.dirname(path)) and not os.path.lexists(path)
                and os.path.isfile(entry['new_version'])]

    def changes(self) -> list[dict]:
        """Every change to the owner's files, newest first. A replacement
        shows once, as its "done" line (an "undone" one, when it was refused or put back, shows nothing); a "started"
        line without either (the app stopped halfway) shows too: it says
        where the backup and the new version are."""
        found = [entry for entry in self._change_lines() if entry.get('step') != 'staging']

        def same(a, b):                     # one change: same id (lines from before ids: same file)
            return a.get('id') == b.get('id') if a.get('id') or b.get('id') else a.get('path') == b.get('path')

        finished = [i for i, e in enumerate(found) if e.get('step') in ('done', 'undone')]
        shown = [e for i, e in enumerate(found)
                 if e.get('step') not in ('started', 'undone')
                 or (e.get('step') == 'started' and not any(j > i and same(found[j], e) for j in finished))]
        return sorted(shown, key=lambda e: str(e.get('time', '')), reverse=True)

    # ----- manifest -----
    def _key(self, path: Path) -> str:
        return os.path.normcase(str(path.relative_to(self.root)))

    def _stamp(self) -> tuple | None:
        """Which version of the list is on disk (None: there is none yet). Every save makes a new file, so the file's
        own number tells two versions of the same size and moment apart."""
        try:
            info = (self.root / MANIFEST).stat()
        except FileNotFoundError:
            return None
        return info.st_mtime_ns, info.st_size, info.st_ino

    def _load(self, wait: float | None = None) -> dict:
        """The manifest (a copy the caller may change). Call with the lock held.

        It is re-read only when the file changed on disk (e.g. another copy of the app wrote
        it), instead of being parsed again for every file a batch checks or records.

        Only a list that does not exist counts as empty. One that cannot be read (locked, a drive hiccup) is tried
        again for ``wait`` seconds and is then a FileProblem: taken for empty, the next save would wipe it.
        """
        def read():
            stamp = self._stamp()
            if stamp is None or (self._cache is not None and self._cache[0] == stamp):
                return stamp, None
            return stamp, (self.root / MANIFEST).read_text('utf-8')

        try:
            stamp, text = _patiently(read, self._list_wait() if wait is None else wait)
        except FileNotFoundError:           # removed between the two steps
            stamp, text = None, None
        except ValueError:                  # not text
            stamp, text = self._stamp(), ''
        except OSError as error:
            if wait is None:
                self._no_wait_until = time.monotonic() + LIST_TROUBLE
            raise file_problem(error) or error
        if stamp is None:
            self._cache, self._unsaved_damage = None, False
            data = {}
        elif text is None:
            data = self._cache[1]
        else:
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if isinstance(data, dict):
                self._unsaved_damage = False
            else:
                data = {}
                self._back_up_damaged()
            self._cache = (stamp, data)
        if not self._looked_aside:
            self._looked_aside = True
            self._read_set_aside()
        data = dict(data)
        for key, entry in self._pending.items():    # changes that could not be saved yet
            if entry is None:
                self._take_off(data, key)
            elif str((data.get(key) or {}).get('time', '')) <= str(entry.get('time', '')):
                data[key] = entry                   # not if the list has a newer one meanwhile (another copy's)
        return data

    def _back_up_damaged(self):
        """Keep a copy of a damaged manifest before a new one replaces it. Call with the lock held."""
        stamp = datetime.now().strftime('%Y-%m-%d %H-%M-%S')
        number = 0
        while True:
            name = BROKEN_MANIFEST.format(stamp=stamp + (f' ({number})' if number else ''))
            try:
                with open(self.root / MANIFEST, 'rb') as origin, open(self.root / name, 'xb') as out:
                    shutil.copyfileobj(origin, out)
                break
            except FileExistsError:
                number += 1
            except OSError as error:
                self._unsaved_damage = True
                note(f'The list of files the app created ({MANIFEST} in the output folder) is damaged, and a '
                     f'backup copy could not be made ({error}). The app will not change the list until '
                     'the problem is fixed.')
                return
        self._unsaved_damage = False
        note(f'The list of files the app created ({MANIFEST} in the output folder) was damaged and could '
             f'not be read. A copy was kept as {name}, and a new list is started. Files made before are no '
             'longer marked as made by the app, so saving tags on them makes a new copy in Tagged.')

    @contextmanager
    def _swap_turn(self):
        """One file at a time gets a new version in its place, also when two copies of the app are open."""
        with self._swap_lock, self._between_copies(SWAP_WAIT, needed=False, lock=SWAP_LOCK):
            yield

    def _list_wait(self) -> float:
        return LIST_WAIT if time.monotonic() >= self._no_wait_until else LIST_WAIT / 10

    @contextmanager
    def _between_copies(self, wait: float, needed: bool = True, lock: str = LIST_LOCK):
        """One copy of the app at a time changes the lists. After ``wait`` seconds in vain: OSError, or on without the
        lock if it is not ``needed``. A drive without locks: on without it (``_write_list`` still checks)."""
        handle, locked = None, False
        try:
            try:
                deadline = time.monotonic() + wait
                handle = _patiently(lambda: os.open(self.root / lock, os.O_RDWR | os.O_CREAT, 0o666), wait)
                locked = _patiently(lambda: _lock_file(handle), deadline - time.monotonic())
            except OSError:
                if needed:
                    raise
            yield
        finally:
            if handle is not None:
                if locked:
                    _unlock_file(handle)
                os.close(handle)

    def _refuse_damaged_list(self):
        """Before a file is published: a damaged list that could not be backed up has to be looked at first."""
        with self._lock:
            try:
                self._load(wait=0)
            except (OSError, MultitoolError):
                return                      # only locked: the entry is added later
            self._check_damage()

    def _check_damage(self):
        if self._unsaved_damage:
            raise MultitoolError(f'The list of files the app created ({MANIFEST} in the output folder) is '
                                 'damaged and could not be backed up, so it was not changed. Move that file '
                                 'somewhere safe, then try again.')

    def _change_list(self, changes: dict):
        """Put entries on the list ({key: entry}) and take files that are gone off it ({key: None}).

        The files themselves are finished by now, so this never fails and never waits long: a change that cannot be saved
        (list locked, drive full) counts from now on all the same, is written to a small file of its own beside the list
        (for the case the app is closed) and goes into the list with the next save, by this copy of the app or another.
        """
        with self._lock:
            trouble = time.monotonic() < self._no_wait_until
            try:
                self._save_list(changes, self._list_wait())
                return
            except (OSError, MultitoolError) as error:
                problem = error
            self._pending.update(changes)
            self._no_wait_until = time.monotonic() + LIST_TROUBLE
            try:
                with open(self.root / f'{SET_ASIDE}{os.urandom(6).hex()}.json', 'xb') as out:
                    out.write(_json(changes))
                    _to_disk(out)
            except OSError:
                pass                        # it is still remembered until the app is closed
            if not trouble:
                note(f'The list of files the app created ({MANIFEST} in the output folder) could not be changed just '
                     f'now ({problem}). The files are fine and will be added to it later.')

    def _save_list(self, changes: dict, wait: float):
        """The list as it is on disk now, with everything set aside and ``changes``, saved. Call with the lock held."""
        deadline = time.monotonic() + wait
        self.root.mkdir(parents=True, exist_ok=True)
        with self._between_copies(wait):
            set_aside = self._read_set_aside()
            saved = False
            while not saved:
                data = self._load(deadline - time.monotonic())
                self._check_damage()
                before = self._cache[0] if self._cache is not None else None
                for key, entry in changes.items():
                    if entry is None:
                        self._take_off(data, key)
                    else:
                        data[key] = entry
                saved = self._write_list(data, before, deadline - time.monotonic())
                if not saved and time.monotonic() > deadline:
                    raise BlockingIOError(errno.EAGAIN, 'another program keeps changing it', MANIFEST)
            self._pending.clear()
            self._no_wait_until = 0.0
            for path in set_aside:          # in the list now; one that stays is only read once more
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass

    def _write_list(self, data: dict, before: tuple | None, wait: float) -> bool:
        """Replace the list in one step, so it is always whole. False if it is no longer the version ``before`` (an
        older copy of the app, which knows no lock, saved meanwhile): nothing is changed then."""
        temp = self.root / f'{MANIFEST}.{os.urandom(4).hex()}.tmp'

        def swap():
            if self._stamp() != before:
                return False
            os.replace(temp, self.root / MANIFEST)
            return True

        try:
            with open(temp, 'xb') as out:
                out.write(_json(data, indent=1))
                _to_disk(out)
            if not _patiently(swap, wait):
                return False
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
        self._cache = None                  # read again if its stamp cannot be had now
        try:
            stamp = self._stamp()
        except OSError:
            return True
        self._cache = (stamp, data) if stamp is not None else None
        return True

    def _read_set_aside(self) -> list[Path]:
        """Take in list changes set aside by this or another copy of the app. Returns the files read."""
        found = []
        try:
            names = [name for name in os.listdir(self.root) if name.startswith(SET_ASIDE)]
        except OSError:
            return found
        for name in names:
            try:
                changes = json.loads((self.root / name).read_text('utf-8'))
            except (OSError, ValueError):   # in use, being written or cut off: left for the next time
                continue
            if not isinstance(changes, dict):
                continue
            for key, entry in changes.items():
                mine = self._pending.get(key)
                if entry is None:
                    self._pending.setdefault(key, None)
                elif isinstance(entry, dict) and (mine is None or str(mine.get('time')) < str(entry.get('time'))):
                    self._pending[key] = entry
            found.append(self.root / name)
        return found

    def _take_off(self, data: dict, key: str):
        """Take a file off the list, unless there is one (an old note that it is gone may be read again later)."""
        if key in data and not os.path.lexists(self.root / key):
            del data[key]

    def record(self, path, *, source=None, kind: str = ''):
        """Note that this app created ``path`` (also used for files yt-dlp wrote for us)."""
        path = self.check(path)
        self._remember(path, _patiently(lambda: file_sha256(path)), source=source, kind=kind)

    def _remember(self, path: Path, sha: str, *, source, kind: str):
        self._change_list({self._key(path): {
            'path': str(path.relative_to(self.root)),
            'sha256': sha,
            'source': str(source) if source else None,
            'kind': kind,
            'time': datetime.now().isoformat(timespec='seconds'),
        }})

    def recorded_sources(self, folder) -> list[Path]:
        """The sources of the files this app made inside ``folder`` (at any depth), as the list has them (``entries``)."""
        inside = self._key(self.check(folder)) + os.sep
        return [Path(entry['source']) for entry in self.entries()
                if entry.get('source') and os.path.normcase(str(entry.get('path', ''))).startswith(inside)]

    def unchanged_since_recorded(self, path, cancel=None) -> bool:
        """True if the file is still exactly as the app recorded it (same SHA-256 as in the manifest)."""
        resolved = self.check(path)
        with self._lock:
            entry = self._load().get(self._key(resolved))
        recorded = (entry or {}).get('sha256')
        return bool(recorded) and file_sha256(resolved, cancel) == recorded

    def is_own(self, path) -> bool:
        if not self.contains(path):
            return False
        resolved = resolve(path)
        with self._lock:
            return resolved.is_file() and self._key(resolved) in self._load()

    def entries(self) -> list[dict]:
        """Every file on the list, newest first, for showing (Settings): it never waits long and never fails. While the
        list cannot be read, what was last read is shown, and the log says so."""
        problem = 'busy'
        if self._lock.acquire(timeout=0.3):
            try:
                data = self._load(wait=0.1)
                problem = None
            except (OSError, MultitoolError) as error:
                problem = error
            finally:
                self._lock.release()
        if problem is not None:
            cache = self._cache
            data = dict(cache[1]) if cache is not None else {}
            note(f'The list of files the app created could not be read just now ({problem}), so it may be shown '
                 'incomplete. Nothing in it was changed.')
        return sorted(data.values(), key=lambda e: e.get('time', ''), reverse=True)


_busy_workspaces: set[str] = set()      # temp folders in use by this app right now (normcased paths)
_busy_lock = threading.Lock()


def _newest_change(folder: Path) -> float:
    """The latest modification time of a folder or anything inside it (links are not followed)."""
    newest = folder.lstat().st_mtime
    for parent, dirs, files in os.walk(folder):
        for name in dirs + files:
            try:
                newest = max(newest, os.lstat(os.path.join(parent, name)).st_mtime)
            except OSError:
                continue
    return newest


_guards: dict[str, OutputGuard] = {}


def swap_running() -> bool:
    """True while one of the owner's files is between "to the Recycle Bin" and "new version in place"
    (``replace_original``): the app must not end now (v.8.10.0)."""
    return any(guard._swap_lock.locked() for guard in list(_guards.values()))


def check_output_folder(text: str) -> tuple[Path | None, str]:
    """A folder typed or chosen for Settings → Output folder: (the normalised folder, '') when it can be used, or
    (None, a plain reason) when not (UX-17). It does not have to exist yet (it is made when first used), but it must be a
    whole path, not a file, and somewhere this app may write."""
    text = (text or '').strip()
    if not text:
        return None, texts.FOLDER_EMPTY
    path = Path(os.path.expanduser(text))
    if not path.is_absolute():
        return None, texts.FOLDER_NOT_WHOLE_WINDOWS if os.name == 'nt' else texts.FOLDER_NOT_WHOLE_MAC
    path = Path(os.path.normpath(str(path)))
    if path.exists() and not path.is_dir():
        return None, texts.FOLDER_IS_A_FILE.format(name=path.name)
    existing = path
    while not existing.exists() and existing.parent != existing:
        existing = existing.parent
    if not existing.is_dir() or not os.access(existing, os.W_OK):
        return None, texts.FOLDER_NOT_ALLOWED.format(folder=existing)
    return path, ''


def current_guard() -> OutputGuard:
    """The guard for the output folder chosen in Settings."""
    from . import settings
    root = settings.current().get('output_root')
    key = os.path.normcase(str(resolve(Path(root).expanduser())))
    if key not in _guards:
        _guards[key] = OutputGuard(root)
    return _guards[key]
