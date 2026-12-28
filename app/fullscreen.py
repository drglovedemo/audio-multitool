"""The window on its way to fullscreen and back (v.8.13.3, Windows): it grows from its place, or returns to it, while its old
look goes over into the new one. There is no empty moment.

The change itself is made at once: the window is in its new place and takes the keys and the mouse from the first moment on.
Until the movement is over it is there without being seen (``UNSEEN``); what is seen is a picture on a sheet over the whole
screen that lets every click through. So the window is laid out once, and nothing flashes while Windows changes its frame.
F11 again turns it round from where it is seen; a click, the wheel or a key ends it at once.

Without animation, and on a Mac (whose system has a movement of its own), it is the bare change.
"""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QWidget

from core import motion, system, theme

UNSEEN = 0.004          # the window's opacity: nobody sees it, but the mouse still finds it (at 0 a click would go through it)
OLD_GONE = 0.9          # of the way: from there on only the new look is drawn
STAYS = 40              # ms the sheet stays after the window is seen again, until the system has drawn that
AT_MOST = 1200          # ms: then the window is seen whatever happened


def on_screen(window: QWidget) -> QRectF:
    return QRectF(window.rect()).translated(QPointF(window.mapToGlobal(QPoint(0, 0))))


class Sheet(QWidget):
    """Lies over one screen; ``draw(painter)`` draws what moves, in the screens' own places."""

    def __init__(self, draw):
        kind = Qt.WindowType
        super().__init__(None, kind.Tool | kind.FramelessWindowHint | kind.WindowStaysOnTopHint | kind.NoDropShadowWindowHint
                         | kind.WindowTransparentForInput | kind.WindowDoesNotAcceptFocus)
        self.draw, self._was, self._now = draw, QRegion(), QRegion()
        for attribute in (Qt.WidgetAttribute.WA_TranslucentBackground, Qt.WidgetAttribute.WA_ShowWithoutActivating,
                          Qt.WidgetAttribute.WA_TransparentForMouseEvents):
            self.setAttribute(attribute)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)

    def bring(self, place: QRectF):
        """The next picture: only where something was or is."""
        now = QRegion(place.translated(-QPointF(self.pos())).toAlignedRect().adjusted(-1, -1, 1, 1))
        self.repaint(now + self._was)
        self._was = now

    def paintEvent(self, event):            # noqa: N802 (Qt's name)
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(event.rect(), Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        painter.translate(-QPointF(self.pos()))
        self.draw(painter)


class Flight(QObject):
    """The movement of one window, one at a time."""

    def __init__(self, window: QWidget, seen_at=on_screen):
        """``seen_at(window)``: where its contents are on the screens (Windows knows that better than Qt)."""
        super().__init__(window)
        self.window, self.seen_at = window, seen_at
        self.sheet: Sheet | None = None
        self.start = self.goal = QRectF()
        self.part = 1.0
        self.before: QPixmap | None = None
        self.after: QPixmap | None = None
        self.settled = QTimer(self, singleShot=True, interval=0)
        self.settled.timeout.connect(self._look_again)
        self.guard = QTimer(self, singleShot=True, interval=AT_MOST)
        self.guard.timeout.connect(self.end)
        self.stays = QTimer(self, singleShot=True, interval=STAYS)
        self.stays.timeout.connect(self.end)

    def place(self) -> QRectF:
        """Where the window is seen now, on the screens."""
        a, b, part = self.start, self.goal, self.part
        return QRectF(a.topLeft() + (b.topLeft() - a.topLeft()) * part,
                      a.bottomRight() + (b.bottomRight() - a.bottomRight()) * part)

    def go(self, switch):
        """``switch()`` changes the window, to fullscreen or back."""
        window = self.window
        if not motion.enabled() or not system.IS_WINDOWS or not window.isVisible() or window.isMinimized():
            self.end()
            switch()
            return
        on_the_way = self.sheet is not None
        start, before = (self.place(), self._as_seen()) if on_the_way else (self.seen_at(window), window.grab())
        self.stays.stop()
        if on_the_way:
            motion.stop(self.sheet, 'fullscreen')
        else:
            self.sheet = Sheet(self.draw)
            QApplication.instance().installEventFilter(self)
        self.before, self.after, self.start, self.goal, self.part = before, None, start, start, 0.0
        self._cover(window)
        self.sheet.show()
        self.sheet.raise_()
        self.sheet.bring(start)
        self.guard.start()
        try:
            window.setWindowOpacity(UNSEEN)         # before the change, so that nothing of it is seen
            window.setUpdatesEnabled(True)
            switch()
            motion.settle()
            self.after = window.grab()
        except BaseException:
            self.end()
            raise
        window.setUpdatesEnabled(False)             # what nobody sees need not be drawn
        self.goal = self.seen_at(window)
        self._cover(window)
        self.sheet.raise_()
        motion.tween(self.sheet, 'fullscreen', 0.0, 1.0, self._step, duration=motion.LONG, done=self._arrived)

    def draw(self, painter: QPainter):
        """Both looks keep their size and hang at the upper left corner, where the pages begin; the edges around them move."""
        place, new = self.place(), 0.0 if self.after is None else min(1.0, self.part / OLD_GONE)
        painter.setClipRect(place)
        painter.fillRect(place, QColor(theme.PALETTE['background']))
        if new < 1:
            painter.drawPixmap(place.topLeft(), self.before)
        if new > 0:
            painter.setOpacity(new)
            painter.drawPixmap(place.topLeft(), self.after)

    def _as_seen(self) -> QPixmap:
        place, ratio = self.place(), self.before.devicePixelRatio()
        seen = QPixmap((place.size() * ratio).toSize())
        seen.setDevicePixelRatio(ratio)
        painter = QPainter(seen)
        painter.translate(-place.topLeft())
        self.draw(painter)
        painter.end()
        return seen

    def _cover(self, window: QWidget):
        screen = window.screen()
        if screen is not None and self.sheet.geometry() != screen.geometry():
            self.sheet.setScreen(screen)
            self.sheet.setGeometry(screen.geometry())

    def _look_again(self):
        """Windows gave the window its last few pixels a moment after the change: that is where it goes, and how it looks."""
        if self.after is not None and motion.running(self.sheet, 'fullscreen') is not None:
            motion.settle()
            self.window.setUpdatesEnabled(True)     # (a window that is not drawn gives an empty picture)
            self.after, self.goal = self.window.grab(), self.seen_at(self.window)
            self.window.setUpdatesEnabled(False)

    def _step(self, part: float):
        self.part = part
        self.sheet.bring(self.place())

    def _let_see(self):
        window = self.window
        if not window.updatesEnabled():
            window.setUpdatesEnabled(True)
            window.repaint()                        # first its newest look, then the window
        window.setWindowOpacity(1.0)

    def _arrived(self):
        self._let_see()
        self.stays.start()

    def hurry(self):
        """Somebody uses the window: it is there now."""
        if self.sheet is not None and self.after is not None and motion.stop(self.sheet, 'fullscreen'):
            self._step(1.0)
            self._arrived()

    def end(self):
        """It is over: only the window itself is there."""
        sheet, self.sheet = self.sheet, None
        if sheet is None:
            return
        QApplication.instance().removeEventFilter(self)
        for timer in (self.guard, self.stays, self.settled):
            timer.stop()
        self._let_see()
        self.before = self.after = None
        if shiboken6.isValid(sheet):
            motion.stop(sheet, 'fullscreen')
            sheet.hide()
            sheet.deleteLater()

    def eventFilter(self, obj, event):      # noqa: N802 (Qt's name)
        if motion.is_use(event) and isinstance(obj, QWidget) and (obj is self.window or self.window.isAncestorOf(obj)):
            self.hurry()
        elif obj is self.window and event.type() in (QEvent.Type.Resize, QEvent.Type.Move):
            self.settled.start()
        elif obj is self.window and event.type() == QEvent.Type.Close:
            self.end()
        return False
