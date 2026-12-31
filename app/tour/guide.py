"""Goes through the steps of one tour. It knows a step only as ``core.tour.Step``: words, where to point, how to get the page ready."""
from __future__ import annotations

import traceback
from collections.abc import Callable

from PySide6.QtCore import QObject, QPoint, QRect, QTimer, Signal
from PySide6.QtWidgets import QWidget

from core import motion
from core.tour import Spot, Tour

from .card import Card
from .veil import EDGE, PADDING, Blocker, Shade, join, place_card

LOOK_MS = 40                    # how often it is checked that what is pointed at is still there (panels slide, windows change size)


class Guide(QObject):
    ended = Signal(bool)            # True: gone through to the end
    offered = Signal(str)           # the card's extra button: another tour's key

    def __init__(self, area: QWidget, tour: Tour, go: Callable[[str], None], *, free: Callable[[], QRect] = QRect,
                 offer_name: Callable[[str], str] = str, log: Callable[[str], None] = print):
        """``area``: what is dimmed. ``go(page)`` opens a page. ``free()``: the part of ``area`` that stays usable (the window's
        buttons); the card keeps below it. ``offer_name(key)``: the words for another tour ('': do not offer it)."""
        super().__init__(area)
        self.area, self.tour, self.go, self.free, self.offer_name, self.log = area, tour, go, free, offer_name, log
        self.number = -1
        self.moving = False             # the tour itself is changing the page
        self.shade, self.blocker = Shade(area), Blocker(area)
        self.card = Card(self.blocker)
        self.card.next_wanted.connect(self.next)
        self.card.back_wanted.connect(self.back)
        self.card.close_wanted.connect(lambda: self.ended.emit(False))
        self.card.offer_wanted.connect(lambda: self.offered.emit(self.step.offer))
        self._placed = None             # what the card was placed for
        self._timer = QTimer(self)
        self._timer.setInterval(LOOK_MS)
        self._timer.timeout.connect(self.look)

    @property
    def step(self):
        return self.tour.steps[self.number]

    # ----- from step to step -----
    def start(self, number: int = 0):
        self.show_step(number)
        for widget in (self.shade, self.blocker):
            widget.show()
            widget.raise_()
        self.card.take_keyboard()
        self.look()
        self._timer.start()
        motion.tween(self.shade, 'veil', 0.0, 1.0, self.shade.set_strength, duration=motion.NORMAL)

    def next(self):
        if self.number + 1 >= len(self.tour.steps):
            self.ended.emit(True)
        else:
            self.show_step(self.number + 1)

    def back(self):
        if self.number > 0:
            self.show_step(self.number - 1)

    def show_step(self, number: int):
        self.number = number
        step = self.step
        self.moving = True
        try:
            if step.page:
                self.go(step.page)
            if step.show is not None:
                step.show()
        except Exception:               # the words still say it; only the page may not look as they do
            self.log(f'A step of the tour could not get its page ready:\n{traceback.format_exc()}')
        finally:
            self.moving = False
        self.card.say(step.title, step.text, number + 1, len(self.tour.steps), self.tour.note,
                      self.offer_name(step.offer) if step.offer else '')
        self._placed = None
        self.look()

    # ----- where to point -----
    def spots(self) -> list[Spot]:
        """The step's controls that can be seen now."""
        try:
            found = list(self.step.spots())
        except Exception:
            if self._placed is None:            # said once a step, not 25 times a second
                self.log(f'A step of the tour found nothing to point at:\n{traceback.format_exc()}')
            return []
        return [spot for spot in found if spot is not None and spot.widget.isVisibleTo(self.area)]

    def _hole(self, spot: Spot) -> QRect:
        """The place of a spot in the dimmed area, only what is not cut off by what it stands in."""
        widget = spot.widget
        seen = QRect(widget.rect()) if spot.part is None else spot.part.intersected(widget.rect())
        seen.moveTopLeft(widget.mapTo(self.area, seen.topLeft()))
        above = widget.parentWidget()
        while above is not None and above is not self.area:
            seen = seen.intersected(QRect(above.mapTo(self.area, QPoint(0, 0)), above.size()))
            above = above.parentWidget()
        if seen.isEmpty():
            return QRect()
        return seen.adjusted(-PADDING, -PADDING, PADDING, PADDING).intersected(self.area.rect().adjusted(1, 1, -1, -1))

    def look(self):
        """Light what the step is about, where it is right now, and put the card beside it."""
        for widget in (self.shade, self.blocker):
            if widget.size() != self.area.size():
                widget.setGeometry(self.area.rect())
        spots, free = self.spots(), self.free()
        holes = join([hole for hole in map(self._hole, spots) if not hole.isEmpty()])
        self.card.say_menu(list(dict.fromkeys(spot.in_menu for spot in spots if spot.in_menu)))
        now = (self.area.size().toTuple(), [hole.getRect() for hole in holes], self.card.size().toTuple(), free.getRect())
        if now != self._placed:
            self._placed = now
            self.blocker.leave_free(free)
            self.shade.cut(holes)
            place = self.area.rect().adjusted(EDGE, max(EDGE, free.bottom() + 1), -EDGE, -EDGE)
            self.card.move(place_card(self.card.size(), place, holes))
        focus = self.area.window().focusWidget()
        if self.blocker.isVisible() and (focus is None or not self.card.isAncestorOf(focus)):
            self.card.take_keyboard()           # a page that was opened took it

    # ----- the end -----
    def set_shown(self, shown: bool):
        """Out of the way while another tour, offered on the card, runs."""
        for widget in (self.shade, self.blocker):
            widget.setVisible(shown)
        (self._timer.start if shown else self._timer.stop)()

    def finish(self):
        """Take everything off the window and let the tour tidy up what it made."""
        self._timer.stop()
        motion.stop(self.shade, 'veil')
        for widget in (self.shade, self.blocker):
            widget.hide()
            widget.deleteLater()
        if self.tour.end is not None:
            try:
                self.tour.end()
            except Exception:
                self.log(f'A tour could not tidy up:\n{traceback.format_exc()}')
        self.deleteLater()
