"""Running ffmpeg, ffprobe and yt-dlp.

Programs are always started directly (never through a shell), without a console
window, with UTF-8 text. Cancelling kills the whole process tree, so a yt-dlp
download also stops the ffmpeg it started. On Windows they also end when the app
does, however it ends (``core.winjob``, v.8.10.0).
"""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import threading
from pathlib import Path
from types import GeneratorType

from . import programs, settings, texts
from .errors import Cancelled, ProcessFailed, TooSlow, ToolMissing, ToolNotFound

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
# Start every program with no console window (Windows) or as the leader of its own process group
# (Mac), so that cancelling can stop the program together with everything it started.
_POPEN_EXTRA = {'creationflags': NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}
KILL_IS_SLOW = os.name == 'nt'      # taskkill (about 0.3 s), for programs without a job object; a Mac sends one signal
TOOLS = ('ffmpeg', 'ffprobe', 'yt-dlp')


def _no_system_boxes():
    """A damaged program file must be an error the app reports, not a Windows box ("Unsupported 16-Bit Application")
    that also holds the job until someone presses OK (v.8.10.0). Programs started from here inherit the setting."""
    if os.name == 'nt':
        import ctypes
        fail_critical_errors = 0x0001               # SEM_FAILCRITICALERRORS: hand the error back to the caller
        kernel = ctypes.windll.kernel32
        kernel.SetErrorMode(kernel.GetErrorMode() | fail_critical_errors)


_no_system_boxes()


_found: dict[tuple, str] = {}


def _which(name: str) -> str | None:
    """shutil.which, remembered: a PATH search costs a few ms on Windows and runs for every
    ffmpeg/ffprobe call. A remembered program that has since disappeared is looked up again;
    a program that was not found is not remembered, so installing it later works."""
    key = (name, os.environ.get('PATH', ''), os.environ.get('PATHEXT', ''))
    found = _found.get(key)
    if found and os.path.isfile(found):
        return found
    found = shutil.which(name)
    if found:
        _found[key] = found
    return found


def exe(name: str) -> str:
    """Full path of an external program: the path set in Settings, else the app's own programs folder
    (``core.programs``, V7.3), else PATH. A path set in Settings that does not exist is an error, not skipped: the
    owner chose that copy on purpose."""
    configured = (settings.current().get('tool_paths') or {}).get(name) or ''
    if configured:
        if Path(configured).is_file():
            return str(Path(configured))
        found = _which(configured)
        if found:
            return found
        raise ToolMissing(texts.PATH_GONE.format(name=name, path=configured))
    own = programs.installed(name)
    if own is not None:
        return str(own)
    found = _which(name)
    if not found:
        raise ToolNotFound(texts.NOT_FOUND.format(name=name))
    return found


def kill_tree(process: subprocess.Popen):
    """End a program and everything it started. At once for programs started here; for others Windows' ``taskkill`` takes
    about 0.3 s."""
    job = getattr(process, 'job', None)
    if job is not None and job.kill():
        return
    if process.poll() is not None:
        return
    if os.name == 'nt':
        try:
            subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                           capture_output=True, creationflags=NO_WINDOW, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass                            # at least the program itself is ended below
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)      # the program and everything it started
        except (ProcessLookupError, PermissionError):
            pass
    if process.poll() is None:
        try:
            process.kill()
        except PermissionError:             # it is ending at this very moment
            pass


class CancelToken:
    """Shared between a job and the programs it runs. cancel() stops all of them."""

    def __init__(self):
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._processes: set[subprocess.Popen] = set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self):
        """Stop everything, without waiting: Cancel and closing the window call this on the window's own thread.

        A program that starts meanwhile is stopped by ``attach``: the mark is set first, and attach adds first and looks
        at the mark after, so one of the two always sees it."""
        self._event.set()
        with self._lock:
            processes = list(self._processes)
        for process in processes:
            job = getattr(process, 'job', None)
            if job is not None and job.kill():
                continue
            if KILL_IS_SLOW:                # each on a thread of its own; not daemons: the app ends only after them
                threading.Thread(target=kill_tree, args=(process,), name='stop-program', daemon=False).start()
            else:
                kill_tree(process)

    def check(self):
        if self._event.is_set():
            raise Cancelled()

    def attach(self, process: subprocess.Popen):
        with self._lock:
            self._processes.add(process)
        if self._event.is_set():
            kill_tree(process)

    def detach(self, process: subprocess.Popen):
        with self._lock:
            self._processes.discard(process)


def _tail(text: str, lines: int = 6) -> str:
    return '\n'.join(text.strip().splitlines()[-lines:])


def _env():
    env = dict(os.environ)
    env['PYTHONUTF8'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    # Programs the app started find the app's own programs first, in the same order as exe(): yt-dlp looks for deno
    # (and an ffmpeg it is not given) on PATH.
    own = programs.folder()
    if own.is_dir():
        env['PATH'] = os.pathsep.join(filter(None, (str(own), env.get('PATH', ''))))
    return env


def is_damaged_exe(path) -> bool:
    """Windows: an ``.exe`` file that is not a Windows program (no "MZ" and "PE" marks), e.g. a broken download.
    Starting two of those at the same moment can end the whole app without a message: Windows takes them for 16-bit
    programs, and its own code for that is not safe on two threads (docs/lessons.md). What cannot be read here
    is left for Windows to judge."""
    if os.name != 'nt' or not str(path).lower().endswith('.exe'):
        return False
    try:
        with open(path, 'rb') as file:
            head = file.read(64)
            if len(head) < 64 or head[:2] != b'MZ':
                return True
            file.seek(int.from_bytes(head[60:64], 'little'))
            return file.read(4) != b'PE\0\0'
    except OSError:
        return False


def _start(args: list[str], **options) -> subprocess.Popen:
    """Start a program with its output on pipes; ToolMissing when it cannot be started. ``_let_go`` when it is over."""
    if is_damaged_exe(args[0]):
        raise ToolMissing(texts.CANNOT_START.format(program=args[0], reason=texts.NOT_A_PROGRAM))
    options = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.PIPE, 'stderr': subprocess.PIPE, 'env': _env(), **options}
    try:
        process = _start_in_job(args, options) if os.name == 'nt' else None
        return process or subprocess.Popen(args, **options, **_POPEN_EXTRA)
    except OSError as error:
        raise ToolMissing(texts.CANNOT_START.format(program=args[0], reason=error)) from error


def _start_in_job(args: list[str], options: dict) -> subprocess.Popen | None:
    """Windows: the program in a job object of its own, so that it and everything it starts can be ended at once and end
    with the app. It is started paused and only runs once it is in the job, so it cannot start anything outside it.
    None: Windows refused, start it the plain way."""
    from . import winjob
    job = winjob.Job.new()
    if job is None:
        return None
    try:
        process = subprocess.Popen(args, creationflags=NO_WINDOW | winjob.CREATE_SUSPENDED, **options)
    except BaseException:
        job.release()
        raise
    if job.add(process):
        process.job = job
    else:
        job.release()                       # it runs without one; kill_tree then asks taskkill
    if winjob.resume(process):
        return process
    process.kill()
    process.communicate()
    _let_go(process)
    return None


def _let_go(process: subprocess.Popen):
    job = getattr(process, 'job', None)
    if job is not None:
        job.release()


def run(args, *, cancel: CancelToken | None = None, timeout: float | None = None,
        check: bool = True, text: bool = True) -> subprocess.CompletedProcess:
    """Run a program to completion and return its decoded output (``text=False``: stdout as bytes)."""
    args = [str(a) for a in args]
    if cancel:
        cancel.check()
    process = _start(args)
    if cancel:
        cancel.attach(process)
    try:
        out, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        process.communicate()
        raise TooSlow(texts.TOO_SLOW.format(program=Path(args[0]).stem, seconds=timeout))
    finally:
        if process.poll() is None:
            kill_tree(process)
        _let_go(process)
        if cancel:
            cancel.detach(process)
    result = subprocess.CompletedProcess(args, process.returncode,
                                         out.decode('utf-8', 'replace') if text else out, err.decode('utf-8', 'replace'))
    if cancel:
        cancel.check()
    if check and result.returncode:
        raise ProcessFailed(texts.FAILED.format(program=Path(args[0]).stem, code=result.returncode,
                                                output=_tail(result.stderr or (result.stdout if text else ''))))
    return result


def stream(args, *, on_stdout=None, on_stderr=None, cancel: CancelToken | None = None, cwd=None) -> int:
    """Run a program, calling on_stdout/on_stderr with each output line as it arrives.

    Returns the exit code. Raises Cancelled if the token was cancelled.
    """
    args = [str(a) for a in args]
    if cancel:
        cancel.check()
    process = _start(args, cwd=cwd, text=True, encoding='utf-8', errors='replace', bufsize=1)
    if cancel:
        cancel.attach(process)

    def pump(pipe, callback):
        for line in pipe:
            if callback:
                callback(line.rstrip('\r\n'))

    reader = threading.Thread(target=pump, args=(process.stderr, on_stderr), daemon=True)
    reader.start()
    try:
        pump(process.stdout, on_stdout)
        process.wait()
        reader.join()
    finally:
        if process.poll() is None:
            kill_tree(process)
            process.wait()
        reader.join(timeout=5)
        process.stdout.close()
        process.stderr.close()
        _let_go(process)
        if cancel:
            cancel.detach(process)
    if cancel:
        cancel.check()
    return process.returncode


def stream_bytes(args, on_chunk, *, on_stderr=None, cancel: CancelToken | None = None,
                 chunk_size: int = 65536) -> int:
    """Run a program and call ``on_chunk(data)`` with raw stdout bytes as they arrive.

    For raw audio (e.g. ffmpeg writing f32le to stdout), where ``stream`` would split text lines.
    Chunks are at most ``chunk_size`` bytes and may be any length (not aligned to audio frames).
    ``on_chunk`` may block: the program then waits too (the pipe fills up). stderr lines go to
    ``on_stderr`` from a helper thread. Same rules as ``stream``: no shell, no console window,
    the whole process tree is killed on cancel. Returns the exit code; raises Cancelled if cancelled.
    """
    args = [str(a) for a in args]
    if cancel:
        cancel.check()
    process = _start(args)
    if cancel:
        cancel.attach(process)

    def pump_errors():
        for raw in process.stderr:
            if on_stderr:
                on_stderr(raw.decode('utf-8', 'replace').rstrip('\r\n'))

    reader = threading.Thread(target=pump_errors, daemon=True)
    reader.start()
    try:
        while True:
            data = process.stdout.read1(chunk_size)
            if not data:
                break
            on_chunk(data)
        process.wait()
        reader.join()
    finally:
        if process.poll() is None:
            kill_tree(process)
            process.wait()
        reader.join(timeout=5)
        process.stdout.close()
        process.stderr.close()
        _let_go(process)
        if cancel:
            cancel.detach(process)
    if cancel:
        cancel.check()
    return process.returncode


def feed(args, chunks, *, on_stderr=None, cancel: CancelToken | None = None) -> int:
    """Run a program and write every piece of bytes of ``chunks`` to its stdin (raw audio for ffmpeg, say).

    The program sets the pace: the next piece is asked for once it took the last one. Same rules as ``stream_bytes``. A program
    that ends before it took everything is an error (ProcessFailed with its last words), as is whatever ``chunks`` raises.
    Cancel ends the program, also while a write waits for it; a source that waits itself must look at the token too. A generator is
    closed before this returns or raises: what it has open would else stay until nobody remembers the error any more.
    Returns the exit code.
    """
    args = [str(a) for a in args]
    if cancel:
        cancel.check()
    process = _start(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    if cancel:
        cancel.attach(process)
    said: list[str] = []

    def pump_errors():
        for raw in process.stderr:
            said.append(raw.decode('utf-8', 'replace').rstrip('\r\n'))
            del said[:-20]
            if on_stderr:
                on_stderr(said[-1])

    reader = threading.Thread(target=pump_errors, daemon=True)
    reader.start()
    early = False
    try:
        for data in chunks:
            try:
                process.stdin.write(data)
            except OSError:                     # nobody reads any more (Windows: EINVAL, elsewhere EPIPE)
                early = True
                break
        try:
            process.stdin.close()               # what is still in the buffer goes too
        except OSError:
            early = True
        process.wait()
        reader.join()
    finally:
        if process.poll() is None:
            kill_tree(process)
            process.wait()
        reader.join(timeout=5)
        try:
            process.stdin.close()
        except OSError:
            pass
        process.stderr.close()
        _let_go(process)
        if cancel:
            cancel.detach(process)
        if isinstance(chunks, GeneratorType):
            chunks.close()
    if cancel:
        cancel.check()
    if early:
        raise ProcessFailed(texts.FAILED.format(program=Path(args[0]).stem, code=process.returncode, output=_tail('\n'.join(said))))
    return process.returncode


def version(name: str) -> str:
    """First line of a program's version output, e.g. 'ffmpeg version N-121938...'."""
    flag = '--version' if name in ('yt-dlp', 'deno') else '-version'
    result = run([exe(name), flag], timeout=30)
    text = (result.stdout or result.stderr).strip()
    if not text:
        return '(no version output)'
    first = text.splitlines()[0]
    # 'ffmpeg version N-1219... Copyright (c) ...' -> 'N-1219...'
    match = re.match(r'\S+ version (\S+)', first)
    return match.group(1) if match else first
