"""The cover on its way between the page and the big view (v.8.36.0): it grows out of its place on the page into the large
one, and back, while the rest goes over from the one view into the other (``core.motion.blend``, which paints it).

Turned round half-way, it goes on from where it is. Where the page shows no cover (the taller list), the large one grows a
little in its own place instead. The bars beside the cover travel with it (v.8.39.0) and go on moving; where only one
of the two views has them, they fade.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainter

LESS = 0.85         # of its size: where the large cover begins when the page shows none


class CoverFlight:
    """One journey. Made before the view changes; ``tab.flight`` while it lasts."""

    def __init__(self, tab):
        self.tab, self.quiet, self.part = tab, False, 0.0
        before = tab.flight
        if before is not None and before.end is not None:
            self.start, self.old = before.place(), before.new
            before.quiet = True             # the picture taken now must not have it: it goes on from there
        else:
            self.start, self.old = self._seen_at(), self._shown()._seen() if self._seen_at() else None
        self.bars_from = before.bars_at() if before is not None and before.end is not None else tab.visualizer.places()
        self.bars_to = [None, None]
        self.end = self.new = self.view = None
        self.fades = 0                      # 1: it appears, -1: it goes away (the page shows no cover)
        self._away(True)
        tab.flight = self

    def _shown(self):
        return self.tab.big_cover if self.tab.big_view else self.tab.cover

    def _seen_at(self) -> QRectF | None:
        view = self._shown()
        if not view.isVisible():
            return None
        return QRectF(view.square().translated(QPointF(view.mapTo(self.tab, view.rect().topLeft()))))

    def _away(self, away: bool):
        for view in (self.tab.cover, self.tab.big_cover):
            view.away = away
            view.update()
        self.tab.visualizer.set_away(away)

    # ----- called by the blend -----
    def arrive(self):
        """The new view stands: where to?"""
        self.view = self._shown()
        self.end = self._seen_at()
        if self.end is None and self.start is not None:
            self.end, self.fades = _less(self.start), -1
        elif self.start is None and self.end is not None:
            self.start, self.fades = _less(self.end), 1
        self.new = self.view._seen(whole=True) if self.fades >= 0 else self.old
        self.old = self.old or self.new
        self.tab.visualizer.arrange()
        self.bars_to = self.tab.visualizer.places()

    def taken(self):
        """The pictures without it are made."""
        self._away(False)

    def place(self) -> QRectF:
        return _between(self.start, self.end, self.part)

    def bars_at(self) -> list[QRectF | None]:
        """Where the bars of each side are now."""
        return [_between(a, b, self.part) if a and b else a or b for a, b in zip(self.bars_from, self.bars_to)]

    def paint(self, painter: QPainter):
        if self.quiet or self.start is None or self.end is None:
            return
        part = self.part
        for bars, a, b, at in zip(self.tab.visualizer.sides, self.bars_from, self.bars_to, self.bars_at()):
            if at:
                painter.setOpacity(1.0 if a and b else part if b else 1 - part)
                bars.paint_at(painter, at)
        whole = 1.0 if not self.fades else part if self.fades > 0 else 1 - part
        place = self.place()
        painter.setOpacity(whole)
        if not self.view.has_image():       # the quiet square is drawn anew, so its line and disc stay sharp
            self.view._paint_look(painter, place)
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(place, self.old, QRectF(self.old.rect()))
        painter.setOpacity(whole * part)
        painter.drawPixmap(place, self.new, QRectF(self.new.rect()))

    def done(self):
        if self.tab.flight is self:         # (not when the next one has taken over)
            self.tab.flight = None
            self._away(False)
            self.tab.visualizer.arrange()


def _between(a: QRectF, b: QRectF, part: float) -> QRectF:
    return QRectF(*(x + (y - x) * part for x, y in zip(a.getRect(), b.getRect())))


def _less(place: QRectF) -> QRectF:
    side = place.width() * LESS
    return QRectF(place.center().x() - side / 2, place.center().y() - side / 2, side, side)
