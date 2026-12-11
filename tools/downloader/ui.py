"""Download tab."""
from __future__ import annotations

import dataclasses
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame, QHeaderView,
                               QMenu, QMessageBox, QPlainTextEdit, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from core import motion, parallel, safety, theme
from core.bus import play_note
from core.details import add_details_action, add_details_key, show_details, table_row_text
from core.errors import MultitoolError, explain
from core.toolkit import Context
from core.flow import FlowRow
from core.widgets import (CellProgress, EmptyHint, FoldButton, MenuButton, Segmented, SplitButton, button,
                          fade_new_rows, label, open_folder, page, set_role, show_file, style_table)

from . import logic
from .album_ui import AlbumDialog
from .artwork_ui import ArtworkDialog

COLUMNS = ['Title / link', 'Status', 'Progress', 'Speed', 'ETA', 'File', '']
PLAY_COLUMN = 6          # the small Play button of a finished song (or playlist, or album)
# Row statuses that are a final result; any other status after Cancel becomes "Cancelled".
FINISHED = ('Done', 'Downloaded', 'Skipped', 'Failed', 'Same cover', 'Cancelled')


class _Relay(QObject):
    """Carries updates from the download thread to the window."""
    item = Signal(int, object, object)    # url index, item key, Item snapshot
    url_done = Signal(int, object)        # url index, Result


class LinkBox(QPlainTextEdit):
    """The link box with Paste inside its top-right corner; the links wrap before they reach it."""

    GAP = 6                                         # px between Paste and the box's edges

    def __init__(self, paste):
        super().__init__()
        self.paste_button = button('Paste', paste, None, 'Paste links from the clipboard.')
        self.paste_button.setParent(self)
        self.setViewportMargins(0, 0, self.paste_button.sizeHint().width() + 2 * self.GAP, 0)
        # a scroll bar appearing (many links) moves the viewport: Paste moves with it
        self.verticalScrollBar().rangeChanged.connect(lambda *_: QTimer.singleShot(0, self._place_paste))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_paste()

    def _place_paste(self):
        hint = self.paste_button.sizeHint()
        right = self.viewport().geometry().right() + 1          # Paste sits in the margin right of the text
        self.paste_button.setGeometry(right + self.GAP, self.GAP, hint.width(), hint.height())
        self.paste_button.raise_()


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
        self.link_files: dict[int, list[Path]] = {}       # link index -> the files its download made (shown rows only)
        self.batch_urls: list[str] = []
        self.batch_kinds: list[str] = []                  # 'download' or 'artwork', per link
        self.skipped_links: set[int] = set()              # links with songs skipped (history, or file already there)
        self.failed_links: set[int] = set()               # links with songs that failed
        self.requests: dict[int, logic.Request] = {}      # link index -> what was asked for (the "again" buttons reuse it)
        self.results: dict[int, logic.Result] = {}        # link index -> how it went (which songs to leave out)
        self.artwork_count = 0
        # The run in progress (or the last one): its links and what came of them, for the summary line.
        self.run_links: range = range(0)
        self.run_kind = 'download'
        self.run_done: set[int] = set()
        self.run_counts = {'saved': 0, 'skipped': 0, 'failed': 0}

        opts = logic.options()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 8, 28, 16)
        layout.setSpacing(12)
        self.urls = LinkBox(self.paste)
        self.urls.setAccessibleName('Links to download')
        self.urls.setPlaceholderText('YouTube, SoundCloud, Bandcamp… one link per line')
        self.urls.setFixedHeight(92)
        self.paste_button = self.urls.paste_button
        layout.addWidget(self.urls)

        # One row (redesign step 5): what to download and More options on the left, Download with its ▾ menu on the
        # right; in a narrow window they wrap onto another line instead of cutting words off (UX-11).
        options = FlowRow(spacing=10)
        self.mode_switch = Segmented([('audio', 'Audio'), ('video', 'Video')], opts['mode'])
        self.mode_switch.on_change(lambda _value: self._mode_changed())
        options.addWidget(self.mode_switch)
        self.rule = QComboBox()
        self.rule.setAccessibleName('Audio format')
        for key, (text, _) in logic.AUDIO_RULES.items():
            self.rule.addItem(text, key)
        self.rule.setCurrentIndex(max(0, self.rule.findData(opts['format'])))
        self.rule.setToolTip('Audio format')
        self.rule.currentIndexChanged.connect(lambda: logic.save_options(format=self.rule.currentData()))
        options.addWidget(self.rule)
        self.more_button = FoldButton('More options', self.toggle_more,
                                      'Playlist links, SoundCloud artwork and Update yt-dlp (run it first when '
                                      'downloads suddenly start failing).')
        options.addWidget(self.more_button)
        options.add_stretch()
        self.cancel_button = button('Cancel', self.cancel, 'danger')
        self.cancel_button.setVisible(False)
        options.addWidget(self.cancel_button)
        self.download = SplitButton('Download', self.start, 'Other ways to download')
        self.start_button = self.download.main
        self.download_arrow = self.download.arrow
        self.album_action = self.download_arrow.add_action(
            'Download as album', self.start_album,
            'Download the links (a set, a playlist or single tracks) into one folder in “Albums”,\nnumbered and tagged '
            'as one album, with an optional cover. Always audio.')
        options.addWidget(self.download)
        layout.addLayout(options)

        # ----- More options: folds out under the row (remembered) -----
        self.more_panel = QFrame()
        self.more_panel.setProperty('role', 'panel')
        more = FlowRow(self.more_panel, spacing=10)
        more.setContentsMargins(12, 10, 12, 10)
        self.playlist = QComboBox()
        self.playlist.setAccessibleName('Playlist links')
        for text, key in (('Playlist links: ask', logic.PLAYLIST_ASK), ('Playlist links: just the video',
                                                                          logic.PLAYLIST_VIDEO),
                          ('Playlist links: whole playlist', logic.PLAYLIST_ALL)):
            self.playlist.addItem(text, key)
        self.playlist.setCurrentIndex(max(0, self.playlist.findData(opts['playlist'])))
        self.playlist.setToolTip('What to do with a video link that is also part of a playlist (…&list=…).')
        self.playlist.currentIndexChanged.connect(lambda: logic.save_options(playlist=self.playlist.currentData()))
        more.addWidget(self.playlist)
        self.artwork_button = button('Get SoundCloud artwork…', self.show_artwork, None,
                                     'Saves only the full-size cover art (no audio) into the “Artwork” folder.')
        more.addWidget(self.artwork_button)
        divider = QFrame()
        divider.setProperty('role', 'divider')
        divider.setFixedSize(1, 24)
        more.addWidget(divider)
        self.update_button = button('Update yt-dlp', self.update_ytdlp, 'ghost',
                                    'Run this first when downloads suddenly start failing.')
        more.addWidget(self.update_button)
        layout.addWidget(self.more_panel)
        self._more_open = bool(opts['more_open'])
        self.more_panel.setVisible(self._more_open)
        self.more_button.set_open(self._more_open)
        self._artwork: ArtworkDialog | None = None

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setAccessibleName('Downloads')
        self.table.setHorizontalHeaderLabels(COLUMNS)
        style_table(self.table)
        fade_new_rows(self.table)               # new downloads fade in, their progress bars too (v.8.2.0)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 200), (2, 150), (3, 90), (4, 60), (PLAY_COLUMN, 64)):
            self.table.setColumnWidth(column, width)
        self.table.doubleClicked.connect(self._reveal_row)
        self.table.itemSelectionChanged.connect(self._update_send_button)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        add_details_key(self.table, self.show_row_details)
        EmptyHint(self.table, 'Downloads will show up here.')
        layout.addWidget(self.table, 1)

        # Under the list: Open folder ▾, Send to Library, the "again" buttons when there is something to retry or skip
        # (they wrap onto another line when too wide), and Clear list on the right.
        bottom = FlowRow()
        self.folder_button = MenuButton('Open folder', None, 'Open the folder of a download.', up=True)
        self.folder_button.add_action('Output folder', self.open_results_folder,
                                      'Open the folder of the newest download in this list, or the “Downloads” (or '
                                      '“Videos”) folder.')
        self.folder_button.add_action('Albums folder', self.open_albums,
                                      'Open the “Albums” folder, where Download as album saves its albums.')
        bottom.addWidget(self.folder_button)
        self.send_button = button('Send to Library', self.send_to_library, None,
                                  'Open the downloaded files in Library & Tags: those of the selected rows, or of every '
                                  'row in the list. Only files shown in the list are sent.')
        self.send_button.setEnabled(False)
        bottom.addWidget(self.send_button)
        self.retry_button = button('Retry failed', self.retry_failed, None,
                                   'Try the songs that failed again, as they were first asked for (audio or video, '
                                   'format, whole playlist or one video). Songs that worked are not downloaded twice.')
        self.retry_button.setVisible(False)
        bottom.addWidget(self.retry_button)
        self.force_button = button('Download skipped again', self.force_download, None,
                                   'Download the songs that were skipped because they were downloaded before. If the '
                                   'old file is still there, the new one is saved next to it as “name (1)”; nothing '
                                   'is replaced.')
        self.force_button.setVisible(False)
        bottom.addWidget(self.force_button)
        bottom.add_stretch()
        self.clear_button = button('Clear list', self.clear_list, 'ghost', 'Empty the list. Nothing is deleted.')
        bottom.addWidget(self.clear_button)
        layout.addLayout(bottom)
        self.summary = label('', 'dim', wrap=True)              # its own line: a long summary never squeezes buttons
        layout.addWidget(self.summary)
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
            self._say('The clipboard has no links.')

    def accept_files(self, paths) -> str | None:
        """Links go into the link box (never refused); files dropped here go to Library & Tags, which may be busy:
        its reason is returned so the window can show it."""
        urls = [p for p in paths if str(p).lower().startswith(('http://', 'https://'))]
        files = [p for p in paths if p not in urls]
        if urls:
            current = self.urls.toPlainText().strip()
            self.urls.setPlainText((current + '\n' if current else '') + '\n'.join(urls))
        if files:
            return self.ctx.bus.send('library', files)
        return None

    def _mode_changed(self):
        audio = self.mode_switch.value() == 'audio'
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
            self._say('Paste at least one link (starting with http).')
            return
        requests = []
        mode = self.mode_switch.value()
        for url in urls:
            try:
                playlist = self._playlist_choice(url)
            except KeyError:
                return
            requests.append(logic.Request(url, mode, self.rule.currentData(), playlist))
        self.urls.clear()
        self._run(urls, requests, lambda request, guard, **kw: logic.download(request, guard, **kw),
                  f'Download {len(urls)} link(s)', 'Downloading…')

    # ----- the "again" buttons (UX-10): the original request, never a skip -----
    def download_again(self, index: int):
        """Download a whole link again, exactly as first asked for, whatever the controls say now. Nothing is skipped:
        not by the download history, and a song whose file is still there gets a new copy ("name (1)")."""
        self._again([index], lambda i: logic.again(self.requests[i]), 'Download again', 'Downloading again…')

    def retry_failed(self):
        """Every link with failed songs, as first asked for; the songs that worked are left out."""
        self._again(sorted(self.failed_links), lambda i: logic.retry(self.requests[i], self.results[i]),
                    'Retry failed', 'Trying the failed songs again…')

    def force_download(self):
        """Every link with skipped songs, as first asked for, downloading them anyway (new copies if still there);
        the songs that worked are left out."""
        self._again(sorted(self.skipped_links), lambda i: logic.retry(self.requests[i], self.results[i]),
                    'Download skipped again', 'Downloading the skipped songs…')

    def _again(self, indexes: list[int], make, title: str, message: str):
        indexes = [i for i in indexes if i in self.requests]
        if not indexes:
            return
        if self.job is not None and self.job.active:
            self._say('Wait for the current downloads to finish first.')
            return
        requests = [make(i) for i in indexes]
        for index in indexes:                               # they are being fetched now
            self.skipped_links.discard(index)
            self.failed_links.discard(index)
        self._run([r.url for r in requests], requests, lambda request, guard, **kw: logic.download(request, guard, **kw),
                  f'{title}: {len(requests)} link(s)', message)

    def _update_force_button(self, busy: bool):
        """Retry failed / Download skipped again: shown only when there is something to do, with how many songs;
        greyed out while downloads are running."""
        failed = sum(len(self.results[i].errors) for i in self.failed_links if i in self.results)
        skipped = sum(self.results[i].skipped for i in self.skipped_links if i in self.results)
        self.retry_button.setText(f'Retry failed ({failed})' if failed else 'Retry failed')
        self.force_button.setText(f'Download skipped again ({skipped})' if skipped else 'Download skipped again')
        self.retry_button.setVisible(bool(self.failed_links))
        self.force_button.setVisible(bool(self.skipped_links))
        self.retry_button.setEnabled(not busy)
        self.force_button.setEnabled(not busy)

    def _context_menu(self, point):
        row = self.table.rowAt(point.y())
        if row < 0:
            return
        menu = QMenu(self)
        index = next((i for i, r in self.url_rows.items() if r == row), None)
        if index is None or self.batch_kinds[index] != 'download':
            if self._playable(row):                     # a song under a playlist, or an album row
                for text, now in (('Play', True), ('Add to queue', False)):
                    action = QAction(text, menu)
                    action.triggered.connect(lambda _=False, now=now: self.play_row(row, now))
                    menu.addAction(action)
                menu.addSeparator()
            add_details_action(menu, lambda: self.show_row_details(row))
            menu.exec(self.table.viewport().mapToGlobal(point))
            return
        url = self.batch_urls[index]
        if self._playable(row):
            for text, now in (('Play', True), ('Add to queue', False)):
                action = QAction(text, menu)
                action.triggered.connect(lambda _=False, now=now: self.play_row(row, now))
                menu.addAction(action)
            menu.addSeparator()
        busy = self.job is not None and self.job.active
        if index in self.failed_links:
            retry = QAction('Retry failed songs', menu)
            retry.triggered.connect(lambda: self._again([index], lambda i: logic.retry(self.requests[i], self.results[i]),
                                                        'Retry failed', 'Trying the failed songs again…'))
            retry.setEnabled(not busy)
            menu.addAction(retry)
        again = QAction('Download again (even if downloaded before)', menu)
        again.triggered.connect(lambda: self.download_again(index))
        again.setEnabled(not busy and index in self.requests)
        menu.addAction(again)
        copy = QAction('Copy link', menu)
        copy.triggered.connect(lambda: QGuiApplication.clipboard().setText(url))
        menu.addAction(copy)
        add_details_action(menu, lambda: self.show_row_details(row))
        menu.exec(self.table.viewport().mapToGlobal(point))

    def show_row_details(self, row: int | None = None):
        """The Details window of a row (the current row when none is given): its whole status, every error of its
        link, the link itself and the saved file, readable without hovering. A sign-in problem offers Open Settings."""
        row = self.table.currentRow() if row is None else row
        if not 0 <= row < self.table.rowCount():
            return None
        title = self.table.item(row, 0).toolTip() or self.table.item(row, 0).text().strip(' ↳')
        status = self.table.item(row, 1)
        index = next((i for i, r in self.url_rows.items() if r == row), None)
        lines = [table_row_text(self.table, row)]
        if index is not None and self.batch_urls[index] != title:
            lines.append(f'Link: {self.batch_urls[index]}')
        file = self.table.item(row, 5).data(Qt.ItemDataRole.UserRole)
        if file:
            lines.append(f'Saved as: {file}')
        details = '\n'.join(lines)
        action = None
        if logic.is_sign_in_problem(details):
            action = ('Open Settings', lambda: self.ctx.bus.show_tool.emit('settings'))
        return show_details(self, 'Download details', f'{title}: {status.text() if status else ""}', details, action)

    # ----- playing -----
    def _playable(self, row: int) -> list[str]:
        """The files (or the album folder) a row stands for that exist now: its own File cell, or, for a
        playlist's or link's own row, the File cells of its songs."""
        def cell_path(r):
            cell = self.table.item(r, 5)
            path = cell.data(Qt.ItemDataRole.UserRole) if cell else None
            return path if path and Path(path).exists() else None
        link = self._link_of(row)
        if link is not None and self.batch_kinds[link] == 'artwork':      # pictures are never played
            return []
        index = next((i for i, r in self.url_rows.items() if r == row), None)
        own = cell_path(row)
        if own:
            return [own]
        if index is None:
            return []
        songs = sorted(r for (i, _key), r in self.rows.items() if i == index)
        return [p for p in (cell_path(r) for r in songs) if p]

    def _refresh_play_button(self, row: int):
        """A Play button in the last column, only on rows whose songs are on disk."""
        if not self._playable(row):
            self.table.removeCellWidget(row, PLAY_COLUMN)
            return
        if self.table.cellWidget(row, PLAY_COLUMN) is None:
            play = button('Play', lambda _=False, row_item=self.table.item(row, 0): self.play_row(
                self.table.row(row_item), True), 'ghost', 'Play in the Player (right-click for Add to queue).')
            play.setAccessibleName('Play ' + self.table.item(row, 0).text().strip(' ↳'))
            self.table.setCellWidget(row, PLAY_COLUMN, play)

    def play_row(self, row: int, now: bool = True):
        paths = self._playable(row)
        if not paths:
            self._say('That song is not on disk (moved or deleted), so it cannot be played.')
            return
        self._say(play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now))

    def start_album(self):
        """Ask which tracks make the album (and its name and cover), then download them into Albums."""
        if self.job is not None and self.job.active:
            return
        urls = logic.parse_urls(self.urls.toPlainText())
        if not urls:
            self._say('Paste the album’s links first: a set, a playlist or single tracks.')
            return
        dialog = AlbumDialog(self, self.ctx, urls, playlist=self.playlist.currentData(),
                             audio_rule=self.rule.currentData())
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        album = dialog.album()
        self.urls.clear()
        self._run([album.name], [album], lambda album, guard, **kw: logic.download_album(album, guard, **kw),
                  f'Album “{album.name}” ({len(album.tracks)} tracks)', f'Downloading the album “{album.name}”…',
                  kind='album')

    def start_artwork(self) -> bool:
        """Get the artwork of the links in the artwork window; True when it started (the window then closes)."""
        if self.job is not None and self.job.active:
            return False
        urls = logic.parse_urls(self.art_urls.text())
        if not urls:
            self._say('Paste a SoundCloud link first.')
            return False
        other = [u for u in urls if not logic.is_soundcloud(u)]
        urls = [u for u in urls if logic.is_soundcloud(u)]
        if not urls:
            self._say('Artwork only works with SoundCloud links.')
            return False
        self.art_urls.clear()
        if other:
            self.ctx.log(f'Skipped {len(other)} non-SoundCloud link(s) for artwork.')
        self._run(urls, urls, lambda url, guard, **kw: logic.artwork(url, guard, **kw),
                  f'Artwork for {len(urls)} link(s)', 'Getting artwork…', kind='artwork')
        return True

    # ----- More options and the artwork window (redesign step 5) -----
    def toggle_more(self):
        self.set_more_open(not self._more_open)

    def set_more_open(self, open_: bool):
        """Fold More options out or in (remembered between starts): it opens by height over ``motion.NORMAL``, or at
        once with Reduce Motion or the Animations setting off; pressing again half-way turns round from there."""
        show = bool(open_)
        if show == self._more_open and motion.running(self, 'reveal') is None:
            return
        self._more_open = show
        logic.save_options(more_open=show)
        self.more_button.set_open(show)
        panel = self.more_panel

        def done():
            panel.setMaximumHeight(16777215)              # QWIDGETSIZE_MAX: free again
            panel.setVisible(show)
        if not self.isVisible():
            motion.stop(self, 'reveal')
            done()
            return
        start = panel.maximumHeight() if motion.running(self, 'reveal') else (0 if show else panel.height())
        panel.setVisible(True)
        wanted = panel.heightForWidth(self.urls.width())          # its options may wrap onto a second line
        target = (wanted if wanted > 0 else panel.sizeHint().height()) if show else 0
        panel.setMaximumHeight(start)
        motion.tween(self, 'reveal', start, target, lambda value: panel.setMaximumHeight(round(value)),
                     duration=motion.NORMAL, done=done)

    def artwork_dialog(self) -> ArtworkDialog:
        """The SoundCloud artwork window, made the first time it is needed."""
        if self._artwork is None:
            self._artwork = ArtworkDialog(self, self.start_artwork,
                                          lambda: open_folder(self.ctx.guard().folder(safety.ARTWORK), self),
                                          lambda: self.summary.text())
            self._artwork.get_button.setEnabled(not (self.job is not None and self.job.active))
        return self._artwork

    @property
    def art_urls(self):
        return self.artwork_dialog().urls

    @property
    def art_button(self):
        return self.artwork_dialog().get_button

    def show_artwork(self):
        self.artwork_dialog().open()

    def _set_busy(self, busy: bool):
        """While downloads run: Download, its ▾ menu, Get artwork and Clear list are greyed out; Cancel shows."""
        for widget in (self.start_button, self.download_arrow, self.clear_button):
            widget.setEnabled(not busy)
        self.album_action.setEnabled(not busy)
        if self._artwork is not None:
            self._artwork.get_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)

    def _run(self, urls, requests, run_one, name: str, message: str, kind: str = 'download'):
        """Run one job that handles each request in turn, showing progress in the table."""
        base = len(self.batch_urls)
        self.batch_urls.extend(urls)
        self.batch_kinds.extend([kind] * len(urls))
        if kind == 'download':
            for offset, request in enumerate(requests):
                self.requests[base + offset] = request
        self.run_links, self.run_kind, self.run_done = range(base, base + len(urls)), kind, set()
        self.run_counts = {'saved': 0, 'skipped': 0, 'failed': 0}
        for offset, url in enumerate(urls):
            self.url_rows[base + offset] = self._add_row(url, 'Waiting', bold=True)
        guard = self.ctx.guard()
        relay = self.relay
        workers = parallel.download_workers()

        def work(job):
            total = len(requests)
            meter = parallel.Progress(total, job.report)
            finished = []

            def one(number, request):
                job.token.check()
                index = base + number
                job.report(message=f'{number + 1} of {total}: {urls[number]}')

                def on_update(item, index=index, number=number):
                    relay.item.emit(index, id(item), dataclasses.replace(item))
                    meter.set(number, item.progress)

                try:
                    result = run_one(request, guard, on_update=on_update, log=job.log, cancel=job.token)
                except (MultitoolError, OSError) as error:
                    problem = explain(error)    # disk full, access denied…: only this link fails
                    if problem is None or job.token.cancelled:
                        raise
                    result = logic.Result(urls[number], errors=[str(problem)])
                meter.set(number, 100)
                relay.url_done.emit(index, result)
                finished.append(number)
                job.report(message=f'{len(finished)} of {total} link(s) finished')
                return result

            # Several links at once (each is its own yt-dlp); results still arrive per link.
            parallel.run_all(one, requests, workers=workers, cancel=job.token)
            job.token.check()
            return True

        # on_done is connected before the job starts, so a job that ends at once still re-enables the buttons.
        self.job = self.ctx.jobs.submit(name, 'Download', work, on_done=self._job_finished)
        self._set_busy(True)
        self._say(message)
        self._update_force_button(busy=True)

    def _say(self, text: str, error: bool = False):
        """The line at the bottom right: red only for a problem (a run where nothing could be saved)."""
        self.summary.setText(text)
        set_role(self.summary, 'error' if error else 'dim')

    def cancel(self):
        if self.job is not None:
            self.job.cancel()

    def _job_finished(self, _result):
        self._set_busy(False)
        self._update_force_button(busy=False)
        state = self.job.state if self.job else ''
        if state == 'Cancelled':
            self._mark_cancelled()
        counts = self.run_counts
        unfinished = (sum(1 for index in self.run_links if index not in self.run_done)
                      if state == 'Cancelled' else 0)
        text = logic.run_summary(counts['saved'], counts['skipped'], counts['failed'],
                                 artwork=self.run_kind == 'artwork', unfinished=unfinished)
        if state == 'Failed' and self.job.error:
            text += f' {self.job.error.splitlines()[0]}'
        if counts['failed'] or state == 'Failed':
            text += ' Right-click a row → Details… to see why.'
        self._say(text, error=bool(counts['failed'] or state == 'Failed') and not counts['saved'])

    def _mark_cancelled(self):
        """After Cancel, every row that was still waiting or mid-way says so (finished rows keep their result)."""
        link_rows = set(self.url_rows.values())
        for row in range(self.table.rowCount()):
            status = self.table.item(row, 1)
            if status is None:
                continue
            if row in link_rows:
                unfinished = status.text() in ('Waiting', 'Working…')
            else:
                text = status.data(Qt.ItemDataRole.UserRole) or status.text()
                unfinished = not text.startswith(FINISHED) and not status.text().startswith('Failed')
            if unfinished:
                status.setText('Cancelled')
                status.setToolTip('Cancelled')
                status.setData(Qt.ItemDataRole.UserRole, 'Cancelled')
                bar = self.table.cellWidget(row, 2)
                if bar is not None and bar.maximum() == 0:
                    bar.setRange(0, 100)            # stop the "busy" animation
                for column in (3, 4):
                    self.table.item(row, column).setText('')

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
        self.table.setCellWidget(row, 2, CellProgress())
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
            self._refresh_play_button(row)
            if url_row is not None and url_row != row:
                self._refresh_play_button(url_row)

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
        artwork = result.kind == 'artwork'
        if artwork:
            self.artwork_count += len(files)
        else:
            self.link_files[index] = files
        if index in self.run_links:
            self.run_done.add(index)
            self.run_counts['saved'] += len(files)
            self.run_counts['skipped'] += result.skipped
            self.run_counts['failed'] += len(result.errors)
        self._update_send_button()
        parts = [f'{len(files)} artwork saved' if artwork else f'{len(files)} downloaded']
        self.results[index] = result
        if result.already:
            parts.append(f'{result.already} done in the earlier run')
        if result.skipped:
            parts.append(f'{result.skipped} duplicate' if artwork else f'{result.skipped} downloaded before')
            if result.kind == 'download':
                self.skipped_links.add(index)
        if result.errors:
            parts.append(f'{len(result.errors)} failed')
            if result.kind == 'download' and index in self.requests:
                self.failed_links.add(index)
        if row is not None:
            status = self.table.item(row, 1)
            status.setText(', '.join(parts))
            status.setToolTip('\n'.join(result.errors) or status.text())
            bar = self.table.cellWidget(row, 2)
            bar.setRange(0, 100)
            bar.setValue(100)
            if len(result.items) <= 1 and result.errors and not files:
                status.setText(f'Failed: {result.errors[0]}')
            if result.kind == 'album' and files:
                folder = files[0].parent
                cell = self.table.item(row, 5)
                cell.setText(str(Path(safety.ALBUMS, folder.name)))
                cell.setToolTip(str(folder))
                cell.setData(Qt.ItemDataRole.UserRole, str(folder))
            if not artwork:
                self._refresh_play_button(row)

    def _reveal_row(self, index):
        cell = self.table.item(index.row(), 5)
        path = cell.data(Qt.ItemDataRole.UserRole) if cell else None
        if path:
            show_file(path, self)

    def open_results_folder(self):
        """Where the newest download in the list really went (also after the output folder changed in Settings,
        UX-17), else the current output's Downloads or Videos folder."""
        made = [path for index in sorted(self.link_files) for path in self.link_files[index] if path.exists()]
        if made:
            open_folder(made[-1].parent, self)
            return
        open_folder(self.ctx.guard().folder(safety.VIDEOS if self.mode_switch.value() == 'video' else safety.DOWNLOADS),
                    self)

    def open_albums(self):
        """Open Albums in the file manager (it is made the first time, so the button always works)."""
        open_folder(self.ctx.guard().folder(safety.ALBUMS), self)

    def clear_list(self):
        if self.job is not None and self.job.active:      # the button is greyed out meanwhile; this is for safety
            self._say('Wait for the downloads to finish (or cancel them) before clearing the list.')
            return
        self.table.setRowCount(0)
        self.rows.clear()
        self.url_rows.clear()
        self.link_files.clear()
        self._update_send_button()
        self.batch_urls.clear()
        self.batch_kinds.clear()
        self.skipped_links.clear()
        self.failed_links.clear()
        self.requests.clear()
        self.results.clear()
        self._update_force_button(busy=False)

    # ----- results shown in the list (UX-02) -----
    def _link_of(self, row: int) -> int | None:
        """The link a row belongs to: its own (a link's row) or its parent's (a song under a playlist)."""
        own = next((i for i, r in self.url_rows.items() if r == row), None)
        return own if own is not None else next((i for (i, _key), r in self.rows.items() if r == row), None)

    def _row_files(self, row: int) -> list[Path]:
        """The downloaded files a row stands for: a link's row, every file of that link; a song's row, its file.
        Artwork is never sent to Library."""
        index = self._link_of(row)
        if index is None or self.batch_kinds[index] == 'artwork':
            return []
        if self.url_rows.get(index) == row:
            return list(self.link_files.get(index, []))
        cell = self.table.item(row, 5)
        path = cell.data(Qt.ItemDataRole.UserRole) if cell else None
        return [Path(path)] if path else []

    def result_paths(self) -> tuple[list[Path], bool]:
        """The files Send to Library uses: the selected rows' files when they have any, else those of every link in
        the list, still on disk, each once; and whether that is the selection. Cleared rows never come back."""
        def gather(rows):
            found = {}
            for row in rows:
                for path in self._row_files(row):
                    found.setdefault(str(path), path)
            return [path for path in found.values() if path.exists()]
        chosen = gather(sorted({index.row() for index in self.table.selectedIndexes()}))
        if chosen:
            return chosen, True
        return gather(sorted(self.url_rows.values())), False

    def _update_send_button(self):
        paths, selection = self.result_paths()
        count = f' ({len(paths)})' if paths else ''
        self.send_button.setText(f'Send selected to Library{count}' if selection else f'Send all to Library{count}')
        self.send_button.setEnabled(bool(paths))

    def send_to_library(self):
        files, _selection = self.result_paths()
        if files:
            refusal = self.ctx.bus.send('library', files)
            if refusal:
                self._say(refusal, error=True)

    def update_ytdlp(self):
        def work(job):
            job.report(None, 'Updating yt-dlp…')
            return logic.update_ytdlp(log=job.log, cancel=job.token)

        def done(message):
            if message:
                self._say(f'yt-dlp: {message}')

        self.ctx.jobs.submit('Update yt-dlp', 'Download', work, on_done=done,
                             on_failed=lambda error: self._say(error, error=True))

    def can_close(self) -> bool:
        return True
