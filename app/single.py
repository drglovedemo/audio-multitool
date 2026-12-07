"""One running copy of the app (V5.1), and the files the computer asks it to open.

When Explorer opens several selected songs with Audio Multitool it starts the app once per file, all at the same time;
Finder may also start it, or send files to the copy already running. So:

- ``claim(paths)`` runs as the app starts. Under a lock file (copies starting together take turns), it tries to hand the
  files to a copy that is already running, through a local socket (a Unix socket on a Mac, a named pipe on Windows; Qt's
  ``QLocalSocket``). If that works, this copy quits. Otherwise this copy listens on that socket and becomes the running
  one. With no files, a second start only brings the running window forward.
- ``Incoming`` gathers what arrives (the command line, other copies, the Mac's open-file events) and, once nothing new has
  come for ``BATCH_MS``, hands the whole batch on in a sensible order (by folder, then by name, with numbers in number order),
  so the songs of a selection queue in the order they are listed, whatever order the copies started in.

Qt's network module adds about 3 ms to the start (measured on a Mac), so it is used rather than a home-made socket.
"""
from __future__ import annotations

import getpass
import json
import os
import re
import time
from pathlib import Path

from PySide6.QtCore import QDir, QEvent, QLockFile, QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from core import system
from core.folders import natural_key

BATCH_MS = 500                  # files arriving within this of each other are one batch
CONNECT_MS = 1000               # waiting for the running copy to answer the socket
LOCK_MS = 10000                 # waiting for the other copies starting at the same moment
NAME_ENV = 'AUDIO_MULTITOOL_INSTANCE'     # another name for the socket (tests, a test copy of the app)


def server_name() -> str:
    """The socket's name: one per user (and per test, through ``AUDIO_MULTITOOL_INSTANCE``)."""
    name = os.environ.get(NAME_ENV) or f'AudioMultitool-{getpass.getuser()}'
    return re.sub(r'[^A-Za-z0-9_.-]', '_', name)


def in_order(paths) -> list[str]:
    """The paths without repeats, in a sensible order (see ``natural_key``)."""
    return sorted(dict.fromkeys(str(p) for p in paths), key=natural_key)


def send(name: str, paths) -> bool:
    """Give the running copy our files and process start time. Return True on handover."""
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(CONNECT_MS):
        return False
    socket.write(json.dumps({'files': [str(p) for p in paths],
                             'started': system.process_started()}).encode() + b'\n')
    socket.flush()
    written = socket.waitForBytesWritten(CONNECT_MS) or socket.bytesToWrite() == 0
    if written:
        socket.waitForReadyRead(3000)            # its "ok": the files are in its queue (they would be read anyway)
    socket.disconnectFromServer()
    return written


def claim(paths, name: str | None = None) -> tuple[bool, QLocalServer | None]:
    """``(True, None)``: a running copy took ``paths``; this copy should quit. ``(False, server)``: this copy is the
    running one now and ``server`` listens for the next ones (None if it could not listen: the app still works, only a
    second start opens a second window)."""
    name = name or server_name()
    lock = QLockFile(os.path.join(QDir.tempPath(), f'{name}.lock'))
    lock.setStaleLockTime(LOCK_MS)
    locked = lock.tryLock(LOCK_MS)
    try:
        if send(name, paths):
            return True, None
        QLocalServer.removeServer(name)          # what a copy that crashed left behind (nobody answered)
        server = QLocalServer()
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        return False, (server if server.listen(name) else None)
    finally:
        if locked:
            lock.unlock()


class Incoming(QObject):
    """Gather files from argv, Finder and other copies. ready(paths, more) distinguishes the
    start of a selection from copies already starting when its first songs were handed on.
    wake() brings the window forward when another copy starts without files."""
    ready = Signal(list, bool)
    wake = Signal()

    def __init__(self, server: QLocalServer | None = None, parent=None):
        super().__init__(parent)
        self._pending: list[str] = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(BATCH_MS)
        self._timer.timeout.connect(self._flush)
        self._buffers: dict[int, bytes] = {}
        self._last_handed: float | None = None          # when the most recent fresh batch was handed on
        self._late: list[str] = []
        self.server = server
        if server is not None:
            server.setParent(self)
            server.newConnection.connect(self._accept)

    def add(self, paths, started: float | None = None):
        """``started``: when the copy of the app that sent them started (None: the command line or Finder)."""
        paths = [str(p) for p in paths]
        if paths:
            if started is not None and self._last_handed is not None and started <= self._last_handed:
                self._late.extend(paths)
            else:
                self._pending.extend(paths)
            self._timer.start()                  # restarted by each arrival: the batch ends when they stop coming

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.FileOpen:
            file = event.file()
            if file:
                self.add([file])
                return True
        return False

    def _accept(self):
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            self._buffers[id(connection)] = b''
            connection.readyRead.connect(lambda c=connection: self._read(c))
            connection.disconnected.connect(lambda c=connection: self._closed(c))
            if connection.bytesAvailable():
                self._read(connection)

    def _read(self, connection):
        data = self._buffers.get(id(connection), b'') + bytes(connection.readAll())
        if b'\n' not in data:
            self._buffers[id(connection)] = data
            return
        line = data.split(b'\n', 1)[0]
        self._buffers[id(connection)] = b''
        try:
            message = json.loads(line.decode('utf-8'))
            files = message.get('files', [])
            files = [str(file) for file in files] if isinstance(files, list) else []
            started = message.get('started')
            if type(started) not in (int, float):
                started = None
        except (ValueError, AttributeError, UnicodeDecodeError):
            files, started = [], None
        connection.write(b'ok\n')
        connection.flush()
        if files:
            self.add(files, started)
        else:
            self.wake.emit()

    def _closed(self, connection):
        self._buffers.pop(id(connection), None)
        connection.deleteLater()

    def _flush(self):
        late, self._late = self._late, []
        fresh, self._pending = self._pending, []
        if fresh:
            self._last_handed = time.time()
        if late:
            self.ready.emit(in_order(late), True)
        if fresh:
            self.ready.emit(in_order(fresh), False)
