"""Rows that join, leave or move in a list do it smoothly (v.8.28.0).

``ShiftingRows`` goes in front of ``FoldingRows`` and a QTreeWidget class. ``with table.shifting(): ...`` around any change of its
rows: the list changes at once; for ``motion.LONG`` pictures of it lie on top, in which rows that left fade out, new ones fade in and
the others glide from where they were to where they are now. A change during a change goes on from what is seen. Using the list
(a click, the wheel, a key, scrolling) ends it at once.

Only the rows in sight are looked at, so the length of the list does not matter.
"""
from __future__ import annotations

# pyright: reportAttributeAccessIssue=false
# (the class here is only half of one: the other half, a Qt list, has what it calls)

from contextlib import contextmanager
from dataclasses import dataclass
from functools import wraps

from PySide6.QtCore import QEvent, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from . import motion, theme


def shifts(method):
    """For a method that changes the rows of ``self.table``: they join, leave and move smoothly."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self.table.shifting():
            return method(self, *args, **kwargs)
    return wrapped


@dataclass
class _Row:
    top: float
    height: int


@dataclass
class _Look:
    """The list as it looked: a picture, and which row was where."""
    pixmap: QPixmap
    rows: dict              # key -> _Row

    def ground(self) -> QColor | None:
        """The colour under the last row (None: the rows fill it)."""
        end, height = max((row.top + row.height for row in self.rows.values()), default=0), self.pixmap.height()
        return self.pixmap.toImage().pixelColor(0, height - 1) if end * self.pixmap.devicePixelRatio() < height - 1 else None


@dataclass
class _Move:
    """One row on its way. ``old`` and ``new``: its place in the picture before and after (None: it is not in that one)."""
    start: float
    end: float
    old: _Row | None
    new: _Row | None


class _Shift(QWidget):
    """Lies over the rows while they change. Clicks go through it."""

    def __init__(self, view, before: _Look):
        super().__init__(view.viewport())
        self.before, self.after, self.part = before, None, 0.0
        self.moves: dict = {}               # rows that are in the list before and after
        self.gone: dict = {}
        self.come: dict = {}
        self.ground = None
        self.known: set = set()
        self.ensurePolished()               # first: the style sheet would take the last of these off again
        for attribute in (Qt.WidgetAttribute.WA_TransparentForMouseEvents, Qt.WidgetAttribute.WA_NoSystemBackground,
                          Qt.WidgetAttribute.WA_OpaquePaintEvent):
            self.setAttribute(attribute)
        self.setGeometry(view.viewport().rect())

    def aim(self, after: _Look, now_at: dict, known: set):
        """``now_at``: where the rows seen before are now (also out of sight). ``known``: the rows that were in the list."""
        self.after = after
        self.ground = after.ground() or self.before.ground() or QColor(theme.PALETTE['list_ground'])
        self.moves = {key: _Move(row.top, now_at[key], row, after.rows.get(key))
                      for key, row in self.before.rows.items() if key in now_at}
        self.gone = {key: row for key, row in self.before.rows.items() if key not in now_at}
        self.come, by = {}, None
        waiting = []                        # rows that were out of sight come in together with the ones beside them
        for key, row in after.rows.items():
            if key in self.moves:
                by = self.moves[key].end - self.moves[key].start
                for early, its in waiting:
                    self.moves[early] = _Move(its.top - by, its.top, None, its)
                waiting = []
            elif key not in known:
                self.come[key] = row
            elif by is None:
                waiting.append((key, row))
            else:
                self.moves[key] = _Move(row.top - by, row.top, None, row)
        if by is None:                      # nothing in sight stayed in sight: the whole list goes over
            self.moves, self.gone, self.come = {}, {}, {}

    def step(self, part: float):
        self.part = part
        self.update()

    def places(self) -> dict:
        """Where each row is seen at this moment."""
        if not self.moves:
            return (self.after or self.before).rows
        seen = {key: _Row(move.start + (move.end - move.start) * self.part, (move.new or move.old).height)
                for key, move in self.moves.items()}
        return {**self.gone, **self.come, **seen}

    def paintEvent(self, _event):       # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.ground or QColor(theme.PALETTE['list_ground']))
        if self.after is None or not self.moves:
            painter.drawPixmap(0, 0, self.before.pixmap)
            if self.after is not None:
                painter.setOpacity(self.part)
                painter.drawPixmap(0, 0, self.after.pixmap)
            return

        def draw(look: _Look, row: _Row, to: float, opacity: float):
            ratio = look.pixmap.devicePixelRatio()
            painter.setOpacity(opacity)
            painter.drawPixmap(QRectF(0, round(to * ratio) / ratio, look.pixmap.width() / ratio, row.height), look.pixmap,
                               QRectF(0, row.top * ratio, look.pixmap.width(), row.height * ratio))
        for row in self.gone.values():
            draw(self.before, row, row.top, 1.0 - self.part)
        for row in self.come.values():
            draw(self.after, row, row.top, self.part)
        for move in self.moves.values():
            top = move.start + (move.end - move.start) * self.part
            if move.old is not None:
                draw(self.before, move.old, top, 1.0)
            if move.new is not None:        # (its stripe, its selection or its number may have changed)
                draw(self.after, move.new, top, self.part if move.old is not None else 1.0)


class ShiftingRows:
    """In front of ``FoldingRows``. The class it is part of names its rows before a change (``name_rows``), knows a row's name
    (``row_key``) and finds the row again after it (``row_of``)."""
    _shift: _Shift | None = None
    _shift_open = False                 # inside ``shifting()``
    ENDS = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.Wheel)

    @contextmanager
    def shifting(self):
        """Around a change of the rows (inside another one: the outer one shows it all)."""
        if self._shift_open or not motion.enabled() or not self.isVisible():
            if not self._shift_open:
                self.end_shift()
            yield
            return
        self.end_slide()
        running = self._shift
        before = _Look(self.viewport().grab(), dict(running.places()) if running is not None else {})
        known = self.name_rows()
        self.end_shift(keep_names=True)
        if running is None:
            before.rows = self._rows_in_sight()
        self._shift_open = True
        try:
            yield
        finally:
            self._shift_open = False
        if not self._show_shift(before, known):
            self.forget_names()

    def _show_shift(self, before: _Look, known: set) -> bool:
        self.executeDelayedItemsLayout()
        motion.settle()                     # the scroll bar may have come or gone: the list is a little wider or narrower then
        after, now_at = self._look_now(before)
        if after.rows == before.rows and now_at.keys() == before.rows.keys():
            return False                    # nothing in sight changed
        self._shift = shift = _Shift(self, before)
        shift.known = known
        shift.aim(after, now_at, known)
        shift.show()
        self.verticalScrollBar().valueChanged.connect(self.end_shift)
        motion.tween(self, 'shift', 0.0, 1.0, shift.step, duration=motion.LONG, done=self.end_shift)
        return True

    def _look_now(self, before: _Look) -> tuple[_Look, dict]:
        """The list as it is now, and where the rows of ``before`` are in it."""
        now_at = {}
        for key in before.rows:
            item = self.row_of(key)
            rect = self.visualItemRect(item) if item is not None else None
            if rect is not None and rect.isValid() and not item.isHidden():
                now_at[key] = rect.top()
        return _Look(self.viewport().grab(), self._rows_in_sight()), now_at

    def _renew_shift(self):
        """The scroll bar came or went after all (Qt does that a moment later): the new look once more, and on."""
        shift = self._shift
        shift.hide()
        shift.aim(*self._look_now(shift.before), shift.known)
        shift.setGeometry(self.viewport().rect())
        shift.show()

    def _rows_in_sight(self) -> dict:
        rows, height, item = {}, self.viewport().height(), self.itemAt(0, 0)
        while item is not None:
            rect = self.visualItemRect(item)
            if rect.top() >= height:
                break
            key = self.row_key(item)
            while key in rows:              # a folder that was split in two
                key = (key, 'again')
            rows[key] = _Row(rect.top(), rect.height())
            item = self.itemBelow(item)
        return rows

    def end_shift(self, *_, keep_names: bool = False):
        shift, self._shift = self._shift, None
        if shift is not None:
            if not keep_names:
                self.forget_names()
            motion.stop(self, 'shift')
            self.verticalScrollBar().valueChanged.disconnect(self.end_shift)
            shift.hide()
            shift.deleteLater()

    @contextmanager
    def folding(self, index):
        self.end_shift()
        with super().folding(index):
            yield

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        self.end_shift()
        super().keyPressEvent(event)

    def viewportEvent(self, event):         # noqa: N802
        if self._shift is not None and event.type() in self.ENDS:
            self.end_shift()
        if self._shift is not None and event.type() == QEvent.Type.Resize:
            done = super().viewportEvent(event)
            if self._shift is not None:
                if event.size().height() == event.oldSize().height():
                    self._renew_shift()
                else:
                    self.end_shift()
            return done
        return super().viewportEvent(event)
