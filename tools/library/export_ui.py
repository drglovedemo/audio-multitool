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

from . import logic, texts
from .rename_ui import pattern_box


@dataclass
class ExportChoice:
    name: str
    tracks: list
    cover: bytes | None
    explicit: bool
    names: str = ''             # name the files from their tags: a pattern of ``rename.PATTERNS``
    square: bool = False        # crop covers that are not square (Apple Music; Spotify's always are)


def track_text(track: logic.Track) -> str:
    title = (track.current.get('title') or '').strip() or track.path.stem
    artist = (track.current.get('artist') or '').strip()
    return title + (f' — {artist}' if artist else '')


class _FactsRelay(QObject):
    ready = Signal(object)          # {id(track): ExportFacts}, read on a helper thread


class ExportDialog(QDialog):
    def __init__(self, parent, ctx: Context, target: logic.ExportTarget, tracks: list, *, explicit: bool = False,
                 names: str = '', pattern: str = '', square: bool = False):
        super().__init__(parent)
        self.ctx = ctx
        self.target = target
        self.facts: dict[int, logic.ExportFacts] | None = None      # filled in the background (UX-14)
        self.setWindowTitle(texts.EXPORT_WINDOW_TITLE.format(target=target.name))
        self.resize(680, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        name_label = label(texts.NAME_HEADING, 'section')
        layout.addWidget(name_label)
        self.name = QLineEdit(logic.default_export_name(tracks))
        name_label.setBuddy(self.name)
        self.name.setAccessibleName(texts.NAME_HEADING)
        self.name.setPlaceholderText(texts.NAME_PLACEHOLDER)
        self.name.textChanged.connect(lambda _text: self._update())
        layout.addWidget(self.name)
        self.where = label('', 'dim', wrap=True)
        layout.addWidget(self.where)
        self.album_note = label('', 'dim', wrap=True)
        layout.addWidget(self.album_note)

        heading = QHBoxLayout()
        tracks_label = label(texts.TRACKS_HEADING, 'section')
        heading.addWidget(tracks_label)
        self.status = label('', 'dim')
        heading.addWidget(self.status, 1)
        select_all = button(texts.SELECT_ALL, lambda: self._check_all(True), 'ghost')
        select_all.setAccessibleName(texts.SELECT_ALL_NAME)
        select_none = button(texts.SELECT_NONE, lambda: self._check_all(False), 'ghost')
        select_none.setAccessibleName(texts.SELECT_NONE_NAME)
        heading.addWidget(select_all)
        heading.addWidget(select_none)
        layout.addLayout(heading)
        self.tracks = QListWidget()
        tracks_label.setBuddy(self.tracks)
        self.tracks.setAccessibleName(texts.TRACKS_TO_EXPORT_NAME)
        self.tracks.setStyleSheet('QListWidget::item { padding: 4px 8px; }')
        self.tracks.setToolTip(texts.TRACKS_TO_EXPORT_TIP)
        for track in tracks:
            item = QListWidgetItem(track_text(track))
            item.setData(Qt.ItemDataRole.UserRole, track)
            item.setToolTip(str(track.path))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.tracks.addItem(item)
        self.tracks.itemChanged.connect(lambda _item: self._update())
        layout.addWidget(self.tracks, 1)

        self.cover_picker = CoverPicker(texts.COVER_OPTIONAL, texts.COVER_NOTES[target.key], square=target.key == 'spotify')
        layout.addWidget(self.cover_picker)
        self.square = QCheckBox(texts.SQUARE_COVERS)
        self.square.setToolTip(texts.SQUARE_COVERS_TIP)
        self.square.toggled.connect(lambda on: self.cover_picker.set_square(on, None))
        self.square.setVisible(target.key == 'apple')               # Spotify's covers are always square
        self.square.setChecked(square and target.key == 'apple')
        layout.addWidget(self.square)

        self.explicit = QCheckBox(texts.MARK_EXPLICIT)
        self.explicit.setChecked(explicit)
        self.explicit.setToolTip(texts.EXPLICIT_TIPS[target.key])
        layout.addWidget(self.explicit)
        layout.addWidget(label(texts.EXPLICIT_TIPS[target.key], 'dim', wrap=True))

        naming = QHBoxLayout()
        naming.setSpacing(8)
        self.name_files = QCheckBox(texts.NAME_FROM_TAGS)
        self.name_files.setToolTip(texts.NAME_FROM_TAGS_TIP)
        self.name_files.setChecked(bool(names))
        self.pattern = pattern_box(names or pattern)
        self.pattern.setEnabled(bool(names))
        self.name_files.toggled.connect(self.pattern.setEnabled)
        naming.addWidget(self.name_files)
        naming.addWidget(self.pattern)
        naming.addStretch(1)
        layout.addLayout(naming)

        # Before anything is written: which files keep their audio as it is, and which tags are not carried over.
        self.preview = label(texts.CHECKING_FILES, 'dim', wrap=True)
        self.preview.setAccessibleName(texts.PREVIEW_NAME)
        layout.addWidget(self.preview)
        self.save_note = label('', 'warning', wrap=True)     # unsaved edits of ticked tracks are saved first
        self.save_note.setVisible(False)
        layout.addWidget(self.save_note)

        bottom = QHBoxLayout()
        bottom.addWidget(label(texts.FORMAT_LINE.format(format=texts.FORMATS[target.key]), 'dim', wrap=True), 1)
        bottom.addWidget(button(texts.CANCEL, self.reject, 'ghost'))
        self.ok_button = button(texts.EXPORT_BUTTON.format(target=target.name), self.accept, 'primary')
        self.ok_button.setDefault(True)
        bottom.addWidget(self.ok_button)
        layout.addLayout(bottom)
        self._update()
        self._relay = _FactsRelay()
        self._relay.ready.connect(self._facts_ready)
        snapshots = [(id(t), t.snapshot()) for t in tracks]

        def read():                                 # ffprobe and tag reads: never on the window's thread
            found = logic.export_facts_many([copy for _key, copy in snapshots])     # several files at a time
            facts = {key: one for (key, _copy), one in zip(snapshots, found)}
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
        """Tick or untick every song, then update the window once (not once per song: thousands took a minute)."""
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        blocked = self.tracks.blockSignals(True)
        for item in self._items():
            item.setCheckState(state)
        self.tracks.blockSignals(blocked)
        self.tracks.viewport().update()             # the list did not hear about the ticks either
        self._update()

    def _update(self):
        chosen = self.selected_tracks()
        self.status.setText(texts.TRACKS_SELECTED.format(count=len(chosen), total=self.tracks.count()))
        name = self.name.text().strip()
        guard = self.ctx.guard()
        parent = guard.root / self.target.subfolder
        if name:
            free = guard.free_name(parent, name)
            text = texts.SAVED_IN.format(path=parent / free)
            if free != safety.safe_filename(name, 'Untitled'):
                text += texts.SAVED_IN_EXISTS.format(name=name)
            self.where.setText(text)
        else:
            self.where.setText(texts.EVERY_EXPORT.format(parent=parent))
        blank = sum(not (t.current.get('album') or '').strip() for t in chosen)
        self.album_note.setText(texts.NO_ALBUM_TAG.format(count=blank) if blank and name else '')
        self.album_note.setVisible(bool(blank and name))
        if self.facts is not None:
            text = logic.export_preview(self.target, [self.facts[id(t)] for t in chosen if id(t) in self.facts])
            self.preview.setText(text)
            self.preview.setVisible(bool(text))
        unsaved = sum(t.changed for t in chosen)
        self.save_note.setText(texts.TICKED_UNSAVED.format(count=unsaved, folder=safety.TAGGED) if unsaved else '')
        self.save_note.setVisible(bool(unsaved))
        self.ok_button.setText(texts.SAVE_AND_EXPORT if unsaved
                               else texts.EXPORT_BUTTON.format(target=self.target.name))
        self.ok_button.setEnabled(bool(name) and bool(chosen))

    def choice(self) -> ExportChoice:
        return ExportChoice(self.name.text().strip(), self.selected_tracks(), self.cover_picker.cover,
                            self.explicit.isChecked(), self.pattern.currentData() if self.name_files.isChecked() else '',
                            self.square.isChecked())
