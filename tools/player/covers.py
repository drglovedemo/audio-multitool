"""Covers as pictures: decoding one, and the small rounded ones beside the titles in the Player's list (v.8.11.0).

``Thumbs`` reads the list's small covers as they come into view: the list's title cells ask ``get`` for theirs while they
are drawn, so only songs on screen are ever read. One thread reads them, the last asked first (after a long scroll the
songs now in view come before those passed on the way, and the oldest of those are dropped). A song without a cover, or
whose cover is still being read, shows a quiet rounded square with a note. Nothing is written anywhere; the last
``KEPT_BYTES`` of covers stay in memory. While the rows change size (``hold``, rowsize.py) a cover already read at another size is
drawn bigger or smaller; it is read again afterwards.
"""
from __future__ import annotations

import threading
from collections import OrderedDict, deque

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap

from core import icons, tags, theme

KEPT_BYTES = 32 * 1024 * 1024    # of small covers kept in memory (v.8.33.0: they may be up to 96 px, 150 KB each on a sharp screen)
WAITING = 150                   # songs waiting to be read: more than the rows of the tallest screen
MARK = 14                       # px: the note on the quiet square
MARK_SHARE = 0.36               # of a big square


def decode_cover(data: bytes | None, limit: int) -> QImage:
    """The cover's bytes as a picture no bigger than ``limit`` on its longer side, in the format the screen draws
    without converting. Runs on the cover thread (v.8.6.1): decoding a 3000 px cover took 50-150 ms on the window's
    thread. ``QImageReader.read`` lets the sound thread run meanwhile (``QImage.fromData`` holds Python's lock all
    along, which would stall it just the same) and decodes a JPEG straight at the smaller size, about 3x faster.
    QImage may be made off the window's thread; QPixmap may not."""
    if not data:
        return QImage()
    buffer = QBuffer()
    buffer.setData(QByteArray(data))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    reader.setQuality(100)                  # the careful way of decoding at a smaller size
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > limit:
        reader.setScaledSize(size.scaled(limit, limit, Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        return QImage()
    if max(image.width(), image.height()) > limit:      # a format that did not say its size beforehand
        image = image.scaled(limit, limit, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    wanted = QImage.Format.Format_ARGB32_Premultiplied if image.hasAlphaChannel() else QImage.Format.Format_RGB32
    return image if image.format() == wanted else image.convertToFormat(wanted)


def radius_of(side: float) -> float:
    """The corners of a small cover of this size (the same roundness in the lower rows of some skins)."""
    return min(side * theme.LIST_COVER_RADIUS / theme.LIST_COVER, theme.LIST_COVER_ROUND)


def rounded(image: QImage, side: int, ratio: float) -> QImage:
    """The picture's middle as a square of ``side`` px with round corners, for a screen of this pixel ratio."""
    size = round(side * ratio)
    if image.isNull():
        return QImage()
    image = image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                         Qt.TransformationMode.SmoothTransformation)
    result = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), radius_of(side) * ratio, radius_of(side) * ratio)
    painter.translate((size - image.width()) / 2, (size - image.height()) / 2)
    painter.fillPath(path.translated((image.width() - size) / 2, (image.height() - size) / 2), image)
    painter.end()
    result.setDevicePixelRatio(ratio)
    return result


def draw(painter: QPainter, square: QRectF, picture: QPixmap | None, playing: bool = False) -> str:
    """One small cover, or the quiet square. ``playing``: room for the level marks (a cover is darkened, the quiet square
    has no note); the answer is the colour the marks are to have on it."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    radius, colour = radius_of(square.width()), theme.PALETTE['playing']
    if picture is not None:
        painter.drawPixmap(square, picture, QRectF(picture.rect()))
        if playing:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.COVER_VEIL))
            painter.drawRoundedRect(square, radius, radius)
            colour = theme.ON_COVER
    else:
        painter.setPen(QPen(QColor(theme.PALETTE['line']), 1))
        painter.setBrush(QColor(theme.PALETTE['surface']))
        painter.drawRoundedRect(square.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        note = max(MARK, round(square.width() * MARK_SHARE))
        mark = None if playing else icons.line_icon('music', theme.PALETTE['faint'], note)
        if mark is not None:
            painter.drawPixmap(QRectF(square.center().x() - note / 2, square.center().y() - note / 2, note, note), mark,
                               QRectF(mark.rect()))
    painter.restore()
    return colour


def _bytes(picture: QPixmap | None) -> int:
    return 200 if picture is None else picture.width() * picture.height() * 4       # (a song without one takes a little too)


class Thumbs(QObject):
    """The small covers of the songs in ``view`` (a ``FolderTree``), read when first drawn (module text)."""

    read = Signal(object, object, object)       # the song, the (side, ratio) it was made for, a QImage or None

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self._ratio = None                      # the screen's pixel ratio now
        self._done: OrderedDict = OrderedDict()     # (song, side) -> QPixmap (None: it could not be read)
        self._sizes: dict = {}                  # song -> the size it was read at last
        self._bytes = 0                         # of the covers in ``_done``
        self.hold = False                       # the rows are changing size: use what is there
        self._lock = threading.Lock()
        self._waiting: deque = deque()          # (song, side) to read, the last asked at the end
        self._coming: set = set()               # those taken by the thread whose cover has not arrived yet
        self._running = False
        self.read.connect(self._arrived)

    def get(self, track, side: int, ratio: float) -> QPixmap | None:
        """This song's cover if it is there; else it is asked for and its row is drawn again when it has come."""
        if ratio != self._ratio:                # another screen
            self._ratio = ratio
            self._done.clear()
            self._sizes.clear()
            self._bytes = 0
        if not track.has_cover:
            return None
        wanted = track, side                    # a folder's cover can be bigger than its songs' (roomy rows)
        if wanted in self._done:
            self._done.move_to_end(wanted)
            return self._done[wanted]
        other = self._done.get((track, self._sizes.get(track)))      # at another size: better than none until it is read
        if self.hold and track in self._sizes:
            return other
        with self._lock:
            if self.hold and any(song is track for song, _side in (*self._waiting, *self._coming)):
                return None
            if wanted in self._coming:
                return other
            if wanted in self._waiting:
                self._waiting.remove(wanted)
            self._waiting.append(wanted)
            if len(self._waiting) > WAITING:
                self._waiting.popleft()
            start = not self._running
            self._running = True
        if start:                               # the thread ends when nothing is left to read
            threading.Thread(target=self._work, args=(), name='player-thumbs', daemon=True).start()
        return other

    def stop(self):
        """The window closes: read no more."""
        with self._lock:
            self._waiting.clear()

    def _work(self):
        while True:
            with self._lock:
                if not self._waiting:
                    self._running = False
                    return
                track, side = self._waiting.pop()
                ratio = self._ratio
                self._coming.add((track, side))
            size = side, ratio
            try:
                found = tags.read_cover(track.path)
                # twice the size: a picture that is not square is cut to its middle, and shrinking once more is smoother
                image = rounded(decode_cover(found[0], round(side * ratio * 2)), side, ratio) if found else None
            except Exception:                   # a broken file or picture: the quiet square
                image = None
            try:
                self.read.emit(track, size, image)
            except RuntimeError:                # the window closed meanwhile
                return

    def _keep(self, track, side: int, picture: QPixmap | None):
        self._forget((track, side))
        self._done[track, side], self._sizes[track] = picture, side
        self._bytes += _bytes(picture)
        while self._bytes > KEPT_BYTES:
            self._forget(next(iter(self._done)))        # the one drawn longest ago

    def _forget(self, key):
        if key in self._done:
            self._bytes -= _bytes(self._done.pop(key))
            if self._sizes.get(key[0]) == key[1]:
                del self._sizes[key[0]]

    def _arrived(self, track, size, image):
        with self._lock:
            self._coming.discard((track, size[0]))
        if size[1] == self._ratio:                  # (else: drawn again below, which asks for the right size)
            self._keep(track, size[0], None if image is None or image.isNull() else QPixmap.fromImage(image))
        row = self.view.song_for(track)
        while row is not None:                  # the song's row, and the folders that may show its cover
            rect = self.view.visualItemRect(row)
            if not rect.isEmpty():
                self.view.viewport().update(rect)
            row = row.parent()
