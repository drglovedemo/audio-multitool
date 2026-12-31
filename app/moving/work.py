"""Moving the app: ``look`` at what is there, ``prepare`` a tested copy beside its place, ``put_in_place``, ``start_there``. No Qt.

At every moment one copy works: until ``put_in_place`` nothing has changed but a temporary folder; an older copy that was there waits in that folder
until the new one runs, and comes back if it does not; the copy that moves is only read. ``recover`` puts right what a crash left."""
from __future__ import annotations

import contextlib
import os
import secrets
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from core import __version__, applog, system
from core.errors import MultitoolError

from ..update import prepare as updating
from ..update import releases, swap
from ..update.where import NAME, Copy, program_in
from . import files, note, place, texts

NOTHING, OLDER, AS_NEW = 'nothing', 'older', 'as new'       # what is in the app's place already
SPARE = 100 * 1024 * 1024                       # bytes free beyond what is copied
RENAME_S = 15                                   # a virus scanner or Explorer may hold a file for a moment
START_S = 90                                    # waiting for the new copy to say that it runs
OLD, NEW, FAILED, MARK = 'old', 'new', 'failed', updating.MOVING      # in the temporary folder; the last one holds the number of the program that works in it


class CannotMove(MultitoolError):
    """The app stays where it is; the message says why in plain words (``details``: a technician's, for the log). Nothing was changed."""

    def __init__(self, message: str, details: str = ''):
        super().__init__(message)
        if details:
            applog.write(f'The app was not moved: {message} ({details})')


@dataclass(frozen=True)
class There:
    kind: str
    version: str = ''


@dataclass(frozen=True)
class Ready:
    """A tested copy waits in ``work``, or (``work`` None) the copy that is there already is as good."""
    source: Copy
    target: Copy
    there: There
    version: str
    work: Path | None = None

    @property
    def new(self) -> Path:
        return self.work / NEW / self.target.folder.name


def look(copy: Copy, version: str = __version__) -> There:
    """What is in the place ``copy`` belongs in. Raises CannotMove when that is not this app's."""
    folder = place.target(copy).folder
    if not os.path.lexists(folder):
        return There(NOTHING)
    if folder.is_symlink() or folder.is_junction() or not folder.is_dir():
        raise CannotMove(texts.PLACE_TAKEN.format(folder=folder))
    if not any(folder.iterdir()):
        return There(NOTHING)
    if not program_in(folder).is_file():
        raise CannotMove(texts.PLACE_TAKEN.format(folder=folder))
    found = files.version_of(folder)
    if found is None or releases.version_key(found) is None:
        raise CannotMove(texts.PLACE_TAKEN.format(folder=folder))
    return There(OLDER if releases.newer(version, found) else AS_NEW, found)


def _size(count: float) -> str:
    return f'{count / 1e9:.1f} GB' if count >= 1e9 else f'{count / 1e6:.0f} MB'


def _work_folder(parent: Path) -> Path:
    """A new folder with the same rights as every folder there. (``tempfile`` locks its folders to one user, and on Windows what is moved out of them keeps
    that lock.) Hidden: a name with a dot is not, on Windows, and it would be tidied away by hand."""
    while True:
        path = parent / f'{updating.WORK_PREFIX}{secrets.token_hex(4)}'
        with contextlib.suppress(FileExistsError):
            os.mkdir(path)
            break
    if system.IS_WINDOWS:
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x2)
    return path


def _cannot_replace(copy: Copy) -> str | None:
    """Why the older copy there has to stay: files of somebody's beside its program, or a folder that cannot be written."""
    if others := files.beside_program(copy.folder):
        return ', '.join(others[:5])
    return updating.cannot_write(copy)


def _readable(copy: Copy) -> Path:
    """Where this copy's files are read from. A Mac may run it from another place than where it is, and asks before an app reads in Downloads."""
    from .. import launch
    running = launch.mac_bundle() if copy.folder.suffix == '.app' else None
    return running or copy.folder


def prepare(copy: Copy, *, cancel, report=lambda percent, words='': None, log=lambda text: None, version: str = __version__, command=None) -> Ready:
    """In a job. ``command(folder)``: what starts the copy in a folder (tests)."""
    if swap.busy():
        raise CannotMove(texts.UPDATE_UNDER_WAY)
    target = place.target(copy)
    recover()
    there = look(copy, version)
    if there.kind == AS_NEW:
        report(None, texts.STEP_LOOKING)
        if files.whole(target.folder):
            return Ready(copy, target, there, version)
        if there.version != version:
            raise CannotMove(texts.NEWER_IS_DAMAGED.format(version=there.version))
        # the same version, damaged: this one takes its place, as it would an older one's
    parent = target.folder.parent
    work = None
    try:
        parent.mkdir(parents=True, exist_ok=True)
        if there.kind != NOTHING and (problem := _cannot_replace(target)):
            raise CannotMove(texts.CANNOT_REPLACE.format(folder=target.folder), details=problem)
        source = _readable(copy)
        needed = files.size(source) + SPARE
        if (free := shutil.disk_usage(parent).free) < needed:
            raise CannotMove(texts.NO_ROOM.format(needed=_size(needed), free=_size(free)))
        updating.sweep(target, busy=swap.busy, log=log)
        work = _work_folder(parent)
        (work / MARK).write_text(str(os.getpid()))
        ready = Ready(copy, target, there, version, work)
        report(0, texts.STEP_COPYING)
        files.copy(source, ready.new, cancel, lambda done, total: report(80 * done / total, texts.STEP_COPYING))
        report(85, texts.STEP_TESTING)
        updating.start_check(command(ready.new) if command else [program_in(ready.new)], version, work / 'check', source, cancel)
        updating.remove_tree(work / 'check')
        report(100, texts.STEP_READY)
        return ready
    except BaseException as error:
        if work is not None:
            updating.remove_tree(work)
        if isinstance(error, files.Damaged):
            raise CannotMove(texts.DAMAGED, details=str(error)) from error
        if isinstance(error, updating.UpdateFailed):
            raise CannotMove(texts.DID_NOT_START, details=str(error)) from error
        if isinstance(error, OSError):
            full = getattr(error, 'winerror', None) in (39, 112) or error.errno == 28
            raise CannotMove(texts.DRIVE_FULL if full else texts.CANNOT_WRITE.format(folder=parent), details=f'{type(error).__name__}: {error}') from error
        raise


def _rename(source: Path, target: Path, seconds: float = RENAME_S) -> None:
    """In one step, never over something that is there."""
    end = time.monotonic() + seconds
    while True:
        try:
            if os.path.lexists(target):
                os.rmdir(target)                        # an empty folder; anything else stops here
            os.rename(source, target)
            return
        except FileNotFoundError:
            raise
        except OSError:
            if time.monotonic() > end:
                raise
            time.sleep(0.25)


def put_in_place(ready: Ready, then: dict, seconds: float = RENAME_S) -> note.Note:
    """The tested copy goes to where the app belongs; an older one there waits in the temporary folder. This copy is closing: nothing else of
    the app's runs. Raises CannotMove, and then all is as before."""
    source = '' if place.translocated(ready.source.folder) else str(ready.source.folder)
    said = note.Note(note.PLACING, source, str(ready.target.folder), str(ready.work or ''), ready.version, os.getpid(), then=then)
    placed = False
    try:
        if ready.work is None:
            said.step = note.OPENED
            return note.write(said)
        _still_the_same(ready)
        if not files.whole(ready.new):                  # it may have waited for an answer to a question for hours
            raise CannotMove(texts.DAMAGED)
        note.write(said)
        if os.path.lexists(ready.target.folder) and ready.there.kind != NOTHING:
            _rename(ready.target.folder, ready.work / OLD, seconds)
        _rename(ready.new, ready.target.folder, seconds)
        placed = True
        said.step = note.STARTING
        return note.write(said)
    except OSError as error:
        take_back(ready, placed)
        raise CannotMove(texts.IN_USE.format(folder=ready.target.folder), details=f'{type(error).__name__}: {error}') from error
    except CannotMove:
        take_back(ready, placed)
        raise


def _still_the_same(ready: Ready) -> None:
    """What is in the place now, looked at once more: a question may have been open for hours. An older copy with anything else in its folder stays."""
    folder = ready.target.folder
    now = look(ready.source, ready.version)
    if now != ready.there:
        raise CannotMove(texts.PLACE_TAKEN.format(folder=folder))
    if now.kind != NOTHING:
        if problem := _cannot_replace(ready.target):
            raise CannotMove(texts.CANNOT_REPLACE.format(folder=folder), details=problem)
        # A copy from before v.8.42 does not say what belongs to it, and a damaged one is not whole: those go to the Recycle Bin like all others.
        if files.listed(folder) is not None and now.kind == OLDER and (found := files.others(folder)):
            raise CannotMove(texts.CANNOT_REPLACE.format(folder=folder), details=', '.join(found[:5]))
        if system.IS_MAC and _runs_from(folder):                    # another account's: macOS would let it be renamed all the same
            raise CannotMove(texts.IN_USE.format(folder=folder))


def _runs_from(folder: Path) -> bool:
    try:
        said = subprocess.run(['/bin/ps', '-axo', 'comm='], capture_output=True, text=True, errors='replace', timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(line.startswith(f'{folder}/') for line in said.splitlines())


def finish(work: Path) -> None:
    """The new copy runs: the older one that waited in ``work`` goes to the Recycle Bin. In one step it first stands beside the app under its version, in
    sight: there it stays when the bin is refused or the power goes. Only what this code put into ``work`` is ever deleted for good."""
    from .arrive import to_the_bin
    old = work / OLD
    if os.path.lexists(old):
        beside = _free(work.parent / old_name(old))
        os.rename(old, beside)
        with contextlib.suppress(OSError):
            to_the_bin(beside)
    updating.remove_tree(work)


def _free(path: Path) -> Path:
    """This name, or the next one that nothing has."""
    name, ending = (path.stem, '.app') if path.suffix == '.app' else (path.name, '')
    number = 1
    while os.path.lexists(path):
        path, number = path.with_name(f'{name} ({number}){ending}'), number + 1
    return path


def old_name(old: Path) -> str:
    """What it is called in the Recycle Bin."""
    version = files.version_of(old) or ''
    ending = '.app' if (old / 'Contents').is_dir() else ''
    return f'{NAME} {version}'.strip() + ending


def take_back(ready: Ready, placed: bool) -> None:
    """All is as before: the older copy in its place again, or nothing there. ``placed``: what stands there is the new copy. When the older one cannot
    be put back just now, the note stays, and the next start does it (``recover``)."""
    if ready.work is None:
        note.clear()
        return
    if placed:
        with contextlib.suppress(OSError):
            _rename(ready.target.folder, ready.work / FAILED)
    if _give_back_old(ready.work, ready.target.folder):
        note.clear()
        updating.remove_tree(ready.work)


def _give_back_old(work: Path, folder: Path) -> bool:
    """False: the older copy is still in ``work``, which must stay."""
    old = work / OLD
    if not os.path.lexists(old):
        return True
    with contextlib.suppress(OSError):
        _rename(old, folder)
    return not os.path.lexists(old)


def start_there(ready: Ready, said: note.Note, *, seconds: float = START_S, command=None) -> bool:
    """Start the copy in its place and wait until it says that it runs. False: it ended without a word, and all is as before. One that runs but
    says nothing is left alone, and so is everything it may need."""
    marker = said.marker
    with contextlib.suppress(OSError):
        marker.unlink(missing_ok=True)
    folder = ready.target.folder
    try:
        from .. import launch
        started = launch.on_its_own([str(part) for part in (command(folder) if command else [program_in(folder)])], cwd=str(folder),
                                    env=updating.child_env(_readable(ready.source)))
    except OSError:
        take_back(ready, True)
        return False
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if marker.exists():
            if ready.work is not None and not os.path.lexists(ready.work / OLD):
                updating.remove_tree(ready.work)        # (an older copy in it is the new one's business: ``finish``)
            return True
        if started.poll() is not None:
            if marker.exists():
                continue
            take_back(ready, True)
            return False
        time.sleep(0.1)
    return True


def recover(here: Path | None = None) -> str:
    """What a crash or a power cut left of a move, looked at when a copy starts that is not the moved one: an older copy that was put aside goes
    back into its place. Returns the sentence for the person who
    uses the copy ``here`` ('': there is nothing to say)."""
    said, words_for_it = note.read(), ''
    if said is not None and said.step == note.FAILED:
        note.clear()
        words_for_it = said.why if here is None or place.same(said.source, here) else ''
    elif said is not None:
        if said.pid != os.getpid() and note.alive(said.pid) and 0 <= time.time() - said.at < note.FRESH_S:
            return ''                                   # it is under way, not left behind
        target, work = Path(said.target), Path(said.work) if said.work else None
        if work is not None and _is_ours(work, target) and not os.path.lexists(target) and not _give_back_old(work, target):
            return texts.NOT_FINISHED                   # held by something: the next start tries again
        note.clear()
        words_for_it = '' if said.step == note.OPENED else texts.NOT_FINISHED
    _sweep(here)
    return words_for_it


def _is_ours(work: Path, target: Path) -> bool:
    """A note is only a file: what it names must be what this code makes."""
    return work.name.startswith(updating.WORK_PREFIX) and place.same(work.parent, target.parent) and place.same(target.parent, place.programs_folder()) \
        and work.is_dir() and not work.is_symlink()


def _sweep(here: Path | None) -> None:
    """Copies that were cut off before anything was changed. One with an older copy in it stays until the app runs in its place (``finish``)."""
    try:
        left = [path for path in place.programs_folder().iterdir() if path.name.startswith(updating.WORK_PREFIX) and (path / MARK).is_file()]
    except OSError:
        return
    for work in left:
        with contextlib.suppress(OSError, ValueError):
            pid = int((work / MARK).read_text())
            if work.is_symlink() or pid == os.getpid() or note.alive(pid):
                continue
            if not os.path.lexists(work / OLD):
                updating.remove_tree(work)
            elif here is not None and place.same(here.parent, work.parent):     # this copy runs in that place
                finish(work)
