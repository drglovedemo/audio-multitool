"""Folder rows in the lists that open and close smoothly, and their arrow (v.8.25.1).

``FoldingRows`` goes in front of a QTreeView class. When the person opens or closes a folder (its arrow, a double click, the
keyboard), the list changes at once; for ``motion.NORMAL`` pictures of it lie on top, in which the songs are uncovered from
under their folder's row and the rows below move down (or back up). The arrow turns with them, down when open, and gets a
light ground and a clearer colour under the mouse. Pressed again half-way, it turns round from there. Folders that the app
opens itself (a search, the list drawn again) are open at once. With ``reveals`` a folder that the person opens near the bottom
also goes up as far as its songs need to be seen (v.8.31.0), in the same movement.
"""
from __future__ import annotations

# pyright: reportAttributeAccessIssue=false
# (the class here is only half of one: the other half, a Qt list, has what it calls)

from contextlib import contextmanager
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPersistentModelIndex, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from . import motion, theme

SPOT = 18                       # px, the ground under the arrow
SPOT_TINT = 0.16                # how strong it is under the mouse, of the words' colour
FOLD_KEYS = (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Plus, Qt.Key.Key_Minus)       # Qt's own, in a tree
PRESSES = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
BESIDE = 8                      # px right of the arrow's place that still count as the arrow (empty: the cell's own edge)


def draw_arrow(painter: QPainter, slot: QRectF, angle: float, hover: float):
    """A › in the middle of ``slot``, turned by ``angle`` (90: down); ``hover`` 0-1: how much the mouse is on it."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(slot.center())
    if hover:
        ground = QColor(theme.PALETTE['list_text'])
        ground.setAlphaF(SPOT_TINT * hover)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ground)
        painter.drawRoundedRect(QRectF(-SPOT / 2, -SPOT / 2, SPOT, SPOT), 4, 4)
    painter.rotate(angle)
    pen = QPen(QColor(theme.mix(theme.PALETTE['list_dim'], theme.PALETTE['list_text'], hover)), 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath(QPointF(-2, -4))
    path.lineTo(2, 0)
    path.lineTo(-2, 4)
    painter.drawPath(path)
    painter.restore()


@dataclass
class _Look:
    """The list as it looked, with the folder open or closed."""
    pixmap: QPixmap             # without this folder's arrow
    bottom: int                 # where the folder's row ends
    end: int                    # where the last row in it ends (the same while it is closed)


class _Slide(QWidget):
    """Lies over the rows while a folder opens or closes. Clicks go through it."""

    def __init__(self, view, row: QPersistentModelIndex, shut: _Look, open_: _Look, opening: bool):
        super().__init__(view.viewport())
        self.view, self.row, self.shut, self.open, self.opening = view, row, shut, open_, opening
        self.part = 0.0 if opening else 1.0         # how far it is open
        self.place: int | None = None               # where the list was scrolled to before this folder was opened
        self.ensurePolished()                       # first: the style sheet would take the last of these off again
        for attribute in (Qt.WidgetAttribute.WA_TransparentForMouseEvents, Qt.WidgetAttribute.WA_NoSystemBackground,
                          Qt.WidgetAttribute.WA_OpaquePaintEvent):
            self.setAttribute(attribute)
        self.setGeometry(view.viewport().rect())

    def renew(self):
        """The list got another width or height (a long folder brings the scroll bar): how it looks now, once more."""
        self.hide()
        look = self.view._look(self.row)
        if self.view.isExpanded(self.row):
            self.open = look
        else:
            self.shut = look
        self.setGeometry(self.view.viewport().rect())
        self.show()

    def step(self, part: float):
        self.part = part
        self.update()

    def bottom(self) -> int:
        """Where the folder's row ends now (a list that was scrolled down may move when it gets shorter)."""
        return round(self.shut.bottom + (self.open.bottom - self.shut.bottom) * self.part)

    def shown(self) -> int:
        """How much of what is in the folder is uncovered now, in px."""
        return round(max(0, min(self.open.end, self.height()) - self.open.bottom) * self.part)

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.PALETTE['list_ground']))
        bottom, shown = self.bottom(), self.shown()

        def draw(look: _Look, top: int, height: int, to: int):
            """The rows of ``look`` from ``top`` on, put at ``to``."""
            if height > 0:
                ratio = look.pixmap.devicePixelRatio()
                painter.drawPixmap(QRectF(0, to, look.pixmap.width() / ratio, height), look.pixmap,
                                   QRectF(0, top * ratio, look.pixmap.width(), height * ratio))
        draw(self.shut, self.shut.bottom, self.height() - self.shut.bottom, bottom + shown)
        if self.opening:
            draw(self.open, self.open.end, self.height() - self.open.end, bottom + shown)
        draw(self.open, self.open.bottom, shown, bottom)
        for look in ((self.shut, self.open) if self.opening else (self.open, self.shut)):
            draw(look, 0, look.bottom, bottom - look.bottom)
        slot = self.view.arrow_slot(self.row)
        slot.moveBottom(bottom - 1)
        draw_arrow(painter, QRectF(slot), 90 * self.part, self.view.arrow_hover(self.row))


class FoldingRows:
    """In front of a QTreeView class: ``class TrackView(FoldingRows, QTreeView)``."""
    draws_arrows = True             # core/style.py leaves Qt's own arrow out
    _slide: _Slide | None = None
    _bare = None                    # the folder whose arrow is left out of a picture
    _arrow_down = False             # the mouse went down on an arrow and is still down
    _pointed = None                 # the folder whose arrow is under the mouse
    reveals = False                 # scroll so that the songs of a folder just opened can be seen
    _hover: list = ()               # [(folder, 0-1)]: arrows with some of the hover look

    # ----- opening and closing -----
    @contextmanager
    def folding(self, index):
        """Around something the person does that may open or close the folder at ``index``."""
        index = index.siblingAtColumn(0)
        slide = self._slide
        again = slide is not None and slide.row == index
        if slide is not None and not again:
            self.end_slide()
        if not (index.isValid() and self.model().hasChildren(index) and self.isVisible()):
            yield
            return
        row = QPersistentModelIndex(index)
        was = self.isExpanded(index)
        if not motion.enabled():
            yield
            if row.isValid() and self.isExpanded(row) and not was:
                self._reveal(row)
            return
        before = None if again else self._look(row)
        yield
        opening = row.isValid() and self.isExpanded(row)
        if not row.isValid() or opening == was:
            return
        place = self.verticalScrollBar().value()
        if opening:
            self._reveal(row)
        elif again and slide.place is not None:         # turned round half-way: back to where the list was
            self.verticalScrollBar().setValue(slide.place)
        if not again or self._slide is None:
            after = self._look(row) if before is not None else None
            if after is None or not all(0 < look.bottom <= self.viewport().height() + self.arrow_slot(row).height()
                                        for look in (before, after)):
                self.end_slide()
                return                              # its row is not in sight
            shut, open_ = (before, after) if opening else (after, before)
            self._slide = slide = _Slide(self, row, shut, open_, opening)
            slide.place = place if opening else None
            slide.show()
        slide.opening = opening
        motion.tween(self, 'fold', slide.part, float(opening), slide.step, done=self.end_slide)

    def _reveal(self, row):
        """Scroll down until the folder just opened ends in sight, but never its own row out at the top."""
        if not self.reveals:
            return
        self.executeDelayedItemsLayout()
        bar, height, before = self.verticalScrollBar(), self.viewport().height(), self.verticalScrollBar().value()

        def hidden() -> int:
            return min(self._end(row) - height, self.visualRect(row).top())
        if self.verticalScrollMode() == self.ScrollMode.ScrollPerPixel:
            bar.setValue(before + max(0, hidden()))
        else:                                       # a row at a time, as this list scrolls
            while hidden() > 0 and bar.value() < bar.maximum():
                bar.setValue(bar.value() + 1)
        if bar.value() != before:
            self.revealed(row)

    def revealed(self, row):
        """The list was scrolled for this folder."""

    def end_slide(self, *_):
        slide, self._slide = self._slide, None
        if slide is not None:
            motion.stop(self, 'fold')
            slide.hide()
            slide.deleteLater()

    def _look(self, row) -> _Look:
        self._bare = row
        try:
            pixmap = self.viewport().grab()
        finally:
            self._bare = None
        bottom = self.visualRect(row).bottom() + 1
        return _Look(pixmap, bottom, self._end(row) if self.isExpanded(row) else bottom)

    def _end(self, row) -> int:
        """Where the last row in this open folder ends: where the next row beside or above it begins, or the list ends."""
        model, index = self.model(), row.model().index(row.row(), 0, row.parent())
        while index.isValid():
            parent = index.parent()
            for number in range(index.row() + 1, model.rowCount(parent)):
                if not self.isRowHidden(number, parent):
                    return self.visualRect(model.index(number, 0, parent)).top()
            index = parent
        last = row.model().index(row.row(), 0, row.parent())
        while self.isExpanded(last) and model.rowCount(last):
            inside = [n for n in range(model.rowCount(last)) if not self.isRowHidden(n, last)]
            if not inside:
                break
            last = model.index(inside[-1], 0, last)
        return self.visualRect(last).bottom() + 1

    # ----- the arrow -----
    def arrow_slot(self, index) -> QRect:
        """The place of a folder's arrow, left of its name."""
        rect = self.visualRect(index)
        return QRect(rect.left() - self.indentation(), rect.top(), self.indentation(), rect.height())

    def arrow_at(self, pos):
        """The folder whose arrow is here (None: no arrow is)."""
        index = self.indexAt(pos).siblingAtColumn(0)
        if index.isValid() and self.model().hasChildren(index) and \
                self.arrow_slot(index).adjusted(0, 0, BESIDE, 0).contains(pos):
            return QPersistentModelIndex(index)
        return None

    def arrow_hover(self, index) -> float:
        return next((amount for row, amount in self._hover if row == index), 0.0)

    def _point(self, row):
        """The mouse is on this folder's arrow now (None: on none)."""
        if row == self._pointed:
            return
        self._pointed = row
        before = {id(known): (known, amount) for known, amount in self._hover if known.isValid()}
        if row is not None and not any(known == row for known, _amount in before.values()):
            before[id(row)] = (row, 0.0)

        def step(part):
            self._hover = [(known, amount + ((1.0 if known == row else 0.0) - amount) * part)
                           for known, amount in before.values() if known.isValid()]
            self._hover = [entry for entry in self._hover if entry[1] > 0]
            (self._slide or self.viewport()).update()
        motion.tween(self, 'arrow', 0.0, 1.0, step, duration=motion.HOVER)

    def drawBranches(self, painter, rect, index):       # noqa: N802 (Qt's name)
        super().drawBranches(painter, rect, index)
        if self._bare is not None and self._bare == index or not self.model().hasChildren(index):
            return
        slot = QRectF(rect.right() + 1 - self.indentation(), rect.top(), self.indentation(), rect.height())
        draw_arrow(painter, slot, 90 if self.isExpanded(index) else 0, self.arrow_hover(index))

    # ----- what the person does -----
    def viewportEvent(self, event):         # noqa: N802
        kind = event.type()
        if kind in PRESSES:
            at = event.position().toPoint()
            row = self.arrow_at(at) if event.button() == Qt.MouseButton.LeftButton else None
            if row is not None:                     # every click counts: a quick second one arrives as a double click, which
                index = self.indexAt(at).siblingAtColumn(0)         # Qt's own arrow does not hear
                with self.folding(index):
                    self.setExpanded(index, not self.isExpanded(index))
                self._arrow_down = True
                event.accept()
                return True
            self._arrow_down = False
            if kind == QEvent.Type.MouseButtonDblClick:
                with self.folding(self.indexAt(at)):
                    return super().viewportEvent(event)
            self.end_slide()
        if self._arrow_down and kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
            self._arrow_down = kind == QEvent.Type.MouseMove and bool(event.buttons() & Qt.MouseButton.LeftButton)
            event.accept()                          # the rest of that click: a small move with it selects no rows
            return True
        if kind == QEvent.Type.MouseMove:
            self._point(self.arrow_at(event.position().toPoint()))
        elif kind == QEvent.Type.Leave:
            self._point(None)
        elif kind == QEvent.Type.Wheel:
            self.end_slide()
        elif kind == QEvent.Type.Resize and self._slide is not None:
            done = super().viewportEvent(event)
            if self._slide is not None and self._slide.row.isValid():
                self._slide.renew()
            return done
        return super().viewportEvent(event)

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() in FOLD_KEYS:
            with self.folding(self.currentIndex()):
                super().keyPressEvent(event)
            return
        self.end_slide()
        super().keyPressEvent(event)
