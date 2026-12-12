"""Now playing above Settings while the user works on another page."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QVBoxLayout

from core import motion
from core.widgets import button
from . import texts
from .compact import CompactPlayer


class SidebarPanel(CompactPlayer):
    def __init__(self, tab):
        super().__init__(tab, cover_size=42)
        self._on_player = False
        self._wanted = False
        self._progress = 0.0
        self.hide()
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(0, 0, 0, 12)
        self.outer.setSpacing(0)
        body = QFrame()
        body.setObjectName('NowPlayingDock')
        self.outer.addWidget(body)
        rows = QVBoxLayout(body)
        rows.setContentsMargins(4, 12, 4, 0)
        rows.setSpacing(6)

        self.open_button = button('', lambda: tab.ctx.bus.show_tool.emit('player'), 'ghost', texts.DOCK_OPEN_TIP)
        self.open_button.setObjectName('OpenPlayingSong')
        self.open_button.setAccessibleName(texts.DOCK_OPEN_NAME)
        info = QHBoxLayout(self.open_button)
        info.setContentsMargins(2, 2, 2, 2)
        info.setSpacing(10)
        self.cover_note = QLabel('♫', self.cover)
        self.cover_note.setProperty('role', 'dim')
        self.cover_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_note.setGeometry(self.cover.rect())
        info.addWidget(self.cover)
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(self.title_label)
        words.addWidget(self.artist_label)
        info.addLayout(words, 1)
        for widget in (self.cover, self.title_label, self.artist_label):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.open_button.setMinimumHeight(info.sizeHint().height())
        rows.addWidget(self.open_button)

        self.seek_slider.setObjectName('DockSeek')
        self.seek_slider.setFixedHeight(14)
        rows.addWidget(self.seek_slider)
        rows.addLayout(self.control_row(compact=True))
        self.sync()

    def set_on_player_page(self, on_player):
        self._on_player = on_player
        self._update_visibility()

    def sync(self):
        super().sync()
        self.cover_note.setVisible(not self.cover.has_image())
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
