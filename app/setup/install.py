"""Installing ffmpeg/ffprobe, yt-dlp and deno into the app's own programs folder (V7.3). No Qt: the setup window and
Settings → Programs run ``install`` in a background job (``app.setup.runner``).

For each download (``app.setup.sources``):
1. pin the "latest" address to the exact version it leads to (same site, https only);
2. read the SHA-256 checksum the publisher published for that version;
3. download into a hidden temporary folder inside the programs folder (``.setup-…``), over https with the
   certificates checked (``core.system.ssl_context``), never larger than ``MAX_BYTES``;
4. compare the checksums; take only the needed programs out of the zip, under names the app chooses;
5. Mac: mark them as programs, and check the publisher's signature where one is required (ffmpeg);
6. start each one with its version option and check the answer;
7. only then move them into the programs folder, never over an existing file.
Anything that fails, and Cancel, leaves nothing behind: the temporary folder is always deleted, and programs this
install already moved in are taken out again. Messages are in ``app.setup.texts``.

v.8.10.0, ``replace``: the app's own copy may give way to the new one (a broken copy, or a newer version). It is only
touched after step 6: it is set aside in a ``.setup-old-…`` folder, the new one moves in, and only then is the old one
deleted. If moving in fails, the old copy is put back; if the app ends right there, the next start puts it back
(``core.programs.put_back_unfinished``). ``newest``: nothing is downloaded when the app's own copy already
is the version the publisher offers.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import posixpath
import re
import shutil
import socket
import ssl
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlparse

from core import net, programs, proc, system
from core.errors import MultitoolError, ProcessFailed, ToolMissing

from . import sources, texts

CHUNK = 256 * 1024
TIMEOUT_S = 30                      # seconds until a connection must stand, and without an answer before it counts as lost
MAX_BYTES = 400 * 1024 * 1024       # far above any of these downloads (ffmpeg for Windows is ~115 MB)
MAX_TEXT = 1024 * 1024              # checksum files are a few kB
RUN_TIMEOUT_S = 120                 # a first start can be slow while a virus scanner looks at the new program
WORK_PREFIX = '.setup-'
OLD_PREFIX = programs.OLD_PREFIX    # the app's own copies set aside while their new ones move in (``_Aside``)
STALE_S = 24 * 3600                 # temporary folders left by a crash are deleted by a later install after this
USER_AGENT = 'Audio-Multitool-setup'
HEX64 = re.compile(r'(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])')
VERSION_NUMBER = re.compile(r'\d+(?:\.\d+)+')
REDIRECTS = (301, 302, 303, 307, 308)


class SetupFailed(MultitoolError):
    """A program could not be installed. The message says why in plain words; nothing was left behind.
    ``unreachable``: the site did not answer or refused (a mirror may still work); never for a wrong checksum."""

    def __init__(self, message: str, unreachable: bool = False, reason: str = ''):
        super().__init__(message)
        self.unreachable = unreachable
        self.reason = reason or message         # short, for the log line when a mirror is used


# ---------- the internet ----------

class _HttpsOnlyRedirects(net.Redirects):
    """Follows redirects only to https addresses (a download must never continue over plain http)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(urljoin(req.full_url, newurl)).scheme != 'https':
            raise SetupFailed(texts.NOT_HTTPS.format(host=_host(req.full_url)))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """Does not follow redirects: ``Web.pin`` reads where a "latest" address leads instead."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _host(url: str) -> str:
    return urlparse(url).hostname or url


def _unreachable(url: str, error: BaseException) -> SetupFailed:
    reason = getattr(error, 'reason', None) or error
    if isinstance(reason, ssl.SSLCertVerificationError):
        return SetupFailed(texts.NOT_SECURE.format(host=_host(url)), unreachable=True,
                           reason=texts.REASON_CERTIFICATE)
    return SetupFailed(texts.NO_CONNECTION.format(host=_host(url), reason=plain_reason(reason)), unreachable=True,
                       reason=str(reason))


def plain_reason(reason) -> str:
    """Why a connection failed, in plain words (V7.7). The system's own text ("[WinError 10060] A connection attempt
    failed because…") stays in ``SetupFailed.reason`` for the log."""
    if (isinstance(reason, TimeoutError) or getattr(reason, 'winerror', None) == 10060
            or 'timed out' in str(reason).lower()):
        return texts.REASON_TIMED_OUT
    if isinstance(reason, socket.gaierror):
        return texts.REASON_NO_NAME
    if isinstance(reason, ConnectionRefusedError):
        return texts.REASON_REFUSED
    if isinstance(reason, (ConnectionResetError, ConnectionAbortedError)):
        return texts.REASON_DROPPED
    return texts.REASON_NO_ANSWER


def _refused(url: str, error: urllib.error.HTTPError) -> SetupFailed:
    return SetupFailed(texts.HTTP_ERROR.format(host=_host(url), code=error.code), unreachable=True,
                       reason=texts.REASON_HTTP.format(code=error.code))


class Web:
    """The internet as the installer uses it: https only, certificates always checked, no waiting for addresses that
    lead nowhere (``core.net``). ``cancel`` (its ``check()``) is looked at all the while, also while connecting and
    waiting for an answer. The tests use a fake with the same three methods instead."""

    def __init__(self):
        context = system.ssl_context()
        self._follow = net.opener(context, _HttpsOnlyRedirects())
        self._stay = net.opener(context, _NoRedirects())

    def _open(self, opener, url: str, cancel=None):
        if urlparse(url).scheme != 'https':
            raise SetupFailed(texts.NOT_HTTPS.format(host=_host(url)))
        return opener.open(net.Request(url, agent=USER_AGENT, cancel=cancel), timeout=TIMEOUT_S)

    def pin(self, url: str, cancel=None) -> str:
        """Where a "latest" address leads (its first redirect: the exact version), or the address itself."""
        try:
            response = self._open(self._stay, url, cancel)
        except urllib.error.HTTPError as error:
            location = error.headers.get('Location') if error.code in REDIRECTS else None
            error.close()
            if location:
                return urljoin(url, location)
            raise _refused(url, error) from error
        except (OSError, http.client.HTTPException) as error:
            raise _unreachable(url, error) from error
        response.close()
        return url

    def text(self, url: str, cancel=None) -> str:
        """A small text file, such as a checksum list."""
        try:
            with self._open(self._follow, url, cancel) as response:
                data = response.read(MAX_TEXT + 1)
        except urllib.error.HTTPError as error:
            error.close()
            raise _refused(url, error) from error
        except (OSError, http.client.HTTPException) as error:
            raise _unreachable(url, error) from error
        data = data[:MAX_TEXT]
        if data[:2] in (b'\xff\xfe', b'\xfe\xff'):        # PowerShell may write its checksum lists as UTF-16
            return data.decode('utf-16', 'replace')
        return data.decode('utf-8', 'replace')

    def save(self, url: str, path: Path, progress, cancel) -> str:
        """Download ``url`` into ``path`` and return its SHA-256 (hex). ``progress(done_bytes, total_bytes or None)``
        after each piece. Raises SetupFailed for anything that goes wrong."""
        digest = hashlib.sha256()
        done = 0
        try:
            with self._open(self._follow, url, cancel) as response:
                length = response.headers.get('Content-Length', '')
                total = int(length) if length.isdigit() else None
                if total is not None and total > MAX_BYTES:
                    raise SetupFailed(texts.TOO_BIG.format(unit=posixpath.basename(urlparse(url).path)))
                progress(0, total)
                with open(path, 'xb') as out:
                    while True:
                        cancel.check()
                        piece = response.read(CHUNK)
                        if not piece:
                            break
                        done += len(piece)
                        if done > MAX_BYTES:
                            raise SetupFailed(texts.TOO_BIG.format(unit=posixpath.basename(urlparse(url).path)))
                        out.write(piece)
                        digest.update(piece)
                        progress(done, total)
        except urllib.error.HTTPError as error:
            error.close()
            raise _refused(url, error) from error
        except (urllib.error.URLError, ssl.SSLError, ConnectionError, TimeoutError, http.client.HTTPException) as error:
            raise _unreachable(url, error) from error
        if total is not None and done != total:
            raise SetupFailed(texts.CUT_OFF.format(unit=posixpath.basename(urlparse(url).path)), unreachable=True,
                              reason=texts.REASON_CUT_OFF)
        return digest.hexdigest()


# ---------- checks ----------

def _names(line: str, file: str) -> bool:
    for word in line.split():
        word = word.lstrip('*')         # sha256sum marks binary files with a '*'
        if word == file or word.endswith('/' + file) or word.endswith('\\' + file):
            return True
    return False


def published_sha256(text: str, file: str) -> str | None:
    """The SHA-256 a checksum file gives for ``file``: from the line that names it, else the one checksum of a file
    that holds only one (gyan.dev's file is just the checksum; Deno's Windows one is PowerShell's "Hash : …" list)."""
    for line in text.splitlines():
        found = HEX64.findall(line)
        if found and _names(line, file):
            return found[0].lower()
    every = {value.lower() for value in HEX64.findall(text)}
    return every.pop() if len(every) == 1 else None


def _take_out(archive: Path, member: str, target: Path, unit: str) -> None:
    """Copy the one file called ``member`` (anywhere in the zip) to ``target``. Only its contents are used: no name
    or folder from the zip ever reaches the disk."""
    def bad(problem):
        return SetupFailed(texts.BAD_ARCHIVE.format(unit=unit, problem=problem))
    try:
        with zipfile.ZipFile(archive) as bundle:
            matches = [info for info in bundle.infolist() if not info.is_dir()
                       and PurePosixPath(info.filename.replace('\\', '/')).name == member]
            if not matches:
                raise bad(texts.ARCHIVE_MISSING.format(file=member))
            if len(matches) > 1:
                raise bad(texts.ARCHIVE_TWICE.format(file=member))
            if matches[0].file_size > MAX_BYTES:
                raise SetupFailed(texts.TOO_BIG.format(unit=unit))
            with bundle.open(matches[0]) as source, open(target, 'xb') as out:
                shutil.copyfileobj(source, out, CHUNK)          # zipfile checks the zip's own CRC at the end
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, EOFError, NotImplementedError) as error:
        raise bad(texts.ARCHIVE_DAMAGED) from error


def _take_all(archive: Path, member: str, target: Path, unit: str) -> Path:
    """Unpack a whole program folder (v.8.6.2) into the new folder ``target``; return its program, ``member`` at the
    top of the zip. Names inside the zip are used only below ``target``: one that would lead out of it, an absolute one
    or a too large total refuses the whole download."""
    def bad(problem):
        return SetupFailed(texts.BAD_ARCHIVE.format(unit=unit, problem=problem))
    try:
        with zipfile.ZipFile(archive) as bundle:
            files = [info for info in bundle.infolist() if not info.is_dir()]
            if sum(info.file_size for info in files) > MAX_BYTES:
                raise SetupFailed(texts.TOO_BIG.format(unit=unit))
            target.mkdir()
            for info in files:
                parts = PurePosixPath(info.filename.replace('\\', '/')).parts
                if not parts or parts[0] in ('/', '') or ':' in parts[0] or any(p in ('.', '..') for p in parts):
                    raise bad(texts.ARCHIVE_DAMAGED)
                out_path = target.joinpath(*parts)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(info) as source, open(out_path, 'xb') as out:
                    shutil.copyfileobj(source, out, CHUNK)
    except FileExistsError as error:
        raise bad(texts.ARCHIVE_DAMAGED) from error
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, EOFError, NotImplementedError) as error:
        raise bad(texts.ARCHIVE_DAMAGED) from error
    program = target / member
    if not program.is_file():
        raise bad(texts.ARCHIVE_MISSING.format(file=member))
    return program


def _check_signature(path: Path, program: str, team: str) -> None:
    """Mac: the program must carry a valid signature made by the publisher's Apple Developer team."""
    codesign = '/usr/bin/codesign'
    try:
        valid = proc.run([codesign, '--verify', '--strict', path], timeout=60, check=False)
        about = proc.run([codesign, '-d', '--verbose=2', path], timeout=60, check=False)
    except (ToolMissing, ProcessFailed) as error:
        raise SetupFailed(texts.BAD_SIGNATURE.format(program=program)) from error
    lines = (about.stderr + '\n' + about.stdout).splitlines()
    if valid.returncode or about.returncode or f'TeamIdentifier={team}' not in (line.strip() for line in lines):
        raise SetupFailed(texts.BAD_SIGNATURE.format(program=program))


def _tail(text: str, lines: int = 4) -> str:
    return ' '.join(text.strip().splitlines()[-lines:])[:400]


def check_runs(path: Path, program: str, cancel=None) -> str:
    """Start the program with its version option; return the first line of its answer. Raises SetupFailed when it
    does not start, fails, or answers something unexpected (not that program)."""
    flag, pattern = sources.VERSION_CHECK[program]
    try:
        result = proc.run([path, flag], cancel=cancel, timeout=RUN_TIMEOUT_S, check=False)
    except (ToolMissing, ProcessFailed) as error:
        raise SetupFailed(texts.DOES_NOT_RUN.format(program=program, output=error)) from error
    answer = (result.stdout or result.stderr).strip()
    first = answer.splitlines()[0] if answer else ''
    if result.returncode or not re.match(pattern, first):
        output = _tail(result.stderr or result.stdout) or f'exit code {result.returncode}'
        raise SetupFailed(texts.DOES_NOT_RUN.format(program=program, output=output))
    return first


# ---------- files ----------

def _remove_tree(folder: Path) -> None:
    """Delete one of the installer's own temporary folders. On Windows a virus scanner may hold a program that just
    ran for a moment, so it tries a few times; what is still left is deleted by a later install (``_sweep``)."""
    for attempt in range(5):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(0.4)


def _sweep(target: Path) -> None:
    """Delete temporary folders a crash or force-quit left behind (older than a day, so never a running install's)."""
    now = time.time()
    for leftover in target.glob(WORK_PREFIX + '*'):
        try:
            if leftover.is_dir() and now - leftover.stat().st_mtime > STALE_S:
                if leftover.name.startswith(OLD_PREFIX):
                    programs.put_back(leftover)
                _remove_tree(leftover)
        except OSError:
            pass


def _place(source: Path, target: Path, program: str) -> None:
    """Move a checked program into the programs folder, never over an existing file."""
    for attempt in range(10):
        try:
            if system.IS_WINDOWS:
                os.rename(source, target)           # refuses when the target exists
            else:
                try:
                    os.link(source, target)         # refuses when the target exists
                except FileExistsError:
                    raise
                except OSError:                     # a drive without hard links
                    if target.exists():
                        raise FileExistsError(target)
                    os.rename(source, target)
                    return
                os.unlink(source)
            return
        except FileExistsError as error:
            raise SetupFailed(texts.ALREADY_THERE.format(program=program, folder=target.parent)) from error
        except PermissionError:
            if not system.IS_WINDOWS or attempt == 9:
                raise
            time.sleep(0.5)                         # a virus scanner is still looking at the program that just ran


def _move(source: Path, target: Path) -> None:
    """Rename one of the app's own programs, waiting a few seconds for a virus scanner to let go of it."""
    for attempt in range(10):
        try:
            os.rename(source, target)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.5)


class _Aside:
    """The app's own copies a new one takes the place of (v.8.10.0): renamed into a ``.setup-old-…`` folder beside them,
    then deleted once every new program is in place, or put back when that failed."""

    def __init__(self, target: Path, log):
        self.target, self.log = target, log
        self.folder: Path | None = None
        self.moved: list[tuple[Path, Path, str]] = []

    def take(self, path: Path, program: str) -> None:
        if not os.path.lexists(path):
            return
        if self.folder is None:
            self.folder = Path(tempfile.mkdtemp(prefix=OLD_PREFIX, dir=self.target))
        kept = self.folder / path.name
        try:
            _move(path, kept)
        except PermissionError as error:        # Windows: a program in that folder is running (a download)
            raise SetupFailed(texts.BUSY.format(program=program)) from error
        self.moved.append((path, kept, program))

    def put_back(self) -> None:
        for path, kept, program in reversed(self.moved):
            try:
                _move(kept, path)
            except OSError as error:            # its folder stays, so nothing is lost before the next clean-up
                self.log(texts.LOG_NOT_PUT_BACK.format(program=program, folder=self.folder, reason=error))
                self.folder = None
        self.drop()

    def drop(self) -> None:
        """Delete what is left. Renamed first: half deleted, it must never pass for a copy that can go back."""
        if self.folder is None:
            return
        done = self.folder.with_name(self.folder.name.replace(OLD_PREFIX, WORK_PREFIX + 'done-'))
        try:
            os.rename(self.folder, done)
        except OSError:
            done = self.folder
        _remove_tree(done)


# ---------- installing ----------

class _Progress:
    """Turns bytes into the job's percentage and message, at most once per percent (downloads are 90% of the bar)."""

    def __init__(self, report, count: int):
        self.report, self.count, self.index, self._last = report, count, 0, None

    def __call__(self, done: int, total: int | None):
        mb_done = done // (1024 * 1024)
        if total:
            share = (self.index + done / total) / self.count
            key = (self.index, int(share * 100))
            message = texts.STATUS_DOWNLOADING.format(done=mb_done, total=max(1, round(total / (1024 * 1024))))
            percent = share * 90
        else:
            key = (self.index, mb_done)
            message = texts.STATUS_DOWNLOADING_SIZE_UNKNOWN.format(done=mb_done)
            percent = None
        if key != self._last:
            self._last = key
            self.report(percent, message)


def _release_file(web, download, publisher: str, cancel) -> tuple[str, str, str | None]:
    """A GitHub release (API address) → (download address, file name, the SHA-256 GitHub lists for it or None)."""
    problem = SetupFailed(texts.NO_RELEASE_FILE.format(publisher=publisher, pattern=download.asset))
    try:
        release = json.loads(web.text(download.url, cancel))
    except ValueError as error:
        raise problem from error
    assets = release.get('assets') if isinstance(release, dict) else None
    matches = [asset for asset in assets or [] if isinstance(asset, dict)
               and re.fullmatch(download.asset, str(asset.get('name', '')))]
    if len(matches) != 1:
        raise problem
    digest = str(matches[0].get('digest') or '')
    expected = digest[7:].lower() if digest.lower().startswith('sha256:') and HEX64.fullmatch(digest[7:]) else None
    return str(matches[0].get('browser_download_url', '')), str(matches[0]['name']), expected


def _is_version(version: str | None, address: str) -> bool:
    """Is ``version`` (a program's answer: "deno 2.5.4 (stable…)") the one in a download's exact address?"""
    number = VERSION_NUMBER.search(version or '')
    return number is not None and re.search(rf'(?<![\d.]){re.escape(number.group())}(?!\.?\d)',
                                            urlparse(address).path) is not None


def _fetch(web, download, unit_key: str, publisher: str, wanted, work: Path, index: int, progress: _Progress, cancel,
           log, have: dict) -> dict:
    """Steps 1-5 for one download; returns {program: checked file in the temporary folder}. ``have``: versions of the
    app's own copies; nothing is downloaded when they already are the one offered."""
    unit = texts.UNIT_NAMES[unit_key]
    progress.report(None, texts.STATUS_CONNECTING)      # until the first piece of the download is here
    if download.asset:                              # a GitHub release: its file and checksum come from GitHub's list
        pinned, file, expected = _release_file(web, download, publisher, cancel)
        home = 'github.com'
    else:
        pinned = web.pin(download.url, cancel)
        file, expected, home = posixpath.basename(urlparse(pinned).path), None, _host(download.url)
    if urlparse(pinned).scheme != 'https':
        raise SetupFailed(texts.NOT_HTTPS.format(host=_host(download.url)))
    if _host(pinned) != home:
        raise SetupFailed(texts.MOVED.format(unit=unit, host=_host(pinned)))
    ours = [program for program, _ in download.files if program in wanted]
    if all(_is_version(have.get(program), pinned) for program in ours):
        for program in ours:
            log(texts.LOG_ALREADY_NEWEST.format(program=program, version=have[program]))
        return {}
    log(texts.LOG_SOURCE.format(file=file, url=pinned))
    if not download.asset:
        expected = published_sha256(web.text(download.checksum_url(pinned), cancel), file)
    if not expected:
        raise SetupFailed(texts.NO_CHECKSUM.format(publisher=publisher, file=file))
    cancel.check()
    saved = work / f'download-{index}'               # the app's own name, never one from the internet
    progress.index = index
    actual = web.save(pinned, saved, progress, cancel)
    progress.report(None, texts.STATUS_CHECKING)
    if actual.lower() != expected:
        raise SetupFailed(texts.BAD_CHECKSUM.format(unit=unit, publisher=publisher))
    log(texts.LOG_CHECKSUM_OK.format(file=file, sha256=expected))
    ready = {}
    for program, member in download.files:
        if program not in wanted:
            continue
        path = work / programs.file_name(program)
        if download.whole:
            path = _take_all(saved, member, work / program, unit)
        elif member:
            _take_out(saved, member, path, unit)
        else:
            os.replace(saved, path)
        if not system.IS_WINDOWS:
            os.chmod(path, 0o755)
        if download.team:
            _check_signature(path, program, download.team)
            log(texts.LOG_SIGNATURE_OK.format(program=program, team=download.team))
        ready[program] = (path, download.whole)
        cancel.check()
    if saved.exists():
        saved.unlink()
    return ready


def _fetch_all(web, downloads, unit: str, publisher: str, wanted, work: Path, report, cancel, log, have) -> dict:
    work.mkdir()
    progress = _Progress(report, len(downloads))
    ready = {}
    for index, download in enumerate(downloads):
        ready.update(_fetch(web, download, unit, publisher, wanted, work, index, progress, cancel, log, have))
    return ready


def _own_versions(downloads, wanted, target: Path, cancel) -> dict[str, str]:
    """What the app's own copies answer when asked for their version (one that does not start is left out)."""
    have = {}
    for download in downloads:
        for program, _ in download.files:
            path = (target / program if download.whole else target) / programs.file_name(program)
            if program in wanted and path.is_file():
                try:
                    have[program] = check_runs(path, program, cancel)
                except SetupFailed:
                    pass
    return have


def install(unit: str, *, only=None, replace=False, newest=False, cancel=None, report=lambda progress, message=None: None,
            log=lambda text: None, web=None, folder=None) -> list[Path]:
    """Install a group's programs (``only``: just these of them) into the programs folder; return where they went.

    ``replace``: the app's own copy of these programs may be replaced (see the top of this file); without it one that
    is already there is an error. ``newest``: a copy that already is the newest version is left alone (then it is not in
    the returned list).

    Raises SetupFailed with a plain message, or Cancelled; either way nothing new is left behind. Runs in a
    background job: ``report(percent or None, message)`` and ``log(text)`` are the job's, ``cancel`` its token."""
    recipe = sources.recipe(unit)
    if recipe is None:
        raise SetupFailed(texts.NOT_HERE.format(unit=texts.UNIT_NAMES[unit], manual=sources.manual(unit)))
    wanted = [name for name in sources.UNITS[unit] if only is None or name in only]
    downloads = [d for d in recipe.downloads if any(program in wanted for program, _ in d.files)]
    if not downloads:
        log(texts.LOG_NOTHING_TO_DO.format(unit=texts.UNIT_NAMES[unit]))
        return []
    cancel = cancel or proc.CancelToken()
    web = web or Web()
    target = Path(folder) if folder else programs.folder()
    folder_build = {program for d in downloads if d.whole for program, _ in d.files}
    for program in () if replace else wanted:
        if (target / (program if program in folder_build else programs.file_name(program))).exists():
            raise SetupFailed(texts.ALREADY_THERE.format(program=program, folder=target))
    target.mkdir(parents=True, exist_ok=True)
    _sweep(target)
    work = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=target))
    placed: list[Path] = []
    aside = _Aside(target, log)
    try:
        have = _own_versions(downloads, wanted, target, cancel) if newest else {}
        try:
            ready = _fetch_all(web, downloads, unit, sources.shown(recipe.publisher), wanted, work / 'first', report,
                               cancel, log, have)
        except SetupFailed as error:
            mirror = [d for d in recipe.mirror if any(program in wanted for program, _ in d.files)]
            if not (error.unreachable and mirror):
                raise
            log(texts.LOG_MIRROR.format(publisher=sources.shown(recipe.publisher), reason=error.reason,
                                        mirror=sources.shown(recipe.mirror_publisher)))
            ready = _fetch_all(web, mirror, unit, sources.shown(recipe.mirror_publisher), wanted, work / 'mirror',
                               report, cancel, log, have)
        for program, (path, _) in ready.items():
            report(92, texts.STATUS_TESTING.format(program=program))
            log(texts.LOG_RUNS.format(program=program, version=check_runs(path, program, cancel)))
        cancel.check()
        if not ready:
            report(100, texts.ALREADY_NEWEST.format(unit=texts.UNIT_NAMES[unit]))
            return []
        report(98, texts.STATUS_PLACING)
        for program, (path, whole) in ready.items():
            source = path.parent if whole else path
            destination = target / (program if whole else programs.file_name(program))
            if replace:
                aside.take(destination, program)
            _place(source, destination, program)
            placed.append(destination)
            log(texts.LOG_PLACED.format(program=program, folder=target))
        aside.drop()
        return placed
    except BaseException:
        for path in placed:                 # this install's own programs: all or nothing
            try:
                if path.is_dir():
                    _remove_tree(path)
                else:
                    path.unlink()
            except OSError:
                pass
        aside.put_back()
        raise
    finally:
        _remove_tree(work)
