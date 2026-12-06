"""Pieces shared by the "album" popups (Download as album, Export for Apple Music / Spotify)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from .widgets import button, label

COVER_SIZE = 120
SQUARE_MAX = 1000     # px: the largest square cover a Spotify export writes (library.logic.COVER_MAX)
IMAGE_FILTER = 'Images (*.jpg *.jpeg *.png *.webp *.bmp *.gif);;All files (*.*)'


class CoverPicker(QFrame):
    """A card with a cover preview and Choose / Remove buttons. ``cover`` is the image's bytes, or None.

    ``square=True`` (Spotify export): the preview shows the centred square the export will crop to, and says so.
    A file that cannot be read or is not an image is refused with a message, and the preview keeps showing the cover
    that is still chosen (UX-19), so what you see is always what is used."""

    changed = Signal()

    def __init__(self, title: str, note: str, parent=None, *, square: bool = False):
        super().__init__(parent)
        self.cover: bytes | None = None
        self.square = square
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
        # What happened to the last choice (refused file, or the square crop), in words, not only in the picture.
        self.message = label('', 'dim', wrap=True)
        self.message.setVisible(False)
        side.addWidget(self.message)
        side.addStretch()
        row.addLayout(side, 1)

    def choose_cover(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Choose the cover', '', IMAGE_FILTER)
        if not path:
            return
        try:
            data = Path(path).read_bytes()
        except OSError as error:
            self._refuse(f'Couldn’t read “{Path(path).name}” ({error.strerror or error}).')
            return
        self.set_cover(data, Path(path).name)

    def set_cover(self, data: bytes, name: str = 'that file') -> bool:
        """Show and keep an image. Returns False, keeping (and still showing) the previous cover, if it isn't one."""
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self._refuse(f'“{name}” is not an image this app can use.' if name != 'that file'
                         else 'That file is not an image this app can use.')
            return False
        self.cover = bytes(data)
        self._show(pixmap)
        self.remove_button.setEnabled(True)
        self.changed.emit()
        return True

    def _show(self, pixmap: QPixmap):
        width, height = pixmap.width(), pixmap.height()
        shown, crop = pixmap, ''
        side = min(width, height)
        if self.square and width != height:
            shown = pixmap.copy((width - side) // 2, (height - side) // 2, side, side)
            crop = (f'Cropped to the centred square ({side} × {side} of {width} × {height})'
                    + (f', then made {SQUARE_MAX} × {SQUARE_MAX}.' if side > SQUARE_MAX else '.'))
        elif self.square and side > SQUARE_MAX:
            crop = f'Made {SQUARE_MAX} × {SQUARE_MAX} (it is {width} × {height}).'
        self.preview.setPixmap(shown.scaled(COVER_SIZE, COVER_SIZE, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
        self.preview.setToolTip(f'{width}×{height}')
        self.preview.setAccessibleName(f'{self.title}: cover chosen, {width} by {height} pixels'
                                       + (', cropped to a square' if crop else ''))
        self._say(crop, 'dim')

    def _refuse(self, why: str):
        """A choice that cannot be used: say so, and keep showing what is still chosen."""
        still = 'The previous cover is still selected.' if self.cover is not None else 'No cover is selected.'
        self._say(f'{why} {still}', 'error')
        self.preview.setAccessibleName(f'{self.title}: {why} {still}')

    def _say(self, text: str, role: str):
        self.message.setText(text)
        self.message.setProperty('role', role)
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
        self.message.setVisible(bool(text))

    def remove_cover(self):
        self.cover = None
        self.preview.clear()
        self.preview.setText('No cover')
        self.preview.setToolTip('')
        self.preview.setAccessibleName(f'{self.title}: no cover chosen')
        self._say('', 'dim')
        self.remove_button.setEnabled(False)
        self.changed.emit()
