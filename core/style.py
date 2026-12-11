"""The app's Qt style (redesign step 1): Fusion, plus the two things a style sheet cannot do.

- **Check boxes with a check mark.** Style sheets can only fill the box. Here every check box is painted: each
  ``QCheckBox`` and the check boxes inside lists (album tracks, export choices). A ``QCheckBox``'s box fills and its mark
  draws in over 100 ms (``core.motion``; no movement with Reduce Motion or the Animations setting off, nor on its
  first appearance).
- **Rounded drop-down lists.** The open list of every ``QComboBox`` gets a frameless, see-through window, so the style
  sheet's rounded corners are really round, and a small check mark in the main colour beside the current item.

Installed once by ``app.main`` (``app.setStyle(AppStyle())``); the style sheet (``core.theme.QSS``) sits on top and
leaves these parts to it because its ``::indicator`` rules only give a size. Without this style (tests that only set the style
sheet) Qt draws its own check boxes: nothing breaks.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QProxyStyle, QStyle, QStyledItemDelegate

from . import motion, theme

BOX = 18            # px: the check box, as in the mock-up (its size is set in the style sheet: a Python pixelMetric
                    # here would be asked thousands of times while the window is built, costing start-up time)
CHECK_MS = 100      # the box fills and the mark draws in
MARK = ((0.22, 0.52), (0.42, 0.72), (0.79, 0.29))      # the check mark's three points, as parts of the box


def draw_mark(painter: QPainter, box: QRectF, colour: str, amount: float = 1.0, width: float = 2.2):
    """A check mark inside ``box``; ``amount`` (0-1) draws only the first part of the stroke, as if written."""
    if amount <= 0:
        return
    points = [QPointF(box.left() + x * box.width(), box.top() + y * box.height()) for x, y in MARK]
    first = (points[1] - points[0]).manhattanLength()       # near enough for splitting the stroke
    second = (points[2] - points[1]).manhattanLength()
    length = amount * (first + second)
    pen = QPen(QColor(colour), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if length <= first:
        painter.drawLine(points[0], points[0] + (points[1] - points[0]) * (length / first))
        return
    end = points[1] + (points[2] - points[1]) * min(1.0, (length - first) / second)
    painter.drawPolyline([points[0], points[1], end])


def paint_check(painter: QPainter, rect: QRectF, amount: float, *, hover=False, enabled=True, partial=False):
    """The check box itself: an outlined box that fills with the main colour while ``amount`` goes from 0 to 1."""
    p = theme.PALETTE
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = QRectF(rect).adjusted(0.75, 0.75, -0.75, -0.75)
    if not enabled:
        fill = theme.mix(p['surface'], p['faint'], amount)
        border, mark = p['faint'], p['surface']
    else:
        fill = theme.mix(p['raised'], p['primary'], amount)
        border = theme.mix(p['text'] if hover else p['muted'], p['primary'], amount)
        mark = p['on_primary']
    painter.setPen(QPen(QColor(border), 1.5))
    painter.setBrush(QColor(fill))
    painter.drawRoundedRect(box, 4, 4)
    inner = box.adjusted(box.width() * 0.08, box.height() * 0.08, -box.width() * 0.08, -box.height() * 0.08)
    if partial:            # "some of them": a short line
        painter.setPen(QPen(QColor(mark), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        y = inner.center().y()
        painter.drawLine(QPointF(inner.left() + inner.width() * 0.22, y), QPointF(inner.right() - inner.width() * 0.22, y))
    else:
        draw_mark(painter, inner, mark, amount)
    painter.restore()


class ComboItems(QStyledItemDelegate):
    """Items of an open drop-down list: drawn by the style sheet (hover shade, padding), plus a check mark in the main
    colour beside the item that is chosen now."""

    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self.combo = combo

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if index.row() == self.combo.currentIndex() and index.parent() == self.combo.rootModelIndex():
            rect = option.rect
            box = QRectF(rect.left() + 10, rect.center().y() - 5.5, 12, 12)
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            draw_mark(painter, box, theme.PALETTE['primary'], 1.0, 2.0)
            painter.restore()


class AppStyle(QProxyStyle):
    """Fusion with painted check boxes and rounded drop-down lists (see the module text)."""

    def __init__(self):
        super().__init__('Fusion')

    # ---- check boxes ----

    def drawPrimitive(self, element, option, painter, widget=None):
        if element in (QStyle.PrimitiveElement.PE_IndicatorCheckBox,
                       QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck):
            state = option.state
            on = bool(state & QStyle.StateFlag.State_On)
            partial = bool(state & QStyle.StateFlag.State_NoChange)
            amount = 1.0 if partial else self._amount(widget, on) if isinstance(widget, QCheckBox) else float(on)
            size = min(option.rect.width(), option.rect.height(), BOX)
            rect = QRectF(option.rect.x() + (option.rect.width() - size) / 2,
                          option.rect.y() + (option.rect.height() - size) / 2, size, size)
            paint_check(painter, rect, amount, hover=bool(state & QStyle.StateFlag.State_MouseOver),
                        enabled=bool(state & QStyle.StateFlag.State_Enabled), partial=partial)
            return
        super().drawPrimitive(element, option, painter, widget)

    @staticmethod
    def _amount(box: QCheckBox, on: bool) -> float:
        """How far this box is filled now. A change of its state starts a short fill (or empty) animation; the first
        time it is drawn, while it is hidden, or with motion off, it jumps to the end."""
        target = 1.0 if on else 0.0
        known = box.property('check_target')
        shown = box.property('check_shown')
        if known == target:
            return target if shown is None else float(shown)
        box.setProperty('check_target', target)
        if known is None or shown is None or not box.isVisible() or not motion.enabled():
            motion.stop(box, 'check')
            box.setProperty('check_shown', target)
            return target

        def step(value):
            box.setProperty('check_shown', value)
            box.update()
        motion.tween(box, 'check', float(shown), target, step, duration=CHECK_MS)
        return float(shown)

    # ---- polish: rounded lists for drop-downs (Fusion already gives check boxes their hover state) ----

    def polish(self, target):
        result = super().polish(target)
        if isinstance(target, QComboBox) and not target.property('round_popup'):
            # Its list is made round when first opened, not here: making every list window now would slow start-up
            target.setProperty('round_popup', True)
            target.installEventFilter(_opener())
        return result


class _Opener(QObject):
    """Rounds a drop-down's list just before it first opens: by mouse or by key (Space, F4, Alt+Down…)."""

    def eventFilter(self, combo, event):
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress):
            combo.removeEventFilter(self)
            round_popup(combo)
        return False


_shared_opener: _Opener | None = None


def _opener() -> _Opener:
    global _shared_opener
    if _shared_opener is None:
        _shared_opener = _Opener()
    return _shared_opener


class _FitWidth(QObject):
    """Widens an opening drop-down list to its longest item: the room for the check mark makes items wider than the
    drop-down box itself, and Qt would otherwise cut their names short with "…"."""

    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self.combo = combo

    def eventFilter(self, popup, event):
        if event.type() == QEvent.Type.Show:
            view = self.combo.view()
            extra = popup.width() - view.viewport().width()           # the list's padding, border and scroll bar
            needed = view.sizeHintForColumn(0) + extra
            if popup.width() < needed:
                popup.resize(needed, popup.height())
        return False


def round_popup(combo: QComboBox):
    """Give a drop-down its rounded list (once): frameless, see-through popup window and the ComboItems drawing.
    Called just before its first opening; code that opens a list itself (``showPopup``) can call it first."""
    if isinstance(combo.itemDelegate(), ComboItems):
        return
    combo.setItemDelegate(ComboItems(combo))
    popup = combo.view().window()               # Qt's private popup window around the list
    if popup is not combo.window():
        popup.setWindowFlags(popup.windowFlags() | Qt.WindowType.FramelessWindowHint
                             | Qt.WindowType.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        popup.installEventFilter(_FitWidth(combo))
