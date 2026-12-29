"""A row of buttons that wraps onto a second line when the window is too narrow (UX-11 of the V3.85 UI audit).

A plain QHBoxLayout squeezes its buttons until their words are cut off ("nload as al" instead of "Download as
album") once the window is narrower than the row; ``FlowRow`` moves what does not fit onto the next line instead, so
every button stays whole and reachable. ``align='right'`` keeps each line against the right edge (rows that end with
the page's main button, as most action rows here do).

v.8.6.1: ``heightForWidth`` is remembered per width until the row changes (Qt calls ``invalidate`` when a button's
text, size or visibility changes). Before, every call laid out every button again: ~230 layouts and ~4,400 button size
questions per page switch, most of a 20-45 ms switch on Windows, and again on every frame of the Activity slide.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QWidgetItem


class FlowRow(QLayout):
    def __init__(self, parent=None, *, spacing: int = 8, align: str = 'left'):
        super().__init__(parent)
        self._items: list = []
        self._align = align
        self.together = False                           # the right part wraps as one (``fill``)
        self._keep: list = []                           # ... counting these also while they are hidden
        self.spare = 0                                  # px its last button may still grow by: counted when deciding what fits
        self._right_from: int | None = None             # items from this one on sit against the right edge
        self._heights: dict[int, int] = {}              # width -> height, until the row changes
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    # ----- QLayout's list of items -----
    def addItem(self, item):
        self._items.append(item)
        self._heights.clear()

    def addWidget(self, widget):                            # noqa: N802 (Qt's name)
        self.addChildWidget(widget)
        self.addItem(QWidgetItem(widget))

    def add_stretch(self):
        """The items added after this sit against the right edge of their line (a page's main button), the ones
        before against the left; when a line is too narrow they wrap like the rest."""
        self._right_from = len(self._items)
        self._heights.clear()

    def fill(self, left: list, right: list, together: list | None = None):
        """Only these widgets from now on: ``left`` from the left, ``right`` against the right edge (v.8.16.0). What
        was in the row before keeps its parent; the caller puts it elsewhere.
        ``together`` (a list, also an empty one): when one line is too narrow, everything on the right goes to the second
        line. The widgets in the list count while they are hidden too, so nothing jumps when they show."""
        self._items.clear()
        self.together, self._keep, self.spare = together is not None, together or [], 0
        self._right_from = None
        for widget in left:
            self.addWidget(widget)
        if right:
            self.add_stretch()
        for widget in right:
            self.addWidget(widget)
        self.invalidate()

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        self._heights.clear()
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def invalidate(self):
        """Qt's call when anything in the row changed: forget the remembered heights."""
        self._heights.clear()
        super().invalidate()

    # ----- sizes -----
    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        height = self._heights.get(width)
        if height is None:
            if len(self._heights) > 64:                  # a window dragged wider and narrower: keep it small
                self._heights.clear()
            height = self._heights[width] = self._place(QRect(0, 0, width, 0), move=False)
        return height

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, move=True)

    def setSpacing(self, spacing):                          # noqa: N802 (Qt's name)
        super().setSpacing(spacing)
        self._heights.clear()

    def setContentsMargins(self, *margins):                 # noqa: N802 (Qt's name)
        super().setContentsMargins(*margins)
        self._heights.clear()

    def _width(self, items: list) -> int:
        widths = [i.sizeHint().width() for i in items if not i.isEmpty()]
        widths += [i.widget().sizeHint().width() for i in items if i.isEmpty() and i.widget() in self._keep]
        return sum(widths) + self.spacing() * max(0, len(widths) - 1)

    def one_line_width(self) -> int:
        """What the row needs to stay on one line."""
        margins = self.contentsMargins()
        return self._width(self._items) + self.spare + margins.left() + margins.right()

    def two_lines_width(self) -> int:
        """... and with the right part on a line of its own."""
        margins, at = self.contentsMargins(), self._right_from or 0
        right = self._width(self._items[at:]) + self.spare
        return max(self._width(self._items[:at]), right) + margins.left() + margins.right()

    def sizeHint(self):
        """Everything on one line (what the row would like)."""
        visible = [i for i in self._items if not i.isEmpty()]
        width = sum(i.sizeHint().width() for i in visible) + self.spacing() * max(0, len(visible) - 1)
        height = max((i.sizeHint().height() for i in visible), default=0)
        margins = self.contentsMargins()
        return QSize(width + margins.left() + margins.right(), height + margins.top() + margins.bottom())

    def minimumSize(self):
        """As narrow as the widest single button: the rest wraps."""
        size = QSize()
        for item in self._items:
            if not item.isEmpty():
                size = size.expandedTo(item.minimumSize().expandedTo(item.sizeHint()))
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def _place(self, rect: QRect, move: bool) -> int:
        """Lay the items out in lines inside ``rect`` (or only measure); returns the height used."""
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        hints = {id(i): i.sizeHint() for i in self._items if not i.isEmpty()}     # each button asked once
        lines, line, used = [], [], 0
        split = self._items[self._right_from:] if self.together and self.one_line_width() > rect.width() else []
        first_right = next((i for i in split if not i.isEmpty()), None)
        for item in (i for i in self._items if not i.isEmpty()):
            width = hints[id(item)].width()
            if line and (item is first_right or used + self.spacing() + width > area.width()):
                lines.append(line)
                line, used = [], 0
            used += (self.spacing() if line else 0) + width
            line.append(item)
        if line:
            lines.append(line)
        y = area.y()
        for line in lines:
            height = max(hints[id(i)].height() for i in line)
            for part, right in self._parts(line):
                total = sum(hints[id(i)].width() for i in part) + self.spacing() * (len(part) - 1)
                x = area.x() + (area.width() - total if right else 0)
                for item in part:
                    hint = hints[id(item)]
                    if move:
                        item.setGeometry(QRect(QPoint(x, y + (height - hint.height()) // 2), hint))
                    x += hint.width() + self.spacing()
            y += height + self.spacing()
        return (y - self.spacing() - area.y() if lines else 0) + margins.top() + margins.bottom()

    def _parts(self, line: list) -> list[tuple[list, bool]]:
        """A line's items as (items, against the right edge?) groups."""
        if self._right_from is None:
            return [(line, self._align == 'right')]
        right = [i for i in line if self._items.index(i) >= self._right_from]
        left = [i for i in line if i not in right]
        return [(part, side) for part, side in ((left, False), (right, True)) if part]
