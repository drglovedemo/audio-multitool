"""Hand files to the copy of the app that is already running, before Qt is loaded (V5.9).

Explorer starts one copy of the app per opened song. Each copy only has to pass its file to the running copy and quit,
so this module does that with Python's own socket (macOS) or named pipe (Windows), the same channel ``QLocalServer``
listens on in ``app.single``. Loading Qt for it took most of each copy's ~0.18 s on the Mac.

In the packaged Windows program ``first`` runs before anything else (v.8.13.4, ``packager/hooks/first_hand_over.py``):
even PyInstaller's own preparations load Qt. So nothing slow is imported at the top here, in ``app.focus`` or in
``core.system`` (json, re, getpass, pathlib and logging together took longer than the hand-over itself).

``send`` answers True only when the running copy has the files. Anything else (nobody running, a crashed copy's
leftover socket, a busy pipe, an unusual temp folder) answers False and ``app.main`` falls back to ``single.claim``,
the Qt way that also takes the lock and starts listening. Nothing is sent twice: once the message is written, the
answer is True, even if the running copy is slow to say "ok".
"""
from __future__ import annotations

import os
import time

from core import system
from . import focus

QUEUE = '--queue'                         # the command line's word for: these only join the end of the queue
TO = '--to='                              # + a page's id: these go to that page (one word, so it is never taken for a file)
NAME_ENV = 'AUDIO_MULTITOOL_INSTANCE'     # another name for the socket (tests, a test copy of the app)
CONNECT_S = 1.0                           # reaching the running copy
REPLY_S = 3.0                             # waiting for its "ok" (the files are in its queue)
ONLY_WHO = 0x00100000 | 0x00010000        # SECURITY_SQOS_PRESENT, SECURITY_IDENTIFICATION: the pipe's other end may not act as this account


def server_name() -> str:
    """The socket's name: one per user (and per test, through ``AUDIO_MULTITOOL_INSTANCE``)."""
    name = os.environ.get(NAME_ENV) or f'AudioMultitool-{_user()}'
    return ''.join(c if c.isascii() and (c.isalnum() or c in '_.-') else '_' for c in name)


def _user() -> str:
    """``getpass.getuser()``, which reads the same variables in this order, without its slow import (v.8.13.4)."""
    for variable in ('LOGNAME', 'USER', 'LNAME', 'USERNAME'):
        if os.environ.get(variable):
            return os.environ[variable]
    import getpass
    return getpass.getuser()


def asked_page(args) -> str:
    """The page the command line names (``TO``); '' for none."""
    return next((arg[len(TO):] for arg in args if arg.startswith(TO)), '')


def message(paths, queue: bool = False, to: str = '') -> bytes:
    """One JSON line: the files and when this copy started (``Incoming`` uses it to keep a selection together).
    ``queue`` (v.8.7.0, right-click → Add to queue): the files only join the end of the queue. ``to`` (v.8.42.0): they go to this page."""
    try:
        from _json import encode_basestring_ascii as quoted         # what json itself writes text with, without the
    except ImportError:                                             # rest of json and re (v.8.13.4)
        from json import dumps as quoted
    files = ', '.join(quoted(str(p)) for p in paths)
    more = ', "queue": true' if queue else f', "to": {quoted(to)}' if to else ''
    return f'{{"files": [{files}], "started": {system.process_started()!r}{more}}}\n'.encode()


def socket_path(name: str) -> str | None:
    """Where ``QLocalServer.listen(name)`` puts its socket on a Mac or Linux: Qt's temp folder + the name. Qt uses
    ``TMPDIR``; without it a Mac asks the system for the folder, which Python cannot, so None (the Qt way is used)."""
    folder = os.environ.get('TMPDIR') or (None if system.IS_MAC else '/tmp')
    return os.path.join(folder, name) if folder else None


def first(args) -> bool:
    """The packaged program's very first step (v.8.13.4): ``send`` for the command line's files, as ``app.main`` does.
    False: nobody has them, start normally (``app.main`` asks again: another copy may have started listening by then)."""
    return send([a for a in args if os.path.exists(a)], queue=QUEUE in args, to=asked_page(args))


def send(paths, name: str | None = None, queue: bool = False, to: str = '') -> bool:
    """Give the running copy ``paths`` (an empty list brings its window forward). True: it has them, quit now."""
    name = name or server_name()
    data = message(paths, queue, to)
    if not queue:
        focus.allow_foreground()             # this copy was just started by a click: the running one may take the front
    if system.IS_WINDOWS:
        return _send_pipe(rf'\\.\pipe\{name}', data)
    path = socket_path(name)
    return path is not None and _send_unix(path, data)


def _send_unix(path: str, data: bytes) -> bool:
    import socket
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


def _session() -> int | None:
    """The number of the sign-in this program runs in."""
    import ctypes
    number = ctypes.c_ulong()
    return number.value if ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(number)) else None


def of_others(handle: int) -> bool:
    """Whether the pipe ``handle`` is connected to was opened in another sign-in: a pipe's name belongs to whoever takes it first on the whole
    computer, so another account (or a service) could stand there, be told which files are opened, and keep the app from starting."""
    import ctypes
    number, own = ctypes.c_ulong(), _session()
    known = ctypes.windll.kernel32.GetNamedPipeServerSessionId(ctypes.c_void_p(handle), ctypes.byref(number))
    return bool(known) and own is not None and number.value != own


def _send_pipe(pipe: str, data: bytes) -> bool:
    try:
        import _winapi                       # what Python's own multiprocessing uses for named pipes
    except ImportError:
        return False

    def connect():
        return _winapi.CreateFile(pipe, _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, _winapi.NULL, _winapi.OPEN_EXISTING,
                                  ONLY_WHO, _winapi.NULL)
    try:
        try:
            handle = connect()
        except OSError as error:
            if getattr(error, 'winerror', None) != _winapi.ERROR_PIPE_BUSY:
                return False                 # no running copy
            _winapi.WaitNamedPipe(pipe, int(CONNECT_S * 1000))
            handle = connect()
    except OSError:
        return False
    try:
        if of_others(handle):
            return False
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
            time.sleep(0.001)                # it usually answers within a few milliseconds
        return True
    finally:
        _winapi.CloseHandle(handle)
