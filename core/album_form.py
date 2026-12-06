"""Pieces shared by the "album" popups (Download as album, Export for Apple Music / Spotify)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from .widgets import button, label

COVER_SIZE = 120
IMAGE_FILTER = 'Images (*.jpg *.jpeg *.png *.webp *.bmp *.gif);;All files (*.*)'


class CoverPicker(QFrame):
    """A card with a cover preview and Choose / Remove buttons. ``cover`` is the image's bytes, or None."""

    changed = Signal()

    def __init__(self, title: str, note: str, parent=None):
        super().__init__(parent)
        self.cover: bytes | None = None
        self.setProperty('role', 'card')
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(14)
        self.preview = QLabel('No cover')
        self.preview.setAccessibleName(f'{title}: no cover chosen')
        self.title = title
        self.preview.setFixedSize(COVER_SIZE, COVER_SIZE)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.preview)
        side = QVBoxLayout()
        side.addWidget(label(title, 'section'))
        self.note = label(note, 'dim', wrap=True)
        side.addWidget(self.note)
        buttons = QHBoxLayout()
        choose = button('Choose cover…', self.choose_cover)
        choose.setAccessibleName(f'Choose a cover image: {title}')
        buttons.addWidget(choose)
        self.remove_button = button('Remove', self.remove_cover, 'ghost')
        self.remove_button.setAccessibleName(f'Remove the chosen cover: {title}')
        self.remove_button.setEnabled(False)
        buttons.addWidget(self.remove_button)
        buttons.addStretch()
        side.addLayout(buttons)
        side.addStretch()
        row.addLayout(side, 1)

    def choose_cover(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Choose the cover', '', IMAGE_FILTER)
        if path:
            self.set_cover(Path(path).read_bytes())

    def set_cover(self, data: bytes) -> bool:
        """Show and keep an image. Returns False (keeping the previous cover) if it isn't one."""
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self.preview.setText('Not an image')
            self.preview.setAccessibleName(f'{self.title}: that file is not an image')
            return False
        self.cover = bytes(data)
        self.preview.setPixmap(pixmap.scaled(COVER_SIZE, COVER_SIZE, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation))
        self.preview.setToolTip(f'{pixmap.width()}×{pixmap.height()}')
        self.preview.setAccessibleName(f'{self.title}: cover chosen, {pixmap.width()} by {pixmap.height()} pixels')
        self.remove_button.setEnabled(True)
        self.changed.emit()
        return True

    def remove_cover(self):
        self.cover = None
        self.preview.clear()
        self.preview.setText('No cover')
        self.preview.setToolTip('')
        self.preview.setAccessibleName(f'{self.title}: no cover chosen')
        self.remove_button.setEnabled(False)
        self.changed.emit()
