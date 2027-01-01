"""The time above a playback bar while the mouse is on it (v.9.1.1): it stands at one height and follows the mouse sideways only, exactly, up to
both ends of the bar. Before, it was a tooltip: a window of its own that hung at the mouse, went up and down with it and came a little late.

``TimeTip(bar, text)``: ``text(x)`` is what stands there for a place on the bar ('' for nothing). It does the rest itself."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QWidget

from . import motion, theme

HEIGHT, PAD, GAP = 22, 8, 3         # px: the label, beside its words, and from it to the bar


def words_on(ground: QColor) -> QColor:
    """The colour of the words on the label. In most skins that is the one of the words on a main key; where that is as light or dark as the label
    itself (the light looks of Tracker and Two-ink: nothing could be read), the one of a text box's ground."""
    words = QColor(theme.PALETTE['on_primary'])
    return words if abs(words.lightnessF() - ground.lightnessF()) > 0.5 else QColor(theme.PALETTE['field'])


class _Strip(QWidget):
    """As wide as the bar and right above it; the label is painted in it. So nothing but its place along the bar can change."""

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.words, self.middle, self.strength = '', 0.0, 0.0
        font = QFont(theme.app_font())
        font.setWeight(QFont.Weight.DemiBold)
        font.setFeature(QFont.Tag('tnum'), 1)       # every digit as wide as the next, so the label keeps its width
        self.setFont(font)

    def label(self) -> QRectF:
        """Where it is: with its middle at the mouse, and never past an end of the bar."""
        wide = QFontMetricsF(self.font()).horizontalAdvance(self.words) + 2 * PAD
        left = max(0.0, min(self.width() - wide, self.middle - wide / 2))
        fine = self.devicePixelRatioF()             # on a whole dot of the screen, so the digits stay sharp
        return QRectF(round(left * fine) / fine, 0, wide, self.height())

    def say(self, words: str, middle: float):
        before = self.label().toAlignedRect()
        self.words, self.middle = words, middle
        self.update(before.united(self.label().toAlignedRect()).adjusted(-1, 0, 1, 0))

    def set_strength(self, strength: float):
        self.strength = strength
        self.update(self.label().toAlignedRect().adjusted(-1, 0, 1, 0))

    def paintEvent(self, _event):           # noqa: N802 (Qt's name)
        if not self.words or self.strength <= 0:
            return
        painter, place, palette = QPainter(self), self.label(), theme.PALETTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(self.strength)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette['text']))
        round_ = min(theme.skin().radius_panel, HEIGHT / 2)
        painter.drawRoundedRect(place, round_, round_)
        painter.setPen(words_on(QColor(palette['text'])))
        painter.drawText(place, Qt.AlignmentFlag.AlignCenter, self.words)


class TimeTip(QObject):
    def __init__(self, bar: QWidget, text):
        super().__init__(bar)
        self.bar, self.text = bar, text
        self.strip: _Strip | None = None
        self.shown = False
        self._x = 0.0
        bar.setMouseTracking(True)
        bar.installEventFilter(self)

    def eventFilter(self, bar, event):      # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.MouseMove:
            self.follow(event.position().x())
        elif kind == QEvent.Type.Leave and not self._held() or kind == QEvent.Type.MouseButtonRelease and not self._over(event):
            self.leave()
        elif kind in (QEvent.Type.Hide, QEvent.Type.EnabledChange):
            self.leave(at_once=True)
        elif kind in (QEvent.Type.Move, QEvent.Type.Resize) and self.shown:
            self._put()
        return False

    def _held(self) -> bool:
        from PySide6.QtWidgets import QApplication
        return bool(QApplication.mouseButtons() & Qt.MouseButton.LeftButton)

    def _over(self, event) -> bool:
        return self.bar.rect().contains(event.position().toPoint())

    def follow(self, x: float):
        """The mouse is at this place along the bar (while it is held, also beyond it)."""
        self._x = max(0.0, min(float(self.bar.width()), x))
        words = self.text(self._x)
        if not words:
            self.leave(at_once=True)
            return
        if not self.shown:
            self._put()
        self.strip.say(words, self._x)
        if not self.shown:
            self.shown = True
            self.strip.show()
            self.strip.raise_()
            motion.tween(self, 'tip', self.strip.strength, 1.0, self._fade, duration=motion.HOVER)

    def renew(self):
        """Another song, or another length, under a mouse that rests."""
        if self.shown:
            self.follow(self._x)

    def leave(self, at_once: bool = False):
        if self.strip is None or not self.shown and not at_once:
            return
        self.shown = False
        if at_once:
            motion.stop(self, 'tip')
            self._fade(0.0)
        else:
            motion.tween(self, 'tip', self.strip.strength, 0.0, self._fade, duration=motion.HOVER)

    def _fade(self, strength: float):
        self.strip.set_strength(strength)
        if strength <= 0 and not self.shown:
            self.strip.hide()

    def _put(self):
        """Right above the bar, in the window it is in now."""
        window = self.bar.window()
        if self.strip is None:
            self.strip = _Strip(window)
            self.bar.destroyed.connect(self.strip.deleteLater)
        elif self.strip.parentWidget() is not window:
            self.strip.setParent(window)
        corner = self.bar.mapTo(window, QPoint(0, 0))
        self.strip.setGeometry(QRect(corner.x(), max(0, corner.y() - GAP - HEIGHT), self.bar.width(), HEIGHT))
