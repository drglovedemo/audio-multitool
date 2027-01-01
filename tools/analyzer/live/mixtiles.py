"""The presets of a transition as small pictures to click (v.8.45.0). One widget draws them all, so that they can glide from three rows of three to one row
of nine while the card changes its size (``spread``: 0 … 1). Over each picture lies a ``_Choice`` that paints nothing: it has the keyboard, and a screen
reader finds a row of radio buttons with names instead of one picture."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QToolTip, QWidget

from core import icons, theme

from .. import texts
from ..setrows import heavy, small
from .knobs import AUTO, ECHO, KINDS
from .mixpicture import picture

GAP = 7                         # px between two
COMPACT, WIDE = 66, 60          # px high
NARROW = 720                    # px: with less, the wide card has them in two rows
PAD, WORD = 8, 17               # px inside one, and its name's line
DOT = 3.5


def columns_for(width: float, wide: bool) -> int:
    return 3 if not wide else 9 if width >= NARROW else 5


def height_for(width: float, wide: bool) -> int:
    rows = -(-len(KINDS) // columns_for(width, wide))
    return rows * (WIDE if wide else COMPACT) + (rows - 1) * GAP


def tile(number: int, width: float, wide: bool) -> QRectF:
    """Where one stands."""
    columns, high = columns_for(width, wide), WIDE if wide else COMPACT
    size = (width - (columns - 1) * GAP) / columns
    return QRectF(number % columns * (size + GAP), number // columns * (high + GAP), size, high)


class _Choice(QAbstractButton):
    """One preset for the keyboard and a screen reader. The mouse goes through it, and its keys are the tiles'."""

    def __init__(self, parent: QWidget, name: str):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setAccessibleName(name)

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        pass

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        event.ignore()


class MixTiles(QWidget):
    chosen = Signal(str)

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setMouseTracking(True)
        self.setAccessibleName(texts.MIX_NAME)
        self.choices = [_Choice(self, texts.MIX_KINDS[kind]) for kind in KINDS]
        for number, choice in enumerate(self.choices):
            choice.clicked.connect(lambda _=False, number=number: self._pressed(number))
        self.kind, self.suggested, self.works = AUTO, AUTO, {}
        self.spread = 0.0
        self.sizes = (400.0, 800.0)             # the widths of the compact and of the wide card
        self.under: int | None = None
        self._describe()

    def show_kinds(self, kind: str, works: dict, suggested: str):
        """``works``: preset -> '' or why it cannot be used."""
        self.kind, self.works, self.suggested = kind, works, suggested
        self._describe()
        self.update()

    def _describe(self):
        """Say it to a screen reader, and give Tab and the keyboard to the chosen one."""
        had_keyboard, now = self.hasFocus(), self.choices[KINDS.index(self.kind)]
        now.setChecked(True)
        now.setEnabled(True)                    # (it may not work any more: the keyboard has to go on from it)
        for kind, choice in zip(KINDS, self.choices):
            why = self.works.get(kind)
            choice.setAccessibleDescription(texts.MIX_NOT[why] if why else texts.MIX_TIPS[kind])
        before = self.focusProxy()
        if before is not now:
            now.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            if before is not None:
                self.setTabOrder(before, now)                   # Tab's one stop in here stays at its place in the card
            self.setFocusProxy(now)
        if had_keyboard and not now.hasFocus():
            now.setFocus(Qt.FocusReason.OtherFocusReason)
        for kind, choice in zip(KINDS, self.choices):
            if choice is not now:
                choice.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                choice.setEnabled(not self.works.get(kind))

    def _pressed(self, number: int):
        """By a screen reader: the one that counts stays the checked one until the choice was taken."""
        self.choices[KINDS.index(self.kind)].setChecked(True)
        self._choose(number)

    def lay_out(self):
        """The choices over their pictures (not at every step of a movement: nobody sees them)."""
        if self.spread in (0, 1):
            for number, choice in enumerate(self.choices):
                choice.setGeometry(self.place(number).toRect())

    def place(self, number: int) -> QRectF:
        one, other, share = tile(number, self.sizes[0], False), tile(number, self.sizes[1], True), self.spread
        return QRectF(*(a + (b - a) * share for a, b in zip(one.getRect(), other.getRect())))

    def _at(self, point: QPointF) -> int | None:
        return next((n for n in range(len(KINDS)) if self.place(n).contains(point)), None)

    def _choose(self, number: int | None):
        if number is not None and not self.works.get(KINDS[number]) and self.isEnabled():
            self.chosen.emit(KINDS[number])

    # ----- mouse and keys -----
    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        if event.button() == Qt.MouseButton.LeftButton:
            self._choose(self._at(event.position()))

    def mouseMoveEvent(self, event):        # noqa: N802 (Qt's name)
        under = self._at(event.position())
        if under != self.under:
            self.under = under
            self.setCursor(Qt.CursorShape.PointingHandCursor if under is not None and not self.works.get(KINDS[under]) else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, event):            # noqa: N802 (Qt's name)
        super().leaveEvent(event)
        self.under = None
        self.update()

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:
            number = self._at(QPointF(event.pos()))
            if number is None:
                QToolTip.hideText()
            else:
                kind, why = KINDS[number], self.works.get(KINDS[number])
                QToolTip.showText(event.globalPos(), texts.MIX_TIPS[kind] + (f'\n{texts.MIX_NOT[why]}' if why else ''), self)
            return True
        return super().event(event)

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        columns = columns_for(self.sizes[self.spread > 0.5], self.spread > 0.5)
        by = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -columns, Qt.Key.Key_Down: columns}.get(event.key())
        if by is None:
            super().keyPressEvent(event)
            return
        number = KINDS.index(self.kind) + by
        while 0 <= number < len(KINDS) and self.works.get(KINDS[number]):       # over those that cannot be used
            number += 1 if by > 0 else -1
        if 0 <= number < len(KINDS):
            self._choose(number)

    # ----- painting -----
    def sizeHint(self) -> QSize:            # noqa: N802 (Qt's name)
        return QSize(300, height_for(300, False))

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        painter, palette = QPainter(self), theme.PALETTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = small(self.font())
        for number, kind in enumerate(KINDS):
            box, on, off = self.place(number), kind == self.kind, bool(self.works.get(kind)) or not self.isEnabled()
            painter.setPen(QPen(QColor(palette['primary' if on else 'line_strong' if number == self.under and not off else 'border']), 1))
            painter.setBrush(QColor(palette['primary' if on else 'panel_hover' if number == self.under and not off else 'field']))
            painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS_PANEL, theme.RADIUS_PANEL)
            painter.setOpacity(0.35 if off and not on else 1.0)
            face = QRectF(box.left() + PAD, box.top() + PAD, box.width() - 2 * PAD, box.height() - 2 * PAD - WORD + 3)
            if kind == AUTO:
                painter.drawPixmap(QPointF(round(face.center().x() - 9), round(face.center().y() - 9)), icons.line_icon('sliders', palette['on_primary' if on else 'text'], 18))
            elif face.height() > 8:
                wide = self.spread > 0.5                    # (on its way it is only stretched)
                end = tile(number, self.sizes[wide], wide)
                size = QSize(max(8, round(end.width() - 2 * PAD)), max(8, round(end.height() - 2 * PAD - WORD + 3)))
                beats, seconds = (4, 2.0) if kind == ECHO else (32, 16.0)
                pixmap = picture(kind, beats, seconds, size, max(8, int(size.width() / 5.2)), 3, palette['on_primary' if on else 'muted'],
                                 palette['on_primary' if on else 'playing'], self.devicePixelRatioF())
                painter.drawPixmap(face, pixmap, QRectF(pixmap.rect()))
            words = heavy(font) if on else font
            painter.setFont(words)
            painter.setPen(QColor(palette['on_primary' if on else 'text']))
            painter.drawText(QRectF(box.left() + 3, box.bottom() - WORD - 3, box.width() - 6, WORD), Qt.AlignmentFlag.AlignCenter,
                             QFontMetrics(words).elidedText(texts.MIX_KINDS[kind], Qt.TextElideMode.ElideRight, int(box.width() - 6)))
            painter.setOpacity(1.0)
            if kind == self.suggested and kind != AUTO:         # a dot in its corner; the words under the tiles say what it means
                painter.setPen(QPen(QColor(palette['primary' if on else 'field']), 1.5))
                painter.setBrush(QColor(palette['on_primary' if on else 'playing']))
                painter.drawEllipse(QPointF(box.right() - 8, box.top() + 8), DOT, DOT)
