"""The panel beside a DJ set (v.8.42.0): what can be done with the song that is selected, and only that. Without a selection it says how the set is.
The keys are ``SetView``'s; here they get their place."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from core.widgets import Segmented, divider, label, set_icon, set_role, set_stacked

from . import logic, setorder, texts
from .setrows import change_words
from .swappanel import WIDTH, Elided, _Line


class SongPanel(QFrame):
    speed_chosen = Signal(int, float)       # song id, BPM

    def __init__(self, better, listen, pin, out, aside):
        """``better``, ``listen``: about the changes beside the song; ``pin``, ``out``: about its place; ``aside``: the songs not placed."""
        super().__init__()
        self.setProperty('role', 'panel')
        self.setFixedWidth(WIDTH)
        self.better = better
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 8)
        outer.setSpacing(6)
        self.area = QScrollArea()                       # in a low window it scrolls; what is not placed stays in sight under it
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        self.area.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # (its keys are the stops for Tab; it scrolls along with them)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.viewport().setAutoFillBackground(False)
        inside = QWidget()
        self.area.setWidget(inside)
        outer.addWidget(self.area, 1)
        column = QVBoxLayout(inside)
        column.setContentsMargins(15, 13, 15, 4)
        column.setSpacing(8)
        self.number = label('', 'dim')
        column.addWidget(self.number)
        self.name = Elided('', strong=True)
        self.artist = Elided('')
        column.addWidget(self.name)
        column.addWidget(self.artist)
        self.words = label('', 'dim', wrap=True)        # without a selection, or with several songs
        column.addWidget(self.words)
        self.lines = QVBoxLayout()                      # "From 6 ⚠ Hard", "Into 8 ✓ Good"
        self.lines.setSpacing(4)
        column.addLayout(self.lines)
        self.speed_box = QWidget()
        speeds = QHBoxLayout(self.speed_box)
        speeds.setContentsMargins(0, 2, 0, 0)
        speeds.addWidget(label(texts.PANEL_SPEED), 1)
        self.speeds = speeds
        self.speed: Segmented | None = None
        self._asked: tuple | None = None                # (song id, its two speeds): what it asks now
        column.addWidget(self.speed_box)
        self.parts = [divider(), divider()]
        column.addWidget(self.parts[0])
        for key in (better, listen):
            set_stacked(key, True)
            column.addWidget(key)
        column.addWidget(self.parts[1])
        for key in (pin, out):
            set_stacked(key, True)
            column.addWidget(key)
        column.addStretch(1)
        self.aside_line = divider()
        low = QVBoxLayout()
        low.setContentsMargins(15, 0, 15, 0)
        low.setSpacing(6)
        low.addWidget(self.aside_line)
        low.addWidget(aside)
        outer.addLayout(low)
        set_stacked(aside, True)
        self.keys, self.aside = (better, listen, pin, out), aside

    def show_for(self, number: int | None, song, before, after, several: int, summary: str):
        """``number``: the song's place, counted from 0 (None: it is not placed); ``before``, ``after``: its changes; ``several``: so many are
        selected; ``summary``: what to say when none is."""
        one = song is not None and several == 1
        for widget in (self.number, self.name, self.artist):
            widget.setVisible(one)
        self.words.setVisible(not one)
        self.words.setText('' if one else texts.PANEL_SEVERAL.format(count=several) if several else summary)
        while self.lines.count():
            gone = self.lines.takeAt(0).widget()
            gone.setVisible(False)
            gone.deleteLater()
        indent = max(self.fontMetrics().horizontalAdvance(words.format(number=88)) for words in (texts.SWAP_FROM, texts.SWAP_INTO)) + 8
        if one:
            self.number.setText(texts.PANEL_NUMBER.format(number=number + 1) if number is not None else texts.PANEL_ASIDE)
            self.name.say(song.name)
            self.artist.say(song.artist)
            self.artist.setVisible(bool(song.artist))
            for change, words in ((before, texts.SWAP_FROM.format(number=number) if number else ''), (after, texts.SWAP_INTO.format(number=(number or 0) + 2))):
                if change is not None:
                    line = _Line(words, change, indent)
                    line.setToolTip(change_words(change))
                    self.lines.addWidget(line)
        self._show_speed(song if one else None)
        placed = one and number is not None
        for key, on in zip(self.keys, (placed, placed, several > 0 and (placed or several > 1), several > 0)):
            key.setVisible(on)
        self.parts[0].setVisible(placed)
        self.parts[1].setVisible(several > 0)
        hard = placed and any(change is not None and change.fit == setorder.HARD for change in (before, after))
        if self.better.property('role') != ('primary' if hard else None):
            set_role(self.better, 'primary' if hard else None)      # then it is the thing to do
            set_icon(self.better, 'converter')

    def _show_speed(self, song):
        unsure = song is not None and song.unsure_bpm
        asked = (song.id, *song.speeds()) if unsure else None
        if unsure and self.speed is not None and asked == self._asked:      # the same question: its keys stay, so the keyboard does too
            self.speed.set_value(self._nearest(song))
            return
        self._asked = asked
        if self.speed is not None:
            self.speeds.removeWidget(self.speed)
            self.speed.setVisible(False)
            self.speed.deleteLater()
            self.speed = None
        if unsure:
            self.speed = Segmented([(bpm, logic.bpm_text(bpm)) for bpm in song.speeds()], self._nearest(song))
            self.speed.setAccessibleName(texts.PANEL_SPEED)
            self.speed.group.buttonClicked.connect(lambda _button, song=song: self.speed_chosen.emit(song.id, self.speed.value()))
            self.speeds.addWidget(self.speed)
            for before, after in zip([self.area, *self.speed.buttons.values()], self.speed.buttons.values()):       # (new widgets are Tab's last stop)
                QWidget.setTabOrder(before, after)
        self.speed_box.setVisible(unsure)

    @staticmethod
    def _nearest(song) -> float:
        """The one of the two speeds that counts now."""
        return min(song.speeds(), key=lambda bpm: abs(bpm - song.result.bpm))

    def show_aside(self, on: bool):
        self.aside.setVisible(on)
        self.aside_line.setVisible(on)


