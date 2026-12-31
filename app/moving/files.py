"""Which files are the app's own. On Windows the build writes them down with their checksums (``LIST``, by packager/build.py), so a file of
somebody else's in the app's folder is told apart from the app's, and so is a damaged one. On a Mac the app's signature says the same. No Qt."""
from __future__ import annotations

import contextlib
import json
import os
import plistlib
import shutil
import subprocess
from pathlib import Path

from core import system
from core.safety import file_sha256

from ..update.prepare import PROBE
from ..update.where import program_in

LIST = '_internal/app-files.json'
OF_EXPLORER = ('desktop.ini', 'thumbs.db')          # Explorer puts these anywhere: nobody misses them


class Damaged(Exception):
    """A file of the app's is missing, or is not what it was when the app was built."""


def write_list(folder: Path, version: str) -> Path:
    """For the build: every file in ``folder`` with its checksum."""
    where = folder / LIST
    where.unlink(missing_ok=True)
    files = {path.relative_to(folder).as_posix(): file_sha256(path) for path in sorted(folder.rglob('*')) if path.is_file()}
    where.write_bytes(json.dumps({'version': version, 'files': files}, indent=0).encode())
    return where


def listed(folder: Path) -> dict[str, str] | None:
    """{file: checksum} as the build wrote it down, or None (a copy from before v.8.42, or not one of ours)."""
    try:
        files = json.loads((folder / LIST).read_bytes())['files']
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    good = isinstance(files, dict) and program_in(folder).name in files and all(isinstance(value, str) and _stays_inside(name) for name, value in files.items())
    return files if good else None


def _stays_inside(name: str) -> bool:
    return bool(name) and ':' not in name and '\\' not in name and all(part not in ('', '.', '..') for part in name.split('/'))


def version_of(folder: Path) -> str | None:
    """The version of the copy in ``folder``: from its list, the Mac app's Info.plist, or what Windows shows in the program's Properties."""
    try:
        if folder.suffix == '.app':
            return str(plistlib.loads((folder / 'Contents' / 'Info.plist').read_bytes())['CFBundleShortVersionString'])
        return str(json.loads((folder / LIST).read_bytes())['version'])
    except (OSError, ValueError, KeyError, TypeError, RecursionError, plistlib.InvalidFileException):
        pass
    return program_version(program_in(folder)) if system.IS_WINDOWS else None


def program_version(program) -> str | None:
    """Windows: the version in a program's Properties."""
    import ctypes
    from ctypes import wintypes
    api = ctypes.WinDLL('version')
    size = api.GetFileVersionInfoSizeW(str(program), None)
    if not size:
        return None
    data, found, length = ctypes.create_string_buffer(size), ctypes.c_void_p(), wintypes.UINT()
    if not api.GetFileVersionInfoW(str(program), 0, size, data) or not api.VerQueryValueW(data, '\\', ctypes.byref(found), ctypes.byref(length)):
        return None
    numbers = ctypes.cast(found, ctypes.POINTER(wintypes.DWORD))        # VS_FIXEDFILEINFO: the file's version is its third and fourth number
    return f'{numbers[2] >> 16}.{numbers[2] & 0xFFFF}.{numbers[3] >> 16}'


def beside_program(folder: Path) -> list[str]:
    """What stands beside the program in the app's folder on Windows and is not the app's: the program may have been unpacked among other files."""
    if folder.suffix == '.app':
        return []
    for probe in folder.glob(PROBE + '*'):              # empty, made to see whether the folder can be written; left by a crash
        with contextlib.suppress(OSError):
            if not probe.stat().st_size:
                probe.unlink()
    own = {program_in(folder).name.casefold(), '_internal', *OF_EXPLORER}
    return sorted(entry.name for entry in os.scandir(folder) if entry.name.casefold() not in own)


def _is_link(entry) -> bool:
    return entry.is_symlink() or entry.is_junction()


def others(folder: Path) -> list[str]:
    """What in ``folder`` is not exactly the app's own: put there or changed by somebody. Empty: all of it may go. OSError when something
    cannot be read. Reads every file."""
    if folder.is_symlink() or folder.is_junction():
        return [folder.name]
    if folder.suffix == '.app':
        return [] if signed(folder) else [folder.name]
    own = listed(folder)
    if own is None:
        return [folder.name]
    own = {name.casefold(): value for name, value in own.items()}
    folders = {parent.as_posix() for name in own for parent in Path(name).parents}
    found: list[str] = []

    def look(place: Path, before: str):
        for entry in sorted(os.scandir(place), key=lambda entry: entry.name):
            name = before + entry.name
            key = name.casefold()
            if _is_link(entry):
                found.append(name)
            elif entry.is_dir():
                look(Path(entry.path), name + '/') if key in folders else found.append(name)
            elif key == LIST.casefold() or entry.name.casefold() in OF_EXPLORER:
                continue
            elif own.get(key) != file_sha256(Path(entry.path)):
                found.append(name)
    look(folder, '')
    return found


def whole(folder: Path) -> bool:
    """Whether every file of the app's is there and as it was built."""
    try:
        check(folder)
    except (Damaged, OSError):
        return False
    return True


def check(folder: Path, cancel=None) -> None:
    """Raises ``Damaged`` for the first file that is missing or changed."""
    if folder.suffix == '.app':
        if not signed(folder):
            raise Damaged(folder.name)
        return
    own = listed(folder)
    if own is None:
        raise Damaged(LIST)
    for name, wanted in own.items():
        if cancel is not None:
            cancel.check()
        try:
            if file_sha256(folder / name) != wanted:
                raise Damaged(name)
        except FileNotFoundError:
            raise Damaged(name) from None


def signed(app: Path) -> bool:
    """Mac: nothing in the app was added, taken away or changed since it was signed."""
    try:
        return subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)], capture_output=True, timeout=300).returncode == 0
    except OSError:
        return False


def size(folder: Path) -> int:
    return sum(path.stat().st_size for path in folder.rglob('*') if path.is_file() and not path.is_symlink())


def copy(source: Path, new: Path, cancel, report=lambda done, total: None) -> None:
    """The app's own files, and only those, from ``source`` into ``new`` (not there yet), each compared with the original and written to the disk
    before this returns: a power cut may follow. The marks Windows and macOS put on downloads stay on them."""
    if source.suffix == '.app':
        _copy_mac(source, new, cancel)
        return
    own = listed(source)
    if own is None:
        raise Damaged(LIST)
    names = [*own, LIST]
    total = sum((source / name).stat().st_size for name in names) or 1
    done = 0
    for name in names:
        cancel.check()
        original, made = source / name, new / name
        made.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, made)
        _to_the_disk(made)
        wanted = own.get(name) or file_sha256(original)
        if file_sha256(original) != wanted or file_sha256(made) != wanted:
            raise Damaged(name)
        done += made.stat().st_size
        report(done, total)


def _to_the_disk(path: Path) -> None:
    try:
        with open(path, 'r+b') as file:
            os.fsync(file.fileno())
    except PermissionError:                             # a read-only one: Windows writes it out by itself, a moment later
        pass


def _copy_mac(source: Path, new: Path, cancel) -> None:
    from core import proc
    new.parent.mkdir(parents=True, exist_ok=True)
    proc.run(['/usr/bin/ditto', source, new], cancel=cancel, timeout=600)
    if _sums(source, cancel) != _sums(new, cancel) or not signed(new):
        raise Damaged(new.name)
    for path in new.rglob('*'):
        if path.is_file() and not path.is_symlink():
            _to_the_disk(path)


def _sums(folder: Path, cancel) -> str:
    from ..update.prepare import fingerprint
    return fingerprint(folder, cancel)

