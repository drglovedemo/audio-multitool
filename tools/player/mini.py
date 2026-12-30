"""The mini player (V7.55): a small window that stays on top of other windows, with the song playing, Previous /
Play-Pause / Next, a seek bar, the volume and a way back to the full window.

It is only a second face of the Player page (``PlayerTab``): every control calls the page's own methods, and it
redraws itself from the page's ``shown`` and ``position_shown`` signals, so the two never disagree. It is built the
first time it is opened (nothing at start-up) and then kept, hidden, until the app closes.

It is a window of its own, without a parent, so it stays while the main window is minimized or hidden in the tray.
``Qt.Tool`` keeps it off the taskbar and the Dock; on a Mac a tool window would hide whenever another app is in front,
which ``WA_MacAlwaysShowToolWindow`` turns off. Where it was is remembered (the Player option ``mini_pos``).

V7.65 (owner's request): no title bar, rounded corners. The window is frameless and see-through; ``paintEvent`` draws
the rounded panel. v.8.5.0 ("Hi-fi silver"): the sidebar panel's floating twin, in the same dark display look (dark
glass with a thin track-coloured edge, phosphor words and icons, the times in the dot-matrix font; ``look``). Without a title bar it is moved by dragging any empty spot
(the system's own move, ``QWindow.startSystemMove``; by hand where the system has none) and closed with its own ×.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from core import blocked, motion, system, theme
from core.widgets import add_shortcut, label, shortcut_text

from . import logic
from . import mini_texts as T
from .compact import CompactPlayer, SKIP_SECONDS

WIDTH = 380                         # px; the height follows from the contents (about 120)
COVER = 72
MARGIN = 24                         # px from the screen's corner the first time
VOLUME_STEP = 5                     # Up / Down
RISE = 16                           # px it comes up while it fades in (v.8.14.1)
MOST_ROUND = 12                     # px: corners twice as round as the skin's buttons (Hi-fi silver: 8), at most this


class MiniPlayer(CompactPlayer):
    def nativeEvent(self, kind, message):     # noqa: N802 (Qt's name)
        if system.IS_WINDOWS and bytes(kind) == b'windows_generic_MSG':
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == blocked.WM_SETCURSOR and blocked.quiet_click(msg):
                return True, 1
        return False, 0

    def __init__(self, tab):
        super().__init__(tab, cover_size=COVER, flags=Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)     # the corners outside the curve
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self._home = QPoint()                       # the place it opens at
        self._drag_from = None                      # where a drag by hand started (no system move), else None
        self.setWindowTitle(T.WINDOW_TITLE)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 10)
        outer.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(self.cover)
        right = QVBoxLayout()
        right.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setSpacing(4)
        title_row.addWidget(self.title_label, 1)
        self.close_button = self._icon_button('close', T.CLOSE, self.close, size=14)
        self.close_button.setProperty('small', True)     # 24 px (look.display_sheet)
        self.close_button.setFixedSize(24, 24)
        title_row.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        right.addLayout(title_row)
        right.addWidget(self.artist_label)
        right.addStretch()
        controls = self.control_row(compact=False)
        controls.addSpacing(6)
        self.full_button = self._icon_button('open_window', T.FULL_WINDOW, self.show_full_window)
        controls.addWidget(self.full_button)
        right.addLayout(controls)
        top.addLayout(right, 1)
        outer.addLayout(top)

        seek = QHBoxLayout()
        seek.setSpacing(8)
        self.elapsed_label = label('0:00', 'time_small')
        self.elapsed_label.setMinimumWidth(48)
        self.elapsed_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.elapsed_label.setAccessibleName(T.TIME_PLAYED)
        self.seek_slider.sliderMoved.connect(lambda ms: self.elapsed_label.setText(logic.time_text(ms / 1000)))
        self.total_label = label('', 'time_small')
        self.total_label.setMinimumWidth(48)
        self.total_label.setAccessibleName(T.LENGTH)
        seek.addWidget(self.elapsed_label)
        seek.addWidget(self.seek_slider, 1)
        seek.addWidget(self.total_label)
        outer.addLayout(seek)

        add_shortcut(self, 'Space', tab.toggle_play, what=T.KEY_PLAY)
        add_shortcut(self, 'Left', lambda: tab.skip(-SKIP_SECONDS), what=T.KEY_BACK.format(seconds=SKIP_SECONDS))
        add_shortcut(self, 'Right', lambda: tab.skip(SKIP_SECONDS), what=T.KEY_FORWARD.format(seconds=SKIP_SECONDS))
        add_shortcut(self, 'Ctrl+Left', tab.previous, what=T.PREVIOUS)
        add_shortcut(self, 'Ctrl+Right', tab.next, what=T.NEXT)
        add_shortcut(self, 'Up', lambda: self.volume_slider.setValue(self.volume_slider.value() + VOLUME_STEP),
                     what=T.KEY_LOUDER)
        add_shortcut(self, 'Down', lambda: self.volume_slider.setValue(self.volume_slider.value() - VOLUME_STEP),
                     what=T.KEY_QUIETER)
        add_shortcut(self, 'Escape', self.close, what=T.CLOSE)
        add_shortcut(self, tab.MINI_KEYS, self.close, what=T.CLOSE)
        self.previous_button.setToolTip(self._tip(T.PREVIOUS, 'Ctrl+Left'))
        self.next_button.setToolTip(self._tip(T.NEXT, 'Ctrl+Right'))
        self.full_button.setToolTip(self._tip(T.FULL_WINDOW, tab.MINI_KEYS))
        self.close_button.setToolTip(self._tip(T.CLOSE, 'Escape'))

        self.setFixedWidth(WIDTH)
        self.sync()
        self._position(tab.seek_slider.value() / 1000)
        self.setFixedHeight(self.sizeHint().height())
        # Without this Qt gives the opening focus to Previous, whose keyboard ring shows before anyone touched the keys
        # (as in the main window); Tab still reaches every control.
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    # ----- the rounded panel, and moving it without a title bar (V7.65) -----
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.PALETTE['vfd_track']), 1))
        painter.setBrush(QColor(theme.PALETTE['vfd_glass']))
        corner = min(MOST_ROUND, 2 * theme.RADIUS)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), corner, corner)

    def mousePressEvent(self, event):
        """A press on an empty spot (the cover and the words count: they take no clicks) starts moving the window."""
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        self._settle()                          # a drag has the window from now on
        handle = self.windowHandle()
        if handle is not None and handle.startSystemMove():
            self._drag_from = None              # the system moves it (snapping and screen edges as usual)
        else:
            self._drag_from = event.globalPosition().toPoint() - self.pos()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_from)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_from = None
        super().mouseReleaseEvent(event)

    @staticmethod
    def _tip(text: str, keys: str) -> str:
        return text + '\n' + T.SHORTCUT.format(keys=shortcut_text(keys))

    # ----- following the page -----
    def sync(self):
        super().sync()
        track = self.tab.queue.current
        self.total_label.setText(logic.time_text(track.length) if track else '')
        if track is None:
            self.elapsed_label.setText('0:00')
        self.play_button.setToolTip(self._tip(self.play_button.accessibleName(), shortcut_text('Space')))

    def _position(self, seconds):
        super()._position(seconds)
        if not self.seek_slider.isSliderDown():
            self.elapsed_label.setText(logic.time_text(seconds) or '0:00')

    # ----- opening, closing, where it is -----
    def open(self):
        """Show it where it was last time (if that place is still on a screen), else near a corner of the screen. It fades in
        while it rises to its place (v.8.14.1)."""
        self.sync()
        if not self.isVisible():
            self._home = self._place()
            self.move(self._home)
            motion.popup_in(self, up=True, distance=RISE, duration=motion.NORMAL)
        self.show()
        self.raise_()
        self.activateWindow()
        if not self.focusWidget() or self.focusWidget() is self.previous_button:
            self.setFocus(Qt.FocusReason.OtherFocusReason)

    def _place(self) -> QPoint:
        size = self.frameGeometry().size() if self.isVisible() else self.sizeHint()
        saved = logic.options()['mini_pos']
        if saved is not None:
            point = QPoint(*saved)
            if on_a_screen(QRect(point, size)):
                return point
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return QPoint(MARGIN, MARGIN)
        room = screen.availableGeometry()
        return QPoint(room.right() - size.width() - MARGIN, room.bottom() - size.height() - MARGIN - 40)

    def _settle(self) -> bool:
        """End the opening movement here, fully seen. True if it was still on its way."""
        moving = motion.stop(self, 'popup')
        if moving:
            self.setWindowOpacity(1.0)
        return moving

    def show_full_window(self):
        self.tab.full_window_wanted.emit()
        self.close()

    def hideEvent(self, event):
        if not event.spontaneous():                 # closed, not the whole app hidden by the system
            place = self._home if self._settle() else self.pos()       # closed on its way up: where it was going
            logic.save_options(mini_pos=[place.x(), place.y()])
        super().hideEvent(event)


def on_a_screen(rect: QRect) -> bool:
    """True when most of ``rect`` (its title bar at least) is on one of the screens now attached: a remembered place
    on a monitor that was unplugged would open the window where nobody can see it."""
    grip = QRect(rect.topLeft(), QSize(rect.width(), 30))
    for screen in QGuiApplication.screens():
        shared = screen.availableGeometry().intersected(grip)
        if shared.width() * shared.height() >= grip.width() * grip.height() // 2:
            return True
    return False
