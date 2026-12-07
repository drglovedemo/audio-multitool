"""The Export for Apple Music / Spotify window: folder (album) name, cover, Mark as Explicit, and which tracks."""
from __future__ import annotations

import threading
from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from core import safety
from core.album_form import CoverPicker
from core.toolkit import Context
from core.widgets import button, label

from . import logic

FORMATS = {
    'apple': 'AAC 256 kbps .m4a (AAC files are copied without re-encoding)',
    'spotify': 'MP3 320 kbps, ID3v2.3 tags, one square cover (MP3 files are copied without re-encoding)',
}
COVER_NOTES = {
    'apple': 'Embedded in every exported song. Without one, each song keeps its own cover.',
    'spotify': 'Embedded in every exported song, cropped to a centred square of at most 1000 px. '
               'Without one, each song keeps its own cover.',
}
EXPLICIT_TIPS = {
    'apple': 'Unticked: each song keeps its own Explicit setting. Apple Music shows the E badge.',
    'spotify': 'Unticked: each song keeps its own Explicit setting. The tag is written for other players, but '
               'Spotify never shows an E badge for local files.',
}


@dataclass
class ExportChoice:
    name: str
    tracks: list
    cover: bytes | None
    explicit: bool


def track_text(track: logic.Track) -> str:
    title = (track.current.get('title') or '').strip() or track.path.stem
    artist = (track.current.get('artist') or '').strip()
    return title + (f' — {artist}' if artist else '')


class _FactsRelay(QObject):
    ready = Signal(object)          # {id(track): ExportFacts}, read on a helper thread


class ExportDialog(QDialog):
    def __init__(self, parent, ctx: Context, target: logic.ExportTarget, tracks: list, *, explicit: bool = False):
        super().__init__(parent)
        self.ctx = ctx
        self.target = target
        self.facts: dict[int, logic.ExportFacts] | None = None      # filled in the background (UX-14)
        self.setWindowTitle(f'Export for {target.name}')
        self.resize(680, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        name_label = label('Album or folder name', 'section')
        layout.addWidget(name_label)
        self.name = QLineEdit(logic.default_export_name(tracks))
        name_label.setBuddy(self.name)
        self.name.setAccessibleName('Album or folder name')
        self.name.setPlaceholderText('Name of the new folder for this export')
        self.name.textChanged.connect(lambda _text: self._update())
        layout.addWidget(self.name)
        self.where = label('', 'dim', wrap=True)
        layout.addWidget(self.where)
        self.album_note = label('', 'dim', wrap=True)
        layout.addWidget(self.album_note)

        heading = QHBoxLayout()
        tracks_label = label('Tracks', 'section')
        heading.addWidget(tracks_label)
        self.status = label('', 'dim')
        heading.addWidget(self.status, 1)
        select_all = button('Select all', lambda: self._check_all(True), 'ghost')
        select_all.setAccessibleName('Select all tracks to export')
        select_none = button('Select none', lambda: self._check_all(False), 'ghost')
        select_none.setAccessibleName('Select no tracks to export')
        heading.addWidget(select_all)
        heading.addWidget(select_none)
        layout.addLayout(heading)
        self.tracks = QListWidget()
        tracks_label.setBuddy(self.tracks)
        self.tracks.setAccessibleName('Tracks to export')
        self.tracks.setStyleSheet('QListWidget::item { padding: 4px 8px; }')
        self.tracks.setToolTip('Ticked tracks are exported, in this order (change the order in the list behind).')
        for track in tracks:
            item = QListWidgetItem(track_text(track))
            item.setData(Qt.ItemDataRole.UserRole, track)
            item.setToolTip(str(track.path))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.tracks.addItem(item)
        self.tracks.itemChanged.connect(lambda _item: self._update())
        layout.addWidget(self.tracks, 1)

        self.cover_picker = CoverPicker('Cover (optional)', COVER_NOTES[target.key], square=target.key == 'spotify')
        layout.addWidget(self.cover_picker)

        self.explicit = QCheckBox('Mark as Explicit')
        self.explicit.setChecked(explicit)
        self.explicit.setToolTip(EXPLICIT_TIPS[target.key])
        layout.addWidget(self.explicit)
        layout.addWidget(label(EXPLICIT_TIPS[target.key], 'dim', wrap=True))

        # Before anything is written: which files keep their audio as it is, and which tags are not carried over.
        self.preview = label('Checking the files…', 'dim', wrap=True)
        self.preview.setAccessibleName('What the export will do')
        layout.addWidget(self.preview)
        self.save_note = label('', 'warning', wrap=True)     # unsaved edits of ticked tracks are saved first
        self.save_note.setVisible(False)
        layout.addWidget(self.save_note)

        bottom = QHBoxLayout()
        bottom.addWidget(label(f'Format: {FORMATS[target.key]}', 'dim', wrap=True), 1)
        bottom.addWidget(button('Cancel', self.reject, 'ghost'))
        self.ok_button = button(f'Export for {target.name}', self.accept, 'primary')
        self.ok_button.setDefault(True)
        bottom.addWidget(self.ok_button)
        layout.addLayout(bottom)
        self._update()
        self._relay = _FactsRelay()
        self._relay.ready.connect(self._facts_ready)
        snapshots = [(id(t), t.snapshot()) for t in tracks]

        def read():                                 # ffprobe and tag reads: never on the window's thread
            facts = {key: logic.export_facts(copy) for key, copy in snapshots}
            try:
                self._relay.ready.emit(facts)
            except RuntimeError:                    # the window was closed meanwhile
                pass
        threading.Thread(target=read, name='export preview', daemon=True).start()

    def _facts_ready(self, facts):
        self.facts = facts
        self._update()

    def _items(self) -> list[QListWidgetItem]:
        return [self.tracks.item(row) for row in range(self.tracks.count())]

    def selected_tracks(self) -> list:
        return [item.data(Qt.ItemDataRole.UserRole) for item in self._items()
                if item.checkState() == Qt.CheckState.Checked]

    def _check_all(self, checked: bool):
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for item in self._items():
            item.setCheckState(state)

    def _update(self):
        chosen = self.selected_tracks()
        self.status.setText(f'{len(chosen)} of {self.tracks.count()} track(s) selected')
        name = self.name.text().strip()
        guard = self.ctx.guard()
        parent = guard.root / self.target.subfolder
        if name:
            free = guard.free_name(parent, name)
            text = f'Saved in a new folder: {parent / free}'
            if free != safety.safe_filename(name, 'Untitled'):
                text += f'  (“{name}” already exists, so a new folder is made next to it)'
            self.where.setText(text)
        else:
            self.where.setText(f'Every export gets its own new folder in {parent}')
        blank = sum(not (t.current.get('album') or '').strip() for t in chosen)
        self.album_note.setText(f'{blank} song(s) have no Album tag: they get this name as their album.'
                                if blank and name else '')
        self.album_note.setVisible(bool(blank and name))
        if self.facts is not None:
            text = logic.export_preview(self.target, [self.facts[id(t)] for t in chosen if id(t) in self.facts])
            self.preview.setText(text)
            self.preview.setVisible(bool(text))
        unsaved = sum(t.changed for t in chosen)
        self.save_note.setText(f'{unsaved} ticked track(s) have unsaved edits. They are saved (into “{safety.TAGGED}”, '
                               'or the app’s own copy) when you export; unticked tracks are not saved. Cancel saves '
                               'nothing.' if unsaved else '')
        self.save_note.setVisible(bool(unsaved))
        self.ok_button.setText('Save edits and export' if unsaved else f'Export for {self.target.name}')
        self.ok_button.setEnabled(bool(name) and bool(chosen))

    def choice(self) -> ExportChoice:
        return ExportChoice(self.name.text().strip(), self.selected_tracks(), self.cover_picker.cover,
                            self.explicit.isChecked())
