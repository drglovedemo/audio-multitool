"""Running ffmpeg, ffprobe and yt-dlp.

Programs are always started directly (never through a shell), without a console
window, with UTF-8 text. Cancelling kills the whole process tree, so a yt-dlp
download also stops the ffmpeg it started. A token made with ``CancelToken(kill=kill_one)`` kills only
the program itself, at once: for the Player's ffmpeg, which starts nothing.
"""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import threading
from pathlib import Path

from . import programs, settings, texts
from .errors import Cancelled, ProcessFailed, ToolMissing

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
# Start every program with no console window (Windows) or as the leader of its own process group
# (Mac), so that cancelling can stop the program together with everything it started.
_POPEN_EXTRA = {'creationflags': NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}
TOOLS = ('ffmpeg', 'ffprobe', 'yt-dlp')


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
        raise ToolMissing(texts.NOT_FOUND.format(name=name))
    return found


def kill_tree(process: subprocess.Popen):
    if process.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                       capture_output=True, creationflags=NO_WINDOW)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)      # the program and everything it started
        except (ProcessLookupError, PermissionError):
            pass
    if process.poll() is None:
        process.kill()


def kill_one(process: subprocess.Popen):
    """Kill one program at once, without looking for programs it started (V8.6.1). Only for programs that start none,
    such as ffmpeg decoding for the Player: on Windows ``kill_tree`` waits ~240 ms for ``taskkill /T``, this ~13 ms."""
    if process.poll() is None:
        try:
            process.kill()
        except OSError:                     # it ended in the meantime
            pass


class CancelToken:
    """Shared between a job and the programs it runs. cancel() stops all of them, with ``kill`` (default
    ``kill_tree``: the program and everything it started)."""

    def __init__(self, kill=None):
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._processes: set[subprocess.Popen] = set()
        self._kill = kill

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self):
        self._event.set()
        with self._lock:
            processes = list(self._processes)
        for process in processes:
            self.kill(process)

    def kill(self, process: subprocess.Popen):
        """Stop one of this token's programs the way the token was made for."""
        (self._kill or kill_tree)(process)

    def check(self):
        if self._event.is_set():
            raise Cancelled()

    def attach(self, process: subprocess.Popen):
        with self._lock:
            self._processes.add(process)
        if self._event.is_set():
            self.kill(process)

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


def run(args, *, cancel: CancelToken | None = None, timeout: float | None = None,
        check: bool = True, text: bool = True) -> subprocess.CompletedProcess:
    """Run a program to completion and return its decoded output (``text=False``: stdout as bytes)."""
    args = [str(a) for a in args]
    if cancel:
        cancel.check()
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, env=_env(), **_POPEN_EXTRA)
    except OSError as error:
        raise ToolMissing(texts.CANNOT_START.format(program=args[0], reason=error)) from error
    if cancel:
        cancel.attach(process)
    try:
        out, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        process.communicate()
        raise ProcessFailed(texts.TOO_SLOW.format(program=Path(args[0]).stem, seconds=timeout))
    finally:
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
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, env=_env(), cwd=cwd, **_POPEN_EXTRA,
                                   text=True, encoding='utf-8', errors='replace', bufsize=1)
    except OSError as error:
        raise ToolMissing(texts.CANNOT_START.format(program=args[0], reason=error)) from error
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
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, env=_env(), **_POPEN_EXTRA)
    except OSError as error:
        raise ToolMissing(texts.CANNOT_START.format(program=args[0], reason=error)) from error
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
            (cancel.kill if cancel else kill_tree)(process)
            process.wait()
        reader.join(timeout=5)
        process.stdout.close()
        process.stderr.close()
        if cancel:
            cancel.detach(process)
    if cancel:
        cancel.check()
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
