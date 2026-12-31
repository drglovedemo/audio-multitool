"""What a tour lays over the window: the dim ground with the holes, something that takes every click, and where the card goes."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRegion
from PySide6.QtWidgets import QWidget

from core import theme

PADDING = 6                     # px of light around a control
GAP = 12                        # px between a hole and the card
EDGE = 12                       # px between the card and the window's edges
CLEAR = 4                       # px the card at least keeps from a hole
STEP = 12                       # px: how finely a free place is looked for when none beside a hole is


def join(rects: list[QRect]) -> list[QRect]:
    """Holes that touch and lie side by side, or under each other, become one: two buttons in a row are one bright field."""
    joined = [rect for rect in rects if not rect.isEmpty()]
    found = True
    while found:
        found = False
        for n, one in enumerate(joined):
            for other in joined[n + 1:]:
                both = one.united(other)
                if one.intersects(other) and _area(both) <= 1.1 * (_area(one) + _area(other)):
                    joined = [rect for rect in joined if rect is not one and rect is not other] + [both]
                    found = True
                    break
            if found:
                break
    return joined


def _area(rect: QRect) -> int:
    return rect.width() * rect.height()


def place_card(size: QSize, area: QRect, holes: list[QRect]) -> QPoint:
    """Where the card stands: beside what it is about, never over it. ``area``: where it may be. Without a hole, the middle."""
    middle = area.center() - QRect(QPoint(0, 0), size).center()
    if not holes:
        return middle
    whole = QRect(holes[0])
    for hole in holes:
        whole = whole.united(hole)
    kept = [hole.adjusted(-CLEAR, -CLEAR, CLEAR, CLEAR) for hole in holes]
    most = QPoint(max(area.left(), area.right() + 1 - size.width()), max(area.top(), area.bottom() + 1 - size.height()))

    def inside(point: QPoint) -> QRect:
        return QRect(QPoint(max(area.left(), min(point.x(), most.x())), max(area.top(), min(point.y(), most.y()))), size)
    for hole in (whole, *holes):
        under, over = hole.bottom() + 1 + GAP, hole.top() - GAP - size.height()
        for x, y in ((hole.left(), under), (hole.left(), over), (hole.right() + 1 + GAP, hole.top()),
                     (hole.left() - GAP - size.width(), hole.top()), (hole.right() + 1 - size.width(), under),
                     (hole.right() + 1 - size.width(), over)):
            card = inside(QPoint(x, y))
            if not any(card.intersects(each) for each in kept):
                return card.topLeft()
    free, least = middle, None                  # anywhere there is room, near the first hole; else where it covers the least
    for y in (*range(area.top(), most.y(), STEP), most.y()):
        for x in (*range(area.left(), most.x(), STEP), most.x()):
            card = QRect(QPoint(x, y), size)
            covered = sum(_area(card.intersected(each)) for each in kept if card.intersects(each))
            far = (card.center() - holes[0].center()).manhattanLength()
            if least is None or (covered, far) < least:
                free, least = card.topLeft(), (covered, far)
    return free


class Shade(QWidget):
    """The dim ground. It only paints: the mouse goes through it."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.holes: list[QRect] = []
        self.strength = 1.0                     # goes up from 0 when a tour begins

    def cut(self, holes: list[QRect]):
        self.holes = holes
        self.update()

    def set_strength(self, strength: float):
        self.strength = strength
        self.update()

    def paintEvent(self, _event):               # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        ground, light = QPainterPath(), QPainterPath()
        ground.addRect(QRectF(self.rect()))
        for hole in self.holes:
            one = QPainterPath()
            one.addRoundedRect(QRectF(hole), theme.RADIUS_PANEL, theme.RADIUS_PANEL)
            light = light.united(one)
        dim, dark = QColor(theme.VEIL), theme.is_dark()
        dim.setAlphaF((theme.VEIL_DARK if dark else theme.VEIL_LIGHT) * self.strength)
        painter.fillPath(ground.subtracted(light), dim)
        painter.setOpacity(self.strength)
        painter.setPen(QPen(QColor(theme.PALETTE['line_strong' if dark else 'panel']), 2))
        painter.drawPath(light)


class Blocker(QWidget):
    """Lies over the window and takes what the mouse does, so nothing under it can be pressed, scrolled or dropped on.
    ``free``: the part that stays usable (the window's own buttons)."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAcceptDrops(True)               # and takes none

    def leave_free(self, free: QRect):
        self.setMask(QRegion(self.rect()).subtracted(QRegion(free)))

    def _take(self, event):
        event.accept()

    mousePressEvent = mouseReleaseEvent = mouseDoubleClickEvent = mouseMoveEvent = wheelEvent = contextMenuEvent = _take

    def dragEnterEvent(self, event):            # noqa: N802 (Qt's name)
        event.ignore()

