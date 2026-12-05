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
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .errors import Cancelled, UnsafePath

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
SUBFOLDERS = (DOWNLOADS, VIDEOS, TAGGED, CONVERTED, APPLE, SPOTIFY, EDITED, REPORTS, ARTWORK)

MANIFEST = '.multitool-manifest.json'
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
        self.root = Path(root).expanduser().resolve()
        self._lock = threading.RLock()

    # ----- path checks -----
    def contains(self, path) -> bool:
        try:
            resolved = Path(path).resolve()
        except OSError:
            return False
        return resolved != self.root and resolved.is_relative_to(self.root)

    def check(self, path) -> Path:
        resolved = Path(path).resolve()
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

    @contextmanager
    def workspace(self, *parts: str):
        """A temporary folder inside an output folder, deleted afterwards (even on failure)."""
        folder = self.folder(*parts)
        with tempfile.TemporaryDirectory(prefix='.multitool-', dir=folder) as temp:
            yield Path(temp)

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

    def _load(self) -> dict:
        try:
            data = json.loads((self.root / MANIFEST).read_text('utf-8'))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, data: dict):
        self.root.mkdir(parents=True, exist_ok=True)
        temp = self.root / (MANIFEST + '.tmp')
        temp.write_text(json.dumps(data, indent=1, ensure_ascii=False), 'utf-8')
        os.replace(temp, self.root / MANIFEST)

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

    def is_own(self, path) -> bool:
        if not self.contains(path):
            return False
        resolved = Path(path).resolve()
        with self._lock:
            return resolved.is_file() and self._key(resolved) in self._load()

    def entries(self) -> list[dict]:
        with self._lock:
            data = self._load()
        return sorted(data.values(), key=lambda e: e.get('time', ''), reverse=True)


_guards: dict[str, OutputGuard] = {}


def current_guard() -> OutputGuard:
    """The guard for the output folder chosen in Settings."""
    from . import settings
    root = settings.current().get('output_root')
    key = os.path.normcase(str(Path(root).expanduser().resolve()))
    if key not in _guards:
        _guards[key] = OutputGuard(root)
    return _guards[key]
