"""The bars (or wave, or dots: ``core/visuals.py``) beside the page's cover that move with the music (v.8.35.0), as in the logo: the bass next to the cover, the treble
at the edges, where they get lower and paler.

In the big view too (v.8.36.0), beside the large cover; on the way there they go with it (v.8.39.0, ``coverflight.py``).

They show the real sound after the equalizer (``soundtap.py``), lined up with what is heard now. ``Visualizer`` finds the free
room on both sides of the cover (one side when the song's name or the page's edge is on the other, none when there is too little), and runs only
while there is something to see: the page is open, a song plays, the switch in Settings and "Use animations" are on. Paused, the
bars sink to a thin still line and everything stops. When the window is busy pictures are left out, never sound.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, QSizeF, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QWidget

from core import covercolours, motion, settings, theme, visuals

from . import logic
from .soundtap import SoundTap, Spectrum

FRAME_MS = 33                   # about 30 pictures a second
GAP = 18                        # px between the cover (or the song's name) and the first bar
LEAST_WIDTH, LEAST_HEIGHT = 120, 48     # px: with less room there are no bars on that side
STILL = 0.004                   # below this a bar has come to rest
LATE = 2.5                      # pictures: the window was busy this long, so the next one is left out too
LOOK_AGAIN = 15                 # pictures: how often the free room is looked at again (a longer name)
QUIETEST = 0.01                 # volume: below it the bars get smaller with it


class Visualizer(QObject):
    def __init__(self, tab, content: QWidget):
        super().__init__(tab)
        self.tab, self.content = tab, content
        self.tap = SoundTap()
        self.look = visuals.look_of(settings.current().section('player'))
        self.sides = [visuals.Side(content, -1, self.look), visuals.Side(content, 1, self.look)]
        self._cover, self._colours = QImage(), None     # the playing song's cover; its colours, once they are asked for
        self.paint = visuals.paint_for(self.look)
        self.playing = False
        self.clock = time.perf_counter
        self._levels = None                 # what is shown now, for the side with more bars
        self._spectrum: Spectrum | None = None
        self._last = self._pictures = 0
        self._rest = False
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self._tick)
        self._soon = QTimer(self)           # looks at the room once after a run of changes
        self._soon.setSingleShot(True)
        self._soon.setInterval(0)
        self._soon.timeout.connect(self.arrange)
        content.placed = self.arrange       # with the cover, not a picture later (v.8.39.0)
        for part in (content, tab.cover, tab.big_cover, tab):
            part.installEventFilter(self)
        tab.ctx.settings.on_change(self._setting_changed)
        for bars in self.sides:
            theme.bind(bars, bars.update)
        theme.bind(self.sides[0], self._themed)
        self.on = logic.options()['visualizer']

    # ----- when -----
    def wanted(self) -> bool:
        return self.on and motion.enabled() and self.tab.queue.current is not None

    def seen(self) -> bool:
        return self.tab.isVisible() and not self.tab.window().isMinimized() and any(not bars.isHidden() for bars in self.sides)

    def set_playing(self, playing: bool):
        self.playing = playing
        self.arrange()

    def refresh(self):
        """Start or stop to match what is going on now."""
        moving = self.seen() and (self.playing or self._up())
        if moving and not self.timer.isActive():
            self._last = self.clock()
            self.timer.start()
        elif not moving:
            self.timer.stop()
        if self.tab.audio is not None:      # the sound thread hands nothing over while nobody looks
            self.tab.audio.set_tap(self.tap if moving and self.playing else None)

    def _up(self) -> bool:
        return self._levels is not None and bool((self._levels > STILL).any())

    def close(self):
        self.on = False
        self.timer.stop()
        self._soon.stop()
        if self.tab.audio is not None:
            self.tab.audio.set_tap(None)

    def _setting_changed(self, key: str):
        if key not in ('player', motion.SETTING):
            return
        try:
            on, look = logic.options()['visualizer'], visuals.look_of(settings.current().section('player'))
            if look != self.look:
                self.look = look
                self._recolour()
                self.arrange()
                self._move()                    # (paused too: in its new shape at once)
            if on != self.on or key == motion.SETTING:
                self.on = on
                self.arrange()
        except RuntimeError:                # the window is gone
            pass

    # ----- its colours -----
    def set_cover(self, image: QImage | None):
        """The cover of the song that plays now: with "Cover colors" the colours go over as the cover does."""
        self._cover, self._colours = image if image is not None else QImage(), None
        if self.look.colour == visuals.COVER:
            self._recolour(slowly=True)

    def _themed(self):
        self._colours = None                    # (what can be seen depends on the ground)
        self._recolour()

    def _recolour(self, slowly: bool = False):
        if self.look.colour == visuals.COVER and self._colours is None:
            self._colours = covercolours.of_cover(self._cover, QColor(theme.PALETTE['background']))
        before, after = self.paint, visuals.paint_for(self.look, self._colours or ())
        if slowly and self.seen() and motion.enabled():
            motion.tween(self, 'colours', 0.0, 1.0, lambda part: self._show_paint(before.towards(after, part)),
                         duration=motion.COVER, easing=motion.EVEN, done=lambda: self._show_paint(after))
        else:
            motion.stop(self, 'colours')
            self._show_paint(after)

    def _show_paint(self, paint):
        self.paint = paint
        for side in self.sides:
            side.set_look(self.look, paint)

    def eventFilter(self, part, event):     # noqa: N802 (Qt's name)
        if event.type() in (QEvent.Type.LayoutRequest, QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show, QEvent.Type.Hide,
                            QEvent.Type.ParentChange):
            self._soon.start()
            if part in (self.tab.cover, self.tab.big_cover) and event.type() in (QEvent.Type.Resize, QEvent.Type.Move):
                self.arrange()                  # it may be drawn before the page is told
        return False

    def set_away(self, away: bool):
        """They travel with the cover into the other view (coverflight.py), which draws them meanwhile."""
        for bars in self.sides:
            bars.away = away
            bars.update()

    def places(self) -> list[QRectF | None]:
        """Where each side is on the tab now (None: it is not shown)."""
        return [None if bars.isHidden() or not bars.isVisible() else
                QRectF(QPointF(bars.mapTo(self.tab, QPoint())), QSizeF(bars.size())) for bars in self.sides]

    def look_soon(self):
        self._soon.start()

    # ----- where -----
    def arrange(self):
        """Put the bars where there is room for them now."""
        rooms = self._rooms() if self.wanted() else [None, None]
        for bars, room in zip(self.sides, rooms):
            if room is not None:
                if bars.geometry() != room:
                    bars.setGeometry(room)
                bars.raise_()
            if bars.isHidden() != (room is None):
                bars.setVisible(room is not None)
        if self._levels is not None and self._count() and self._as_many(self._count()):     # as high in the new width at once
            self._show_levels()
        self.refresh()

    def _count(self) -> int:
        return max((side.count for side in self.sides if not side.isHidden()), default=0)

    def _as_many(self, bars: int) -> bool:
        """The levels for this number of bars. Were they for another?"""
        if self._levels is not None and len(self._levels) == bars:
            return False
        import numpy as np
        self._levels = np.zeros(bars) if self._levels is None else np.array(visuals.resampled(self._levels, bars))
        return True

    def _show_levels(self):
        for side in self.sides:
            if not side.isHidden():
                side.show_levels(self._levels)

    def _rooms(self) -> list[QRect | None]:
        """The free room left and right of the cover, on the page."""
        content, cover = self.content, self.tab.big_cover if self.tab.big_view else self.tab.cover
        if not content.isAncestorOf(cover) or not cover.isVisibleTo(content):       # (in the side column there is none beside it)
            return [None, None]
        at = cover.square().toRect().translated(cover.mapTo(content, QPoint()))       # (the big one's widget is wider than its picture)
        margins = content.layout().contentsMargins()
        edges = margins.left(), content.width() - margins.right()
        rooms = [QRect(QPoint(edges[0], at.top()), QPoint(at.left() - GAP - 1, at.bottom())),
                 QRect(QPoint(at.right() + GAP + 1, at.top()), QPoint(edges[1] - 1, at.bottom()))]
        for number, towards in ((0, -1), (1, 1)):
            for taken in self._taken():
                rooms[number] = _beside(rooms[number], taken, towards)
        if all(room.width() >= LEAST_WIDTH for room in rooms):          # alike on both sides
            top, bottom = max(room.top() for room in rooms), min(room.bottom() for room in rooms)
            wide = min(room.width() for room in rooms)
            rooms = [QRect(rooms[0].right() - wide + 1, top, wide, bottom - top + 1), QRect(rooms[1].left(), top, wide, bottom - top + 1)]
        return [room if room.width() >= LEAST_WIDTH and room.height() >= LEAST_HEIGHT else None for room in rooms]

    def _taken(self) -> list[QRect]:
        """What else stands on the page near the cover: the song's name as wide as its words, buttons, whole rows."""
        tab, found = self.tab, []
        for part in (tab.title_label, tab.detail_label, tab.big_title, tab.big_artist, tab.big_album):
            if part.text() and part.isVisibleTo(self.content) and self.content.isAncestorOf(part):
                box = QRect(part.mapTo(self.content, QPoint()), part.size())
                wide = min(box.width(), part.fontMetrics().horizontalAdvance(part.text()) + 4)
                if part.alignment() & Qt.AlignmentFlag.AlignRight:
                    box.setLeft(box.right() - wide)
                elif part.alignment() & Qt.AlignmentFlag.AlignHCenter:
                    box = QRect(box.center().x() - wide // 2, box.top(), wide, box.height())
                else:
                    box.setWidth(wide)
                found.append(box)
        for part in (tab.shuffle_button, tab.previous_button, tab.play_button, tab.next_button, tab.repeat_button, tab.mute_button,
                     tab.volume_slider, tab.output_button, tab.eq_panel.header, tab.layouts.corner, tab.bar_box, tab.seek_row,
                     tab.sound_row, tab.list_head, tab.table):
            if self.content.isAncestorOf(part) and part.isVisibleTo(self.content):
                found.append(QRect(part.mapTo(self.content, QPoint()), part.size()))
        return found

    # ----- moving -----
    def _tick(self):
        if not self.seen() or not (self.playing or self._up()):
            self.refresh()
            return
        now = self.clock()
        late, self._last = now - self._last > LATE * FRAME_MS / 1000, now
        self._rest = late and not self._rest        # the window has other work: leave a picture out
        if self._rest:
            return
        self._pictures += 1
        if self._pictures % LOOK_AGAIN == 0:
            self.arrange()
        self._move()

    def _move(self):
        bars = self._count()
        if not bars:
            return
        import numpy as np
        self._as_many(bars)
        rise, fall, sink = visuals.MOVES[self.look.speed]
        wanted, down = np.zeros(bars), sink
        if self.playing:
            down, sound = fall, self.tap.latest()
            if sound is not None:
                samples, rate = sound
                if self._spectrum is None or (self._spectrum.bars, self._spectrum.rate) != (bars, rate):
                    self._spectrum = Spectrum(bars, rate)
                wanted = self._spectrum.levels(samples, 1 / max(QUIETEST, self.tab.audio.volume))
        self._levels = self._levels + (wanted - self._levels) * np.where(wanted > self._levels, rise, down)
        if not self.playing and not self._up():
            self._levels = np.zeros(bars)
        self._show_levels()


def _beside(room: QRect, taken: QRect, towards: int) -> QRect:
    """What is left of ``room`` beside something that stands in it: above or below it when it is in the lower or upper part and wide,
    else past it (it is next to the cover) or up to it (it is at the far end)."""
    spaced = taken.adjusted(-GAP, -8, GAP, 8)
    if not room.isValid() or not room.intersects(spaced):
        return room
    room = QRect(room)
    if spaced.top() > room.top() + room.height() * 0.5:
        room.setBottom(spaced.top() - 1)
    elif spaced.bottom() < room.top() + room.height() * 0.15:
        room.setTop(spaced.bottom() + 1)
    elif (taken.center().x() - room.center().x()) * towards < 0:        # next to the cover
        if towards > 0:
            room.setLeft(spaced.right() + 1)
        else:
            room.setRight(spaced.left() - 1)
    elif towards > 0:
        room.setRight(spaced.left() - 1)
    else:
        room.setLeft(spaced.right() + 1)
    return room
