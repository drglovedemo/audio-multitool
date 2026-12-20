"""Hand files to the copy of the app that is already running, before Qt is loaded (V5.9, docs/performance-audit.md P1).

Explorer starts one copy of the app per opened song. Each copy only has to pass its file to the running copy and quit,
so this module does that with Python's own socket (macOS) or named pipe (Windows), the same channel ``QLocalServer``
listens on in ``app.single``. Loading Qt for it took most of each copy's ~0.18 s on the Mac.

``send`` answers True only when the running copy has the files. Anything else (nobody running, a crashed copy's
leftover socket, a busy pipe, an unusual temp folder) answers False and ``app.main`` falls back to ``single.claim``,
the Qt way that also takes the lock and starts listening. Nothing is sent twice: once the message is written, the
answer is True, even if the running copy is slow to say "ok".
"""
from __future__ import annotations

import getpass
import json
import os
import re
import socket
import time

from core import system
from . import focus

NAME_ENV = 'AUDIO_MULTITOOL_INSTANCE'     # another name for the socket (tests, a test copy of the app)
CONNECT_S = 1.0                           # reaching the running copy
REPLY_S = 3.0                             # waiting for its "ok" (the files are in its queue)


def server_name() -> str:
    """The socket's name: one per user (and per test, through ``AUDIO_MULTITOOL_INSTANCE``)."""
    name = os.environ.get(NAME_ENV) or f'AudioMultitool-{getpass.getuser()}'
    return re.sub(r'[^A-Za-z0-9_.-]', '_', name)


def message(paths, queue: bool = False) -> bytes:
    """One JSON line: the files and when this copy started (``Incoming`` uses it to keep a selection together).
    ``queue`` (v.8.7.0, right-click → Add to queue): the files only join the end of the queue."""
    data = {'files': [str(p) for p in paths], 'started': system.process_started()}
    if queue:
        data['queue'] = True
    return json.dumps(data).encode() + b'\n'


def socket_path(name: str) -> str | None:
    """Where ``QLocalServer.listen(name)`` puts its socket on a Mac or Linux: Qt's temp folder + the name. Qt uses
    ``TMPDIR``; without it a Mac asks the system for the folder, which Python cannot, so None (the Qt way is used)."""
    folder = os.environ.get('TMPDIR') or (None if system.IS_MAC else '/tmp')
    return os.path.join(folder, name) if folder else None


def send(paths, name: str | None = None, queue: bool = False) -> bool:
    """Give the running copy ``paths`` (an empty list brings its window forward). True: it has them, quit now."""
    name = name or server_name()
    data = message(paths, queue)
    if not queue:
        focus.allow_foreground()             # this copy was just started by a click: the running one may take the front
    if system.IS_WINDOWS:
        return _send_pipe(rf'\\.\pipe\{name}', data)
    path = socket_path(name)
    return path is not None and _send_unix(path, data)


def _send_unix(path: str, data: bytes) -> bool:
    if not hasattr(socket, 'AF_UNIX'):
        return False
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(CONNECT_S)
        try:
            connection.connect(path)
            connection.sendall(data)
        except OSError:                      # nobody listens (not running, or a crashed copy's socket), too slow
            return False
        try:
            connection.settimeout(REPLY_S)
            connection.recv(16)              # its "ok"; the files are read even without it
        except OSError:
            pass
        return True


def _send_pipe(pipe: str, data: bytes) -> bool:
    try:
        import _winapi                       # what Python's own multiprocessing uses for named pipes
    except ImportError:
        return False
    try:
        try:
            handle = _winapi.CreateFile(pipe, _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, _winapi.NULL,
                                        _winapi.OPEN_EXISTING, 0, _winapi.NULL)
        except OSError as error:
            if getattr(error, 'winerror', None) != _winapi.ERROR_PIPE_BUSY:
                return False                 # no running copy
            _winapi.WaitNamedPipe(pipe, int(CONNECT_S * 1000))
            handle = _winapi.CreateFile(pipe, _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, _winapi.NULL,
                                        _winapi.OPEN_EXISTING, 0, _winapi.NULL)
    except OSError:
        return False
    try:
        try:
            written, _ = _winapi.WriteFile(handle, data)
        except OSError:
            return False
        if written != len(data):
            return False
        end = time.monotonic() + REPLY_S
        while time.monotonic() < end:        # wait for its "ok" without a read that could hang
            try:
                if _winapi.PeekNamedPipe(handle, 0)[0]:
                    break
            except OSError:
                break
            time.sleep(0.005)
        return True
    finally:
        _winapi.CloseHandle(handle)
