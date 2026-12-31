"""What stands beside the songs of a DJ set: the panel of the chosen song and, while the set plays, its player under it. In a low window the
player leaves out what comes next, and then the song's panel gives way. The songs that fit better, once asked for, come before the player."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

GAP = 12                        # px between the two
SONG_LEAST = 128                # px the song's panel needs to be of use (it scrolls)


class Column(QWidget):
    def __init__(self, song: QWidget, better: QWidget, deck):
        """The song's panel; the one with better songs, shown in its place; the set's player."""
        super().__init__()
        self.song, self.better, self.deck = song, better, deck
        self.playing = False
        self.upper = QWidget()
        above = QVBoxLayout(self.upper)
        above.setContentsMargins(0, 0, 0, 0)
        above.setSpacing(0)
        above.addWidget(song)
        above.addWidget(better)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(GAP)
        column.addWidget(self.upper, 1)
        column.addWidget(deck, 0, Qt.AlignmentFlag.AlignBottom)
        self.setMinimumHeight(1)                # it never keeps the window from being made lower: it makes room itself

    def open(self, on: bool):
        """The set plays, or not any more."""
        self.playing = on
        self.fit()

    def fit(self):
        """Who has room."""
        room, high = self.height() - GAP - SONG_LEAST, self.height()
        whole, short = (self.deck.tall(True), self.deck.tall(False)) if self.playing else (0, 0)
        both, wanted = short <= room, self.better.isVisibleTo(self.upper)
        deck = self.playing and (both or not wanted)
        self.deck.tall(whole <= (room if both else high))
        self.deck.setVisible(deck)
        self.upper.setVisible(both or not deck)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self.fit()
