"""The panel beside a DJ set that shows which songs fit better at one place (Find a better song…, v.8.26.0). It takes the place of the
song's own panel (``songpanel.py``) while it is open."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from core import skins, theme
from core.widgets import button, divider, label

from . import logic, texts
from .setrows import draw_change, draw_chip, small

WIDTH = 300                     # px beside the chain, for both panels
MOST = 8                        # songs offered


class _Line(QWidget):
    """"From 7   ✓ Good  same key, +2 BPM"."""

    def __init__(self, begin: str, change, indent: int):
        super().__init__()
        self.begin, self.change, self.indent = begin, change, indent
        self.setAccessibleName(f'{begin}: {texts.CHANGE_WORDS[change.fit]}, {change.reason()}')
        self.setToolTip(f'{texts.CHANGE_WORDS[change.fit]}: {change.reason()}')
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        return QSize(120, max(18, self.fontMetrics().height() + 2))

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = small(self.font())
        painter.setFont(font)
        painter.setPen(QColor(theme.PALETTE['muted']))
        painter.drawText(QRectF(0, 0, self.indent, self.height()), Qt.AlignmentFlag.AlignVCenter, self.begin)
        draw_change(painter, QRectF(self.indent, 0, self.width() - self.indent, self.height()), self.change, font=font)


class _Facts(QWidget):
    """A song's BPM and key: "118  [11A] F#m"."""

    def __init__(self, song):
        super().__init__()
        self.song = song
        result = song.result
        self.name = logic.short_key(result.key)
        self.setAccessibleName(f'{result.bpm_text()} BPM, {result.camelot} {self.name}')
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        wide = self.fontMetrics().horizontalAdvance
        return QSize(wide('188.8') + 8 + wide('12A') + 14 + 6 + wide(self.name) + 2, self.fontMetrics().height() + 6)

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        wide, result = self.fontMetrics().horizontalAdvance('188.8'), self.song.result
        painter.setPen(QColor(theme.PALETTE['text']))
        painter.drawText(QRectF(0, 0, wide, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, result.bpm_text())
        used = draw_chip(painter, wide + 8, self.height() / 2, result.camelot, self.font())
        painter.setPen(QColor(theme.PALETTE['muted']))
        painter.drawText(QRectF(wide + 8 + used + 6, 0, 200, self.height()), Qt.AlignmentFlag.AlignVCenter, self.name)


class Elided(QWidget):
    """A song's name that gives way when there is no room; whole in its tooltip."""

    def __init__(self, words: str, strong: bool = False):
        super().__init__()
        self.words, self.strong = words, strong
        self.setAccessibleName(words)
        self.setToolTip(words)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def say(self, words: str):
        self.words = words
        self.setAccessibleName(words)
        self.setToolTip(words)
        self.update()

    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        return QSize(60, self.fontMetrics().height() + 4)

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter = QPainter(self)
        font = QFont(self.font())
        font.setWeight(QFont.Weight(skins.weight(500 if self.strong else 400)))
        painter.setFont(font)
        painter.setPen(QColor(theme.PALETTE['text' if self.strong else 'muted']))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter,
                         QFontMetrics(font).elidedText(self.words, Qt.TextElideMode.ElideRight, self.width()))


class SwapPanel(QFrame):
    chosen = Signal(object)         # setlist.Better
    closed = Signal()

    def __init__(self):
        super().__init__()
        self.setProperty('role', 'panel')
        self.setFixedWidth(WIDTH)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 8, 1, 1)
        outer.setSpacing(6)
        top = QHBoxLayout()
        top.setContentsMargins(15, 0, 7, 0)
        self.title = label('', 'section')
        self.close_button = button('', self.closed.emit, 'icon', texts.SWAP_CLOSE, icon='close')
        self.close_button.setAccessibleName(texts.SWAP_CLOSE)
        top.addWidget(self.title, 1)
        top.addWidget(self.close_button)
        outer.addLayout(top)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        self.area.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # (its keys are the stops for Tab; it scrolls along with them)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.viewport().setAutoFillBackground(False)
        outer.addWidget(self.area, 1)
        self.buttons = []
        self.song_id = 0            # whose place it is about
        self.setVisible(False)

    def show_for(self, number: int, song, before, after, better: list):
        """The songs that fit better than ``song`` as number ``number`` (counted from 1); ``before`` and ``after``: its changes now."""
        self.title.setText(texts.SWAP_TITLE.format(number=number))
        inside = QWidget()
        rows = QVBoxLayout(inside)
        rows.setContentsMargins(15, 0, 15, 12)
        rows.setSpacing(8)
        indent = max(self.fontMetrics().horizontalAdvance(words.format(number=88)) for words in (texts.SWAP_FROM, texts.SWAP_INTO)) + 8
        self._song(rows, texts.SWAP_NOW.format(name=song.name), song, number, before, after, indent)
        rows.addWidget(divider())
        self.buttons = []
        for one in better[:MOST]:
            place = texts.SWAP_OUTSIDE if one.number is None else texts.SWAP_IN_SET.format(number=one.number + 1)
            key = button(texts.SWAP_DO, lambda _=False, one=one: self.chosen.emit(one))
            key.setAccessibleName(texts.SWAP_DO_NAME.format(name=one.song.name))
            self.buttons.append(key)
            self._song(rows, one.song.name, one.song, number, one.before, one.after, indent, place, key)
            rows.addWidget(divider())
        if not better:
            rows.addWidget(label(texts.SWAP_NONE, 'dim', wrap=True))
        rows.addStretch(1)
        old = self.area.takeWidget()
        self.area.setWidget(inside)
        if old is not None:
            old.deleteLater()
        for key, then in zip([self.close_button, *self.buttons], self.buttons):         # (new widgets are Tab's last stop, after the whole window)
            QWidget.setTabOrder(key, then)

    @staticmethod
    def _song(rows, name: str, song, number: int, before, after, indent: int, place: str = '', key=None):
        block = QVBoxLayout()
        block.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(Elided(name, strong=True), 1)
        top.addWidget(_Facts(song))
        block.addLayout(top)
        if before is not None:
            block.addWidget(_Line(texts.SWAP_FROM.format(number=number - 1), before, indent))
        if after is not None:
            block.addWidget(_Line(texts.SWAP_INTO.format(number=number + 1), after, indent))
        if key is not None:
            under = QHBoxLayout()
            under.setSpacing(8)
            under.addWidget(Elided(place), 1)
            under.addWidget(key)
            block.addLayout(under)
        rows.addLayout(block)
