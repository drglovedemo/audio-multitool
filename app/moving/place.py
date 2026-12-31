"""Where the app belongs, and what the place it stands in says: is it there already (``THERE``), did it just land somewhere (``LOOSE``: Downloads,
the desktop, a temporary folder, anywhere else on the computer's own drive), or does somebody keep it there on purpose (``ON_PURPOSE``: a USB stick,
another drive, the network)? Only ``LOOSE`` is offered as the usual thing. No Qt."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from core import system

from .. import trial
from ..update.where import NAME, Copy, program_in

THERE, LOOSE, ON_PURPOSE = 'there', 'loose', 'on purpose'
_DOWNLOADS, _DESKTOP = '{374DE290-123F-4565-9164-39C4925E467B}', '{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}'
_FIXED = 3                              # GetDriveType: a drive of the computer's own


def programs_folder() -> Path:
    """The folder programs belong in: on Windows this account's own, on a Mac Applications (this account's own where that cannot be written)."""
    if (stand_in := trial.folder('Programs')) is not None:
        return stand_in
    if system.IS_MAC:
        shared = Path('/Applications')
        return shared if os.access(shared, os.W_OK) else Path.home() / 'Applications'
    return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'Programs'


def target(copy: Copy) -> Copy:
    """Where ``copy`` belongs."""
    folder = programs_folder() / (f'{NAME}.app' if copy.folder.suffix == '.app' else NAME)
    return Copy(folder, program_in(folder))


def translocated(folder: Path) -> bool:
    """macOS runs a downloaded app from a random read-only place until somebody moves it, and does not say where it really is."""
    return '/AppTranslocation/' in folder.as_posix()


def same(one, other) -> bool:
    """Whether both name one folder, also over a link or in other letters."""
    try:
        return os.path.samefile(one, other)
    except OSError:
        return os.path.normcase(os.path.abspath(one)) == os.path.normcase(os.path.abspath(other))


def inside(path: Path, folder) -> bool:
    if not folder:
        return False
    path, folder = (os.path.normcase(os.path.realpath(which)) for which in (path, folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def _proper() -> list:
    """Where a copy needs no moving: also where somebody with the right to do so put it for everyone."""
    if trial.folder('') is not None:
        return [programs_folder()]
    if system.IS_MAC:
        return [Path('/Applications'), Path.home() / 'Applications']
    return [programs_folder(), *(os.environ.get(name) for name in ('ProgramFiles', 'ProgramFiles(x86)', 'ProgramW6432'))]


def _known(which: str) -> str | None:
    """One of Windows' own folders, wherever the person has put it."""
    import ctypes
    from uuid import UUID
    found = ctypes.c_wchar_p()
    ident = (ctypes.c_ubyte * 16)(*UUID(which).bytes_le)
    try:
        if ctypes.windll.shell32.SHGetKnownFolderPath(ident, 0, None, ctypes.byref(found)) == 0:
            return found.value
        return None
    finally:
        ctypes.windll.ole32.CoTaskMemFree(found)


def _landing() -> list:
    """Where downloads land and things are unpacked."""
    if (stand_in := trial.folder('Downloads')) is not None:
        return [stand_in, trial.folder('Desktop')]
    if system.IS_WINDOWS:
        return [_known(_DOWNLOADS), _known(_DESKTOP), tempfile.gettempdir()]
    return [Path.home() / 'Downloads', Path.home() / 'Desktop', tempfile.gettempdir()]


def _own_drive(folder: Path) -> bool:
    """Whether it is on the drive programs belong on."""
    home = programs_folder()
    while not home.exists() and home != home.parent:
        home = home.parent
    try:
        return os.stat(folder).st_dev == os.stat(home).st_dev
    except OSError:
        return False


def _fixed(folder: Path) -> bool:
    if not system.IS_WINDOWS:
        return not folder.as_posix().startswith('/Volumes/')
    import ctypes
    return ctypes.windll.kernel32.GetDriveTypeW(os.path.splitdrive(os.path.realpath(folder))[0] + '\\') == _FIXED


def standing(copy: Copy) -> str:
    if translocated(copy.folder):
        return LOOSE
    if any(inside(copy.folder, folder) for folder in _proper()):
        return THERE
    if any(inside(copy.folder, folder) for folder in _landing()) and _fixed(copy.folder):
        return LOOSE
    return LOOSE if _own_drive(copy.folder) else ON_PURPOSE


def shown(folder: Path) -> str:
    """A folder in the few words of a line: "Downloads", not the whole way there."""
    if translocated(folder):
        return ''
    for part in (folder.parent, *folder.parent.parents):         # what the zip unpacks into says nothing to anybody
        if part.name and not part.name.casefold().startswith((NAME.casefold(), NAME.casefold().replace(' ', '-'))):
            return part.name
    return str(folder.parent)
