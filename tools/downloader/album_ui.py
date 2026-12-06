"""The "Download as album" window: pick the tracks, their order, the album name and an optional cover."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QVBoxLayout)

from core import safety
from core.album_form import CoverPicker
from core.details import job_text, show_details
from core.toolkit import Context
from core.widgets import button, label, set_role

from . import logic

class _Relay(QObject):
    progress = Signal(int, int)       # links read, links in total


def track_text(track: logic.AlbumTrack) -> str:
    text = track.title + (f' — {track.artist}' if track.artist else '')
    if track.duration:
        minutes, seconds = divmod(int(round(track.duration)), 60)
        text += f'  ({minutes}:{seconds:02d})'
    return text


class AlbumDialog(QDialog):
    """Reads the links in the background, then lets the person choose what goes in the album."""

    def __init__(self, parent, ctx: Context, urls: list[str], *, playlist: str | None = None,
                 audio_rule: str = 'm4a_else_mp3', lister=logic.list_album):
        super().__init__(parent)
        self.ctx = ctx
        self.urls = list(urls)
        self.audio_rule = audio_rule
        self.listings: list[logic.Listing] = []
        self._name_edited = False
        self.setWindowTitle('Download as album')
        self.resize(720, 640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        name_label = label('Album name', 'section')
        layout.addWidget(name_label)
        self.name = QLineEdit()
        name_label.setBuddy(self.name)
        self.name.setAccessibleName('Album name')
        self.name.setPlaceholderText('Album name (also the name of its folder)')
        self.name.textEdited.connect(self._name_changed)
        layout.addWidget(self.name)
        self.where = label('', 'dim', wrap=True)
        layout.addWidget(self.where)

        heading = QHBoxLayout()
        tracks_label = label('Tracks', 'section')
        heading.addWidget(tracks_label)
        self.status = label(f'Reading {len(self.urls)} link(s)…', 'dim')
        heading.addWidget(self.status, 1)
        self.all_button = button('Select all', lambda: self._check_all(True), 'ghost')
        self.none_button = button('Select none', lambda: self._check_all(False), 'ghost')
        self.up_button = button('Move up', lambda: self._move(-1), 'ghost', 'Move the selected track up.')
        self.down_button = button('Move down', lambda: self._move(1), 'ghost', 'Move the selected track down.')
        for widget, words in ((self.all_button, 'Select all tracks for the album'),
                              (self.none_button, 'Select no tracks for the album'),
                              (self.up_button, 'Move the selected track up'),
                              (self.down_button, 'Move the selected track down')):
            widget.setAccessibleName(words)
            heading.addWidget(widget)
        layout.addLayout(heading)
        self.tracks = QListWidget()
        tracks_label.setBuddy(self.tracks)
        self.tracks.setAccessibleName('Tracks to include in the album')
        self.tracks.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tracks.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.tracks.setToolTip('Ticked tracks go into the album, in this order (drag to reorder).')
        self.tracks.setStyleSheet('QListWidget::item { padding: 4px 8px; }')
        self.tracks.itemChanged.connect(lambda _item: self._update())
        self.tracks.model().rowsMoved.connect(lambda *_: self._update())
        layout.addWidget(self.tracks, 1)
        problems = QHBoxLayout()
        self.problems = label('', 'error', wrap=True)
        self.problems.setVisible(False)
        problems.addWidget(self.problems, 1)
        # The whole problem, on top of this window (Activity is behind it while it is open).
        self.details_button = button('Details…', self.show_problem_details, 'ghost',
                                     'Every problem in full, as text you can copy.')
        self.details_button.setAccessibleName('Details of the problems reading the links')
        self.details_button.setVisible(False)
        problems.addWidget(self.details_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(problems)
        self.problem_lines: list[str] = []

        self.cover_picker = CoverPicker('Album cover (optional)', 'Embedded in every song of the album. Without '
                                        'one, each song keeps its own artwork from the site.')
        self.remove_cover_button = self.cover_picker.remove_button
        layout.addWidget(self.cover_picker)

        bottom = QHBoxLayout()
        rule = logic.AUDIO_RULES.get(audio_rule, ('',))[0]
        bottom.addWidget(label(f'Audio format: {rule}', 'dim'))
        bottom.addStretch()
        bottom.addWidget(button('Cancel', self.reject, 'ghost'))
        self.ok_button = button('Download album', self.accept, 'primary')
        self.ok_button.setDefault(True)
        bottom.addWidget(self.ok_button)
        layout.addLayout(bottom)
        self._update()

        relay = self.relay = _Relay()
        relay.progress.connect(lambda done, total: self.status.setText(f'Reading links… {done} of {total}'))

        def work(job):
            job.report(None, f'Reading {len(self.urls)} link(s) for an album')
            return lister(self.urls, playlist=playlist, log=job.log, cancel=job.token,
                          report=lambda done, total: relay.progress.emit(done, total))

        self.job = ctx.jobs.submit('Read album links', 'Download', work, on_done=self._listed)

    # ----- reading the links -----
    def _listed(self, listings):
        if listings is None:
            if self.job.state != 'Cancelled':
                self.status.setText('The links could not be read.')
                set_role(self.status, 'error')
                self.problems.setText(self.job.error or self.job.message or 'Reading the links failed.')
                self.problems.setVisible(True)
                self.details_button.setVisible(True)
            return
        self.listings = listings
        tracks = logic.album_tracks(listings)
        self.tracks.blockSignals(True)
        for track in tracks:
            item = QListWidgetItem(track_text(track))
            item.setData(Qt.ItemDataRole.UserRole, track)
            item.setToolTip(track.url)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsDragEnabled)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
            item.setCheckState(Qt.CheckState.Checked)
            self.tracks.addItem(item)
        self.tracks.blockSignals(False)
        errors = [f'{listing.url}: {error}' for listing in listings for error in listing.errors]
        if errors:
            self.problem_lines = errors
            more = f'\n… and {len(errors) - 6} more (see Details).' if len(errors) > 6 else ''
            self.problems.setText(f'{len(errors)} problem(s) reading the links:\n' + '\n'.join(errors[:6]) + more)
            self.problems.setVisible(True)
            self.details_button.setVisible(True)
        if not self._name_edited and not self.name.text().strip():
            self.name.setText(logic.default_album_name(listings))
        self._update()

    def show_problem_details(self):
        """Every problem reading the links, in full, with what the reading job wrote to the log."""
        summary, log = job_text(self.job)
        if self.problem_lines:
            summary = f'{len(self.problem_lines)} problem(s) reading the links'
            log = '\n'.join(self.problem_lines) + ('\n\n' + log if log else '')
        action = None
        if logic.is_sign_in_problem(log):
            action = ('Open Settings', self._open_settings)
        return show_details(self, 'Album links: details', summary, log, action)

    def _open_settings(self):
        """Close this window (nothing is downloaded) and show Settings, where the sign-in browser is chosen."""
        self.reject()
        self.ctx.bus.show_tool.emit('settings')

    def _name_changed(self, _text):
        self._name_edited = True
        self._update()

    # ----- tracks -----
    def _items(self) -> list[QListWidgetItem]:
        return [self.tracks.item(row) for row in range(self.tracks.count())]

    def selected_tracks(self) -> list[logic.AlbumTrack]:
        return [item.data(Qt.ItemDataRole.UserRole) for item in self._items()
                if item.checkState() == Qt.CheckState.Checked]

    def _check_all(self, checked: bool):
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for item in self._items():
            item.setCheckState(state)

    def _move(self, step: int):
        row = self.tracks.currentRow()
        target = row + step
        if row < 0 or not 0 <= target < self.tracks.count():
            return
        item = self.tracks.takeItem(row)
        self.tracks.insertItem(target, item)
        self.tracks.setCurrentRow(target)
        self._update()

    # ----- cover -----
    @property
    def cover(self) -> bytes | None:
        return self.cover_picker.cover

    def set_cover(self, data: bytes) -> bool:
        return self.cover_picker.set_cover(data)

    def remove_cover(self):
        self.cover_picker.remove_cover()

    # ----- result -----
    def _number(self):
        """Show each ticked track's place in the album (01, 02 …); unticked ones get a dash."""
        self.tracks.blockSignals(True)
        position = 0
        for item in self._items():
            track = item.data(Qt.ItemDataRole.UserRole)
            if item.checkState() == Qt.CheckState.Checked:
                position += 1
                item.setText(f'{position:02d}   {track_text(track)}')
            else:
                item.setText(f'—    {track_text(track)}')
        self.tracks.blockSignals(False)

    def _update(self):
        self._number()
        chosen = len(self.selected_tracks())
        total = self.tracks.count()
        name = self.name.text().strip()
        if self.listings:
            self.status.setText(f'{chosen} of {total} track(s) selected')
            set_role(self.status, 'dim')
        if name:
            folder = safety.safe_filename(name, 'Untitled')
            path = self.ctx.guard().root / safety.ALBUMS / folder
            text = f'Saved in {path}'
            if path.is_dir():
                text += '  ·  This album folder already exists: new songs are added to it, nothing is replaced.'
            self.where.setText(text)
        else:
            self.where.setText(f'Each album gets its own folder in {self.ctx.guard().root / safety.ALBUMS}')
        self.ok_button.setEnabled(bool(self.listings) and chosen > 0 and bool(name))
        for widget in (self.all_button, self.none_button, self.up_button, self.down_button):
            widget.setEnabled(total > 0)

    def album(self) -> logic.Album:
        return logic.Album(self.name.text().strip(), self.selected_tracks(), self.audio_rule, self.cover)

    def done(self, result):
        if self.job is not None and self.job.active:
            self.job.cancel()
        super().done(result)
