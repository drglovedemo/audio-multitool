"""The set's player at the bottom right of the DJ sets page (design "A", v.8.44.0): the song and its shape, the keys, the EQ and the filter, the
volume, and what comes next and how. What it does: ``deck.SetPlayer``."""
from __future__ import annotations

import threading

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from core import icons, tags, theme
from core.coverart import decode_cover, draw, rounded
from core.volumeslider import VolumeSlider
from core.widgets import add_shortcut, button, divider, label, set_icon, shortcut_text

from .. import texts
from ..swappanel import WIDTH, Elided
from . import deck
from .knob import Knob
from .knobs import DEAD, How, Knobs, decibels, filter_hz
from .mixkey import MixKey
from .wave import Wave, time_text

COVER, NEXT_COVER, PLAY = 48, 28, 46        # px
PLAY_PAD = 9                    # px above and below its sign
FRAME_MS = 40                   # how often the place in the song is drawn while it moves
MIX_KEYS, PLAY_KEYS = 'Ctrl+Return', 'Ctrl+K'         # (⌘M and ⌘Space are the Mac's own)
KEPT = 6                        # covers


def band_words(turn: float) -> str:
    value = 0.0 if abs(turn) < DEAD else decibels(turn)
    return texts.DECK_OFF if value is None else '0' if round(value) == 0 else f'{"+" if value > 0 else "−"}{abs(round(value))}'


def filter_words(turn: float) -> str:
    if abs(turn) < DEAD:
        return texts.DECK_OFF
    hz = filter_hz(turn)
    return f'{hz / 1000:.1f}k' if hz >= 1000 else f'{round(hz, -1):.0f}'


class Cover(QWidget):
    def __init__(self, side: int):
        super().__init__()
        self.setFixedSize(side, side)
        self._picture: QPixmap | None = None

    def show_image(self, image: QImage | None):
        found = rounded(image, self.width(), self.devicePixelRatioF()) if image is not None and not image.isNull() else None
        self._picture = QPixmap.fromImage(found) if found is not None else None
        self.update()

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        draw(QPainter(self), QRectF(self.rect()), self._picture)


class SetPlayerPanel(QFrame):
    mix_wanted = Signal()               # the card for the next transition
    moved = Signal()                    # the place in the song was drawn anew
    _read = Signal(str, object)

    def __init__(self, player: deck.SetPlayer):
        super().__init__()
        self.player = player
        self.setProperty('role', 'panel')
        self.setFixedWidth(WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(texts.DECK_NAME)
        self._waits: QWidget | None = None          # the key that had the keyboard until it could not be used for a moment
        self._covers: dict[str, QImage] = {}
        self._read.connect(self._cover_read)
        column = QVBoxLayout(self)
        column.setContentsMargins(15, 12, 15, 13)
        column.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(11)
        self.cover = Cover(COVER)
        self.name, self.facts, self.count = Elided('', strong=True), label('', 'dim'), label('', 'dim')
        self.close_button = button('', player.stop, 'icon', texts.DECK_CLOSE, icon='close')
        self.close_button.setAccessibleName(texts.DECK_CLOSE)
        names = QVBoxLayout()
        names.setSpacing(1)
        names.addStretch(1)
        names.addWidget(self.name)
        names.addWidget(self.facts)
        names.addStretch(1)
        top.addWidget(self.cover)
        top.addLayout(names, 1)
        corner = QHBoxLayout()
        corner.setSpacing(2)
        corner.addWidget(self.count)
        corner.addWidget(self.close_button)
        top.addLayout(corner)
        top.setAlignment(corner, Qt.AlignmentFlag.AlignTop)
        column.addLayout(top)

        self.wave = Wave()
        self.wave.sought.connect(player.seek)
        times = QHBoxLayout()
        self.played, self.soon, self.left = label('0:00', 'dim'), label('', 'dim'), label('', 'dim')
        times.addWidget(self.played)
        times.addStretch(1)
        times.addWidget(self.soon)
        times.addStretch(1)
        times.addWidget(self.left)
        shape = QVBoxLayout()
        shape.setSpacing(4)
        shape.addWidget(self.wave)
        shape.addLayout(times)
        column.addLayout(shape)

        keys = QHBoxLayout()
        keys.setSpacing(8)
        self.back_button = button('', player.previous, 'icon', texts.DECK_BACK, icon='previous')
        self.play_button = button('', player.toggle, 'primary', texts.DECK_PAUSE)
        self.play_button.setStyleSheet(f'QPushButton {{ padding: {PLAY_PAD}px 0px; }}')
        self.play_button.setFixedWidth(PLAY)
        self.next_button = button('', player.next, 'icon', texts.DECK_NEXT, icon='next')
        self.mix_button = button(texts.DECK_MIX, player.mix_now, None, texts.DECK_MIX_TIP)
        for key, words in ((self.back_button, texts.DECK_BACK), (self.next_button, texts.DECK_NEXT)):
            key.setAccessibleName(words)
        keys.addStretch(1)
        for key in (self.back_button, self.play_button, self.next_button):
            keys.addWidget(key)
        keys.addSpacing(6)
        keys.addWidget(self.mix_button)
        keys.addStretch(1)
        column.addLayout(keys)

        knobs = QHBoxLayout()
        knobs.setSpacing(0)
        self.low, self.mid, self.high = (Knob(name, band_words) for name in (texts.DECK_LOW, texts.DECK_MID, texts.DECK_HIGH))
        self.filter = Knob(texts.DECK_FILTER, filter_words, texts.DECK_FILTER_TIP)
        for knob in (self.low, self.mid, self.high, self.filter):
            knob.valueChanged.connect(self._turned)
            knobs.addWidget(knob, 1)
        column.addLayout(knobs)

        loud = QHBoxLayout()
        loud.setSpacing(9)
        self.speaker = label('')
        self.volume = VolumeSlider()
        self.volume.setRange(0, 100)
        self.volume.setValue(player.volume)
        self.volume.setAccessibleName(texts.DECK_VOLUME)
        self.volume.setToolTip(texts.DECK_VOLUME)
        self.volume.valueChanged.connect(self._loudness)
        loud.addWidget(self.speaker)
        loud.addWidget(self.volume, 1)
        column.addLayout(loud)

        self.coming = QWidget()                     # what comes next: in a low window it is only in the list
        low = QVBoxLayout(self.coming)
        low.setContentsMargins(0, 0, 0, 0)
        low.setSpacing(9)
        low.addWidget(divider())
        after = QHBoxLayout()
        after.setSpacing(9)
        self.next_cover = Cover(NEXT_COVER)
        self.next_name = Elided('')
        after.addWidget(self.next_cover)
        after.addWidget(label(texts.DECK_COMES, 'dim'))
        after.addWidget(self.next_name, 1)
        low.addLayout(after)
        column.addWidget(self.coming)
        self.mix_key = MixKey()                     # how the next transition is made: opens its card. Also in a low window
        self.mix_key.clicked.connect(self.mix_wanted)
        column.addWidget(self.mix_key)

        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._move)
        player.changed.connect(self.refresh)
        theme.bind(self, self._draw_speaker)
        self.setVisible(False)

    def shortcuts(self, page: QWidget):
        """The keys that work on the whole page while a set plays."""
        add_shortcut(page, PLAY_KEYS, self.player.toggle, shown_on=self.play_button, what=texts.DECK_PLAY)
        add_shortcut(page, MIX_KEYS, self.player.mix_now, shown_on=self.mix_button)

    # ----- what is asked for -----
    def _turned(self, *_):
        self.player.knobs = Knobs(self.low.turn, self.mid.turn, self.high.turn, self.filter.turn)

    def _loudness(self, value: int):
        self.player.set_volume(value)
        self._draw_speaker()

    def _draw_speaker(self):
        self.speaker.setPixmap(icons.line_icon('speaker' if self.volume.value() else 'speaker_off', theme.PALETTE['muted'], 16))

    # ----- showing it -----
    def tall(self, all_of_it: bool) -> int:
        """How high it is with everything, or without what comes next."""
        if all_of_it != self.coming.isVisibleTo(self):
            self.coming.setVisible(all_of_it)
        self.layout().invalidate()                  # (or it remembers how high it was before)
        return self.sizeHint().height()

    def refresh(self):
        """Another song, another state or another plan."""
        player = self.player
        song, following = player.song, player.following
        if song is None:
            self._timer.stop()
            return
        self.name.say(song.name)
        result = song.result
        self.facts.setText(' · '.join(filter(None, (f'{result.bpm_text()} BPM' if result.bpm_text() else '', result.camelot))))
        number = player.number
        self.count.setText(f'{(number if number is not None else player._last_number) + 1} / {len(player.songs)}')
        heard = player.shape(song)
        self.wave.show_song(heard, song.seconds or 0.0, player.mix)
        running = player.running
        set_icon(self.play_button, 'pause' if running else 'play', 20)
        words = texts.DECK_PAUSE if running else texts.DECK_PLAY
        self.play_button.setToolTip(f'{words}\n{shortcut_text(PLAY_KEYS)}')
        self.play_button.setAccessibleName(words)
        ready = player.state != deck.GETTING
        self._set_enabled(((self.back_button, ready), (self.next_button, ready and following is not None),
                           (self.mix_button, player.state == deck.PLAYING and player.mix is not None), (self.wave, ready)))
        self.next_name.say(following.name if following is not None else '—')
        self.mix_key.setVisible(following is not None)
        self.mix_key.show_mix(player.how(song, following) if following is not None else How(), player.mix)
        self._show_cover(self.cover, song)
        self._show_cover(self.next_cover, following)
        self._move()
        self._timer.start() if player.state == deck.PLAYING and self.isVisible() else self._timer.stop()

    def _set_enabled(self, keys):
        """Next is off while the next song is made ready: whoever pressed it with the keyboard is on it again afterwards, not on some knob."""
        now = self.window().focusWidget()
        if now is not self:                                     # (somebody went on)
            self._waits = next((key for key, on in keys if not on and key is now), None)
        if self._waits is not None:
            self.setFocus(Qt.FocusReason.OtherFocusReason)      # before it is off: Qt would go on to the next key
        for key, on in keys:
            key.setEnabled(on)
        if self._waits is not None and self.player.state != deck.GETTING:
            (self._waits if self._waits.isEnabled() else self.play_button).setFocus(Qt.FocusReason.OtherFocusReason)
            self._waits = None

    def showEvent(self, event):             # noqa: N802 (Qt's name)
        super().showEvent(event)
        self.refresh()

    def hideEvent(self, event):             # noqa: N802 (Qt's name)
        super().hideEvent(event)
        self._timer.stop()

    def _move(self):
        player = self.player
        at, length, place = player.at(), self.wave.length, player.place()
        self.wave.go_to(at)
        self._say(self.played, time_text(at))
        self._say(self.left, f'−{time_text(length - at)}' if length else '')
        mix = player.mix
        if player.state == deck.GETTING:
            words = texts.DECK_WAIT
        elif place is not None and place.other:
            words = texts.DECK_MIXING
        elif player.following is None:
            words = texts.DECK_LAST
        else:
            words = texts.DECK_IN.format(time=time_text(mix.out_at - at + 0.5)) if mix is not None else ''
        self._say(self.soon, words)
        self.moved.emit()

    @staticmethod
    def _say(where, words: str):
        if where.text() != words:
            where.setText(words)

    # ----- covers: read on a thread, a few are kept -----
    def _show_cover(self, where: Cover, song):
        path = str(song.path) if song is not None else ''
        if where.property('path') == path:
            return
        where.setProperty('path', path)
        where.show_image(self._covers.get(path))
        if path and path not in self._covers:
            def read():
                try:
                    found = tags.read_cover(song.path)
                    image = decode_cover(found[0], COVER * 3) if found else QImage()
                except Exception:                   # noqa: BLE001 (a song without a readable cover shows a note)
                    image = QImage()
                try:
                    self._read.emit(path, image)
                except RuntimeError:                # the window is gone
                    pass
            threading.Thread(target=read, name='set-player-cover', daemon=True).start()

    def _cover_read(self, path: str, image: QImage):
        self._covers[path] = image
        while len(self._covers) > KEPT:
            del self._covers[next(iter(self._covers))]
        for where in (self.cover, self.next_cover):
            if where.property('path') == path:
                where.show_image(image)
