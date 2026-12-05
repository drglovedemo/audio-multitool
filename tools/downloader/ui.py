"""Download tab."""
from __future__ import annotations

import dataclasses
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QHeaderView,
                               QMessageBox, QPlainTextEdit, QProgressBar, QRadioButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core import safety, theme
from core.errors import MultitoolError
from core.toolkit import Context
from core.widgets import button, heading, label, page, show_in_explorer

from . import logic

COLUMNS = ['Title / link', 'Status', 'Progress', 'Speed', 'ETA', 'File']


class _Relay(QObject):
    """Carries updates from the download thread to the window."""
    item = Signal(int, object, object)    # url index, item key, Item snapshot
    url_done = Signal(int, object)        # url index, Result


class DownloaderTab(QWidget):
    def __init__(self, ctx: Context):
        super().__init__()
        page(self)
        self.ctx = ctx
        self.relay = _Relay()
        self.relay.item.connect(self._on_item)
        self.relay.url_done.connect(self._on_url_done)
        self.job = None
        self.rows: dict[tuple[int, int], int] = {}       # (url index, item key) -> table row
        self.url_rows: dict[int, int] = {}                # url index -> table row
        self.finished_files: list[Path] = []
        self.batch_urls: list[str] = []

        opts = logic.options()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.addWidget(heading('Paste links — one per line. YouTube, SoundCloud, Bandcamp, Mixcloud, '
                                 'Audiomack, TikTok, X and 1,000+ more sites'))
        top = QHBoxLayout()
        self.urls = QPlainTextEdit()
        self.urls.setPlaceholderText('https://www.youtube.com/watch?v=…\nhttps://soundcloud.com/artist/track\n'
                                     'https://artist.bandcamp.com/album/…')
        self.urls.setFixedHeight(96)
        top.addWidget(self.urls, 1)
        side = QVBoxLayout()
        side.addWidget(button('Paste from clipboard', self.paste))
        side.addWidget(button('Clear links', self.urls.clear))
        side.addStretch()
        top.addLayout(side)
        layout.addLayout(top)

        row = QHBoxLayout()
        self.audio = QRadioButton('Audio')
        self.video = QRadioButton('Video (MP4)')
        group = QButtonGroup(self)
        group.addButton(self.audio)
        group.addButton(self.video)
        (self.video if opts['mode'] == 'video' else self.audio).setChecked(True)
        self.audio.toggled.connect(self._mode_changed)
        row.addWidget(label('Get:'))
        row.addWidget(self.audio)
        row.addWidget(self.video)
        row.addSpacing(18)
        row.addWidget(label('Audio format:'))
        self.rule = QComboBox()
        for key, (text, _) in logic.AUDIO_RULES.items():
            self.rule.addItem(text, key)
        self.rule.setCurrentIndex(max(0, self.rule.findData(opts['format'])))
        self.rule.currentIndexChanged.connect(lambda: logic.save_options(format=self.rule.currentData()))
        row.addWidget(self.rule)
        row.addSpacing(18)
        row.addWidget(label('Video links inside a playlist:'))
        self.playlist = QComboBox()
        for text, key in (('Ask each time', logic.PLAYLIST_ASK), ('Just the video', logic.PLAYLIST_VIDEO),
                          ('Whole playlist', logic.PLAYLIST_ALL)):
            self.playlist.addItem(text, key)
        self.playlist.setCurrentIndex(max(0, self.playlist.findData(opts['playlist'])))
        self.playlist.currentIndexChanged.connect(lambda: logic.save_options(playlist=self.playlist.currentData()))
        row.addWidget(self.playlist)
        row.addStretch()
        layout.addLayout(row)

        actions = QHBoxLayout()
        self.start_button = button('Download', self.start, 'primary')
        self.cancel_button = button('Cancel', self.cancel, 'danger')
        self.cancel_button.setEnabled(False)
        actions.addWidget(self.start_button)
        actions.addWidget(self.cancel_button)
        actions.addWidget(button('Update yt-dlp', self.update_ytdlp,
                                 tip='Run this first when downloads suddenly start failing.'))
        actions.addStretch()
        self.summary = label('', 'dim')
        actions.addWidget(self.summary)
        layout.addLayout(actions)

        layout.addWidget(heading('Queue'))
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 210), (2, 140), (3, 90), (4, 60)):
            self.table.setColumnWidth(column, width)
        self.table.doubleClicked.connect(self._reveal_row)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.send_button = button('Send finished to Library', self.send_to_library, 'primary',
                                  'Open the downloaded files in the Library & Tags tab.')
        self.send_button.setEnabled(False)
        bottom.addWidget(self.send_button)
        bottom.addWidget(button('Open downloads folder', lambda: show_in_explorer(
            self.ctx.guard().folder(safety.VIDEOS if self.video.isChecked() else safety.DOWNLOADS))))
        bottom.addWidget(button('Clear list', self.clear_list))
        bottom.addStretch()
        bottom.addWidget(label('Downloads go to the output folder. Already-downloaded links are skipped.', 'dim'))
        layout.addLayout(bottom)
        self._mode_changed()

        try:
            imported = logic.import_old_archives()
            if imported:
                ctx.log(f'Imported {imported} entries from the old downloaders’ archives (they were only read).')
        except OSError as error:
            ctx.log(f'Could not import old archives: {error}')

    # ----- input -----
    def paste(self):
        text = QGuiApplication.clipboard().text()
        urls = logic.parse_urls(text)
        if urls:
            current = self.urls.toPlainText().strip()
            self.urls.setPlainText((current + '\n' if current else '') + '\n'.join(urls))
        else:
            self.summary.setText('The clipboard has no links.')

    def accept_files(self, paths):
        urls = [p for p in paths if str(p).lower().startswith(('http://', 'https://'))]
        files = [p for p in paths if p not in urls]
        if urls:
            current = self.urls.toPlainText().strip()
            self.urls.setPlainText((current + '\n' if current else '') + '\n'.join(urls))
        if files:
            self.ctx.bus.send('library', files)

    def _mode_changed(self):
        audio = self.audio.isChecked()
        self.rule.setEnabled(audio)
        logic.save_options(mode='audio' if audio else 'video')

    # ----- running -----
    def _playlist_choice(self, url: str):
        """None = yt-dlp default; or PLAYLIST_VIDEO / PLAYLIST_ALL. Raises KeyError if the user cancelled."""
        if not logic.is_video_in_playlist(url):
            return None
        choice = self.playlist.currentData()
        if choice != logic.PLAYLIST_ASK:
            return choice
        box = QMessageBox(self)
        box.setWindowTitle('Video inside a playlist')
        box.setText(f'This link points to one video and to the playlist it belongs to:\n\n{url}\n\n'
                    'Download just this video, or the whole playlist?')
        just = box.addButton('Just this video', QMessageBox.ButtonRole.AcceptRole)
        whole = box.addButton('Whole playlist', QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        remember = QCheckBox('Remember my choice')
        box.setCheckBox(remember)
        box.exec()
        clicked = box.clickedButton()
        if clicked not in (just, whole):
            raise KeyError('cancelled')
        choice = logic.PLAYLIST_VIDEO if clicked is just else logic.PLAYLIST_ALL
        if remember.isChecked():
            self.playlist.setCurrentIndex(self.playlist.findData(choice))
        return choice

    def start(self):
        if self.job is not None and self.job.active:
            return
        urls = logic.parse_urls(self.urls.toPlainText())
        if not urls:
            self.summary.setText('Paste at least one link (starting with http).')
            return
        requests = []
        mode = 'video' if self.video.isChecked() else 'audio'
        for url in urls:
            try:
                playlist = self._playlist_choice(url)
            except KeyError:
                return
            requests.append(logic.Request(url, mode, self.rule.currentData(), playlist))
        base = len(self.batch_urls)
        self.batch_urls.extend(urls)
        for offset, url in enumerate(urls):
            self.url_rows[base + offset] = self._add_row(url, 'Waiting', bold=True)
        self.urls.clear()
        guard = self.ctx.guard()
        relay = self.relay

        def work(job):
            total = len(requests)
            for number, request in enumerate(requests):
                job.token.check()
                index = base + number
                job.report(number / total * 100, f'{number + 1} of {total}: {request.url}')

                def on_update(item, index=index, number=number):
                    relay.item.emit(index, id(item), dataclasses.replace(item))
                    if item.progress is not None:
                        job.report((number + item.progress / 100) / total * 100)

                try:
                    result = logic.download(request, guard, on_update=on_update, log=job.log, cancel=job.token)
                except MultitoolError as error:
                    if job.token.cancelled:
                        raise
                    result = logic.Result(request.url, errors=[str(error)])
                relay.url_done.emit(index, result)
            return True

        self.job = self.ctx.jobs.submit(f'Download {len(urls)} link(s)', 'Download', work)
        self.job.finished.connect(self._job_finished)
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.summary.setText('Downloading…')

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    def _job_finished(self, _result):
        self.start_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        state = self.job.state if self.job else ''
        for index, row in self.url_rows.items():
            status = self.table.item(row, 1)
            if status and status.text() in ('Waiting', 'Working…'):
                status.setText('Cancelled' if state == 'Cancelled' else status.text())
        self.summary.setText(f'{len(self.finished_files)} file(s) downloaded this session.'
                             + (' Cancelled.' if state == 'Cancelled' else ''))

    # ----- table -----
    def _add_row(self, title: str, status: str, bold=False, indent=False) -> int:
        row = self.table.rowCount()
        self.table.insertRow(row)
        title_item = QTableWidgetItem(('    ↳ ' if indent else '') + title)
        title_item.setToolTip(title)
        if bold:
            font = title_item.font()
            font.setBold(True)
            title_item.setFont(font)
        self.table.setItem(row, 0, title_item)
        self.table.setItem(row, 1, QTableWidgetItem(status))
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        self.table.setCellWidget(row, 2, bar)
        for column in (3, 4, 5):
            self.table.setItem(row, column, QTableWidgetItem(''))
        return row

    def _on_item(self, index: int, key, item: logic.Item):
        url_row = self.url_rows.get(index)
        if url_row is not None and self.table.item(url_row, 1).text() == 'Waiting':
            self.table.item(url_row, 1).setText('Working…')
        row = self.rows.get((index, key))
        if row is None:
            title = item.title or item.id or 'Item'
            if item.playlist_index and item.n_entries:
                title = f'{item.playlist_index}/{item.n_entries}  {title}'
            row = self._add_row(title, item.status, indent=True)
            self.rows[(index, key)] = row
        self.table.item(row, 1).setText(item.error or item.status)
        self.table.item(row, 1).setToolTip(item.error or item.status)
        self.table.item(row, 1).setData(Qt.ItemDataRole.UserRole, item.status)
        bar = self.table.cellWidget(row, 2)
        if item.progress is None:
            bar.setRange(0, 0)
        else:
            bar.setRange(0, 100)
            bar.setValue(int(item.progress))
        self.table.item(row, 3).setText(item.speed)
        self.table.item(row, 4).setText(item.eta)
        failed = bool(item.error)
        self.table.item(row, 1).setForeground(QColor(theme.ERROR) if failed else QColor(theme.TEXT))
        if url_row is not None and url_row != row:
            self._update_header(index, url_row, item.n_entries)
        if item.file:
            cell = self.table.item(row, 5)
            cell.setText(Path(item.file).name)
            cell.setToolTip(item.file)
            cell.setData(Qt.ItemDataRole.UserRole, item.file)

    def _update_header(self, index: int, url_row: int, n_entries):
        """A playlist's own row shows overall progress across its items."""
        values = []
        for (i, _key), row in self.rows.items():
            if i != index:
                continue
            bar = self.table.cellWidget(row, 2)
            status = self.table.item(row, 1).data(Qt.ItemDataRole.UserRole) or ''
            finished = status.startswith(('Done', 'Skipped', 'Failed'))
            values.append(100 if finished else (bar.value() if bar.maximum() == 100 else 0))
        total = max(n_entries or 0, len(values)) or 1
        header_bar = self.table.cellWidget(url_row, 2)
        header_bar.setRange(0, 100)
        header_bar.setValue(int(sum(values) / total))

    def _on_url_done(self, index: int, result: logic.Result):
        row = self.url_rows.get(index)
        files = [p for p in result.files if p.is_file()]
        self.finished_files.extend(files)
        self.send_button.setEnabled(bool(self.finished_files))
        parts = [f'{len(files)} downloaded']
        if result.skipped:
            parts.append(f'{result.skipped} already had')
        if result.errors:
            parts.append(f'{len(result.errors)} failed')
        if row is not None:
            status = self.table.item(row, 1)
            status.setText(', '.join(parts))
            status.setToolTip('\n'.join(result.errors) or status.text())
            bar = self.table.cellWidget(row, 2)
            bar.setRange(0, 100)
            bar.setValue(100)
            if len(result.items) <= 1 and result.errors and not files:
                status.setText(f'Failed: {result.errors[0]}')

    def _reveal_row(self, index):
        cell = self.table.item(index.row(), 5)
        path = cell.data(Qt.ItemDataRole.UserRole) if cell else None
        if path:
            show_in_explorer(path)

    def clear_list(self):
        if self.job is not None and self.job.active:
            return
        self.table.setRowCount(0)
        self.rows.clear()
        self.url_rows.clear()
        self.batch_urls.clear()

    def send_to_library(self):
        files = [str(p) for p in self.finished_files if Path(p).is_file()]
        if files:
            self.ctx.bus.send('library', files)

    def update_ytdlp(self):
        def work(job):
            job.report(None, 'Updating yt-dlp…')
            return logic.update_ytdlp(log=job.log, cancel=job.token)

        def done(message):
            if message:
                self.summary.setText(f'yt-dlp: {message}')

        self.ctx.jobs.submit('Update yt-dlp', 'Download', work, on_done=done,
                             on_failed=lambda error: self.summary.setText(error))

    def can_close(self) -> bool:
        return True
