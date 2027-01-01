"""The page's cover: where it is and how big (v.8.14.0, v.8.15.0).

**Where:** left, in the middle (above the song's name and the play buttons) or right. Dragging the cover sideways snaps it to
the nearest of the three; Settings has the same choice. **How big:** its lower corner is dragged, the list below gives or takes
the room; a double-click there brings the usual size back. Both are remembered. What is shown may differ for a while: when a
small window or the equalizer's sliders need the room, the cover gets smaller, and in the middle, where every pixel of it
costs the list room, it goes to the left. It comes back when there is room again.

The page's button layouts (layouts.py, v.8.17.0) change what there is room for: "Side column" and "Minimal" have no middle, and
"Top bar" and "Side column" remember a size of their own."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from core import motion, theme
from core.narrow import SCROLL_BAR
from core.buttonlayout import PAGE_ROOM
from core.settings import COVER_CENTRE, COVER_LEFT, COVER_RIGHT, LAYOUT_BOTTOM, LAYOUT_MINIMAL, LAYOUT_SIDE, LAYOUT_TOP

from . import logic, look, texts

WORDS_LEAST = 160               # px: what the song's name keeps beside the cover
GRIP = 20                       # px: the corner that is dragged
MARK = (5, 10)                  # px: how far from the corner its two lines cross the edges
WIDER = {COVER_LEFT: 1, COVER_CENTRE: 2, COVER_RIGHT: -1}     # how much wider the cover gets per px the mouse goes right


class Grip(QWidget):
    """The corner itself (on the side of the page's middle): seen while the mouse is on the cover."""

    def __init__(self, sizes: CoverSize, cover: QWidget):
        super().__init__(cover)
        self.sizes, self._from = sizes, None        # (where the mouse was pressed, the cover's side then)
        self.setProperty('takes_double_click', True)        # core.widgets: also where every click arrives twice
        self.setFixedSize(GRIP, GRIP)
        self.setToolTip(texts.COVER_GRIP_TIP)
        self.hide()

    @property
    def dragging(self) -> bool:
        return self._from is not None

    def put(self, side: int, right: bool):
        """Into the corner: bottom right, or bottom left when the cover is on the right."""
        self.move(0 if right else side - GRIP, side - GRIP)
        self.setCursor(Qt.CursorShape.SizeBDiagCursor if right else Qt.CursorShape.SizeFDiagCursor)
        self.update()

    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton:
            self._from = event.globalPosition(), self.sizes.shown

    def mouseMoveEvent(self, event):        # noqa: N802
        if self._from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            moved = event.globalPosition() - self._from[0]
            self.sizes.choose(self._from[1] + round(logic.dragged(moved.x() * WIDER[self.sizes.place], moved.y())))

    def mouseReleaseEvent(self, _event):    # noqa: N802
        if self._from is not None:
            self._from = None
            self.sizes.save()
            self.setVisible(self.parentWidget().underMouse())

    def mouseDoubleClickEvent(self, _event):        # noqa: N802
        self._from = None
        self.sizes.wanted = logic.COVER_SIZES[self.sizes.key]
        self.sizes.fit()
        self.sizes.save()

    def paintEvent(self, _event):           # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.COVER_VEIL))
        painter.drawRoundedRect(self.rect(), theme.RADIUS_SMALL, theme.RADIUS_SMALL)
        painter.setPen(QPen(QColor(theme.ON_COVER), 1.5))
        if self.sizes.place == COVER_RIGHT:
            painter.translate(GRIP, 0)
            painter.scale(-1, 1)
        edge = GRIP - 4
        for far in MARK:
            painter.drawLine(QPointF(edge, edge - far), QPointF(edge - far, edge))


def least_height(layout, width: int) -> int:
    """The least height of a layout at this width. Qt answers -1 when the height does not depend on the width (so here as soon
    as a song's name is shown): then its ordinary least height counts. Never use that -1 as a height (v.8.16.2)."""
    height = layout.totalMinimumHeightForWidth(width)
    return height if height >= 0 else layout.totalMinimumSize().height()


class CoverSize(QObject):
    """Keeps the cover at the place and size chosen, or as near to them as fits."""

    def __init__(self, tab, content: QWidget):
        super().__init__(tab)
        self.tab, self.content, self.viewport = tab, content, tab.scroll.viewport()
        options = logic.options()
        self.sides, self.shown = {key: options[key] for key in logic.COVER_SIZES}, 0
        self.wanted_place, self.place = options['cover_place'], None
        self._pressed = None                        # the cover is held: (the mouse's x, the cover's middle then)
        self.closed = False
        self._slides = None                         # the movement of Activity that is waited for
        self.grip = Grip(self, tab.cover)
        tab.cover.setCursor(Qt.CursorShape.OpenHandCursor)
        tab.cover.setToolTip(texts.COVER_MOVE_TIP)
        self._show(self.wanted_place, min(self.wanted, logic.COVER_SIZE))
        for watched in (tab.cover, content, self.viewport):
            watched.installEventFilter(self)
        tab.ctx.settings.on_change(self._setting_changed)

    @property
    def key(self) -> str:
        """The setting with the size chosen for the page's button layout."""
        return {LAYOUT_TOP: 'cover_size_top', LAYOUT_SIDE: 'cover_size_side'}.get(self.tab.layouts.shown, 'cover_size')

    @property
    def wanted(self) -> int:
        return self.sides[self.key]

    @wanted.setter
    def wanted(self, side: int):
        self.sides[self.key] = side

    # ----- what fits -----
    def _width(self) -> int:
        """The page's width with the scroll bar's room always kept free: what fits must never depend on whether the bar is
        there, or cover and bar would take turns for ever."""
        return self.tab.scroll.maximumViewportSize().width() - SCROLL_BAR

    def _across(self) -> int:
        margins = self.content.layout().contentsMargins()
        return self._width() - margins.left() - margins.right()

    def _height(self) -> int:
        """What the cover, the name and the play buttons may take together while the list keeps its least height."""
        spare = self.viewport.height() - least_height(self.content.layout(), self._width())
        if self.tab.layouts.cover_over_page(self.place):        # it is not among those three: a row of its own
            spare += self.shown + look.ROW_GAP
        return spare + least_height(self.tab.head, self._across())

    def _under(self) -> int:
        """What stands under a cover in the middle: the song's name and the play buttons."""
        words = least_height(self.tab.now_words.layout(), self._across())
        return words + look.KEY + 2 * look.ROW_GAP

    def centre_fits(self) -> bool:
        return self._height() - self._under() >= logic.COVER_LEAST

    def fitting(self, side: int, place: str) -> int:
        """This side, or the biggest that fits there. In the middle the list must keep its least height; at a side the cover
        stays clear of the play buttons and leaves room for the song's name, and the usual size costs the list nothing."""
        layouts = self.tab.layouts
        if layouts.shown == LAYOUT_SIDE:
            return max(logic.COVER_LEAST, min(side, self._column_room()))
        across = self._across() - (layouts.corner.sizeHint().width() if layouts.shown == LAYOUT_MINIMAL else 0)
        if place == COVER_CENTRE:
            side = min(side, across, self._height() - self._under())
        else:
            buttons = 4 * look.KEY + look.PLAY_WIDTH + 4 * look.KEY_GAP
            side = min(side, (across - buttons) // 2 - look.COVER_GAP, across - WORDS_LEAST - look.COVER_GAP)
            if side > logic.COVER_SIZE:
                side = max(logic.COVER_SIZE, min(side, self._height()))
        return max(logic.COVER_LEAST, side)

    def _column_room(self) -> int:
        """The biggest cover for which the side column is not higher than the page, and the list keeps its width."""
        column = self.tab.layouts.column
        margins = column.layout().contentsMargins()
        across = column.minimumWidth()
        others = least_height(column.layout(), across) - self.shown
        self.tab.layouts.side_needs(others + logic.COVER_LEAST)
        return min(self.tab.height() - others, self.tab.width() - PAGE_ROOM - margins.left() - margins.right() - 1)

    def allowed(self) -> str:
        """The place chosen, or the left where the page's layout has no middle."""
        return COVER_LEFT if self.wanted_place == COVER_CENTRE and not self.tab.layouts.middle else self.wanted_place

    def arrange_again(self):
        """Another button layout: everything goes to its new place."""
        self.place, self.shown = None, 0
        self._show(self.allowed(), min(self.wanted, logic.COVER_SIZES[self.key]))
        self.fit()

    def fit(self):
        """Show the place and size chosen, or as much of them as there is room for."""
        if self.tab.isVisible() and not self.tab.big_view:
            place = self.allowed()
            if place == COVER_CENTRE and not self.centre_fits():
                place = COVER_LEFT
            self._show(place, self.fitting(self.wanted, place))

    # ----- choosing -----
    def choose(self, side: int):
        self.wanted = self.fitting(side, self.place)
        self.fit()
        motion.settle(self.tab.cover)           # everything moves in the same picture

    def choose_place(self, place: str):
        if place != self.wanted_place:
            self.wanted_place = place
            with motion.blend(self.tab, duration=motion.NORMAL):      # the one look goes over straight into the other
                self.fit()
                if not self.tab.isVisible():
                    self._show(self.allowed(), self.shown)

    def save(self):
        logic.save_options(**{self.key: self.wanted}, cover_place=self.wanted_place)

    def _setting_changed(self, key):
        if key == 'player' and not self.closed:     # Settings, or a save of our own (then nothing changes)
            self.choose_place(logic.options()['cover_place'])

    def _snap(self, x: float):
        """The cover is dragged: the place whose middle is nearest to where the cover's middle would be now."""
        layouts = self.tab.layouts
        if layouts.shown == LAYOUT_SIDE:                    # the whole column changes sides
            half = layouts.column.width() / 2
            left = self._pressed[1] + x - self._pressed[0] < self.tab.width() / 2
            if abs(self._pressed[1] + x - self._pressed[0] - (half if self.place == COVER_LEFT else self.tab.width() - half)) > half:
                self.choose_place(COVER_LEFT if left else COVER_RIGHT)
            return
        across, half = self._across(), self.shown / 2
        middles = {COVER_LEFT: half, COVER_CENTRE: across / 2, COVER_RIGHT: across - half}
        if not layouts.middle or self.place != COVER_CENTRE and not self.centre_fits():
            del middles[COVER_CENTRE]
        middle = self._pressed[1] + x - self._pressed[0]
        self.choose_place(min(middles, key=lambda place: abs(middles[place] - middle)))

    # ----- showing -----
    def _show(self, place: str, side: int):
        if place != self.place:
            self.place = place
            self.tab.layouts.put(place)
            self.shown = 0
        if side != self.shown:
            self.shown = side
            self.tab.cover.setFixedSize(side, side)
            column = self.tab.layouts.shown == LAYOUT_SIDE
            if column:
                self.tab.layouts.set_column_width(side)
            self.tab.now_words.setMinimumHeight(0 if column or place == COVER_CENTRE else max(0, side - look.ROW_GAP - look.KEY))
            self.grip.put(side, place == COVER_RIGHT)

    def eventFilter(self, watched, event):          # noqa: N802
        kind = event.type()
        if watched is self.tab.cover:
            return self._cover_event(kind, event)
        if kind == QEvent.Type.Resize and watched is self.viewport \
                or kind in (QEvent.Type.LayoutRequest, QEvent.Type.Show) and watched is self.content:
            sliding = motion.running(self.tab.window(), 'drawer')
            if sliding is None:
                self.fit()
            elif sliding is not self._slides:       # Activity opens or closes: once, when it stands. On the way the cover got
                self._slides = sliding              # smaller for two pictures and then went to the left (v.8.37.0)
                sliding.finished.connect(self._stands)
        return False

    def _stands(self):
        self._slides = None
        with motion.blend(self.tab, duration=motion.NORMAL):
            self.fit()

    def _cover_event(self, kind, event) -> bool:
        cover = self.tab.cover
        if kind == QEvent.Type.Enter:
            self.grip.show()
        elif kind == QEvent.Type.Leave and not self.grip.dragging:
            self.grip.hide()
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick) \
                and event.button() == Qt.MouseButton.LeftButton:
            if self.tab.layouts.shown == LAYOUT_SIDE:
                at = cover.mapTo(self.tab, QPoint()).x()
            else:
                at = cover.mapTo(self.content, QPoint()).x() - self.content.layout().contentsMargins().left()
            self._pressed = event.globalPosition().x(), at + self.shown / 2
            return True
        elif kind == QEvent.Type.MouseMove and self._pressed is not None:
            x = event.globalPosition().x()
            if cover.cursor().shape() == Qt.CursorShape.ClosedHandCursor \
                    or abs(x - self._pressed[0]) >= QApplication.startDragDistance():
                cover.setCursor(Qt.CursorShape.ClosedHandCursor)
                if self.tab.layouts.shown != LAYOUT_BOTTOM:     # (there it goes into another part: that would let go of it)
                    self._snap(x)
            return True
        elif kind == QEvent.Type.MouseButtonRelease and self._pressed is not None:
            if self.tab.layouts.shown == LAYOUT_BOTTOM and cover.cursor().shape() == Qt.CursorShape.ClosedHandCursor:
                self._snap(event.globalPosition().x())
            self._pressed = None
            cover.setCursor(Qt.CursorShape.OpenHandCursor)
            self.save()
            return True
        return False
