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

from . import logic, texts


class _Relay(QObject):
    progress = Signal(int, int)       # links read, links in total
    named = Signal(object, object)    # a track listed without a name, and what was found about it


def track_text(track: logic.AlbumTrack) -> str:
    text = track.title + (f' — {track.artist}' if track.artist else '')
    if track.duration:
        minutes, seconds = divmod(int(round(track.duration)), 60)
        text += f'  ({minutes}:{seconds:02d})'
    return text


class AlbumDialog(QDialog):
    """Reads the links in the background, then lets the person choose what goes in the album."""

    def __init__(self, parent, ctx: Context, urls: list[str], *, playlist: str | None = None,
                 audio_rule: str = 'm4a_else_mp3', audio_quality: str = 'best', lister=logic.list_album,
                 namer=logic.read_names):
        super().__init__(parent)
        self.ctx = ctx
        self.urls = list(urls)
        self.audio_rule, self.audio_quality = audio_rule, audio_quality
        self.listings: list[logic.Listing] = []
        self._name_edited = False
        self.namer = namer
        self.names_job = None                       # reads the names the listing did not have
        self.setWindowTitle(texts.ALBUM_TITLE)
        self.resize(720, 640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        name_label = label(texts.ALBUM_NAME, 'section')
        layout.addWidget(name_label)
        self.name = QLineEdit()
        name_label.setBuddy(self.name)
        self.name.setAccessibleName(texts.ALBUM_NAME)
        self.name.setPlaceholderText(texts.ALBUM_NAME_PLACEHOLDER)
        self.name.textEdited.connect(self._name_changed)
        layout.addWidget(self.name)
        self.where = label('', 'dim', wrap=True)
        layout.addWidget(self.where)

        heading = QHBoxLayout()
        tracks_label = label(texts.TRACKS, 'section')
        heading.addWidget(tracks_label)
        self.status = label(texts.READING_LINKS.format(count=len(self.urls)), 'dim')
        heading.addWidget(self.status, 1)
        self.all_button = button(texts.SELECT_ALL, lambda: self._check_all(True), 'ghost')
        self.none_button = button(texts.SELECT_NONE, lambda: self._check_all(False), 'ghost')
        self.up_button = button(texts.MOVE_UP, lambda: self._move(-1), 'ghost', texts.MOVE_UP_TIP)
        self.down_button = button(texts.MOVE_DOWN, lambda: self._move(1), 'ghost', texts.MOVE_DOWN_TIP)
        for widget, words in ((self.all_button, texts.SELECT_ALL_NAME),
                              (self.none_button, texts.SELECT_NONE_NAME),
                              (self.up_button, texts.MOVE_UP_NAME),
                              (self.down_button, texts.MOVE_DOWN_NAME)):
            widget.setAccessibleName(words)
            heading.addWidget(widget)
        layout.addLayout(heading)
        self.tracks = QListWidget()
        tracks_label.setBuddy(self.tracks)
        self.tracks.setAccessibleName(texts.TRACKS_NAME)
        self.tracks.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tracks.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.tracks.setToolTip(texts.TRACKS_TIP)
        self.tracks.setStyleSheet('QListWidget::item { padding: 4px 8px; }')
        self.tracks.itemChanged.connect(lambda _item: self._update())
        self.tracks.model().rowsMoved.connect(lambda *_: self._update())
        layout.addWidget(self.tracks, 1)
        problems = QHBoxLayout()
        self.problems = label('', 'error', wrap=True)
        self.problems.setVisible(False)
        problems.addWidget(self.problems, 1)
        # The whole problem, on top of this window (Activity is behind it while it is open).
        self.details_button = button(texts.PROBLEMS_DETAILS, self.show_problem_details, 'ghost',
                                     texts.PROBLEMS_DETAILS_TIP)
        self.details_button.setAccessibleName(texts.PROBLEMS_DETAILS_NAME)
        self.details_button.setVisible(False)
        problems.addWidget(self.details_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(problems)
        self.problem_lines: list[str] = []

        self.cover_picker = CoverPicker(texts.COVER_TITLE, texts.COVER_TIP)
        self.remove_cover_button = self.cover_picker.remove_button
        layout.addWidget(self.cover_picker)

        bottom = QHBoxLayout()
        bottom.addWidget(label(texts.AUDIO_FORMAT_LINE.format(rule=logic.rule_name(audio_rule, audio_quality)), 'dim'))
        bottom.addStretch()
        bottom.addWidget(button(texts.CANCEL, self.reject, 'ghost'))
        self.ok_button = button(texts.DOWNLOAD_ALBUM, self.accept, 'primary')
        self.ok_button.setDefault(True)
        bottom.addWidget(self.ok_button)
        layout.addLayout(bottom)
        self._update()

        relay = self.relay = _Relay()
        relay.named.connect(self._track_named)
        relay.progress.connect(self._reading)

        def work(job):
            job.report(None, texts.READING_JOB.format(count=len(self.urls)))
            return lister(self.urls, playlist=playlist, log=job.log, cancel=job.token,
                          report=lambda done, total: relay.progress.emit(done, total))

        self.job = ctx.jobs.submit(texts.READING_JOB_NAME, 'Download', work, on_done=self._listed)

    # ----- reading the links -----
    def _reading(self, done: int, total: int):
        self.status.setText(texts.READING_PROGRESS.format(done=done, total=total))

    def _listed(self, listings):
        if listings is None:
            if self.job.state != 'Cancelled':
                self.status.setText(texts.LINKS_NOT_READ)
                set_role(self.status, 'error')
                self.problems.setText(self.job.error or self.job.message or texts.READING_FAILED)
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
            more = '\n' + texts.PROBLEMS_MORE.format(count=len(errors) - 6) if len(errors) > 6 else ''
            self.problems.setText(texts.PROBLEMS_READING.format(count=len(errors)) + '\n' + '\n'.join(errors[:6]) + more)
            self.problems.setVisible(True)
            self.details_button.setVisible(True)
        if not self._name_edited and not self.name.text().strip():
            self.name.setText(logic.default_album_name(listings))
        if any(not track.named for track in tracks):
            self.names_job = self.ctx.jobs.submit(
                texts.READING_NAMES_JOB, 'Download', lambda job: self.namer(
                    tracks, on_name=self.relay.named.emit, log=job.log, cancel=job.token), on_done=self._names_read,
                on_failed=self._names_read,
                ask_before_close=False)
        self._update()

    def _track_named(self, track: logic.AlbumTrack, found: logic.AlbumTrack):
        track.title, track.artist, track.duration, track.named = found.title, found.artist, found.duration, True
        self._number()

    def _names_read(self, _result):
        self.names_job = None                       # a name that could not be read stays "Track 6"
        self._number()

    def show_problem_details(self):
        """Every problem reading the links, in full, with what the reading job wrote to the log."""
        summary, log = job_text(self.job)
        if self.problem_lines:
            summary = texts.PROBLEMS_SUMMARY.format(count=len(self.problem_lines))
            log = '\n'.join(self.problem_lines) + ('\n\n' + log if log else '')
        action = None
        if logic.is_sign_in_problem(log):
            action = (texts.OPEN_SETTINGS, self._open_settings)
        return show_details(self, texts.PROBLEMS_WINDOW, summary, log, action)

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
            text = track_text(track)
            if not track.named and self.names_job is not None:
                text = texts.TRACK_NAME_LOADING.format(title=text)
            if item.checkState() == Qt.CheckState.Checked:
                position += 1
                item.setText(f'{position:02d}   {text}')
            else:
                item.setText(f'—    {text}')
        self.tracks.blockSignals(False)

    def _update(self):
        self._number()
        chosen = len(self.selected_tracks())
        total = self.tracks.count()
        name = self.name.text().strip()
        if self.listings:
            self.status.setText(texts.TRACKS_SELECTED.format(count=chosen, total=total))
            set_role(self.status, 'dim')
        if name:
            folder = safety.safe_filename(name, 'Untitled')
            path = self.ctx.guard().root / safety.ALBUMS / folder
            text = texts.SAVED_IN.format(path=path)
            if path.is_dir():
                text += texts.ALBUM_FOLDER_EXISTS
            self.where.setText(text)
        else:
            self.where.setText(texts.EACH_ALBUM_FOLDER.format(path=self.ctx.guard().root / safety.ALBUMS))
        self.ok_button.setEnabled(bool(self.listings) and chosen > 0 and bool(name))
        for widget in (self.all_button, self.none_button, self.up_button, self.down_button):
            widget.setEnabled(total > 0)

    def album(self) -> logic.Album:
        return logic.Album(self.name.text().strip(), self.selected_tracks(), self.audio_rule, self.audio_quality, self.cover)

    def done(self, result):
        for job in (self.job, self.names_job):
            if job is not None and job.active:
                job.cancel()
        super().done(result)
        self.deleteLater()                          # (the page is its parent: it would stay, one more with every album)
