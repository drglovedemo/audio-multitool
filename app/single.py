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
from pathlib import Path

from PySide6.QtCore import QDir, QElapsedTimer, QEvent, QLockFile, QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from core.folders import natural_key

BATCH_MS = 500                  # files arriving within this of each other are one batch
FOLLOW_MS = 2000                # a batch starting this soon after the last file belongs to the same selection (V5.3)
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
    """Give ``paths`` to the running copy listening on ``name``. True when it was there and took them."""
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(CONNECT_MS):
        return False
    socket.write(json.dumps({'files': [str(p) for p in paths]}).encode() + b'\n')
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
    """Files to open, from wherever they come (see the module text). ``ready(paths, more)`` gives a batch in order;
    ``more`` is True when the batch began within ``FOLLOW_MS`` of the previous batch's last file: the rest of the same
    selection, arriving late (a slow computer starting many copies), which must join the queue and not interrupt (V5.3);
    ``wake()`` means another start without files (bring the window forward). Install it as an event filter on the
    application to receive the Mac's open-file events (``QFileOpenEvent``), also those sent before the window exists."""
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
        self._since_last = QElapsedTimer()             # time since the last file of the last batch arrived
        self._batch_follows = False
        self.server = server
        if server is not None:
            server.setParent(self)
            server.newConnection.connect(self._accept)

    def add(self, paths):
        paths = [str(p) for p in paths]
        if paths:
            if not self._pending:                      # a new batch: is it the rest of the last selection?
                self._batch_follows = self._since_last.isValid() and self._since_last.elapsed() < FOLLOW_MS
            self._since_last.restart()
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
            files = json.loads(line.decode('utf-8')).get('files', [])
            files = [str(file) for file in files] if isinstance(files, list) else []
        except (ValueError, AttributeError, UnicodeDecodeError):
            files = []
        connection.write(b'ok\n')
        connection.flush()
        if files:
            self.add(files)
        else:
            self.wake.emit()

    def _closed(self, connection):
        self._buffers.pop(id(connection), None)
        connection.deleteLater()

    def _flush(self):
        batch, self._pending = in_order(self._pending), []
        self._since_last.restart()
        if batch:
            self.ready.emit(batch, self._batch_follows)
