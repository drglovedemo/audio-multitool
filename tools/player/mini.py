"""The mini player (V7.55): a small window that stays on top of other windows, with the song playing, Previous /
Play-Pause / Next, a seek bar, the volume and a way back to the full window.

It is only a second face of the Player page (``PlayerTab``): every control calls the page's own methods, and it
redraws itself from the page's ``shown`` and ``position_shown`` signals, so the two never disagree. It is built the
first time it is opened (nothing at start-up) and then kept, hidden, until the app closes.

It is a window of its own, without a parent, so it stays while the main window is minimised or hidden in the tray.
``Qt.Tool`` keeps it off the taskbar and the Dock; on a Mac a tool window would hide whenever another app is in front,
which ``WA_MacAlwaysShowToolWindow`` turns off. Where it was is remembered (the Player option ``mini_pos``).

V7.65 (owner's request): no title bar, rounded corners. The window is frameless and see-through; ``paintEvent`` draws
the rounded panel (``surface`` with a ``border`` line). Without a title bar it is moved by dragging any empty spot
(the system's own move, ``QWindow.startSystemMove``; by hand where the system has none) and closed with its own ×.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget

from core import icons, theme
from core.widgets import add_shortcut, button, label, shortcut_text

from . import logic
from . import mini_texts as T
from .nowplaying import CoverView, LinesLabel

WIDTH = 380                         # px; the height follows from the contents (about 120)
COVER = 72
MARGIN = 24                         # px from the screen's corner the first time
VOLUME_STEP = 5                     # Up / Down
SKIP_SECONDS = 5                    # Left / Right, as on the Player page
RADIUS = 10                         # px: the rounded corners (V7.65)


class MiniPlayer(QWidget):
    def __init__(self, tab):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)     # the corners outside the curve
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self._drag_from = None                      # where a drag by hand started (no system move), else None
        self.setWindowTitle(T.WINDOW_TITLE)
        self.tab = tab
        self._cover_key = None                      # which picture the cover shows (QImage.cacheKey)
        from .ui import SeekSlider, icon             # the page's module is loaded already (it opens this window)
        self._icon = icon

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 10)
        outer.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(12)
        self.cover = CoverView(T.COVER)
        self.cover.setFixedSize(COVER, COVER)
        top.addWidget(self.cover)
        right = QVBoxLayout()
        right.setSpacing(2)
        self.title_label = LinesLabel('strong', 1, T.SONG, Qt.AlignmentFlag.AlignLeft)
        self.artist_label = LinesLabel('dim', 1, T.ARTIST, Qt.AlignmentFlag.AlignLeft)
        title_row = QHBoxLayout()
        title_row.setSpacing(4)
        title_row.addWidget(self.title_label, 1)
        self.close_button = self._icon_button('close', T.CLOSE, self.close, size=14)
        self.close_button.setFixedSize(24, 24)
        title_row.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        right.addLayout(title_row)
        right.addWidget(self.artist_label)
        right.addStretch()
        controls = QHBoxLayout()
        controls.setSpacing(2)
        self.previous_button = self._icon_button('previous', T.PREVIOUS, tab.previous)
        self.play_button = button('', tab.toggle_play, 'primary')
        self.play_button.setFixedWidth(44)
        self.play_button.setIconSize(QSize(18, 18))
        self.next_button = self._icon_button('next', T.NEXT, tab.next)
        for widget in (self.previous_button, self.play_button, self.next_button):
            controls.addWidget(widget)
        controls.addStretch()
        speaker = QLabel()
        speaker.setPixmap(icons.line_icon('speaker', theme.DIM, 16))
        controls.addWidget(speaker)
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setFixedWidth(80)
        self.volume_slider.setAccessibleName(T.VOLUME)
        self.volume_slider.setToolTip(T.VOLUME)
        self.volume_slider.setValue(tab.volume_slider.value())
        self.volume_slider.valueChanged.connect(tab.volume_slider.setValue)    # the page saves it and tells the sound
        controls.addWidget(self.volume_slider)
        controls.addSpacing(6)
        self.full_button = self._icon_button('open_window', T.FULL_WINDOW, self.show_full_window)
        controls.addWidget(self.full_button)
        right.addLayout(controls)
        top.addLayout(right, 1)
        outer.addLayout(top)

        seek = QHBoxLayout()
        seek.setSpacing(8)
        self.elapsed_label = label('0:00', 'dim')
        self.elapsed_label.setMinimumWidth(40)
        self.elapsed_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.elapsed_label.setAccessibleName(T.TIME_PLAYED)
        self.seek_slider = SeekSlider()
        self.seek_slider.setAccessibleName(T.POSITION)
        self.seek_slider.sliderMoved.connect(lambda ms: self.elapsed_label.setText(logic.time_text(ms / 1000)))
        self.seek_slider.sought.connect(lambda ms: tab.seek(ms / 1000))
        self.total_label = label('', 'dim')
        self.total_label.setMinimumWidth(40)
        self.total_label.setAccessibleName(T.LENGTH)
        seek.addWidget(self.elapsed_label)
        seek.addWidget(self.seek_slider, 1)
        seek.addWidget(self.total_label)
        outer.addLayout(seek)

        add_shortcut(self, 'Space', tab.toggle_play)
        add_shortcut(self, 'Left', lambda: tab.skip(-SKIP_SECONDS))
        add_shortcut(self, 'Right', lambda: tab.skip(SKIP_SECONDS))
        add_shortcut(self, 'Ctrl+Left', tab.previous)
        add_shortcut(self, 'Ctrl+Right', tab.next)
        add_shortcut(self, 'Up', lambda: self.volume_slider.setValue(self.volume_slider.value() + VOLUME_STEP))
        add_shortcut(self, 'Down', lambda: self.volume_slider.setValue(self.volume_slider.value() - VOLUME_STEP))
        add_shortcut(self, 'Escape', self.close)
        add_shortcut(self, tab.MINI_KEYS, self.close)
        self.previous_button.setToolTip(self._tip(T.PREVIOUS, 'Ctrl+Left'))
        self.next_button.setToolTip(self._tip(T.NEXT, 'Ctrl+Right'))
        self.full_button.setToolTip(self._tip(T.FULL_WINDOW, tab.MINI_KEYS))
        self.close_button.setToolTip(self._tip(T.CLOSE, 'Escape'))

        tab.shown.connect(self.sync)
        tab.position_shown.connect(self._position)
        tab.volume_slider.valueChanged.connect(self._volume)
        self.setFixedWidth(WIDTH)
        self.sync()
        self.setFixedHeight(self.sizeHint().height())
        # Without this Qt gives the opening focus to Previous, whose keyboard ring shows before anyone touched the keys
        # (as in the main window); Tab still reaches every control.
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    # ----- small builders -----
    def _icon_button(self, name, text, slot, size=18):
        widget = button('', slot, 'icon', text)
        widget.setAccessibleName(text)
        widget.setIconSize(QSize(size, size))
        widget.setIcon(self._icon(name, theme.DIM, size))
        return widget

    # ----- the rounded panel, and moving it without a title bar (V7.65) -----
    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.PALETTE['border']), 1))
        painter.setBrush(QColor(theme.PALETTE['surface']))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), RADIUS, RADIUS)

    def mousePressEvent(self, event):
        """A press on an empty spot (the cover and the words count: they take no clicks) starts moving the window."""
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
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
        """Show what the Player page shows now: the song, its cover, Play or Pause, and which buttons work."""
        tab = self.tab
        track = tab.queue.current
        playing = tab.state in ('playing', 'connecting')
        if track is None:
            self.title_label.set_full_text(T.NOTHING)
            self.artist_label.set_full_text('')
            self.total_label.setText('')
            self.seek_slider.setRange(0, 0)
            self.elapsed_label.setText('0:00')
        else:
            self.title_label.set_full_text(track.title)
            self.artist_label.set_full_text(track.artist or track.album or '')
            self.total_label.setText(logic.time_text(track.length))
            self.seek_slider.setRange(0, int((track.length or 0) * 1000))
        image = tab.cover_image if track is not None else None
        key = image.cacheKey() if image is not None and not image.isNull() else None
        if key != self._cover_key:
            self._cover_key = key
            self.cover.set_image(image, animate=self.isVisible())
        has_songs = bool(len(tab.queue))
        for widget in (self.previous_button, self.play_button, self.next_button):
            widget.setEnabled(has_songs)
        self.seek_slider.setEnabled(track is not None and self.seek_slider.maximum() > 0)
        name = T.PAUSE if playing else T.PLAY
        self.play_button.setIcon(self._icon('pause' if playing else 'play', theme.PALETTE['on_primary'], 18))
        self.play_button.setAccessibleName(name)
        self.play_button.setToolTip(self._tip(name, 'Space'))

    def _position(self, seconds: float):
        if not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(int(seconds * 1000))
            self.elapsed_label.setText(logic.time_text(seconds) or '0:00')

    def _volume(self, value: int):
        if self.volume_slider.value() != value:
            self.volume_slider.blockSignals(True)       # coming from the page: no need to send it back
            self.volume_slider.setValue(value)
            self.volume_slider.blockSignals(False)

    # ----- opening, closing, where it is -----
    def open(self):
        """Show it where it was last time (if that place is still on a screen), else near a corner of the screen."""
        self.sync()
        self.move(self._place())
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

    def show_full_window(self):
        self.tab.full_window_wanted.emit()
        self.close()

    def hideEvent(self, event):
        if not event.spontaneous():                 # closed, not the whole app hidden by the system
            logic.save_options(mini_pos=[self.x(), self.y()])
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
