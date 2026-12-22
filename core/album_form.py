"""Pieces shared by the "album" popups (Download as album, Export for Apple Music / Spotify)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from . import texts
from .widgets import button, label

COVER_SIZE = 120
SQUARE_MAX = 1000     # px: the largest square cover a Spotify export writes (library.logic.COVER_MAX)


class CoverPicker(QFrame):
    """A card with a cover preview and Choose / Remove buttons. ``cover`` is the image's bytes, or None.

    ``square=True`` (Spotify export): the preview shows the centred square the export will crop to, and says so
    (``limit``: the largest side it writes, None for any; ``set_square`` changes both later). ``size``: the preview's
    height and width in pixels.
    A file that cannot be read or is not an image is refused with a message, and the preview keeps showing the cover
    that is still chosen (UX-19), so what you see is always what is used."""

    changed = Signal()

    def __init__(self, title: str, note: str, parent=None, *, square: bool = False,
                 limit: int | None = SQUARE_MAX, size: int = COVER_SIZE):
        super().__init__(parent)
        self.cover: bytes | None = None
        self.square, self.limit = square, limit
        self.setProperty('role', 'card')
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(14)
        self.preview = QLabel(texts.NO_COVER)
        self.preview.setAccessibleName(texts.NO_COVER_NAME.format(title=title))
        self.title = title
        self.size_shown = size
        self.preview.setFixedSize(size, size)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.preview)
        side = QVBoxLayout()
        side.addWidget(label(title, 'section'))
        self.note = label(note, 'dim', wrap=True)
        side.addWidget(self.note)
        buttons = QHBoxLayout()
        choose = button(texts.CHOOSE_COVER, self.choose_cover)
        choose.setAccessibleName(texts.CHOOSE_COVER_NAME.format(title=title))
        buttons.addWidget(choose)
        self.remove_button = button(texts.REMOVE_COVER, self.remove_cover, 'ghost')
        self.remove_button.setAccessibleName(texts.REMOVE_COVER_NAME.format(title=title))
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
        path, _ = QFileDialog.getOpenFileName(self, texts.CHOOSE_COVER_TITLE, '', texts.IMAGES_FILTER)
        if not path:
            return
        try:
            data = Path(path).read_bytes()
        except OSError as error:
            self._refuse(texts.COVER_UNREADABLE.format(name=Path(path).name, reason=error.strerror or error))
            return
        self.set_cover(data, Path(path).name)

    def set_cover(self, data: bytes, name: str | None = None) -> bool:
        """Show and keep an image. Returns False, keeping (and still showing) the previous cover, if it isn't one."""
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self._refuse(texts.COVER_NOT_AN_IMAGE_NAMED.format(name=name) if name is not None
                         else texts.COVER_NOT_AN_IMAGE)
            return False
        self.cover = bytes(data)
        self._show(pixmap)
        self.remove_button.setEnabled(True)
        self.changed.emit()
        return True

    def set_square(self, on: bool, limit: int | None = SQUARE_MAX):
        """Will the cover be cut to a square? The preview follows (v.8.10.0: the tick in the Apple Music window)."""
        self.square, self.limit = on, limit
        pixmap = QPixmap()
        if self.cover is not None and pixmap.loadFromData(self.cover):
            self._show(pixmap)

    def _show(self, pixmap: QPixmap):
        width, height = pixmap.width(), pixmap.height()
        shown, crop = pixmap, ''
        side = min(width, height)
        if self.square and width != height:
            shown = pixmap.copy((width - side) // 2, (height - side) // 2, side, side)
            crop = (texts.COVER_CROPPED.format(side=side, width=width, height=height)
                    + (texts.COVER_CROPPED_THEN.format(limit=self.limit) if self.limit and side > self.limit
                       else texts.COVER_CROPPED_END))
        elif self.square and self.limit and side > self.limit:
            crop = texts.COVER_MADE.format(limit=self.limit, width=width, height=height)
        self.preview.setPixmap(shown.scaled(self.size_shown, self.size_shown, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
        self.preview.setToolTip(f'{width}×{height}')
        self.preview.setAccessibleName(texts.COVER_CHOSEN_NAME.format(title=self.title, width=width, height=height)
                                       + (texts.COVER_CROPPED_NAME if crop else ''))
        self._say(crop, 'dim')

    def _refuse(self, why: str):
        """A choice that cannot be used: say so, and keep showing what is still chosen."""
        still = texts.COVER_PREVIOUS_KEPT if self.cover is not None else texts.COVER_NONE_SELECTED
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
        self.preview.setText(texts.NO_COVER)
        self.preview.setToolTip('')
        self.preview.setAccessibleName(texts.NO_COVER_NAME.format(title=self.title))
        self._say('', 'dim')
        self.remove_button.setEnabled(False)
        self.changed.emit()
