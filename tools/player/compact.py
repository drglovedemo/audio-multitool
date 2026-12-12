"""Transport, metadata and volume shared by the Player's compact views."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QStyle, QToolTip, QWidget

from core import icons, theme
from core.widgets import button
from . import logic, mini_texts as T, texts
from .nowplaying import CoverView, LinesLabel

SKIP_SECONDS = 5
PAGE_SECONDS = 30


def icon(name: str, colour: str = theme.TEXT, size: int = 20) -> QIcon:
    """A transport icon drawn in code (core.icons), in one colour; greyed when disabled."""
    result = QIcon()
    result.addPixmap(icons.line_icon(name, colour, size), QIcon.Mode.Normal)
    result.addPixmap(icons.line_icon(name, theme.PALETTE['faint'], size), QIcon.Mode.Disabled)
    return result


class SeekSlider(QSlider):
    """A seek bar: a click jumps there, dragging moves, and hovering shows the time you would jump to.
    Positions are milliseconds. ``sought(ms)`` is emitted when the mouse is let go, or after a key: Left/Right
    (and Down/Up) move 5 seconds, Page Down/Page Up 30 seconds, Home goes to the start. A screen reader is told
    the time ("1:05 of 3:40") instead of the raw milliseconds."""
    sought = Signal(int)

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)    # the Tab key only: a mouse click leaves no outline behind
        self.setSingleStep(SKIP_SECONDS * 1000)
        self.setPageStep(PAGE_SECONDS * 1000)
        self._spoken = ''
        self.valueChanged.connect(self._describe)
        self.rangeChanged.connect(self._describe)
        self.setRange(0, 0)

    def _describe(self, *_):
        text = (texts.POSITION_OF.format(played=logic.time_text(self.value() / 1000),
                                         length=logic.time_text(self.maximum() / 1000))
                if self.maximum() > 0 else '')
        if text != self._spoken:                    # changes once a second, not with every little movement
            self._spoken = text
            self.setAccessibleDescription(text)

    def keyPressEvent(self, event):
        key = event.key()
        moves = {Qt.Key.Key_Left: -SKIP_SECONDS, Qt.Key.Key_Down: -SKIP_SECONDS, Qt.Key.Key_Right: SKIP_SECONDS,
                 Qt.Key.Key_Up: SKIP_SECONDS, Qt.Key.Key_PageDown: -PAGE_SECONDS, Qt.Key.Key_PageUp: PAGE_SECONDS}
        if self.maximum() <= 0 or not (key in moves or key == Qt.Key.Key_Home):
            event.ignore()                          # End is left out on purpose: it would jump past the last second
            return
        at = 0 if key == Qt.Key.Key_Home else min(max(self.value() + moves[key] * 1000, 0), self.maximum())
        self.setValue(at)
        self.sought.emit(at)
        event.accept()

    def _value_at(self, x: float) -> int:
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x), max(1, self.width()))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.maximum() > 0:
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()

    def mouseMoveEvent(self, event):
        if self.maximum() <= 0:
            return
        at = self._value_at(event.position().x())
        if self.isSliderDown():
            self.setSliderPosition(at)
        QToolTip.showText(event.globalPosition().toPoint(), logic.time_text(at / 1000), self)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown():
            self.setSliderDown(False)
            self.sought.emit(self.sliderPosition())
            event.accept()


class CompactPlayer(QWidget):
    """The Player owns playback and settings. Each view lays out the same controls."""

    def __init__(self, tab, *, cover_size, flags=Qt.WindowType.Widget):
        super().__init__(None, flags)
        self.tab = tab
        self._cover_key = None
        self.cover = CoverView(T.COVER)
        self.cover.setFixedSize(cover_size, cover_size)
        self.title_label = LinesLabel('strong', 1, T.SONG, Qt.AlignmentFlag.AlignLeft)
        self.artist_label = LinesLabel('dim', 1, T.ARTIST, Qt.AlignmentFlag.AlignLeft)
        self.seek_slider = SeekSlider()
        self.seek_slider.setAccessibleName(T.POSITION)
        self.seek_slider.sought.connect(lambda ms: tab.seek(ms / 1000))
        self.previous_button = self._icon_button('previous', T.PREVIOUS, tab.previous)
        self.play_button = button('', tab.toggle_play, 'primary')
        self.play_button.setIconSize(QSize(18, 18))
        self.next_button = self._icon_button('next', T.NEXT, tab.next)
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setAccessibleName(T.VOLUME)
        self.volume_slider.setToolTip(T.VOLUME)
        self.volume_slider.setValue(tab.volume_slider.value())
        # QSlider emits only when its value changes, so these connections cannot loop.
        self.volume_slider.valueChanged.connect(tab.volume_slider.setValue)
        tab.volume_slider.valueChanged.connect(self.volume_slider.setValue)
        tab.shown.connect(self.sync)
        tab.position_shown.connect(self._position)

    def control_row(self, *, compact):
        layout = QHBoxLayout()
        layout.setSpacing(2)
        self.play_button.setFixedWidth(34 if compact else 44)
        for widget in (self.previous_button, self.play_button, self.next_button):
            layout.addWidget(widget)
        if compact:
            self.previous_button.setFixedWidth(28)
            self.next_button.setFixedWidth(28)
            layout.addSpacing(4)
        else:
            layout.addStretch()
            self.volume_slider.setFixedWidth(80)
        speaker = QLabel()
        speaker.setPixmap(icons.line_icon('speaker', theme.DIM, 16))
        layout.addWidget(speaker)
        layout.addWidget(self.volume_slider)
        return layout

    @staticmethod
    def _icon_button(name, text, slot, size=18):
        widget = button('', slot, 'icon', text)
        widget.setAccessibleName(text)
        widget.setIconSize(QSize(size, size))
        widget.setIcon(icon(name, theme.DIM, size))
        return widget

    def sync(self):
        tab = self.tab
        track = tab.queue.current
        playing = tab.state in ('playing', 'connecting')
        self.title_label.set_full_text(track.title if track else T.NOTHING)
        self.artist_label.set_full_text((track.artist or track.album or '') if track else '')
        length = track.length if track else 0
        self.seek_slider.setRange(0, int((length or 0) * 1000))
        image = tab.cover_image if track else None
        key = image.cacheKey() if image is not None and not image.isNull() else None
        if key != self._cover_key:
            self._cover_key = key
            self.cover.set_image(image, animate=self.isVisible())
        for widget in (self.previous_button, self.play_button, self.next_button):
            widget.setEnabled(bool(len(tab.queue)))
        self.seek_slider.setEnabled(self.seek_slider.maximum() > 0)
        name = T.PAUSE if playing else T.PLAY
        self.play_button.setIcon(icon('pause' if playing else 'play', theme.PALETTE['on_primary'], 18))
        self.play_button.setAccessibleName(name)
        self.play_button.setToolTip(name)

    def _position(self, seconds):
        if not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(int(seconds * 1000))
