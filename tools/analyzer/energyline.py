"""The energy of a DJ set as one line from its first song to its last (v.8.42.0): how the evening goes, at a glance. A click goes to that song."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from core import theme

from . import texts
from .setrows import small

HEIGHT = 72
SIDE, TOP, BOTTOM = 34, 24, 20      # px round the line; the numbers stand under it
DOT, CHOSEN = 3.5, 5.5              # px: half a song's dot
CLOSE = 12                          # px between two dots: with less there are none


class EnergyLine(QWidget):
    chosen = Signal(int)                # a song's id

    def __init__(self):
        super().__init__()
        self.setFixedHeight(HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self.setAccessibleName(texts.ENERGY_LINE)
        self.songs, self.ids = (), set()
        self.playing: int | None = None         # the id of the song in the Player

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        return QSize(300, HEIGHT)

    def known(self) -> bool:
        """Is there a line to draw?"""
        return sum(song.energy is not None for song in self.songs) > 1

    def show_set(self, songs):
        self.songs = tuple(songs)
        values = [f'{song.energy:.0f}' for song in self.songs if song.energy is not None]
        self.setAccessibleDescription(', '.join(values))
        self.update()

    def mark(self, ids):
        self.ids = set(ids)
        self.update()

    def set_playing(self, song_id: int | None):
        if song_id != self.playing:
            self.playing = song_id
            self.update()

    def points(self) -> list[tuple[int, QPointF]]:
        """(place in the set, where) of every song whose energy is known."""
        step = (self.width() - 2 * SIDE) / max(1, len(self.songs) - 1)
        height = self.height() - TOP - BOTTOM
        return [(n, QPointF(SIDE + n * step, TOP + height * (1 - (song.energy - 1) / 9))) for n, song in enumerate(self.songs) if song.energy is not None]

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter, palette = QPainter(self), theme.PALETTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(palette['border']), 1))
        painter.setBrush(QColor(palette['list_ground']))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS_PANEL, theme.RADIUS_PANEL)
        painter.setFont(small(self.font()))
        painter.setPen(QColor(palette['list_dim']))
        painter.drawText(QRectF(10, 3, 200, 16), Qt.AlignmentFlag.AlignVCenter, texts.ENERGY_WORD)
        points = self.points()
        if len(points) < 2:
            return
        painter.setPen(QPen(QColor(palette['list_text']), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPolyline(QPolygonF([point for _, point in points]))
        step = (self.width() - 2 * SIDE) / max(1, len(self.songs) - 1)
        every = next(n for n in (1, 2, 5, 10, 20, 50, 100, 1000) if n * step >= 26)     # so the numbers never touch
        for number, point in points:
            on = self.songs[number].id in self.ids
            if self.songs[number].id == self.playing:       # where the evening is now
                painter.setPen(QPen(QColor(palette['playing']), 2))
                painter.drawLine(QPointF(point.x(), 6), QPointF(point.x(), self.height() - BOTTOM + 2))
            if on or step >= CLOSE:
                painter.setBrush(QColor(palette['list_ground' if on else 'list_text']))
                painter.setPen(QPen(QColor(palette['list_text']), 2))
                size = CHOSEN if on else DOT
                painter.drawEllipse(point, size, size)
            if on or number == 0 or (number + 1) % every == 0:
                painter.setPen(QColor(palette['list_text' if on else 'list_dim']))
                painter.drawText(QRectF(point.x() - 20, self.height() - BOTTOM + 3, 40, 15), Qt.AlignmentFlag.AlignCenter, str(number + 1))

    def _near(self, x: float) -> int | None:
        points = self.points()
        return min(points, key=lambda one: abs(one[1].x() - x))[0] if points else None

    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        number = self._near(event.position().x())
        if event.button() == Qt.MouseButton.LeftButton and number is not None:
            self.chosen.emit(self.songs[number].id)

    def mouseMoveEvent(self, event):        # noqa: N802 (Qt's name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        number = self._near(event.position().x())
        if number is not None:
            song = self.songs[number]
            QToolTip.showText(event.globalPosition().toPoint(), f'{number + 1}. {song.name}\n{texts.ENERGY_TIP.format(energy=f"{song.energy:.0f}")}', self)
