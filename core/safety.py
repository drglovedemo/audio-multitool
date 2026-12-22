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
ORIGINALS = 'Originals backup'      # old versions of changed originals that could not go to the Recycle Bin
SUBFOLDERS = (DOWNLOADS, VIDEOS, TAGGED, CONVERTED, APPLE, SPOTIFY, EDITED, REPORTS, ARTWORK, ALBUMS, ORIGINALS)

MANIFEST = '.multitool-manifest.json'
CHANGES_LOG = '.multitool-changes.jsonl'   # every change to a file outside the app's own (one JSON object per line)
BROKEN_MANIFEST = '.multitool-manifest.broken-{stamp}.json'
WORKSPACE_PREFIX = '.multitool-'
STALE_AFTER = 24 * 3600        # s; a temp folder untouched this long is left over from a crash or force-quit
LIST_WAIT = 1.5                # s; how long to try again while another program has the app's own list open
LONG_PREFIX = '\\\\?\\'
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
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


def _note(text: str) -> None:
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
    """Copy the backup back to the original's place, never replacing a file that appeared there."""
    with open(backup, 'rb') as origin, open(target, 'xb') as out:
        shutil.copyfileobj(origin, out, 1024 * 1024)
    shutil.copystat(backup, target)


def _move_into_place(staged: Path, target: Path):
    """Rename ``staged`` to ``target`` without ever replacing a file there (FileExistsError if one appeared)."""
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
        _note(f'{target.name} was saved, but a hidden temporary copy could not be removed: {staged}')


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
        pause = min(pause * 2, 0.1)


@contextmanager
def _plain_errors():
    """Expected disk and permission errors as the plain-language FileProblem; anything else as it is."""
    try:
        yield
    except OSError as error:
        raise file_problem(error) or error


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
        """A temporary folder inside an output folder, deleted afterwards (even on failure)."""
        folder = self.folder(*parts)
        with tempfile.TemporaryDirectory(prefix=WORKSPACE_PREFIX, dir=folder) as temp:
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
        last ``max_age`` seconds (another copy of the app may still be working in a newer one).
        """
        now = time.time() if now is None else now
        removed = []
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
        target = self._publish_unique(temp, folder, filename, cancel)
        self.record(target, source=source, kind=kind)
        return target

    def _publish_unique(self, temp: Path, folder: Path, filename: str, cancel) -> Path:
        """Put a copy (or hard link) of ``temp`` in ``folder`` as ``filename``, or "name (1).ext"… if taken."""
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
        with open(target, 'xb') as out, open(temp, 'rb') as origin:
            try:
                while block := origin.read(1024 * 1024):
                    if cancel is not None and cancel.cancelled:
                        raise Cancelled()
                    out.write(block)
            except BaseException:
                out.close()
                target.unlink(missing_ok=True)
                raise

    def replace_own(self, temp, target, *, source=None, kind: str = '') -> Path:
        """Replace a file this app created earlier (never anything else)."""
        temp = self.check(temp)
        target = self.check(target)
        if not self.is_own(target):
            raise UnsafePath(f'Refusing to replace a file this app did not create: {target}')
        os.replace(temp, target)
        self.record(target, source=source, kind=kind)
        return target

    def rename_own(self, path, filename: str, *, source=None, kind: str = '') -> Path:
        """Give a file this app created a new name in the same folder (never replacing anything)."""
        path = self.check(path)
        if not self.is_own(path):
            raise UnsafePath(f'Refusing to rename a file this app did not create: {path}')
        if safe_filename(filename) == path.name:
            return path
        target = self.finalize(path, path.parent, filename, source=source, kind=kind)
        path.unlink()
        with self._lock:
            data = self._load()
            data.pop(self._key(path), None)
            self._save(data)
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
        if resolved.parent == self.root and resolved.name in (MANIFEST, CHANGES_LOG):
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

        1. refused if the original changed since ``copy_original_in`` (size, time or SHA-256) or is read-only;
        2. a backup copy of the original is published in ``Originals backup`` (a normal, listed file: a crash or a
           failure from here on leaves it there), and the new version is written next to the original under a
           hidden name (same drive, so the last step is one rename) and checked;
        3. the original goes to the Recycle Bin / Trash. If the system refuses (file in use, no Recycle Bin), the
           hidden file and the backup are removed and the original stays as it was;
        4. the new version is renamed into the original's place. If that fails, the old version is put back;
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
            try:
                staged = self._stage_beside(temp, original, new_sha, cancel)
                if cancel is not None and cancel.cancelled:
                    raise Cancelled()
                with self._swap_lock:
                    self._still_as_loaded(original, stamp)      # again: another save may have finished meanwhile
                    self._log_change({'id': change_id, 'kind': kind, 'step': 'started', 'path': str(original),
                                      'backup': str(backup), 'new_version': str(staged)})
                    started = True
                    touched = True
                    try:
                        where = trash(original)
                    except Exception:           # the stand-in or Qt failed: same as a refusal
                        where = None
                    if original.exists():
                        raise FileProblem(texts.NOT_TRASHED.format(name=original.name))
                    try:
                        _move_into_place(staged, original)
                    except FileExistsError as error:  # something else took the name meanwhile: never replace it
                        raise FileProblem(texts.TAKEN_MEANWHILE.format(name=original.name, where=backup)) from error
                    except OSError as error:
                        self._put_back(original, where, backup, stamp)
                        raise FileProblem(texts.SWAP_FAILED.format(name=original.name, reason=error)) from error
                    staged = None
            except BaseException:
                if staged is not None:
                    staged.unlink(missing_ok=True)
                if not touched or _holds(original, stamp.sha256):   # the original as it was: no backup needed
                    self._forget_own(backup)
                    if started:
                        self._log_change({'id': change_id, 'kind': kind, 'step': 'undone', 'path': str(original)})
                raise
            in_bin = _holds(where, stamp.sha256)
            if in_bin:
                self._forget_own(backup)
            old_version = where if in_bin else backup
        try:
            self._log_change({'id': change_id, 'kind': kind, 'step': 'done', 'path': str(original),
                              'sha256_before': stamp.sha256, 'sha256_after': new_sha, 'old_version': str(old_version),
                              'in_recycle_bin': in_bin})
        except OSError as error:            # the file was replaced: say so in the log, don't report a failure
            _note(f'{original.name} was saved, but the list of changes could not be written: {error}')
        return Replaced(original, old_version, in_bin)

    @staticmethod
    def _still_as_loaded(original: Path, stamp: OriginalStamp):
        now = os.stat(original)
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

    def _forget_own(self, path: Path):
        """Delete a file this app made (here: a backup no longer needed) and its manifest line."""
        path = self.check(path)
        if not self.is_own(path):
            return
        path.unlink(missing_ok=True)
        with self._lock:
            data = self._load()
            data.pop(self._key(path), None)
            self._save(data)

    def _stage_beside(self, temp: Path, original: Path, sha: str, cancel) -> Path:
        """The new version, written next to the original under a hidden name and checked byte for byte."""
        for _ in range(100):
            staged = original.parent / f'{WORKSPACE_PREFIX}{os.urandom(4).hex()}{original.suffix}'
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
            staged.unlink(missing_ok=True)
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
        try:
            target = self._publish_unique(temp, original.parent, filename, cancel)
        except OSError as error:
            raise file_problem(error) or error
        if self.contains(target):           # the original lives inside the output folder: list it as the app's
            self.record(target, source=original, kind=kind)
        self._log_change({'kind': kind, 'path': str(target), 'source': str(original),
                          'sha256_after': file_sha256(target, cancel)})
        return target

    def _log_change(self, entry: dict):
        entry = {'time': datetime.now().isoformat(timespec='seconds'), **entry}
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            with open(self.root / CHANGES_LOG, 'a', encoding='utf-8', newline='\n') as log:
                log.write(json.dumps(entry, ensure_ascii=False) + '\n')

    def changes(self) -> list[dict]:
        """Every change to the owner's files, newest first (lines that cannot be read are skipped). A replacement
        shows once, as its "done" line (an "undone" one, when it was refused or put back, shows nothing); a "started"
        line without either (the app stopped halfway) shows too: it says
        where the backup and the new version are."""
        try:
            lines = (self.root / CHANGES_LOG).read_text('utf-8').splitlines()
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
            stamp, text = _patiently(read, wait)
        except FileNotFoundError:           # removed between the two steps
            stamp, text = None, None
        except ValueError:                  # not text
            stamp, text = self._stamp(), ''
        except OSError as error:
            raise file_problem(error) or error
        if stamp is None:
            self._cache, self._unsaved_damage = None, False
            return {}
        if text is None:
            return dict(self._cache[1])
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
        return dict(data)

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
                _note(f'The list of files the app created ({MANIFEST} in the output folder) is damaged, and a '
                      f'backup copy could not be made ({error}). The app will not change the list until '
                      'the problem is fixed.')
                return
        self._unsaved_damage = False
        _note(f'The list of files the app created ({MANIFEST} in the output folder) was damaged and could '
              f'not be read. A copy was kept as {name}, and a new list is started. Files made before are no '
              'longer marked as made by the app, so saving tags on them makes a new copy in Tagged.')

    def _save(self, data: dict):
        if self._unsaved_damage:
            raise MultitoolError(f'The list of files the app created ({MANIFEST} in the output folder) is '
                                 'damaged and could not be backed up, so it was not changed. Move that file '
                                 'somewhere safe, then try again.')
        self.root.mkdir(parents=True, exist_ok=True)
        temp = self.root / (MANIFEST + '.tmp')
        temp.write_text(json.dumps(data, indent=1, ensure_ascii=False), 'utf-8')
        os.replace(temp, self.root / MANIFEST)
        stamp = self._stamp()
        self._cache = (stamp, dict(data)) if stamp is not None else None

    def record(self, path, *, source=None, kind: str = ''):
        """Note that this app created ``path`` (also used for files yt-dlp wrote for us)."""
        path = self.check(path)
        entry = {
            'path': str(path.relative_to(self.root)),
            'sha256': file_sha256(path),
            'source': str(source) if source else None,
            'kind': kind,
            'time': datetime.now().isoformat(timespec='seconds'),
        }
        with self._lock:
            data = self._load()
            data[self._key(path)] = entry
            self._save(data)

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
            _note(f'The list of files the app created could not be read just now ({problem}), so it may be shown '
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


def check_output_folder(text: str) -> tuple[Path | None, str]:
    """A folder typed or chosen for Settings → Output folder: (the normalised folder, '') when it can be used, or
    (None, a plain reason) when not (UX-17). It does not have to exist yet (it is made when first used), but it must be a
    whole path, not a file, and somewhere this app may write."""
    text = (text or '').strip()
    if not text:
        return None, 'Type a folder, or use Choose….'
    path = Path(os.path.expanduser(text))
    if not path.is_absolute():
        return None, ('Type the whole path, starting with a drive letter such as C:\\' if os.name == 'nt'
                      else 'Type the whole path, starting with / (or ~ for your home folder).')
    path = Path(os.path.normpath(str(path)))
    if path.exists() and not path.is_dir():
        return None, f'“{path.name}” is a file, not a folder.'
    existing = path
    while not existing.exists() and existing.parent != existing:
        existing = existing.parent
    if not existing.is_dir() or not os.access(existing, os.W_OK):
        return None, f'This app is not allowed to write in “{existing}”. Choose another folder.'
    return path, ''


def current_guard() -> OutputGuard:
    """The guard for the output folder chosen in Settings."""
    from . import settings
    root = settings.current().get('output_root')
    key = os.path.normcase(str(resolve(Path(root).expanduser())))
    if key not in _guards:
        _guards[key] = OutputGuard(root)
    return _guards[key]
