"""The gatekeeper for every file the app writes.

Rules enforced here:
  * Nothing is written outside the output folder (``OutputGuard.root``).
  * New files never replace existing ones: a taken name gets " (1)", " (2)" ...
  * A file may only be replaced if the manifest says this app created it.
  * Every created file is recorded in ``.multitool-manifest.json`` with its SHA-256.

Source files are only ever read. Code that writes files must get its paths from
an OutputGuard (``folder``, ``workspace``) and publish results with
``finalize`` or ``replace_own``.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .errors import Cancelled, MultitoolError, UnsafePath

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
SUBFOLDERS = (DOWNLOADS, VIDEOS, TAGGED, CONVERTED, APPLE, SPOTIFY, EDITED, REPORTS, ARTWORK, ALBUMS)

MANIFEST = '.multitool-manifest.json'
BROKEN_MANIFEST = '.multitool-manifest.broken-{stamp}.json'
WORKSPACE_PREFIX = '.multitool-'
STALE_AFTER = 24 * 3600        # s; a temp folder untouched this long is left over from a crash or force-quit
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


class OutputGuard:
    def __init__(self, root):
        self.root = resolve(Path(root).expanduser())
        self._lock = threading.RLock()
        self._cache: tuple[tuple, dict] | None = None   # (manifest file stamp, its contents)
        self._unsaved_damage = False    # a damaged manifest could not be backed up: never overwrite it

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
        self.record(target, source=source, kind=kind)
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

    # ----- manifest -----
    def _key(self, path: Path) -> str:
        return os.path.normcase(str(path.relative_to(self.root)))

    def _stamp(self) -> tuple | None:
        try:
            info = (self.root / MANIFEST).stat()
        except OSError:
            return None
        return info.st_mtime_ns, info.st_size

    def _load(self) -> dict:
        """The manifest (a copy the caller may change). Call with the lock held.

        It is re-read only when the file changed on disk (e.g. another copy of the app wrote
        it), instead of being parsed again for every file a batch checks or records.
        """
        stamp = self._stamp()
        if stamp is not None and self._cache is not None and self._cache[0] == stamp:
            return dict(self._cache[1])
        try:
            data = json.loads((self.root / MANIFEST).read_text('utf-8'))
        except OSError:
            data = {}
        except ValueError:
            data = None
        if not isinstance(data, dict):
            data = {}
            self._back_up_damaged()
        self._cache = (stamp, data) if stamp is not None else None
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
        with self._lock:
            data = self._load()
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
