"""Now playing above Settings while the user works on another page.

One of the app's two dark display strips (v.8.5.0, DESIGN.md; look in ``look.display_sheet``): dark glass, the small
cover with the title and artist, the time ("1:12 / 3:05") in the dot-matrix font, a thin phosphor progress line (it
seeks), then Previous / Play-Pause / Next and the volume.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QVBoxLayout

from core import motion
from core.widgets import button
from . import logic, mini_texts, texts
from .compact import CompactPlayer

COVER = 40                      # px (tile: .np-cover)
COVER_NARROW = 32               # px: in the narrow side menu


class SidebarPanel(CompactPlayer):
    def __init__(self, tab):
        super().__init__(tab, cover_size=COVER)
        self._on_player = False
        self._wanted = False
        self._progress = 0.0
        self.narrow = False
        self.hide()
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 12)
        self.outer.setSpacing(0)
        body = QFrame()
        body.setObjectName('NowPlayingDock')
        self.outer.addWidget(body)
        self.rows = rows = QVBoxLayout(body)
        rows.setContentsMargins(8, 10, 8, 8)
        rows.setSpacing(0)

        self.open_button = button('', lambda: tab.ctx.bus.show_tool.emit('player'), 'ghost', texts.DOCK_OPEN_TIP)
        self.open_button.setObjectName('OpenPlayingSong')
        self.open_button.setAccessibleName(texts.DOCK_OPEN_NAME)
        self.info = info = QHBoxLayout(self.open_button)
        info.setContentsMargins(2, 2, 2, 2)
        info.setSpacing(8)
        info.addWidget(self.cover)
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addStretch()
        words.addWidget(self.title_label)
        words.addWidget(self.artist_label)
        words.addStretch()
        info.addLayout(words, 1)
        for widget in (self.cover, self.title_label, self.artist_label):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._full_height = info.sizeHint().height()
        self.open_button.setMinimumHeight(self._full_height)
        rows.addWidget(self.open_button)

        rows.addSpacing(6)
        self.time_label = QLabel()                 # "1:12 / 3:05" in the display's dot-matrix font
        self.time_label.setProperty('role', 'time')
        self.time_label.setAccessibleName(mini_texts.TIME_PLAYED)
        self.time_label.setContentsMargins(2, 0, 0, 0)
        rows.addWidget(self.time_label)
        rows.addSpacing(2)
        self.seek_slider.setObjectName('DockSeek')
        self.seek_slider.setFixedHeight(12)
        rows.addWidget(self.seek_slider)
        rows.addSpacing(4)
        rows.addLayout(self.control_row(compact=True))
        self.sync()

    def set_narrow(self, narrow: bool):
        """Only the cover (a click opens the Player, its tooltip says the song) and Play: the side menu shows only icons."""
        self.narrow = narrow
        size, edge = (COVER_NARROW, 3) if narrow else (COVER, 8)
        self.cover.setFixedSize(size, size)
        self.info.setContentsMargins(*((0, 0, 0, 0) if narrow else (2, 2, 2, 2)))
        self.rows.setContentsMargins(edge, edge if narrow else 10, edge, edge)
        self.open_button.setMinimumHeight(size if narrow else self._full_height)
        for part in (self.title_label, self.artist_label, self.time_label, self.seek_slider, self.previous_button, self.next_button,
                     self.speaker, self.volume_slider):
            part.setVisible(not narrow)
        self.sync()

    def _show_time(self, seconds):
        played = logic.time_text(seconds) or '0:00'
        self.time_label.setText(f'{played} / {self._length}' if self._length else played)

    def set_on_player_page(self, on_player):
        self._on_player = on_player
        self._update_visibility()

    def sync(self):
        super().sync()
        song = self.tab.queue.current
        name = ' · '.join(part for part in (song.title, song.artist) if part) if self.narrow and song else ''
        self.open_button.setToolTip('\n'.join(part for part in (name, texts.DOCK_OPEN_TIP) if part))
        self._update_visibility()

    def _update_visibility(self):
        wanted = (not self._on_player and self.tab.queue.current is not None
                  and self.tab.state in ('playing', 'connecting', 'paused'))
        if self._wanted == wanted:
            return
        self._wanted = wanted
        self.setEnabled(wanted)
        if wanted:
            self.show()
        effect = self.graphicsEffect()
        if motion.enabled() and effect is None:
            effect = QGraphicsOpacityEffect(self)
            effect.setOpacity(self._progress)
            self.setGraphicsEffect(effect)

        def frame(progress):
            self._progress = progress
            offset = round(12 * (1 - progress))
            self.outer.setContentsMargins(0, offset, 0, 12 - offset)
            if effect:
                effect.setOpacity(progress)

        def finish():
            self.setVisible(wanted)
            self.setGraphicsEffect(None)

        motion.tween(self, 'dock', self._progress, float(wanted), frame, done=finish)
