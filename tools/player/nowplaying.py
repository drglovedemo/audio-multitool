"""The big "now playing" view's two parts (V4.9): a cover that fills the room it gets, and text that wraps.

``CoverView`` draws the cover as the largest square that fits, scaled each time from the full-size picture (never from
an already shrunk copy, so it stays sharp at any size). Without a cover it draws a quiet square of the same size with a
disc icon in its middle (v.8.5.0; on the page in the faceplate grey, on the dark display glass in its dim phosphor).

``LinesLabel`` shows text on at most ``lines`` lines, wrapping at spaces (or inside a word too long for a line), and ends
the last line in "…" when the rest does not fit, so long titles are never cut off by the window's edge. The whole text
stays in its tooltip and its accessible name.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPen, QPixmap, QTextLayout, QTextOption
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from core import icons, motion, theme

from . import mini_texts

COVER_MIN = 120                 # px: the smallest the big cover gets (a 960×600 window leaves room for about 230)
MIDDLE = 1000                   # px: see ``CoverView._for``
SMALL_COVER = 48                # px: up to this size the corners are the small radius (2 px), above it 4 px


class CoverView(QWidget):
    """The cover, as large as the widget's room allows (a square at the bottom centre of it)."""

    def __init__(self, name: str | None = None, blank: dict | None = None):
        """``blank``: the quiet square's colours, {'fill', 'line' (None: no outline), 'mark' (the disc icon)}; the
        page's faceplate grey when not given."""
        super().__init__()
        name = mini_texts.COVER if name is None else name
        self._blank = blank        # a function giving the colours (read when drawing, so a theme switch shows)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(COVER_MIN, COVER_MIN)
        self.setAccessibleName(name)
        self.away = False                                     # on its way to another place (coverflight.py): not drawn here
        self._image = QImage()
        self._scaled: tuple[tuple, QPixmap] | None = None     # (size key, picture) of the last drawing
        self._middle: QImage | None = None                    # a very big picture, made smaller once: quick to draw at every size while it is dragged
        self._before: QPixmap | None = None                   # what was seen before, while the new cover fades in over it
        self._now: QPixmap | None = None                      # the new look, whole (made once per fade and size)
        self._fade = 1.0                                      # how far the new cover has faded in (0..1)

    def sizeHint(self) -> QSize:
        return QSize(COVER_MIN, COVER_MIN)

    def set_image(self, image: QImage | None, animate: bool = False):
        """Show this cover (None: the quiet square). ``animate``: go over from what is seen now (V5.2), also half-way
        through another fade, straight into the new one (v.8.28.0: it went through the grey square under them)."""
        before = self._seen() if animate and self.isVisible() and motion.enabled() else None
        nothing = not self.has_image()
        self._image = image if image is not None and not image.isNull() else QImage()
        self._scaled = self._middle = None
        if before is not None and not (nothing and not self.has_image()):
            self._before, self._now, self._fade = before, None, 0.0
            motion.tween(self, 'cover', 0.0, 1.0, self._faded, duration=motion.COVER, done=self._fade_done, easing=motion.EVEN)
        else:
            motion.stop(self, 'cover')
            self._fade_done()
        self.update()

    def _faded(self, value: float):
        self._fade = value
        self.update()

    def _fade_done(self):
        self._before, self._now, self._fade = None, None, 1.0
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
            scaled = QPixmap.fromImage(self._for(side).scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio,
                                                          Qt.TransformationMode.SmoothTransformation))
            scaled.setDevicePixelRatio(ratio)
            self._scaled = (key, scaled)
        return self._scaled[1]

    def _for(self, side: int) -> QImage:
        """The picture to make this size from: still twice as big at least, so it is as sharp."""
        if min(self._image.width(), self._image.height()) <= MIDDLE or side * 2 > MIDDLE:
            return self._image
        if self._middle is None:
            self._middle = self._image.scaled(MIDDLE, MIDDLE, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        return self._middle

    def _seen(self, whole: bool = False) -> QPixmap:
        """The square as it is on the screen at this moment (``whole``: as it will be when the fade is over)."""
        square, ratio = self.square(), self.devicePixelRatioF()
        side = max(1, round(square.width() * ratio))
        pixmap = QPixmap(side, side)
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.translate(-square.topLeft())
        (self._paint_look if whole else self._paint)(painter, square)
        painter.end()
        return pixmap

    def paintEvent(self, _event):
        if not self.away:
            self._paint(QPainter(self), self.square())

    def _paint(self, painter: QPainter, square: QRectF):
        if self._before is None:
            self._paint_look(painter, square)
            return
        if self._now is None or self._now.width() != round(square.width() * self.devicePixelRatioF()):
            self._now = self._seen(whole=True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(square, self._before, QRectF(self._before.rect()))       # stays whole under the new one: no dip
        painter.setOpacity(self._fade)
        painter.drawPixmap(square, self._now, QRectF(self._now.rect()))

    def _paint_look(self, painter: QPainter, square: QRectF):
        """The cover, or the quiet square."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        picture = self.picture()
        if picture is None or picture.width() != picture.height():
            # no cover (or a cover that is not square): a quiet square, a disc icon in its middle, no text
            blank = self._blank() if self._blank else {'fill': theme.PALETTE['surface'],
                                                       'line': theme.PALETTE['line'], 'mark': theme.PALETTE['muted']}
            radius = theme.RADIUS_SMALL if square.width() <= SMALL_COVER else theme.RADIUS
            painter.setPen(QPen(QColor(blank['line']), 1) if blank['line'] else Qt.PenStyle.NoPen)
            painter.setBrush(QColor(blank['fill']))
            painter.drawRoundedRect(square.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
            if picture is None:
                side = max(16, min(64, round(square.width() * 0.4)))
                mark = icons.line_icon('disc', blank['mark'], side)
                if mark is not None:
                    painter.drawPixmap(QRectF(square.center().x() - side / 2, square.center().y() - side / 2, side,
                                              side), mark, QRectF(mark.rect()))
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
