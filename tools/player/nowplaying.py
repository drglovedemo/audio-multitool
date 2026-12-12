"""The big "now playing" view's two parts (V4.9): a cover that fills the room it gets, and text that wraps.

``CoverView`` draws the cover as the largest square that fits, scaled each time from the full-size picture (never from
an already shrunk copy, so it stays sharp at any size). Without a cover it draws a quiet square of the same size.

``LinesLabel`` shows text on at most ``lines`` lines, wrapping at spaces (or inside a word too long for a line), and ends
the last line in "…" when the rest does not fit, so long titles are never cut off by the window's edge. The whole text
stays in its tooltip and its accessible name.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPen, QPixmap, QTextLayout, QTextOption
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from core import motion, theme

from . import mini_texts

COVER_MIN = 120                 # px: the smallest the big cover gets (a 960×600 window leaves room for about 230)


class CoverView(QWidget):
    """The cover, as large as the widget's room allows (a square at the bottom centre of it)."""

    def __init__(self, name: str | None = None):
        super().__init__()
        name = mini_texts.COVER if name is None else name
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(COVER_MIN, COVER_MIN)
        self.setAccessibleName(name)
        self._image = QImage()
        self._scaled: tuple[tuple, QPixmap] | None = None     # (size key, picture) of the last drawing
        self._before: QPixmap | None = None                   # the previous cover while the new one fades in (V5.2)
        self._fade = 1.0                                      # how far the new cover has faded in (0..1)

    def sizeHint(self) -> QSize:
        return QSize(COVER_MIN, COVER_MIN)

    def set_image(self, image: QImage | None, animate: bool = False):
        """Show this cover (None: the quiet square). ``animate``: cross-fade from what is shown now (V5.2)."""
        before = self.picture() if animate else None
        self._image = image if image is not None and not image.isNull() else QImage()
        self._scaled = None
        if animate and (before is not None or self.has_image()):
            self._before = before
            motion.tween(self, 'cover', 0.0, 1.0, self._faded, duration=motion.NORMAL, done=self._fade_done)
        else:
            motion.stop(self, 'cover')
            self._fade_done()
        self.update()

    def _faded(self, value: float):
        self._fade = value
        self.update()

    def _fade_done(self):
        self._before, self._fade = None, 1.0
        self.update()

    def has_image(self) -> bool:
        return not self._image.isNull()

    def square(self) -> QRectF:
        side = min(self.width(), self.height())
        return QRectF((self.width() - side) / 2, self.height() - side, side, side)

    def picture(self) -> QPixmap | None:
        """The cover at the size it is drawn now (made from the full-size picture), or None without one."""
        if self._image.isNull():
            return None
        ratio = self.devicePixelRatioF()
        side = round(self.square().width() * ratio)
        key = (side, ratio)
        if self._scaled is None or self._scaled[0] != key:
            scaled = QPixmap.fromImage(self._image.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio,
                                                          Qt.TransformationMode.SmoothTransformation))
            scaled.setDevicePixelRatio(ratio)
            self._scaled = (key, scaled)
        return self._scaled[1]

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        square = self.square()
        picture = self.picture()
        if picture is None or picture.width() != picture.height() or self._before is not None:
            # no cover (or a cover that is not square): a quiet square in the panel colours, no text
            painter.setPen(QPen(QColor(theme.PALETTE['line']), 1))
            painter.setBrush(QColor(theme.PALETTE['surface']))
            painter.drawRoundedRect(square.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        if self._before is not None:                         # the old cover fading out under the new one
            painter.setOpacity(1.0 - self._fade)
            self._draw(painter, square, self._before)
            painter.setOpacity(self._fade)
        if picture is not None:
            self._draw(painter, square, picture)

    @staticmethod
    def _draw(painter: QPainter, square: QRectF, picture: QPixmap):
        ratio = picture.devicePixelRatio()
        width, height = min(picture.width() / ratio, square.width()), min(picture.height() / ratio, square.height())
        painter.drawPixmap(QRectF(square.x() + (square.width() - width) / 2,
                                  square.y() + (square.height() - height) / 2, width, height),
                           picture, QRectF(picture.rect()))


class LinesLabel(QLabel):
    """Text on at most ``lines`` lines; the last one ends in "…" if the rest does not fit (see the module text)."""

    def __init__(self, role: str | None = None, lines: int = 2, name: str = '',
                 align=Qt.AlignmentFlag.AlignHCenter):
        super().__init__()
        if role:
            self.setProperty('role', role)
        self._full = ''
        self._lines = lines
        self._name = name
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(False)
        self.setAlignment(align | Qt.AlignmentFlag.AlignTop)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        policy = QSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        if name:
            self.setAccessibleName(name)

    def full_text(self) -> str:
        return self._full

    def set_full_text(self, text: str):
        self._full = ' '.join(str(text).split())             # line breaks and runs of spaces become one space
        self.setAccessibleName(f'{self._name}: {self._full}' if self._name and self._full else self._name)
        self._fit()
        self.updateGeometry()

    def fitted(self, width: int) -> list[str]:
        """The lines shown at this width."""
        if not self._full or width <= 0:
            return []
        metrics = QFontMetrics(self.font())
        layout = QTextLayout(self._full, self.font())
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        spans = []
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            spans.append((line.textStart(), line.textLength()))
        layout.endLayout()
        if len(spans) <= self._lines:
            return [self._full[start:start + length].strip() for start, length in spans]
        shown = [self._full[start:start + length].strip() for start, length in spans[:self._lines - 1]]
        rest = self._full[spans[self._lines - 1][0]:].strip()
        return shown + [metrics.elidedText(rest, Qt.TextElideMode.ElideRight, width)]

    def heightForWidth(self, width: int) -> int:
        lines = max(1, len(self.fitted(width)))
        margins = self.contentsMargins()
        return QFontMetrics(self.font()).lineSpacing() * lines + margins.top() + margins.bottom()

    def sizeHint(self) -> QSize:
        width = QFontMetrics(self.font()).horizontalAdvance(self._full) + 4
        return QSize(width, self.heightForWidth(max(self.width(), 1) if self.width() > 1 else width))

    def minimumSizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        return QSize(metrics.horizontalAdvance('Wi…'), metrics.lineSpacing())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def showEvent(self, event):
        super().showEvent(event)
        self._fit()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (event.Type.FontChange, event.Type.StyleChange):
            self._fit()
            self.updateGeometry()

    def _fit(self):
        # Until it is on screen it has no real width yet: it holds the whole text on one line.
        lines = self.fitted(self.width()) if self.isVisible() else ([self._full] if self._full else [])
        shown = '\n'.join(lines)
        if shown != self.text():
            super().setText(shown)
        self.setToolTip(self._full if shown.replace('\n', ' ') != self._full else '')
