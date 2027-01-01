"""A card to choose from: a picture, a name and a few words. The skins (``core/skinpicker.py``) and the button layouts in the
setup (``app/setup/layoutstep.py``) use it."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy

from . import motion, theme

COLUMNS = 4
GAP = 12                    # px between the cards
PAD = 8                     # px from a card's edge to its picture and words
PICTURE = QSize(160, 100)   # the picture's smallest size; it grows with the card and keeps this shape
SMALLEST = 100              # px: below this width the words no longer fit


class PictureCard(QAbstractButton):
    """A picture (``paint_picture``), a name and a note. The chosen one has a thick edge and a check mark (never colour alone).
    Cards belong together in a ``QButtonGroup``; ``COLUMNS`` stand in a row."""

    def __init__(self, name: str, note: str, parent=None):
        super().__init__(parent)
        self.name, self.note = name, note
        self._hover = 0.0                               # 0 = resting colours, 1 = hover colours; between while fading
        self.setCheckable(True)
        self.setAutoExclusive(True)             # (their group sees to that; to a screen reader they are radio buttons, not check boxes)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(self.name)
        self.setAccessibleDescription(self.note)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def paint_picture(self, painter: QPainter, box: QRectF):
        raise NotImplementedError

    # ----- fonts and size -----
    def _name_font(self) -> QFont:
        return theme.app_font()

    def _fonts(self) -> tuple[QFont, QFont]:
        name = self._name_font()
        name.setWeight(QFont.Weight.DemiBold)
        note = theme.app_font()
        if not theme.skin().text_step:
            note.setPointSizeF(note.pointSizeF() * 0.9)
        return name, note

    def _picture_height(self, width: int) -> int:
        return round((width - 2 * PAD) * PICTURE.height() / PICTURE.width())

    def hasHeightForWidth(self) -> bool:     # noqa: N802 (Qt's name)
        return True

    def heightForWidth(self, width: int) -> int:     # noqa: N802
        name, note = self._fonts()
        words = QFontMetrics(note).boundingRect(0, 0, max(SMALLEST, width - 2 * PAD), 1000,
                                                int(Qt.TextFlag.TextWordWrap), self.note).height()
        return PAD + self._picture_height(width) + 6 + QFontMetrics(name).height() + 2 + words + PAD

    def sizeHint(self) -> QSize:     # noqa: N802
        width = PICTURE.width() + 2 * PAD
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self) -> QSize:     # noqa: N802
        width = SMALLEST + 2 * PAD
        return QSize(width, self.heightForWidth(width))

    def keyPressEvent(self, event):     # noqa: N802
        """The arrow keys choose the card beside, above or below; Space (Qt's own) chooses this one."""
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -COLUMNS, Qt.Key.Key_Down: COLUMNS}.get(event.key())
        if step is None:
            super().keyPressEvent(event)
            return
        cards = self.group().buttons()
        place = cards.index(self) + step
        if 0 <= place < len(cards):
            cards[place].setFocus(Qt.FocusReason.OtherFocusReason)
            cards[place].click()

    # ----- hover (100 ms, like every button's) -----
    def enterEvent(self, event):     # noqa: N802
        super().enterEvent(event)
        self._fade_hover(1.0)

    def leaveEvent(self, event):     # noqa: N802
        super().leaveEvent(event)
        self._fade_hover(0.0)

    def _fade_hover(self, target: float):
        def step(value):
            self._hover = value
            self.update()
        motion.tween(self, 'hover', self._hover, target, step, duration=motion.HOVER)

    # ----- drawing -----
    def paintEvent(self, event):     # noqa: N802
        p = theme.PALETTE
        chosen = self.isChecked()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        thick = 2 if chosen else 1
        edge = p['primary'] if chosen else theme.mix(p['border'], p['text'], self._hover)
        inset = thick / 2
        painter.setPen(QPen(QColor(edge), thick))
        painter.setBrush(QColor(p['pressed'] if self.isDown() else theme.mix(p['panel'], p['panel_hover'], self._hover)))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), theme.RADIUS_PANEL,
                                theme.RADIUS_PANEL)
        picture = QRectF(PAD + 0.5, PAD + 0.5, self.width() - 2 * PAD - 1, self._picture_height(self.width()) - 1)
        self.paint_picture(painter, picture)
        name, note = self._fonts()
        room = self.width() - 2 * PAD
        top = PAD + self._picture_height(self.width()) + 6
        height = QFontMetrics(name).height()
        painter.setPen(QColor(p['text']))
        painter.setFont(name)
        painter.drawText(QRectF(PAD, top, room - (18 if chosen else 0), height), Qt.AlignmentFlag.AlignVCenter,
                         QFontMetrics(name).elidedText(self.name, Qt.TextElideMode.ElideRight,
                                                       room - (18 if chosen else 0)))
        if chosen:
            painter.setPen(QPen(QColor(p['primary']), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                Qt.PenJoinStyle.RoundJoin))
            left, middle = self.width() - PAD - 12, top + height / 2
            painter.drawPolyline([QPointF(left, middle), QPointF(left + 4, middle + 4), QPointF(left + 11, middle - 4)])
        painter.setPen(QColor(p['muted']))
        painter.setFont(note)
        painter.drawText(QRectF(PAD, top + height + 2, room, self.height()), int(Qt.TextFlag.TextWordWrap), self.note)
