"""The Export for Apple Music / Spotify window: folder (album) name, cover, Mark as Explicit, and which tracks."""
from __future__ import annotations

import threading
from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QSizePolicy, QVBoxLayout)

from core import safety
from core.album_form import CoverPicker
from core.flow import FlowRow
from core.proc import CancelToken
from core.settings import SAVE_TO_ORIGINALS
from core.toolkit import Context
from core.widgets import button, label

from . import logic, texts
from .rename_ui import pattern_box


COVER_SIZE = 88             # px: smaller than in Download's album window, so more songs are in sight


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


class PathLine(QLabel):
    """One line with a path in it: when there is no room, the middle of the path goes, never its folder's name at the end
    (a wrapped path broke after "C:"). ``text()`` and the tooltip have all of it."""

    def __init__(self):
        super().__init__()
        self.setProperty('role', 'dim')
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._parts = ('', '', '')

    def say(self, words: str, path, after: str = ''):
        """``words`` holds ``{path}``."""
        before, rest = words.split('{path}')
        self._parts = (before, str(path), rest + after)
        self.setToolTip(str(path))
        self.setAccessibleName(self.text())
        self._fit()

    def text(self) -> str:
        return ''.join(self._parts)

    def resizeEvent(self, event):       # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        before, path, after = self._parts
        room = self.width() - self.fontMetrics().horizontalAdvance(before + after) - 4
        self.setText(before + self.fontMetrics().elidedText(path, Qt.TextElideMode.ElideMiddle, max(60, room)) + after)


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
        self.where = PathLine()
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

        self.cover_picker = CoverPicker(texts.COVER_OPTIONAL, texts.COVER_NOTES[target.key],
                                        square=target.key == 'spotify', size=COVER_SIZE)
        layout.addWidget(self.cover_picker)
        self.square = QCheckBox(texts.SQUARE_COVERS)
        self.square.setToolTip(texts.SQUARE_COVERS_TIP)
        self.square.toggled.connect(lambda on: self.cover_picker.set_square(on, None))
        self.square.setVisible(target.key == 'apple')               # Spotify's covers are always square
        self.square.setChecked(square and target.key == 'apple')

        self.explicit = QCheckBox(texts.MARK_EXPLICIT)
        self.explicit.setChecked(explicit)
        self.explicit.setToolTip(texts.EXPLICIT_TIPS[target.key])
        # Every choice on one line where there is room; the tooltips explain them.
        choices = FlowRow(spacing=12)
        self.name_files = QCheckBox(texts.NAME_FROM_TAGS)
        self.name_files.setToolTip(texts.NAME_FROM_TAGS_TIP)
        self.name_files.setChecked(bool(names))
        self.pattern = pattern_box(names or pattern)
        self.pattern.setEnabled(bool(names))
        self.name_files.toggled.connect(self.pattern.setEnabled)
        for widget in (self.explicit, self.square, self.name_files, self.pattern):
            choices.addWidget(widget)
        layout.addLayout(choices)
        layout.addWidget(label(texts.EXPLICIT_NOTES[target.key], 'dim', wrap=True))

        # Before anything is written: which files keep their audio as it is, and which tags are not carried over.
        self.preview = label(texts.CHECKING_FILES, 'dim', wrap=True)
        self.preview.setAccessibleName(texts.PREVIEW_NAME)
        layout.addWidget(self.preview)
        self.save_note = label('', 'warning', wrap=True)     # unsaved edits of ticked tracks are saved first
        self.save_note.setVisible(False)
        layout.addWidget(self.save_note)

        bottom = QHBoxLayout()
        self.hint = label('', 'dim', wrap=True)              # the format, or what is still missing before Export wakes up
        bottom.addWidget(self.hint, 1)
        bottom.addWidget(button(texts.CANCEL, self.reject, 'ghost'))
        self.ok_button = button(texts.EXPORT_BUTTON.format(target=target.name), self.accept, 'primary')
        self.ok_button.setDefault(True)
        bottom.addWidget(self.ok_button)
        layout.addLayout(bottom)
        self._update()
        self._relay = _FactsRelay()
        self._relay.ready.connect(self._facts_ready)
        self._looking = CancelToken()               # stopped when the window closes
        snapshots, looking = [(id(t), t.snapshot()) for t in tracks], self._looking

        def read():                                 # ffprobe and tag reads: never on the window's thread
            found = logic.export_facts_many([copy for _key, copy in snapshots], cancel=looking)     # several files at a time
            if looking.cancelled:                   # the window was closed meanwhile
                return
            facts = {key: one for (key, _copy), one in zip(snapshots, found)}
            try:
                self._relay.ready.emit(facts)
            except RuntimeError:                    # the window was closed meanwhile
                pass
        threading.Thread(target=read, name='export preview', daemon=True).start()

    def done(self, result: int):
        """Export, Cancel, Esc or the window's own Close: what it was still finding out about the songs is not needed any more."""
        self._looking.cancel()
        super().done(result)
        self.deleteLater()                          # (the page is its parent: it would stay, one more with every export)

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
            taken = free != safety.safe_filename(name, 'Untitled')
            self.where.say(texts.SAVED_IN, parent / free, texts.SAVED_IN_EXISTS.format(name=name) if taken else '')
        else:
            self.where.say(texts.EVERY_EXPORT, parent)
        blank = sum(not (t.current.get('album') or '').strip() for t in chosen)
        self.album_note.setText(texts.NO_ALBUM_TAG.format(count=blank) if blank and name else '')
        self.album_note.setVisible(bool(blank and name))
        if self.facts is not None:
            text = logic.export_preview(self.target, [self.facts[id(t)] for t in chosen if id(t) in self.facts])
            self.preview.setText(text)
            self.preview.setVisible(bool(text))
        unsaved = sum(t.changed for t in chosen)
        self.save_note.setText((texts.TICKED_UNSAVED_ORIGINALS if self.ctx.settings.get(SAVE_TO_ORIGINALS) is True else
                                texts.TICKED_UNSAVED).format(count=unsaved, folder=safety.TAGGED) if unsaved else '')
        self.save_note.setVisible(bool(unsaved))
        self.ok_button.setText(texts.SAVE_AND_EXPORT if unsaved
                               else texts.EXPORT_BUTTON.format(target=self.target.name))
        self.ok_button.setEnabled(bool(name) and bool(chosen))
        self.hint.setText(texts.TYPE_A_NAME if not name else texts.TICK_A_SONG if not chosen
                          else texts.FORMATS_SHORT[self.target.key])
        self.hint.setToolTip(texts.FORMAT_LINE.format(format=texts.FORMATS[self.target.key]))

    def choice(self) -> ExportChoice:
        return ExportChoice(self.name.text().strip(), self.selected_tracks(), self.cover_picker.cover,
                            self.explicit.isChecked(), self.pattern.currentData() if self.name_files.isChecked() else '',
                            self.square.isChecked())
