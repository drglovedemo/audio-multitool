"""Where the card for a transition is on the DJ sets page: small, beside the player over the list, or wide, between the two songs in the list, which makes
room for it (v.8.45.0). It opens and closes, goes from one size to the other, moves with the list, and follows the player to the next transition."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QRect, QRectF, Qt
from PySide6.QtGui import QRegion
from PySide6.QtWidgets import QWidget

from shiboken6 import isValid

from core import motion

from .. import logic
from ..setrows import CARD, GAP, LINK
from .mixcard import SMALL_WIDTH, MixCard, holds_keyboard

MORPH_MS, OPEN_MS = 320, 220
EDGE = 12                       # px between the small card and what stands beside it
EASING = QEasingCurve.Type.InOutCubic


def give_keyboard(before: QWidget | None, table: QWidget):
    """Back to what had it, else to the songs."""
    there = before is not None and isValid(before) and before.window() is table.window() and before.isVisible() and before.isEnabled()
    (before if there else table).setFocus(Qt.FocusReason.OtherFocusReason)


class MixPlace(QObject):
    def __init__(self, view, table, beside, player):
        """``view``: the page, the card's parent; ``table``: ``SetRows``; ``beside``: the column with the player; ``player``: ``deck.SetPlayer``."""
        super().__init__(view)
        self.view, self.table, self.beside, self.player = view, table, beside, player
        self.card = MixCard(view)
        self.card.setVisible(False)
        self.card.size_wanted.connect(self.resize)
        self.card.closed.connect(self.close)
        self.pair: tuple[int, int] | None = None        # the ids of the two songs
        self.follows = False                            # it goes on to the next transition with the player
        self.wide = bool(logic.options()['mix_wide'])
        self._from: QRectF | None = None                # where the small card was when it began to grow
        self._before: QWidget | None = None             # what had the keyboard when it opened
        table.verticalScrollBar().valueChanged.connect(lambda _value: self.put())
        for watched in (table.viewport(), beside, self.card):
            watched.installEventFilter(self)
        player.changed.connect(self._player_changed)

    @property
    def open(self) -> bool:
        return self.pair is not None

    # ----- opening and closing -----
    def show(self, number: int):
        """The card for the transition after song ``number`` (counted from 0); the same one again: closed."""
        songs = self.view.set.songs
        if not 0 <= number < len(songs) - 1:
            return
        pair = songs[number].id, songs[number + 1].id
        if pair == self.pair:
            self.close()
            return
        for moving in ('gap', 'morph'):             # (it may be closing just now)
            motion.stop(self, moving)
        if self.pair is None or not self.wide:
            self.table.set_gap(None, 0)
        current = self.player.current is not None and pair[0] == self.player.current
        was_open, self.pair, self.follows = self.open, pair, current
        if not was_open:
            self._before = self.view.window().focusWidget()
            self.card.order_tabs(self.table)
        self.refresh()
        if self.wide:
            if was_open:
                self.table.set_gap(None, 0)
            self.card.set_spread(1.0, self._widths())
            self._grow_gap(0.0, 1.0)
            self.card.setVisible(True)
        else:
            self.card.set_spread(0.0, self._widths())
            self.put()
            if not was_open:
                motion.fade_in(self.card)
        self.card.raise_()
        self.card.setFocus()                        # (its presets take it as soon as they can be used)

    def close(self):
        if self.pair is None:
            return
        self.pair = None
        motion.stop(self, 'morph')
        back = holds_keyboard(self.card)

        def gone():
            self.card.setVisible(False)
            self.card.clearMask()
            self.table.set_gap(None, 0)
        if self.wide and self.table.gap_height:
            self._grow_gap(1.0, 0.0, gone)
        else:
            gone()
        if back:                                    # (it also closes by itself, while somebody is at another key)
            give_keyboard(self._before, self.table)

    def _grow_gap(self, start: float, end: float, done=None):
        """The list makes room for the wide card, or closes it."""
        number = self._number() if self.pair else self.table.gap_number()
        if number is None:
            if done:
                done()
            return
        song, high = self.view.set.songs[number].id if self.pair else self.table.gap_song, self._high()
        begin = self.table.verticalScrollBar().value()

        def step(share: float):
            self.table.set_gap(song, round(high * share))
            if end > start:                                     # the songs above and below come into sight
                self.table.verticalScrollBar().setValue(round(begin + (self.table.gap_scroll() - begin) * share))
            self.put()
        motion.tween(self, 'gap', start, end, step, duration=OPEN_MS, done=done, easing=EASING)

    # ----- from one size to the other -----
    def resize(self, wide: bool):
        if wide == self.wide or self.pair is None:
            return
        self.wide = wide
        logic.save_options(mix_wide=wide)
        motion.stop(self, 'gap')
        number, high = self._number(), self._high()
        if number is None:
            return
        song, bar, begin = self.view.set.songs[number].id, self.table.verticalScrollBar(), self.table.verticalScrollBar().value()
        self.card.clearMask()

        def step(spread: float):
            self.table.set_gap(song, round(high * spread))
            if wide:
                bar.setValue(round(begin + (self.table.gap_scroll() - begin) * spread))
            self.card.set_spread(spread, self._widths())
            self.put()
        motion.tween(self, 'morph', self.card.spread, 1.0 if wide else 0.0, step, duration=MORPH_MS, easing=EASING)

    # ----- where it is -----
    def _number(self) -> int | None:
        """The place in the set of the song that goes."""
        return self.view.set.place(self.pair[0]) if self.pair else None

    def _high(self) -> int:
        """The room the list makes for the wide card."""
        self.card.room = self.table.viewport().height() - CARD - LINK - 2 * GAP
        return self.card.height_for(self._widths()[1], True) + GAP

    def _widths(self) -> tuple[float, float]:
        return float(min(SMALL_WIDTH, self.table.viewport().width() - 2 * EDGE)), float(self.table.gap_rect().width())

    def _small(self) -> QRectF:
        """Beside the player, on the same ground."""
        width = self._widths()[0]
        high = self.card.height_for(width, False)
        corner = self.beside.mapTo(self.view, self.beside.rect().bottomLeft())
        return QRectF(corner.x() - EDGE - width, max(8, corner.y() + 1 - high), width, high)

    def _in_list(self) -> QRectF:
        gap = self.table.gap_rect()
        corner = self.table.viewport().mapTo(self.view, gap.topLeft())
        return QRectF(corner.x(), corner.y(), gap.width(), self.card.height_for(gap.width(), True))

    def put(self):
        """The card where it belongs now, also half-way between its two sizes."""
        if self.card.isHidden() and self.pair is None:
            return
        spread = self.card.spread
        self.card.widths = self._widths()
        one = self._small() if spread < 1 else None
        two = self._in_list() if spread > 0 else None
        if one is not None and two is not None:
            place = QRectF(*(a + (b - a) * spread for a, b in zip(one.getRect(), two.getRect())))
        else:
            place = one or two
        self.card.setGeometry(place.toRect())
        if spread == 1:                                         # it scrolls away under the edges of the list, and unfolds with its gap
            window = QRect(self.table.viewport().mapTo(self.view, self.table.viewport().rect().topLeft()), self.table.viewport().size())
            window = window.intersected(QRect(place.toRect().topLeft(), place.toRect().size()).adjusted(0, 0, 0, min(0, self.table.gap_height - GAP - round(place.height()))))
            self.card.setMask(QRegion(window.translated(-self.card.pos()))) if window.height() > 0 else self.card.setMask(QRegion(-5, -5, 1, 1))
        elif not self.card.mask().isEmpty():
            self.card.clearMask()

    def eventFilter(self, watched, event):  # noqa: N802 (Qt's name)
        kind = event.type()
        if watched is self.card:
            if kind == QEvent.Type.Wheel and self.card.spread > 0.5:        # the list goes on scrolling under the mouse
                bar = self.table.verticalScrollBar()
                bar.setValue(bar.value() - round(event.angleDelta().y() / 120 * bar.singleStep() * 3))
                return True
        elif kind in (QEvent.Type.Resize, QEvent.Type.Move) and self.pair is not None:
            if self.wide and self.card.spread == 1 and not motion.running(self, 'gap'):
                self.table.set_gap(self.table.gap_song, self._high())       # (the picture is lower in a low list)
            self.put()
        return False

    # ----- what it is about -----
    def refresh(self):
        """The set or a choice was changed."""
        if self.pair is None:
            return
        number, songs = self._number(), self.view.set.songs
        if number is None or number + 1 >= len(songs):
            self.close()
            return
        one, other = songs[number], songs[number + 1]
        self.pair = one.id, other.id
        how = self.view.set.how(one, other)
        self.card.show_pair(number + 2, one, other, how)
        if self.wide and not motion.running(self, 'gap') and not motion.running(self, 'morph'):
            self.table.set_gap(one.id, self._high())
        self.put()
        self.player.study(one, other, how, lambda *found, pair=self.pair: self.card.show_look(*found) if pair == self.pair else None)

    def _player_changed(self):
        if self.pair is None or not self.follows:
            return
        player = self.player
        place = player.place()
        if player.current is None or player.current == self.pair[0] or place is not None and place.other:
            return                                              # (while it is heard it stays, to be watched)
        number = self.view.set.place(player.current)
        if number is None or number + 1 >= len(self.view.set.songs):
            self.close()
            return
        with motion.blend(self.view):
            self.pair = self.view.set.songs[number].id, self.view.set.songs[number + 1].id
            self.refresh()

    def follow_sound(self):
        """How far the mix is, for the line in the big picture (asked for many times a second)."""
        if self.pair is None:
            return
        place = self.player.place()
        now = place is not None and place.other and {place.key, place.other} == set(self.pair)
        self.card.picture.go_to(place.share if now else None)
        if self.follows and not now and self.player.current != self.pair[0]:
            self._player_changed()
