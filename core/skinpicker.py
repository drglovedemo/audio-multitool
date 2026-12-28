"""The skin picker: a card per skin with a small drawing of the app in that skin's own colours, corners and fonts, its
name and a few words. Used by the setup window's look step and by Settings → App → Skin. Choosing one saves it
(``skin``) and changes the whole app at once; there is no restart. Skins: ``core/skins``.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractButton, QButtonGroup, QGridLayout, QSizePolicy, QWidget

from . import fonts, motion, skins, texts, theme

SETTING = 'skin'
COLUMNS = 4
GAP = 12                    # px between the cards
PAD = 8                     # px from a card's edge to its picture and words
PICTURE = QSize(160, 100)   # the picture's smallest size; it grows with the card and keeps this shape
SMALLEST = 100              # px: below this width the words no longer fit
SHRINK = 0.45               # the pictures' corners against the real ones
TOOLS = ('downloader', 'library', 'converter', 'analyzer', 'player')    # the sidebar's icons, for their colours
OPEN = 1                    # the open page in the pictures


def paint_app(painter: QPainter, box: QRectF, skin: skins.Skin, mode: str) -> None:
    """A small app window in ``skin``: sidebar, title, two keys, a list with a chosen row, the main key, the strip."""
    p = skin.palette(mode)
    icons = skin.icon_colours(mode)
    unit = box.width() / 160
    corner = skin.radius * SHRINK * unit

    def block(x, y, w, h, colour, radius=0.0, edge=None):
        painter.setPen(QPen(QColor(edge), 1) if edge else Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        rect = QRectF(box.left() + x * unit, box.top() + y * unit, w * unit, h * unit)
        painter.drawRoundedRect(rect, min(radius, rect.height() / 2), min(radius, rect.height() / 2))

    painter.save()
    outline = QPainterPath()
    outline.addRoundedRect(box, theme.RADIUS_SMALL + 1, theme.RADIUS_SMALL + 1)
    painter.setClipPath(outline)
    painter.fillRect(box, QColor(p['background']))
    block(0, 0, 42, 100, p['nav_ground'])
    if skin.decorate is not None:
        painter.save()
        skin.decorate(painter, QRectF(box.left() + 42 * unit, box.top(), box.width() - 42 * unit, box.height()), p, mode)
        painter.restore()
    for number, tool in enumerate(TOOLS):
        top = 14 + number * 11
        is_open = number == OPEN
        if is_open:
            block(3, top - 2.5, 36, 9, p['nav_active'], corner, p['border'])
        block(6.5, top, 4, 4, icons.get(tool, p['nav_ink'] if is_open else p['nav_quiet']), skin.radius * 0.3 * unit)
        block(14, top + 1, (15, 19, 13, 16, 11)[number], 2, p['nav_ink'] if is_open else p['nav_text'], unit)
    block(48, 11, 34, 3.5, p['text'], unit)
    for left in (48, 72):
        block(left, 19, 21, 7.5, p['key_face'], corner, p['border'])
        block(left + 5, 22, 11, 1.8, p['key_ink'], unit)
    panel = skin.radius_panel * SHRINK * unit
    block(48, 31, 106, 41, p['list_ground'], panel, p['border'])
    for row in range(5):
        top = 33.5 + row * 7.6
        if row == 2:
            block(48.6, top - 1.4, 104.8, 7.2, p['selection'])
        elif row % 2:
            block(48.6, top - 1.4, 104.8, 7.2, p['stripe'])
        block(52, top + 1.2, (30, 24, 34, 20, 28)[row], 2, p['playing'] if row == 1 else p['list_text'], unit)
        block(96, top + 1.2, (18, 22, 16, 20, 14)[row], 2, p['list_dim'], unit)
        block(140, top + 1.2, 9, 2, p['list_dim'], unit)
    block(119, 77, 35, 8.5, p['primary'], corner)
    block(126, 80.4, 21, 1.8, p['on_primary'], unit)
    block(42, 91, 118, 9, p['vfd_glass'])
    block(47, 94.5, 30, 2, p['vfd_text'], unit)
    block(140, 94.5, 14, 2, p['vfd_dim'], unit)
    painter.restore()
    painter.setPen(QPen(QColor(theme.PALETTE['line_strong']), 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(outline)


class SkinCard(QAbstractButton):
    """One skin: its picture, name and note. The chosen one has a thick edge and a check mark (never colour alone)."""

    def __init__(self, skin: skins.Skin, parent=None):
        super().__init__(parent)
        self.skin = skin
        self.name, self.note = texts.SKIN_NAMES[skin.key], texts.SKIN_NOTES[skin.key]
        self._hover = 0.0                               # 0 = resting colours, 1 = hover colours; between while fading
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(self.name)
        self.setAccessibleDescription(self.note)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    # ----- fonts and size -----
    def _fonts(self) -> tuple[QFont, QFont]:
        name = QFont(self.skin.name_font or self.skin.ui)
        grid = self.skin.text_step * theme.FONT_SCALE       # pixel letters are only sharp in their own size
        name.setPointSizeF(grid or theme.app_font().pointSizeF())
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
        thick = 2 if chosen or self.hasFocus() else 1
        edge = p['teal'] if self.hasFocus() else p['primary'] if chosen else theme.mix(p['border'], p['text'], self._hover)
        inset = thick / 2
        painter.setPen(QPen(QColor(edge), thick))
        painter.setBrush(QColor(p['pressed'] if self.isDown() else theme.mix(p['panel'], p['panel_hover'], self._hover)))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), theme.RADIUS_PANEL,
                                theme.RADIUS_PANEL)
        picture = QRectF(PAD + 0.5, PAD + 0.5, self.width() - 2 * PAD - 1, self._picture_height(self.width()) - 1)
        paint_app(painter, picture, self.skin, theme.current())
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


class SkinPicker(QWidget):
    """The cards, four across. Tab reaches the chosen one, the arrow keys choose the next."""

    changed = Signal()          # another skin is on the app now

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.group = QButtonGroup(self)
        self.cards: dict[str, SkinCard] = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(GAP)
        for number, skin in enumerate(skins.available()):
            card = SkinCard(skin)
            self.group.addButton(card)
            self.cards[skin.key] = card
            grid.addWidget(card, number // COLUMNS, number % COLUMNS)
        for column in range(COLUMNS):
            grid.setColumnStretch(column, 1)
        self.group.buttonClicked.connect(lambda card: self.choose(card.skin.key))
        theme.bind(self, self.show_current)

    def showEvent(self, event):     # noqa: N802
        for card in self.cards.values():        # each name in its own letters; read only once the cards are looked at
            fonts.load_files(card.skin.font_files)
        super().showEvent(event)

    def show_current(self):
        """Mark the skin in use (also after it was changed somewhere else)."""
        card = self.cards.get(theme.skin().key)
        if card is not None:
            card.setChecked(True)
        for card in self.cards.values():
            card.updateGeometry()
            card.update()

    def choose(self, key: str):
        """Save the skin and put it on the whole app now."""
        if key == theme.skin().key:
            return
        self.settings.set(SETTING, key)
        theme.apply(self.settings.get('appearance') or 'system', skin=key)
        self.changed.emit()
