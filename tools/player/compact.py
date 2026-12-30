"""Transport, metadata and volume shared by the Player's compact views (the sidebar panel and the mini player). Both
wear the dark display look since v.8.5.0 (``look.display_sheet``): phosphor icons and words on dark glass."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QStyle, QStyleOptionSlider, QToolTip, QWidget

from core import icons, theme
from core.widgets import button
from . import logic, look, mini_texts as T, texts
from .nowplaying import CoverView, LinesLabel

SKIP_SECONDS = 5
PAGE_SECONDS = 30
KEY_WIDTH, KEY_HEIGHT = 32, 28     # px: the display's transport keys (tile: .vkey)
VOLUME_COMPACT, VOLUME_WIDE = 40, 80    # px: the volume line in the sidebar panel and in the mini player


def icon(name: str, colour: str = theme.TEXT, size: int = 20, disabled: str | None = None) -> QIcon:
    """A transport icon (Lucide, core.icons), in one colour; ``disabled`` (default: the palette's grey) when disabled."""
    result = QIcon()
    result.addPixmap(icons.line_icon(name, colour, size), QIcon.Mode.Normal)
    result.addPixmap(icons.line_icon(name, disabled or theme.PALETTE['faint'], size), QIcon.Mode.Disabled)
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


class VolumeSlider(QSlider):
    """The volume line: a click anywhere on it sets the volume right there (a plain slider only steps toward the click),
    dragging follows the pointer, and the whole 28 px strip around the thin line takes clicks, not just the line."""
    HEIGHT = KEY_HEIGHT

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setFixedHeight(self.HEIGHT)

    def _value_at(self, x: float) -> int:
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle,
                                             self).width()
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x - handle / 2),
                                              max(1, self.width() - handle))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown():
            self.setSliderDown(False)
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class CompactPlayer(QWidget):
    """The Player owns playback and settings. Each view lays out the same controls."""

    def __init__(self, tab, *, cover_size, flags=Qt.WindowType.Widget):
        super().__init__(None, flags)
        self.tab = tab
        self._cover_key = None
        self._length = ''                   # the song's length as text (see _show_time)
        self.setStyleSheet(look.display_sheet())
        self.cover = CoverView(T.COVER, look.display_colours)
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
        for widget in (self.previous_button, self.play_button, self.next_button):
            widget.setFixedHeight(KEY_HEIGHT)
        self.volume_slider = VolumeSlider()
        self.volume_slider.setProperty('role', 'volume')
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
        """Previous, Play/Pause, Next, then the volume on the right (as in the tile's sidebar panel: 32 × 28 keys)."""
        layout = QHBoxLayout()
        layout.setSpacing(4 if compact else 6)
        for widget in (self.previous_button, self.play_button, self.next_button):
            widget.setFixedWidth(KEY_WIDTH)
            layout.addWidget(widget)
        layout.addStretch()
        self.volume_slider.setFixedWidth(VOLUME_COMPACT if compact else VOLUME_WIDE)
        self.speaker = QLabel()
        self._show_speaker()
        self.tab.silence_shown.connect(self._show_speaker)
        layout.addWidget(self.speaker)
        layout.addSpacing(2)
        layout.addWidget(self.volume_slider)
        return layout

    def _show_speaker(self):
        """The speaker beside the volume, crossed out while the Player is muted or at 0 (v.8.10.0)."""
        name = 'speaker_off' if self.tab.silent else 'speaker'
        self.speaker.setPixmap(icons.line_icon(name, theme.PALETTE['vfd_dim'], 14))

    @staticmethod
    def _icon_button(name, text, slot, size=18):
        widget = button('', slot, 'icon', text)
        widget.setAccessibleName(text)
        widget.setIconSize(QSize(size, size))
        widget.setProperty('icon_name', name)
        widget.setProperty('icon_size', size)
        widget.setIcon(icon(name, look.ink(True), size, look.ink_off(True)))
        return widget

    def retheme(self):
        """A theme switch: the display sheet, the speaker and the keys' icons are made again."""
        self.setStyleSheet(look.display_sheet())
        self._show_speaker()
        for widget in self.findChildren(QPushButton):
            name = widget.property('icon_name')
            if name:
                size = widget.property('icon_size') or 18
                widget.setIcon(icon(name, look.ink(True), size, look.ink_off(True)))
        self.sync()

    def sync(self):
        tab = self.tab
        track = tab.queue.current
        playing = tab.is_playing
        self.title_label.set_full_text(track.title if track else T.NOTHING)
        self.artist_label.set_full_text((track.artist or track.album or '') if track else '')
        length = track.length if track else 0
        self.seek_slider.setRange(0, int((length or 0) * 1000))
        image = tab.cover_image if track else None
        key = image.cacheKey() if image is not None and not image.isNull() else None
        if key != self._cover_key and not (track and tab.cover_coming):     # (being read: the old one stays till it is here)
            self._cover_key = key
            self.cover.set_image(image, animate=self.isVisible())
        for widget in (self.previous_button, self.play_button, self.next_button):
            widget.setEnabled(bool(len(tab.queue)))
        self.seek_slider.setEnabled(self.seek_slider.maximum() > 0)
        name = T.PAUSE if playing else T.PLAY
        self.play_button.setIcon(icon('pause' if playing else 'play', look.ink(True), 18, look.ink_off(True)))
        self.play_button.setAccessibleName(name)
        self.play_button.setToolTip(name)
        self._length = logic.time_text(length) if track else ''
        if not self.seek_slider.isSliderDown():
            self._show_time(self.seek_slider.value() / 1000 if track else 0.0)

    def _position(self, seconds):
        if not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(int(seconds * 1000))
            self._show_time(seconds)

    def _show_time(self, seconds):
        """A view that shows the time as words draws it here (``_length``: the song's length as text, or '')."""
