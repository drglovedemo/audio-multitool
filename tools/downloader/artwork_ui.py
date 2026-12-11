"""The small "SoundCloud artwork" window (redesign step 5): it opens from Download → More options → Get SoundCloud
artwork…. The work itself stays in the Download page (its list, job and summary); this window only takes the link."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QVBoxLayout

from core.widgets import button, label


class ArtworkDialog(QDialog):
    """``start()`` starts the artwork job and returns True (the window then closes); when it returns False the page's
    reason (``reason()``, e.g. "Artwork only works with SoundCloud links.") shows under the link box."""

    def __init__(self, parent, start, open_artwork_folder, reason):
        super().__init__(parent)
        self._start, self._reason = start, reason
        self.setWindowTitle('SoundCloud artwork')
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        self.urls = QLineEdit()
        self.urls.setAccessibleName('SoundCloud artwork link')
        self.urls.setPlaceholderText('Track, set or profile link')
        layout.addWidget(self.urls)
        layout.addWidget(label('Saves only the full-size cover art (no audio) into the “Artwork” folder. For a set, '
                               'every track’s artwork is saved; identical covers are saved once.', 'dim', wrap=True))
        self.note = label('', 'error', wrap=True)
        self.note.setVisible(False)
        layout.addWidget(self.note)
        row = QHBoxLayout()
        row.setSpacing(10)
        folder = button('Open folder', open_artwork_folder, 'ghost', 'Open the “Artwork” folder.')
        folder.setAutoDefault(False)
        row.addWidget(folder)
        row.addStretch()
        self.get_button = button('Get artwork', self.get, 'primary')
        self.get_button.setDefault(True)                # Enter in the link box presses it
        row.addWidget(self.get_button)
        layout.addLayout(row)

    def get(self):
        if not self.get_button.isEnabled():
            return
        if self._start():
            self.note.setVisible(False)
            self.accept()
            return
        self.note.setText(self._reason())
        self.note.setVisible(bool(self.note.text()))
