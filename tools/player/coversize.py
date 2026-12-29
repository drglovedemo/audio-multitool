"""The page's cover can be made bigger or smaller by dragging its bottom right corner (v.8.14.0): the list below gives or takes
the room. The size chosen is remembered. What is shown may be smaller for a while: a small window or the equalizer's sliders
need the room, and the cover grows back when they leave."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core import theme

from . import logic, look, texts

WORDS_LEAST = 160               # px: what the song's name keeps beside the cover
GRIP = 20                       # px: the corner that is dragged
MARK = (5, 10)                  # px: how far from the corner its two lines cross the edges


class Grip(QWidget):
    """The corner itself: seen while the mouse is on the cover."""

    def __init__(self, sizes: CoverSize, cover: QWidget):
        super().__init__(cover)
        self.sizes, self._from = sizes, None        # (where the mouse was pressed, the cover's side then)
        self.setProperty('takes_double_click', True)        # core.widgets: also where every click arrives twice
        self.setFixedSize(GRIP, GRIP)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip(texts.COVER_GRIP_TIP)
        self.hide()

    @property
    def dragging(self) -> bool:
        return self._from is not None

    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton:
            self._from = event.globalPosition(), self.sizes.shown

    def mouseMoveEvent(self, event):        # noqa: N802
        if self._from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            moved = event.globalPosition() - self._from[0]
            self.sizes.choose(self._from[1] + round(max(moved.x(), moved.y(), key=abs)))

    def mouseReleaseEvent(self, _event):    # noqa: N802
        if self._from is not None:
            self._from = None
            self.sizes.save()
            self.setVisible(self.parentWidget().underMouse())

    def mouseDoubleClickEvent(self, _event):        # noqa: N802
        self._from = None
        self.sizes.wanted = logic.COVER_SIZE
        self.sizes.fit()
        self.sizes.save()

    def paintEvent(self, _event):           # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.COVER_VEIL))
        painter.drawRoundedRect(self.rect(), theme.RADIUS_SMALL, theme.RADIUS_SMALL)
        painter.setPen(QPen(QColor(theme.ON_COVER), 1.5))
        edge = GRIP - 4
        for far in MARK:
            painter.drawLine(QPointF(edge, edge - far), QPointF(edge - far, edge))


class CoverSize(QObject):
    """Keeps the cover at the size chosen, or the biggest that fits."""

    def __init__(self, tab, content: QWidget):
        super().__init__(tab)
        self.tab, self.content, self.viewport = tab, content, tab.scroll.viewport()
        self.wanted, self.shown = logic.options()['cover_size'], 0
        self.grip = Grip(self, tab.cover)
        self._show(min(self.wanted, logic.COVER_SIZE))
        for watched in (tab.cover, content, self.viewport):
            watched.installEventFilter(self)

    def fitting(self, side: int) -> int:
        """This side, or the biggest that fits: clear of the play buttons in the middle of the page, room for the song's
        name, and above the usual size (which costs the list nothing) only while the list keeps its least height."""
        width = self.viewport.width()
        margins = self.content.layout().contentsMargins()
        across = width - margins.left() - margins.right()
        buttons = 4 * look.KEY + look.PLAY_WIDTH + 4 * look.KEY_GAP
        side = min(side, (across - buttons) // 2 - look.COVER_GAP,
                   across - self.tab.acts_row.sizeHint().width() - WORDS_LEAST - 2 * look.COVER_GAP)
        if side > logic.COVER_SIZE:
            spare = self.viewport.height() - self.content.heightForWidth(width)
            side = max(logic.COVER_SIZE, min(side, self.shown + spare))
        return max(logic.COVER_LEAST, side)

    def fit(self):
        """Show the size chosen, or as much of it as there is room for."""
        if self.tab.isVisible() and not self.tab.big_view:
            self._show(self.fitting(self.wanted))

    def choose(self, side: int):
        self.wanted = self.fitting(side)
        self.fit()

    def save(self):
        logic.save_options(cover_size=self.wanted)

    def _show(self, side: int):
        if side != self.shown:
            self.shown = side
            self.tab.cover.setFixedSize(side, side)
            self.tab.now_words.setMinimumHeight(max(0, side - look.ROW_GAP - look.KEY))
            self.grip.move(side - GRIP, side - GRIP)

    def eventFilter(self, watched, event):          # noqa: N802
        kind = event.type()
        if watched is self.tab.cover:
            if kind == QEvent.Type.Enter:
                self.grip.show()
            elif kind == QEvent.Type.Leave and not self.grip.dragging:
                self.grip.hide()
        elif kind == QEvent.Type.Resize and watched is self.viewport \
                or kind in (QEvent.Type.LayoutRequest, QEvent.Type.Show) and watched is self.content:
            self.fit()
        return False
