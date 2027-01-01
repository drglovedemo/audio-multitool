"""Getting a new version ready next to this one (V7.45). No Qt: ``app.update.runner`` runs ``prepare`` in a
background job.

1. ``where.this_copy`` says what gets replaced: the folder holding ``Audio Multitool.exe`` (Windows) or the
   ``Audio Multitool.app`` (Mac). Only a packaged copy can update itself.
2. ``cannot_write`` checks that the folder can be replaced (a copy in Program Files cannot, nor one macOS runs from
   its read-only download place).
3. ``prepare``: a hidden temporary folder is made NEXT TO that folder (the same drive, so the swap is a rename);
   the release's zip is downloaded into it over https with certificates checked (``app.setup.install.Web``),
   compared with the SHA-256 GitHub lists, unpacked (Mac: ``ditto``, which keeps the app's links and signature;
   its signature is then checked), and the new copy is started once with its start-up check
   (``AUDIO_MULTITOOL_CHECK``, temporary settings, off-screen). It must report the expected version and that every
   part loaded.
4. ``ready.json`` notes what was made ready and a fingerprint of every file, so a later start can go straight to
   Restart now (``find_ready``, v.8.10.0). ``update-ready.json`` beside the settings says which folder that is.
Anything that fails, and Cancel, deletes the temporary folder: nothing is changed. Replacing the running copy happens
only after Audio Multitool closes (``app.update.swap``).
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from core import settings, system
from core.errors import MultitoolError

from . import releases, texts
from .where import NAME, Copy, program_in, this_copy  # noqa: F401  (this_copy: for the callers' convenience)

WORK_PREFIX = '.Audio Multitool-update-'       # the temporary folder next to the app (hidden on a Mac)
PROBE = '.update-probe-'                        # an empty file, made and deleted to see whether the app's folder can be written
READY_FILE = 'ready.json'                      # in that folder once all checks passed: a later start may use it
OURS_FILE = 'update-ready.json'                # next to settings.json: which folder that is (another account may be able to put one beside the app)
MOVING = 'moving'                              # in that folder when it is one of a move to Programs (app/moving/work.py), which clears its own away
LEFTOVER_AFTER_S = 600                         # a temporary folder this old, with no update running, is a leftover
MAX_UNPACKED = 1500 * 1024 * 1024              # the Windows app unpacks to ~250 MB
CHECK_TIMEOUT_S = 180                          # a first start can be slow while a virus scanner looks at it
SOURCE_ENV = 'AUDIO_MULTITOOL_UPDATE_SOURCE'   # testing only: a folder with releases.json and zips, instead of GitHub
# A started copy gets no console window (Windows) and its own process group (Mac), as in ``core.proc``.
_POPEN_EXTRA = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}


class UpdateFailed(MultitoolError):
    """The update stopped; the message says why in plain words. Nothing was changed."""


class CannotReplace(UpdateFailed):
    """The app's folder cannot be replaced by this user: the releases page is offered instead."""


def cannot_write(copy: Copy) -> str | None:
    """Why ``copy.folder`` cannot be replaced by this user (plain words), or None when it can."""
    if system.IS_MAC and '/AppTranslocation/' in copy.folder.as_posix():
        return texts.TRANSLOCATED
    probe_folder = None
    try:
        probe_folder = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=copy.folder.parent))
        inside = copy.folder / f'{PROBE}{uuid.uuid4().hex[:8]}'
        inside.write_bytes(b'')
        inside.unlink()
    except OSError as error:
        reason = error.strerror or str(error)
        return texts.NOT_WRITABLE.format(folder=copy.folder, reason=reason)
    finally:
        if probe_folder is not None:
            shutil.rmtree(probe_folder, ignore_errors=True)
    return None


# ---------- where releases come from ----------

RETRY_WAITS_S = (2, 5)              # a dropped or timed-out connection is tried again after these waits (V7.7)


class GitHub:
    """The real source: GitHub's API for the list, GitHub's release downloads for the zips (https only, certificates
    checked, size limit: ``app.setup.install.Web``). A connection that fails (no answer, timed out, dropped, cut off,
    a server error) is tried twice more before the update gives up: such drops are usually brief (V7.7)."""

    def __init__(self, log=lambda text: None, waits=RETRY_WAITS_S):
        from app.setup.install import Web       # loaded only now: it brings the internet code along
        self.web = Web()
        self.log = log
        self.waits = tuple(waits)

    def listing(self) -> str:
        return self._again(lambda: self.web.text(releases.RELEASES_API))

    def save(self, url: str, path: Path, progress, cancel) -> str:
        if not url.startswith(releases.DOWNLOADS) or urlparse(url).scheme != 'https':
            raise UpdateFailed(texts.NOT_GITHUB.format(url=url))

        def attempt():
            path.unlink(missing_ok=True)        # what a failed try left behind
            return self.web.save(url, path, progress, cancel)
        return self._again(attempt, cancel)

    def _again(self, attempt, cancel=None):
        from app.setup.install import SetupFailed
        import urllib.error
        for tries, wait in enumerate((*self.waits, None), start=1):
            try:
                return attempt()
            except SetupFailed as error:
                cause = error.__cause__
                refused = isinstance(cause, urllib.error.HTTPError) and cause.code < 500   # e.g. 404: trying again won't help
                if not error.unreachable or refused:
                    raise
                if wait is None:
                    self.log(texts.LOG_GAVE_UP.format(reason=error.reason, tries=tries))
                    raise
                self.log(texts.LOG_RETRY.format(reason=error.reason, seconds=wait))
                until = time.monotonic() + wait
                while time.monotonic() < until:
                    if cancel is not None:
                        cancel.check()
                    time.sleep(0.1)


class Folder:
    """Testing only (``AUDIO_MULTITOOL_UPDATE_SOURCE``): releases.json and the zips in a folder on this computer, so
    the whole update can be tried without publishing anything. Download addresses are file names in that folder."""

    def __init__(self, folder):
        self.folder = Path(folder)

    def listing(self) -> str:
        return (self.folder / 'releases.json').read_text('utf-8')

    def save(self, url: str, path: Path, progress, cancel) -> str:
        source = self.folder / PurePosixPath(urlparse(url).path).name
        digest, total, done = hashlib.sha256(), source.stat().st_size, 0
        with open(source, 'rb') as data, open(path, 'xb') as out:
            while piece := data.read(1024 * 1024):
                cancel.check()
                out.write(piece)
                digest.update(piece)
                done += len(piece)
                progress(done, total)
        return digest.hexdigest()


def source(log=lambda text: None):
    """Where releases come from: GitHub, or the test folder named by ``AUDIO_MULTITOOL_UPDATE_SOURCE``."""
    folder = os.environ.get(SOURCE_ENV)
    if folder:
        log(texts.LOG_TEST_SOURCE.format(folder=folder))
        return Folder(folder)
    return GitHub(log)


def check(web, current: str, log=lambda text: None) -> releases.Release | None:
    """The newest release for this computer if it is newer than ``current`` (reads the list once)."""
    try:
        found = releases.newest(web.listing(), current, releases.this_system())
    except ValueError as error:
        raise UpdateFailed(texts.NOT_A_LIST) from error
    except OSError as error:
        raise UpdateFailed(str(error)) from error
    if found is None:
        log(texts.LOG_NOTHING_NEWER.format(current=current))
    else:
        log(texts.LOG_CHECKED.format(newest=found.version, current=current))
    return found


# ---------- getting it ready ----------

@dataclass(frozen=True)
class Prepared:
    release: releases.Release
    copy: Copy              # the running app, to be replaced
    work: Path              # the temporary folder next to it
    new: Path               # the checked new copy inside ``work``


def _progress(report):
    last = [None]

    def call(done: int, total: int | None):
        mb = done // (1024 * 1024)
        key = int(done * 100 / total) if total else mb
        if key == last[0]:
            return
        last[0] = key
        if total:
            report(done * 85 / total, texts.STEP_DOWNLOADING.format(done=mb, total=max(1, round(total / 1048576))))
        else:
            report(None, texts.STEP_DOWNLOADING_SIZE_UNKNOWN.format(done=mb))
    return call


def unpack_zip(archive: Path, target: Path, top: str) -> Path:
    """Unpack a Windows release zip into ``target``; return its ``top`` folder. Every name must stay inside ``top``
    (no absolute paths, no ``..``) and the whole must stay a sensible size."""
    def bad(problem):
        return UpdateFailed(texts.BAD_ARCHIVE.format(problem=problem))
    try:
        with zipfile.ZipFile(archive) as bundle:
            members = bundle.infolist()
            if sum(m.file_size for m in members) > MAX_UNPACKED:
                raise bad(texts.ARCHIVE_TOO_BIG)
            for member in members:
                name = member.filename.replace('\\', '/')
                parts = PurePosixPath(name).parts
                if (not parts or parts[0] != top or name.startswith('/') or ':' in name
                        or any(part in ('', '.', '..') for part in parts)):
                    raise bad(texts.ARCHIVE_UNSAFE.format(name=member.filename))
            for member in members:
                destination = target.joinpath(*PurePosixPath(member.filename.replace('\\', '/')).parts)
                if member.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(member) as data, open(destination, 'xb') as out:
                    shutil.copyfileobj(data, out, 1024 * 1024)        # zipfile checks each file's CRC at the end
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, EOFError, NotImplementedError) as error:
        raise bad(texts.ARCHIVE_DAMAGED) from error
    return target / top


def unpack_mac(archive: Path, target: Path, cancel) -> Path:
    """Unpack the Mac release zip with ``ditto`` (as Finder does: it keeps the app's links and signature)."""
    from core import proc
    from core.errors import ProcessFailed, ToolMissing
    target.mkdir()
    try:
        proc.run(['/usr/bin/ditto', '-x', '-k', archive, target], cancel=cancel, timeout=600)
    except (ProcessFailed, ToolMissing) as error:
        raise UpdateFailed(texts.UNPACK_FAILED.format(reason=error)) from error
    return target / f'{NAME}.app'


def check_signature(app: Path, cancel) -> None:
    """Mac: the new app's signature must be intact (the build is signed ad hoc; this proves nothing in it changed)."""
    from core import proc
    from core.errors import ProcessFailed, ToolMissing
    try:
        result = proc.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', app], cancel=cancel, timeout=300,
                          check=False)
    except (ProcessFailed, ToolMissing) as error:
        raise UpdateFailed(texts.NOT_SIGNED.format(reason=error)) from error
    if result.returncode:
        raise UpdateFailed(texts.NOT_SIGNED.format(reason=(result.stderr or result.stdout).strip()[:300]))


def child_env(own_folder: Path | None) -> dict:
    """The environment for a new copy of the app started from this one: without what PyInstaller set up for this
    copy (its folder on PATH, Qt's plugin folder, its ``_PYI``/``_MEI`` notes), so the new copy loads only its own
    files. ``PYINSTALLER_RESET_ENVIRONMENT`` tells the new copy's starter that it is a program of its own."""
    own = str(own_folder) if own_folder else None

    def ours(value: str) -> bool:
        return bool(own) and os.path.normcase(value).startswith(os.path.normcase(own))
    env = {}
    for key, value in os.environ.items():
        if key.upper().startswith(('_PYI', '_MEI')) or key == SOURCE_ENV or key.startswith('AUDIO_MULTITOOL_CHECK'):
            continue
        if own and os.pathsep in value:
            value = os.pathsep.join(part for part in value.split(os.pathsep) if not ours(part))
        elif ours(value):
            continue
        env[key] = value
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return env


def start_check(command: list, expected: str, work: Path, own_folder: Path | None, cancel) -> dict:
    """Start the new copy once, off-screen, with temporary settings and its own single-copy name, and require its
    report to say version ``expected`` with every part loaded. Returns the report."""
    from core import proc
    work.mkdir()
    (work / 'settings.json').write_bytes(json.dumps({'output_root': str(work / 'Output')}).encode())
    report = work / 'report.json'
    env = child_env(own_folder)
    env.update(AUDIO_MULTITOOL_CONFIG=str(work / 'settings.json'), AUDIO_MULTITOOL_CHECK=str(report),
               AUDIO_MULTITOOL_INSTANCE=f'AudioMultitoolUpdateCheck-{uuid.uuid4().hex[:8]}',
               AUDIO_MULTITOOL_MOTION='off', QT_QPA_PLATFORM='offscreen')
    cancel.check()
    started = time.time()
    try:
        process = subprocess.Popen([str(part) for part in command], env=env, cwd=str(work), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_POPEN_EXTRA)
    except OSError as error:
        raise UpdateFailed(texts.CHECK_FAILED.format(problem=error)) from error
    cancel.attach(process)
    try:
        out, err = process.communicate(timeout=CHECK_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        proc.kill_tree(process)
        process.communicate()
        raise UpdateFailed(texts.CHECK_FAILED.format(problem=texts.CHECK_TOO_SLOW.format(seconds=CHECK_TIMEOUT_S)))
    finally:
        cancel.detach(process)
    cancel.check()
    if not report.is_file():
        output = ' '.join((err or out or b'').decode('utf-8', 'replace').split())[-300:]
        raise UpdateFailed(texts.CHECK_FAILED.format(
            problem=texts.CHECK_NO_REPORT.format(code=process.returncode, output=output)))
    data = json.loads(report.read_bytes())
    if data.get('version') != expected:
        raise UpdateFailed(texts.CHECK_FAILED.format(
            problem=texts.CHECK_WRONG_VERSION.format(found=data.get('version'), expected=expected)))
    broken = sorted(data.get('failed') or {})
    if broken or data.get('tool_errors'):
        names = ', '.join(broken) or f'{data.get("tool_errors")} tool page(s)'
        raise UpdateFailed(texts.CHECK_FAILED.format(problem=texts.CHECK_PARTS_MISSING.format(names=names)))
    data['seconds'] = data.get('shown_at', started) - started
    return data


def remove_tree(folder: Path) -> None:
    """Delete one of the update's own temporary folders. On Windows a virus scanner may hold a file that was just
    started for a moment, so it tries a few times; anything left is deleted at a later start (``sweep``)."""
    for _ in range(5):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(0.4)


def prepare(release: releases.Release, copy: Copy, *, web, cancel, report=lambda progress, message=None: None,
            log=lambda text: None) -> Prepared:
    """Download, check, unpack and test ``release`` next to ``copy``. Raises UpdateFailed (or Cancelled); then the
    temporary folder is gone again."""
    if not release.sha256:
        raise UpdateFailed(texts.NO_CHECKSUM.format(file=release.file))
    work = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=copy.folder.parent))
    try:
        archive = work / 'download.zip'                 # the app's own name, never one from the internet
        log(texts.LOG_SOURCE.format(file=release.file, url=release.url))
        report(None, texts.STEP_CONNECTING)
        actual = web.save(release.url, archive, _progress(report), cancel)
        report(86, texts.STEP_CHECKING)
        if actual.lower() != release.sha256.lower():
            raise UpdateFailed(texts.BAD_CHECKSUM.format(file=release.file))
        log(texts.LOG_CHECKSUM_OK.format(file=release.file, sha256=release.sha256))
        cancel.check()
        report(88, texts.STEP_UNPACKING)
        if copy.folder.suffix == '.app':
            new = unpack_mac(archive, work / 'new', cancel)
        else:
            new = unpack_zip(archive, work / 'new', NAME)
        archive.unlink()
        if not program_in(new).is_file():
            raise UpdateFailed(texts.BAD_ARCHIVE.format(problem=texts.ARCHIVE_NO_APP.format(
                name=program_in(new).relative_to(work / 'new').as_posix())))
        cancel.check()
        if new.suffix == '.app':
            check_signature(new, cancel)
            log(texts.LOG_SIGNATURE_OK)
        report(93, texts.STEP_TESTING)
        result = start_check([program_in(new)], release.version, work / 'check', copy.folder, cancel)
        log(texts.LOG_TEST_OK.format(version=release.version, modules=len(result.get('imported') or []),
                                     seconds=result['seconds']))
        remove_tree(work / 'check')
        ready = Prepared(release, copy, work, new)
        remember(ready, cancel, log)
        log(texts.LOG_READY.format(version=release.version, folder=new))
        report(100, texts.STEP_READY)
        return ready
    except BaseException:
        remove_tree(work)
        raise


def fingerprint(folder: Path, cancel=None) -> str:
    """One SHA-256 over every file, link and folder name in ``folder`` and every file's contents."""
    whole = hashlib.sha256()
    for path in sorted(folder.rglob('*'), key=lambda p: p.relative_to(folder).as_posix()):
        if cancel is not None:
            cancel.check()
        if path.is_symlink():                           # the Mac app holds links: where they point is what counts
            kind = ['link', os.readlink(path)]
        elif path.is_dir():
            kind = ['folder']
        else:
            with open(path, 'rb') as data:
                kind = ['file', hashlib.file_digest(data, 'sha256').hexdigest(), path.stat().st_mode & 0o111]
        whole.update(json.dumps([path.relative_to(folder).as_posix(), *kind]).encode() + b'\n')
    return whole.hexdigest()


def _ours(work: Path, files: str) -> dict:
    """What ``OURS_FILE`` says of a folder. Its number on the drive goes with it: another folder under the same name has another one."""
    return {'work': str(work), 'number': work.stat().st_ino, 'files': files}


def remember(ready: Prepared, cancel=None, log=lambda text: None) -> None:
    """Note in the temporary folder that ``ready`` passed every check. Without the note the update still works now;
    only a later start would have to download it again."""
    try:
        note = {'release': dataclasses.asdict(ready.release), 'install': str(ready.copy.folder),
                'files': fingerprint(ready.new, cancel)}
        (ready.work / READY_FILE).write_bytes(json.dumps(note).encode())
        ours = settings.config_path().with_name(OURS_FILE)
        ours.parent.mkdir(parents=True, exist_ok=True)
        ours.write_bytes(json.dumps(_ours(ready.work, note['files'])).encode())
    except OSError as error:
        log(texts.LOG_NOT_REMEMBERED.format(reason=error))


def find_ready(release: releases.Release, copy: Copy, busy=lambda: False, log=lambda text: None) -> Prepared | None:
    """``release`` as an earlier session made it ready next to ``copy`` (Later was chosen, or the app was closed), or
    None. Strict, because the start-up test is not run again: made for this very app folder and download (version and
    checksum), never touched by a finishing step that got as far as moving folders, not one file changed since, and the very
    folder this account's app made (``OURS_FILE``)."""
    if busy():
        return None
    try:
        folders = sorted(p for p in copy.folder.parent.iterdir() if p.name.startswith(WORK_PREFIX))
        ours = json.loads(settings.config_path().with_name(OURS_FILE).read_bytes())
    except (OSError, ValueError):
        return None
    for work in folders:
        try:
            if work.is_symlink() or any((work / name).exists() for name in ('old', 'failed', 'started')):
                continue
            note = json.loads((work / READY_FILE).read_bytes())
            made = note['release']
            if (note['install'] != str(copy.folder) or not release.sha256 or made['version'] != release.version
                    or made['sha256'] != release.sha256):
                continue
            if ours != _ours(work, note['files']):
                continue
            new = work / 'new' / (f'{NAME}.app' if copy.folder.suffix == '.app' else NAME)
            if program_in(new).is_file() and fingerprint(new) == note['files']:
                log(texts.LOG_READY_EARLIER.format(version=release.version, folder=new))
                return Prepared(release, copy, work, new)
        except (OSError, ValueError, KeyError, TypeError):
            pass                                        # no note, or not one of ours: as if it were not there
        else:
            log(texts.LOG_READY_CHANGED.format(version=release.version, folder=work))
    return None


def sweep(copy: Copy, keep: Path | None = None, busy=lambda: False, log=lambda text: None) -> list[Path]:
    """Delete temporary update folders left next to the app (an update that was not finished, or an old copy the
    finishing step could not delete). Never while a finishing step may still be working (``busy``), never ``keep``
    (this session's prepared update), never a folder younger than ``LEFTOVER_AFTER_S``."""
    if busy():
        return []
    removed, now = [], time.time()
    try:
        leftovers = [p for p in copy.folder.parent.iterdir() if p.name.startswith(WORK_PREFIX)]
    except OSError:
        return []
    for leftover in leftovers:
        try:
            if (not leftover.is_dir() or leftover.is_symlink() or (leftover / MOVING).exists() or (keep and leftover == keep)
                    or now - leftover.stat().st_mtime < LEFTOVER_AFTER_S):
                continue
        except OSError:
            continue
        remove_tree(leftover)
        if not leftover.exists():
            removed.append(leftover)
            log(texts.LOG_SWEPT.format(folder=leftover))
    return removed
