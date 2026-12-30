"""Download tab."""
from __future__ import annotations

import dataclasses
import math
import time
import traceback
from bisect import bisect_right
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QMenu,
                               QMessageBox, QPlainTextEdit, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from core import links, proc, programs, safety, system, theme
from core.bus import play_note
from core.buttonlayout import ButtonLayout, Groups
from core.details import add_details_action, add_details_key, show_details, table_row_text
from core.errors import Cancelled, MultitoolError, any_file_problem, explain
from core.sendto import add_send_menu, send_files
from core.toolkit import Context
from core.flow import FlowRow
from core.unfold import folded, unfold
from core.widgets import (STATUS_ROLE, ElideMiddleDelegate, EmptyState, FoldButton, MenuButton,
                          Segmented, SplitButton, StatusDelegate, button, confirm, fade_new_rows,
                          file_manager_name, footer, label, open_folder, page,
                          set_icon, set_role, show_file, style_table)

from . import columns, large, logic, progress, rows, texts
from .album_ui import AlbumDialog
from .artwork_ui import ArtworkDialog
from .notice import Notice
from .run import LinkToken, Run
from .unfinished import UnfinishedFile, entry_of, request_of

PAGE_MARGIN = 28         # px left and right of the page
PROGRESS_COLUMN = 2      # the progress bars (painted by progress.ProgressDelegate)
PLAY_COLUMN = 6          # the small Play button of a finished song (or playlist, or album)
KEEP_LINKS_MS = 1000     # at most this long after a song was saved the file of unfinished links knows it
UPDATE_EVERY = 0.1       # s: a downloading song's row (and the overall bar) changes at most 10 times a second
CLIPBOARD_MOST = 20_000  # characters: a longer text on the clipboard is not searched for links
LINKS_IN_TIP = 12        # so many unfinished links are listed in the offer's tooltip


def column_names() -> list[str]:
    """The table's headers in the language in use; the last column (the Play buttons) has none."""
    return [*texts.COLUMNS, '']


def finished_statuses() -> tuple[str, ...]:
    """The starts of the row statuses that are a final result; any other status after Cancel becomes "Cancelled"."""
    return (texts.STATUS_DONE, texts.STATUS_DOWNLOADED, texts.STATUS_SKIPPED, texts.STATUS_FAILED,
            texts.STATUS_SAME_COVER, texts.STATUS_CANCELLED)


class _Relay(QObject):
    """Carries updates from the download thread to the window."""
    item = Signal(int, object, object)    # url index, item key, Item snapshot
    url_done = Signal(int, object)        # url index, Result


def fetch(request: logic.Request | logic.Album, guard, **kw) -> logic.Result:
    """Download what was asked for: a link, or an album."""
    return (logic.download_album if isinstance(request, logic.Album) else logic.download)(request, guard, **kw)


class LinkBox(QPlainTextEdit):
    """The link box with Paste inside its top-right corner; the links wrap before they reach it."""

    GAP = 6                                         # px between Paste and the box's edges

    def __init__(self, paste):
        super().__init__()
        self.paste_button = button(texts.PASTE, paste, None, texts.PASTE_TIP, icon='paste')
        self.paste_button.setParent(self)
        theme.bind(self, self._fit_paste)               # another skin's letters make Paste wider or narrower
        # a scroll bar appearing (many links) moves the viewport: Paste moves with it
        self.verticalScrollBar().rangeChanged.connect(lambda *_: QTimer.singleShot(0, self._place_paste))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_paste()

    def _fit_paste(self):
        self.setViewportMargins(0, 0, self.paste_button.sizeHint().width() + 2 * self.GAP, 0)
        self._place_paste()

    def _place_paste(self):
        hint = self.paste_button.sizeHint()
        right = self.viewport().geometry().right() + 1          # Paste sits in the margin right of the text
        self.paste_button.setGeometry(right + self.GAP, self.GAP, hint.width(), hint.height())
        self.paste_button.raise_()


class DownloaderTab(QWidget):
    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)      # the window builds it inside its page stack (v.8.6.1)
        page(self)
        self.ctx = ctx
        self.relay = _Relay()
        self.relay.item.connect(self._on_report)
        self.relay.url_done.connect(self._on_url_done)
        self.job = None
        self._busy = False
        self.song_order: dict[int, list] = {}             # url index -> the playlist numbers of the songs under it
        self.single: dict[int, tuple] = {}                # url index -> (item key, Item): its one song, in its own row
        self.song_progress: dict[int, dict] = {}          # url index -> {item key: 0-100}, for its own row's bar
        # yt-dlp reports a downloading song's progress many times a second (one line each): those reports wait here
        # and show together at most every UPDATE_EVERY seconds; anything else (a new song, done, failed) shows at once.
        self._waiting: dict[tuple[int, object], logic.Item] = {}
        self._waiting_timer = QTimer(self)
        self._waiting_timer.setSingleShot(True)
        self._waiting_timer.setInterval(round(UPDATE_EVERY * 1000))
        self._waiting_timer.timeout.connect(self._show_waiting)

        self.link_files: dict[int, list[Path]] = {}       # link index -> the files its download made (shown rows only)
        self.batch_urls: list[str] = []
        self.batch_kinds: list[str] = []                  # 'download' or 'artwork', per link
        self.skipped_links: set[int] = set()              # links with songs skipped (history, or file already there)
        self.failed_links: set[int] = set()               # links with songs that failed
        self.unfinished_links: set[int] = set()           # links that Cancel stopped, or that never started: Continue
        self.requests: dict[int, logic.Request | logic.Album] = {}      # link index -> what was asked for (the "again" buttons reuse it)
        self.results: dict[int, logic.Result] = {}        # link index -> how it went (which songs to leave out)
        self.tasks: dict[int, tuple] = {}                 # link index -> (link, what was asked for, how to run it)
        self.saved_ids: dict[int, list[str]] = {}         # link index -> the archive names of the songs saved so far
        self.unfinished = UnfinishedFile(Path(ctx.settings.path).parent)    # links not finished, for the next start
        self._left_over: list[dict] | None = None         # those of the last time that nobody decided about; None: not read
        self._left_over_busy = False                      # the file could not be read, and the log says so
        self._keep_timer = QTimer(self)
        self._keep_timer.setSingleShot(True)
        self._keep_timer.setInterval(KEEP_LINKS_MS)
        self._keep_timer.timeout.connect(self._keep_links)
        self._hint_ytdlp = True                           # an old yt-dlp is mentioned after a failure (until updated)
        self._counting: list[tuple] = []                  # (requests, job) whose songs are counted before they start
        self._next: list[int] = []                        # links for which the running job was just too late
        self.artwork_count = 0
        # The run in progress (or the last one): its links and what came of them, for the summary line.
        self.running = False
        self.run_links: list[int] = []
        self.run_kind = 'download'
        self.run_done: set[int] = set()
        self.run_stopped: set[int] = set()                # its links that were cancelled
        self.tokens: dict[int, LinkToken] = {}            # link index -> what cancels just that link
        self.run_counts = {'saved': 0, 'skipped': 0, 'failed': 0}

        opts = logic.options()
        across = QHBoxLayout(self)          # the page, and beside it the column of the "Side column" button layout
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        page_box = QVBoxLayout()            # the page, then the bottom strip behind a line (style tile, v.8.5.0)
        across.addLayout(page_box, 1)
        page_box.setContentsMargins(0, 0, 0, 0)
        page_box.setSpacing(0)
        layout = QVBoxLayout()
        layout.setContentsMargins(PAGE_MARGIN, 8, PAGE_MARGIN, 16)
        layout.setSpacing(12)
        page_box.addLayout(layout, 1)
        self.urls = LinkBox(self.paste)
        self.urls.setAccessibleName(texts.LINKS_NAME)
        self.urls.setPlaceholderText(texts.LINKS_PLACEHOLDER)
        self.urls.setFixedHeight(92)
        self.paste_button = self.urls.paste_button
        self.urls.textChanged.connect(self._link_box_edited)
        layout.addWidget(self.urls)

        # One row (redesign step 5): what to download and More options on the left, Download with its ▾ menu on the
        # right; in a narrow window they wrap onto another line instead of cutting words off (UX-11).
        options = FlowRow(spacing=10)
        self.mode_switch = Segmented([('audio', texts.MODE_AUDIO), ('video', texts.MODE_VIDEO)], opts['mode'])
        self.mode_switch.on_change(lambda _value: self._mode_changed())
        # the format, and beside it its quality where it has one; Audio and Video each have their own two
        self.rule = self._choice(texts.FORMAT_NAME, texts.AUDIO_RULES, 'format', texts.AUDIO_TIPS)
        self.audio_quality = self._choice(texts.AUDIO_QUALITY_NAME, texts.AUDIO_QUALITIES, 'audio_quality')
        self.video_format = self._choice(texts.VIDEO_FORMAT_NAME, texts.VIDEO_FORMATS, 'video_format', texts.VIDEO_TIPS)
        self.quality = self._choice(texts.QUALITY_NAME, texts.VIDEO_QUALITIES, 'video_quality')
        self.quality.setToolTip(texts.QUALITY_TIP)
        self.rule.currentIndexChanged.connect(self._mode_changed)
        self.more_button = FoldButton(texts.MORE_OPTIONS, self.toggle_more, texts.MORE_OPTIONS_TIP)
        self.cancel_button = button(texts.CANCEL, self.cancel, 'danger', icon='close')
        self.cancel_button.setVisible(False)
        self.download = SplitButton(texts.DOWNLOAD, self.start, texts.DOWNLOAD_MENU_NAME)
        self.start_button = self.download.main
        set_icon(self.start_button, 'downloader')
        self.download_arrow = self.download.arrow
        self.album_action = self.download_arrow.add_action(
            texts.ALBUM_ACTION, self.start_album, texts.ALBUM_ACTION_TIP)
        under = QVBoxLayout()               # the row and what folds out under it: no space of its own between them
        under.setSpacing(0)
        under.addLayout(options)
        layout.addLayout(under)

        # ----- More options: folds out under the row (remembered) -----
        self.more_panel = QFrame()
        self.more_panel.setProperty('role', 'panel')
        more = FlowRow(self.more_panel, spacing=10)
        more.setContentsMargins(12, 10, 12, 10)
        self.playlist = QComboBox()
        self.playlist.setAccessibleName(texts.PLAYLIST_NAME)
        for key in (logic.PLAYLIST_ASK, logic.PLAYLIST_VIDEO, logic.PLAYLIST_ALL):
            self.playlist.addItem(texts.PLAYLIST_CHOICES[key], key)
        self.playlist.setCurrentIndex(max(0, self.playlist.findData(opts['playlist'])))
        self.playlist.setToolTip(texts.PLAYLIST_TIP)
        self.playlist.currentIndexChanged.connect(lambda: logic.save_options(playlist=self.playlist.currentData()))
        more.addWidget(self.playlist)
        self.artwork_button = button(texts.ARTWORK_BUTTON, self.show_artwork, None, texts.ARTWORK_BUTTON_TIP,
                                     icon='image')
        more.addWidget(self.artwork_button)
        divider = QFrame()
        divider.setProperty('role', 'divider')
        divider.setFixedSize(1, 24)
        more.addWidget(divider)
        self.update_button = button(texts.UPDATE_YTDLP, self.update_ytdlp, 'ghost', texts.UPDATE_YTDLP_TIP,
                                    icon='refresh')
        more.addWidget(self.update_button)
        self.tidy = QCheckBox(texts.TIDY)
        self.tidy.setToolTip(texts.TIDY_TIP)
        self.tidy.setChecked(bool(opts['tidy']))
        self.tidy.toggled.connect(lambda on: logic.save_options(tidy=on))
        more.addWidget(self.tidy)
        self.playlist_file = QCheckBox(texts.PLAYLIST_FILE)
        self.playlist_file.setToolTip(texts.PLAYLIST_FILE_TIP)
        self.playlist_file.setChecked(bool(opts['playlist_file']))
        self.playlist_file.toggled.connect(lambda on: logic.save_options(playlist_file=on))
        more.addWidget(self.playlist_file)
        self.more_fold = folded(self.more_panel, layout.spacing())
        under.addWidget(self.more_fold)
        self._more_open = bool(opts['more_open'])
        self.more_fold.setVisible(self._more_open)
        self.more_button.set_open(self._more_open)
        self._artwork: ArtworkDialog | None = None

        self.left_over = Notice(self.continue_left_over, texts.LEFT_OVER_CONTINUE, texts.LEFT_OVER_CONTINUE_TIP,
                                'downloader', self.forget_left_over, texts.LEFT_OVER_FORGET, texts.LEFT_OVER_FORGET_TIP)
        layout.addWidget(self.left_over)
        self.old_ytdlp = Notice(self.update_ytdlp, texts.UPDATE_YTDLP, texts.UPDATE_YTDLP_TIP, 'refresh',
                                self._stop_ytdlp_hint, texts.NOT_NOW, texts.OLD_YTDLP_NOT_NOW_TIP)
        layout.addWidget(self.old_ytdlp)

        self.table = QTableWidget(0, len(texts.COLUMNS) + 1)
        self.url_rows = rows.RowMap(self.table, lambda index: index, own=True)          # url index -> table row
        self.rows = rows.RowMap(self.table, lambda key: key[0])     # (url index, item key) -> table row
        self.table.setAccessibleName(texts.LIST_NAME)
        self.table.setHorizontalHeaderLabels(column_names())
        style_table(self.table)
        fade_new_rows(self.table)               # new downloads fade in, their progress bars too (v.8.2.0)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setItemDelegateForColumn(1, StatusDelegate(self.table))          # Failed / Done: icon + word
        self.progress_delegate = progress.ProgressDelegate(self.table, PROGRESS_COLUMN)   # bars, not widgets (v.8.6.1)
        self.table.setItemDelegateForColumn(PROGRESS_COLUMN, self.progress_delegate)
        self.table.setItemDelegateForColumn(5, ElideMiddleDelegate(self.table))     # long file names: …middle…
        self.table.setItemDelegateForColumn(0, columns.TitleDelegate(self.table))
        self.columns = columns.list_columns(self.table, column_names(),
                                            button(texts.PLAY_BUTTON, None, 'ghost', icon='play'))
        self.table.doubleClicked.connect(self._reveal_row)
        self.table.itemSelectionChanged.connect(self._update_send_button)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        add_details_key(self.table, self.show_row_details)
        EmptyState(self.table, texts.LIST_EMPTY, 'downloader')
        layout.addWidget(self.table, 1)

        # The bottom strip, behind a line: Open folder ▾, Send to Library, the "again" buttons when there is something
        # to retry or skip (they wrap onto another line when too wide), and Clear list on the right.
        strip, foot = footer(PAGE_MARGIN)
        bottom = FlowRow(spacing=6)
        self.folder_button = MenuButton(texts.OPEN_FOLDER, None, texts.OPEN_FOLDER_TIP, up=True)
        self.folder_button.add_action(texts.OUTPUT_FOLDER, self.open_results_folder, texts.OUTPUT_FOLDER_TIP)
        self.folder_button.add_action(texts.ALBUMS_FOLDER, self.open_albums, texts.ALBUMS_FOLDER_TIP)
        self.send_button = button(texts.SEND_TO_LIBRARY, self.send_to_library, None, texts.SEND_TO_LIBRARY_TIP,
                                  icon='library')
        self.send_button.setEnabled(False)
        self.retry_button = button(texts.RETRY_FAILED, self.retry_failed, None, texts.RETRY_FAILED_TIP, icon='refresh')
        self.retry_button.setVisible(False)
        self.continue_button = button(texts.CONTINUE, self.continue_cancelled, None, texts.CONTINUE_TIP,
                                      icon='downloader')
        self.continue_button.setVisible(False)
        self.force_button = button(texts.FORCE, self.force_download, None, texts.FORCE_TIP, icon='downloader')
        self.force_button.setVisible(False)
        self.clear_button = button(texts.CLEAR_LIST, self.clear_list, 'ghost', texts.CLEAR_LIST_TIP, icon='clear')
        foot.addLayout(bottom)
        self.summary = label('', 'dim', wrap=True)              # its own line: a long summary never squeezes buttons
        foot.addWidget(self.summary)
        page_box.addWidget(strip)
        self.buttons = ButtonLayout(self, ctx.settings, 'downloader', Groups(
            add=[], edit=[self.clear_button], own=[],
            fixed=[self.mode_switch, self.rule, self.audio_quality, self.video_format, self.quality, self.more_button],
            results=[self.folder_button, self.send_button, self.retry_button, self.continue_button, self.force_button],
            finish=[self.cancel_button, self.download], needed=[self.cancel_button],
            short={self.more_button: texts.MORE_SHORT, self.folder_button: texts.FOLDER_SHORT,
                   self.send_button: texts.SEND_SHORT.format(count='')},
            longest=max(texts.DOWNLOAD, texts.ADD_TO_DOWNLOADS, key=len)),
            across=across, top=options, foot=bottom, foot_box=foot, status=self.summary, margins=2 * PAGE_MARGIN)
        self._mode_changed()

        try:
            imported = logic.import_old_archives()
            if imported:
                ctx.log(f'Imported {imported} entries from the old downloaders’ archives (they were only read).')
        except OSError as error:
            ctx.log(f'Could not import old archives: {error}')

    @staticmethod
    def _choice(name: str, choices: dict, option: str, tips: dict | None = None) -> QComboBox:
        """A drop-down that remembers what is chosen; ``tips``: what each choice is good for (also the box's own tooltip)."""
        box = QComboBox()
        box.setAccessibleName(name)
        for key, words in choices.items():
            box.addItem(words, key)
            if tips:
                box.setItemData(box.count() - 1, tips[key], Qt.ItemDataRole.ToolTipRole)
        box.setCurrentIndex(max(0, box.findData(logic.options()[option])))

        def chosen():
            box.setToolTip(tips[box.currentData()] if tips else name)
        chosen()
        box.currentIndexChanged.connect(lambda: (chosen(), logic.save_options(**{option: box.currentData()})))
        return box

    # ----- input -----
    def paste(self):
        text = QGuiApplication.clipboard().text()
        urls = logic.parse_urls(text)
        if urls:
            current = self.urls.toPlainText().strip()
            self.urls.setPlainText((current + '\n' if current else '') + '\n'.join(urls))
        else:
            self._say(texts.CLIPBOARD_EMPTY)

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
        self.rule.setVisible(audio)
        self.audio_quality.setVisible(audio and self.rule.currentData() == 'mp3')
        self.video_format.setVisible(not audio)
        self.quality.setVisible(not audio)
        self.tidy.setEnabled(audio)
        self.buttons.fit()                      # the two lists are not equally wide
        logic.save_options(mode='audio' if audio else 'video')

    # ----- running -----
    def _playlist_choices(self, urls: list[str]) -> dict[str, str]:
        """PLAYLIST_VIDEO or PLAYLIST_ALL for every link that is a video inside a playlist, asked once for all of them
        (v.8.10.0; "Ask for each" goes one by one). Raises KeyError if the user cancelled."""
        both = [url for url in urls if logic.is_video_in_playlist(url)]
        choice = self.playlist.currentData()
        if len(both) > 1 and choice == logic.PLAYLIST_ASK:
            choice = self._ask_playlist(texts.PLAYLIST_ASK_MANY.format(count=len(both), total=len(urls)),
                                        texts.PLAYLIST_JUST_VIDEOS, texts.PLAYLIST_WHOLES, texts.PLAYLIST_EACH)
        return {url: choice if choice != logic.PLAYLIST_ASK else self._ask_playlist(
            texts.PLAYLIST_ASK_TEXT.format(url=url), texts.PLAYLIST_JUST_VIDEO, texts.PLAYLIST_WHOLE) for url in both}

    def _ask_playlist(self, text: str, just_text: str, whole_text: str, each_text: str = '') -> str:
        box = QMessageBox(self)
        box.setWindowTitle(texts.PLAYLIST_ASK_TITLE)
        box.setText(text)
        just = box.addButton(just_text, QMessageBox.ButtonRole.AcceptRole)
        whole = box.addButton(whole_text, QMessageBox.ButtonRole.AcceptRole)
        each = box.addButton(each_text, QMessageBox.ButtonRole.AcceptRole) if each_text else None
        box.addButton(QMessageBox.StandardButton.Cancel)
        remember = QCheckBox(texts.PLAYLIST_REMEMBER)
        box.setCheckBox(remember)
        box.exec()
        clicked = box.clickedButton()
        if clicked is not None and clicked is each:
            return logic.PLAYLIST_ASK
        if clicked not in (just, whole):
            raise KeyError('cancelled')
        choice = logic.PLAYLIST_VIDEO if clicked is just else logic.PLAYLIST_ALL
        if remember.isChecked():
            self.playlist.setCurrentIndex(self.playlist.findData(choice))
        return choice

    def _take_links(self) -> str:
        """The links in the box are on their way: only the lines without a link stay in it, and are named."""
        left = links.find(self.urls.toPlainText()).others
        self.urls.setPlainText('\n'.join(left))
        return ' ' + texts.LINES_WITHOUT_LINK.format(count=len(left)) if left else ''

    def start(self):
        """Download the links in the box, or add them to those that are downloading."""
        urls = logic.parse_urls(self.urls.toPlainText())
        if not urls:
            self._say(texts.PASTE_FIRST, error=True)
            return
        try:
            playlists = self._playlist_choices(urls)
        except KeyError:
            return
        requests = {}                               # the same playlist or video behind two links: once
        for url in urls:
            request = logic.Request(url, self.mode_switch.value(), self.rule.currentData(), playlists.get(url),
                                    quality=self.quality.currentData(), tidy=self.tidy.isChecked(),
                                    playlist_file=self.playlist_file.isChecked(),
                                    audio_quality=self.audio_quality.currentData(), video_format=self.video_format.currentData())
            requests.setdefault(logic.asked_for(request), request)
        new = self._not_under_way(requests.values())
        left = self._take_links()
        if not new:
            self._say(texts.ALREADY_UNDER_WAY.format(count=len(requests)) + left)
            return
        if any(large.may_be(request) for request in new):
            self._count_first(new, left)
        else:
            self._download(new, left)

    def _download(self, new: list[logic.Request], left: str = ''):
        self._run([r.url for r in new], new, fetch, texts.JOB_DOWNLOAD.format(count=len(new)),
                  (texts.MSG_ADDED.format(count=len(new)) if self.running else texts.MSG_DOWNLOADING) + left)

    # ----- a question before very many songs (``large.py``) -----
    def _count_first(self, requests: list[logic.Request], left: str):
        """Count the songs of the links that can hold many, in the background; then ask once for all of them, if any holds
        too many, and start. Cancel puts the links back into the box."""
        unsure = [request for request in requests if large.may_be(request)]

        def counted(counts):
            if self.ctx.jobs.stopping:              # the app is closing: the links are offered at the next start
                return
            self._counting = [entry for entry in self._counting if entry[0] is not requests]
            self.cancel_button.setVisible(self._busy or bool(self._counting))
            many = [(request, count) for request, count in zip(unsure, counts or []) if count > large.MOST]
            chosen = [] if job.state == 'Cancelled' else self._ask_large(requests, many) if many else requests
            if not chosen:
                self.urls.setPlainText('\n'.join([*(r.url for r in requests), self.urls.toPlainText()]).strip())
                self._say(texts.COUNT_CANCELLED)
            elif new := self._not_under_way(chosen):
                self._download(new, left)
            self._links_changed()
        job = self.ctx.jobs.submit(texts.JOB_COUNT.format(count=len(unsure)), 'Download',
                                   lambda job: large.count_all(unsure, job.log, job.token, self.ctx.guard()), on_done=counted, start=False,
                                   ask_before_close=False)
        self._counting.append((requests, job))
        self.cancel_button.setVisible(True)
        self._say(texts.COUNTING + left)
        self._links_changed()
        job.start()

    def _ask_large(self, requests: list, many: list[tuple]) -> list:
        """The links to download: all of them, only the others, or none (Cancel)."""
        box = QMessageBox(self)
        box.setWindowTitle(texts.LARGE_TITLE)
        lines = [(texts.LARGE_LINE_OVER if count > large.COUNT_TO else texts.LARGE_LINE).format(
            files=f'{min(count, large.COUNT_TO):,}', url=request.url) for request, count in many]
        box.setText(texts.LARGE_ASK.format(count=len(many), most=large.MOST, lines='\n'.join(
            lines[:LINKS_IN_TIP] + ['…'] * (len(lines) > LINKS_IN_TIP))))
        every = box.addButton(texts.LARGE_ALL, QMessageBox.ButtonRole.AcceptRole)
        others = [request for request in requests if all(request is not one for one, _count in many)]
        rest = box.addButton(texts.LARGE_OTHERS, QMessageBox.ButtonRole.AcceptRole) if others else None
        box.setDefaultButton(box.addButton(QMessageBox.StandardButton.Cancel))
        box.exec()
        clicked = box.clickedButton()
        return requests if clicked is every else others if rest is not None and clicked is rest else []

    def _under_way(self) -> list[int]:
        """The links that download now or wait for it."""
        return [index for index in self.run_links if self.running and index not in self.run_done | self.run_stopped]

    def _not_under_way(self, requests) -> list:
        busy = {logic.asked_for(self.requests[index]) for index in self._under_way()
                if self.batch_kinds[index] == 'download'}
        busy |= {logic.asked_for(request) for waiting, _job in self._counting for request in waiting}
        return [r for r in requests if isinstance(r, logic.Album) or logic.asked_for(r) not in busy]

    # ----- links that were not finished, kept for the next start (``unfinished.py``) -----
    def _entries(self) -> list[dict]:
        """What is not finished: what runs or waits, what Continue cancelled would do, and what an earlier session left."""
        found = [entry_of(request) for waiting, _job in self._counting for request in waiting]
        for index in sorted({*self._under_way(), *self.unfinished_links} & self.requests.keys()):
            request = self._rest_of(index) if index in self.unfinished_links else self.requests[index]
            if index in self.saved_ids and isinstance(request, logic.Request):
                request = dataclasses.replace(request, done=tuple(dict.fromkeys((*request.done, *self.saved_ids[index]))))
            found.append(entry_of(request))
        return [*(self._left_over or []), *found]

    def _keep_links(self):
        self._look_for_left_over()
        if self._left_over is None:                 # what is in the file is not known yet: not written over
            return
        self._keep_timer.stop()
        self.unfinished.write_later(self._entries(), lambda error: self.ctx.log(texts.LINKS_NOT_KEPT.format(reason=error)))

    def _links_changed(self):
        if not self._keep_timer.isActive():
            self._keep_timer.start()

    def showEvent(self, event):     # noqa: N802 (Qt's name)
        super().showEvent(event)
        self._look_for_left_over()
        self._offer_clipboard()

    def changeEvent(self, event):   # noqa: N802 (Qt's name)
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isVisible() and self.isActiveWindow():
            self._offer_clipboard()         # back from the browser, maybe with a link

    def _offer_clipboard(self):
        """An empty link box says when a new link is on the clipboard; only Paste puts it in. Not on a Mac: macOS may ask
        the owner for permission each time an app looks at the clipboard by itself."""
        words = texts.LINKS_PLACEHOLDER
        if not system.IS_MAC and not self.urls.toPlainText():
            text = QGuiApplication.clipboard().text()
            found = links.find(text).urls if len(text) <= CLIPBOARD_MOST else []
            shown = {links.same(url) for url in self.batch_urls}
            new = [url for url in found if links.same(url) not in shown]
            if new:
                first = new[0] if len(new[0]) <= 60 else f'{new[0][:35]}…{new[0][-24:]}'
                words += '\n' + texts.ON_CLIPBOARD.format(count=len(new), link=first)
        self.urls.setPlaceholderText(words)

    def _look_for_left_over(self):
        """Once, when the page is first shown (not while the app starts)."""
        if self._left_over is None:
            try:
                self._left_over = self.unfinished.read()
            except OSError as error:                # in use for a moment: again soon
                if not self._left_over_busy:
                    self.ctx.log(texts.LINKS_NOT_READ.format(reason=error))
                self._left_over_busy = True
                self._keep_timer.start()
                return
            self._offer_left_over()

    def _offer_left_over(self):
        names = [entry.get('name') or entry.get('url') for entry in self._left_over]
        tip = '\n'.join(names[:LINKS_IN_TIP] + ['…'] * (len(names) > LINKS_IN_TIP))
        self.left_over.say(texts.LEFT_OVER.format(count=len(names)) if names else '', tip)

    def continue_left_over(self):
        entries, self._left_over = self._left_over, []
        self._offer_left_over()
        requests = self._not_under_way([request_of(entry) for entry in entries])
        if not requests:
            self._links_changed()
            return
        self._run([r.name if isinstance(r, logic.Album) else r.url for r in requests], requests, fetch,
                  texts.JOB_DOWNLOAD.format(count=len(requests)),
                  texts.AGAIN_CONTINUE_LEFT_MSG + (' ' + texts.LEFT_OVER_COVER if any(e.get('cover') for e in entries) else ''))

    def forget_left_over(self):
        if confirm(self, texts.LEFT_OVER_FORGET_TITLE, texts.LEFT_OVER_FORGET_CONFIRM.format(count=len(self._left_over))):
            self._left_over = []
            self._offer_left_over()
            self._links_changed()

    def shutdown(self):
        """The app closes: what is unfinished now is offered at the next start."""
        self._keep_timer.stop()
        self._keep_timer.blockSignals(True)         # (the downloads that are stopped now change nothing any more)
        if self._left_over_busy:                    # one more try
            self._look_for_left_over()
        if self._left_over is not None:
            try:
                self.unfinished.write(self._entries())
            except OSError as error:
                self.ctx.log(texts.LINKS_NOT_KEPT.format(reason=error))

    # ----- the "again" buttons (UX-10): the original request, never a skip -----
    def download_again(self, index: int):
        """Download a whole link again, exactly as first asked for, whatever the controls say now. Nothing is skipped:
        not by the download history, and a song whose file is still there gets a new copy ("name (1)")."""
        self._again([index], lambda i: logic.again(self.requests[i]), texts.AGAIN_DOWNLOAD, texts.AGAIN_DOWNLOAD_MSG)

    def retry_failed(self):
        """Every link (and album) with failed songs, as first asked for; the songs that worked are left out."""
        self._again(sorted(self.failed_links), self._retry_of, texts.RETRY_FAILED, texts.AGAIN_RETRY_MSG)

    def _retry_of(self, index: int) -> logic.Request | logic.Album:
        request, result = self.requests[index], self.results[index]
        return logic.retry_album(request, result) if isinstance(request, logic.Album) else logic.retry(request, result)

    def continue_cancelled(self):
        """Every link that Cancel stopped, as first asked for, without the songs that were saved."""
        self._again(sorted(self.unfinished_links), self._rest_of, texts.CONTINUE, texts.AGAIN_CONTINUE_MSG)

    def _rest_of(self, index: int) -> logic.Request | logic.Album:
        return logic.proceed(self.requests[index], self.results.get(index) or logic.Result(self.batch_urls[index]))

    def force_download(self):
        """Every link with skipped songs, as first asked for, downloading them anyway (new copies if still there);
        the songs that worked are left out."""
        self._again(sorted(self.skipped_links), lambda i: logic.retry(self.requests[i], self.results[i]),
                    texts.FORCE, texts.AGAIN_FORCE_MSG)

    def _again(self, indexes: list[int], make, title: str, message: str):
        indexes = [i for i in indexes if i in self.requests]
        if not indexes:
            return
        if self.running:
            self._say(texts.WAIT_FOR_DOWNLOADS)
            return
        requests = [make(i) for i in indexes]
        for index in indexes:                               # they are being fetched now
            self.skipped_links.discard(index)
            self.failed_links.discard(index)
            self.unfinished_links.discard(index)
        self._run([r.name if isinstance(r, logic.Album) else r.url for r in requests], requests, fetch,
                  texts.JOB_AGAIN.format(title=title, count=len(requests)), message)

    def _update_force_button(self, busy: bool):
        """Retry failed / Continue cancelled / Download skipped again: shown only when there is something to do, with how
        many songs (links for Continue); greyed out while downloads are running."""
        failed = sum(len(self.results[i].missing or self.results[i].errors) for i in self.failed_links if i in self.results)
        skipped = sum(self.results[i].skipped for i in self.skipped_links if i in self.results)
        say, stopped = self.buttons.say, len(self.unfinished_links)
        say(self.retry_button, texts.RETRY_FAILED_N.format(count=failed) if failed else texts.RETRY_FAILED,
            texts.RETRY_SHORT.format(count=failed))
        say(self.force_button, texts.FORCE_N.format(count=skipped) if skipped else texts.FORCE,
            texts.FORCE_SHORT.format(count=skipped))
        say(self.continue_button, texts.CONTINUE_N.format(count=stopped), texts.CONTINUE_SHORT.format(count=stopped))
        for widget, indexes in ((self.retry_button, self.failed_links), (self.continue_button, self.unfinished_links),
                                (self.force_button, self.skipped_links)):
            widget.setVisible(bool(indexes))
            widget.setEnabled(not busy)
        self.buttons.fit()

    def _add_retry(self, menu: QMenu, index: int):
        """Continue this link, or Retry failed songs, on the right-click menu of a link that needs it."""
        for indexes, text, make, title, message in (
                (self.unfinished_links, texts.MENU_CONTINUE, self._rest_of, texts.CONTINUE, texts.AGAIN_CONTINUE_MSG),
                (self.failed_links, texts.MENU_RETRY_FAILED, self._retry_of, texts.RETRY_FAILED, texts.AGAIN_RETRY_MSG)):
            if index in indexes:
                action = QAction(text, menu)
                action.triggered.connect(lambda _=False, m=make, t=title, s=message: self._again([index], m, t, s))
                action.setEnabled(not self.running)
                menu.addAction(action)

    def cancel_link(self, index: int):
        """Stop one link; the others go on. What was saved stays, and Continue cancelled fetches the rest later."""
        if index not in self._under_way():
            return
        if index in self._next or self.run.drop(index):         # it has not started
            self._next = [other for other in self._next if other != index]
            self._on_url_done(index, logic.Result(self.batch_urls[index], cancelled=True))
        else:
            self.tokens[index].cancel()

    def _add_show_file(self, menu: QMenu, row: int):
        path = self.table.item(row, 5).data(Qt.ItemDataRole.UserRole)
        if path:
            action = QAction(texts.MENU_SHOW_FILE.format(manager=file_manager_name()), menu)
            action.triggered.connect(lambda: show_file(path, self))
            menu.addAction(action)

    def _add_cancel(self, menu: QMenu, index: int):
        if index in self._under_way():
            action = QAction(texts.MENU_CANCEL_LINK, menu)
            action.triggered.connect(lambda: self.cancel_link(index))
            menu.addAction(action)

    def _add_send(self, menu: QMenu):
        if self._selected_files():
            add_send_menu(menu, self.ctx.bus, 'downloader', self.send_selected)

    def _context_menu(self, point):
        row = self.table.rowAt(point.y())
        menu = QMenu(self)
        if row < 0:
            self._open_menu(menu, point)
            return
        index = rows.own_link(self.table, row)
        if index is None or self.batch_kinds[index] != 'download':
            if self._playable(row):                     # a song under a playlist, or an album row
                for text, now in ((texts.MENU_PLAY, True), (texts.MENU_ADD_TO_QUEUE, False)):
                    action = QAction(text, menu)
                    action.triggered.connect(lambda _=False, now=now: self.play_row(row, now))
                    menu.addAction(action)
                self._add_send(menu)
                menu.addSeparator()
            if index is not None:                       # an album with songs that failed
                self._add_cancel(menu, index)
                self._add_retry(menu, index)
            self._add_show_file(menu, row)
            add_details_action(menu, lambda: self.show_row_details(row))
            self._open_menu(menu, point)
            return
        url = self.batch_urls[index]
        if self._playable(row):
            for text, now in ((texts.MENU_PLAY, True), (texts.MENU_ADD_TO_QUEUE, False)):
                action = QAction(text, menu)
                action.triggered.connect(lambda _=False, now=now: self.play_row(row, now))
                menu.addAction(action)
            self._add_send(menu)
            menu.addSeparator()
        busy = self.running
        self._add_cancel(menu, index)
        self._add_retry(menu, index)
        again = QAction(texts.MENU_DOWNLOAD_AGAIN, menu)
        again.triggered.connect(lambda: self.download_again(index))
        again.setEnabled(not busy and index in self.requests)
        menu.addAction(again)
        self._add_show_file(menu, row)
        copy = QAction(texts.MENU_COPY_LINK, menu)
        copy.triggered.connect(lambda: QGuiApplication.clipboard().setText(url))
        menu.addAction(copy)
        add_details_action(menu, lambda: self.show_row_details(row))
        self._open_menu(menu, point)

    def _open_menu(self, menu: QMenu, point):
        self.buttons.add_lines(menu)                    # button layout "Minimal": the page's hidden buttons too
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(point))

    def show_row_details(self, row: int | None = None):
        """The Details window of a row (the current row when none is given): its whole status, every error of its
        link, the link itself and the saved file, readable without hovering. A sign-in problem offers Open Settings."""
        row = self.table.currentRow() if row is None else row
        if not 0 <= row < self.table.rowCount():
            return None
        title = self.table.item(row, 0).text().strip(' ↳')
        status = self.table.item(row, 1)
        index = rows.own_link(self.table, row)
        lines = [table_row_text(self.table, row)]
        if index is not None and self.batch_urls[index] != title:
            lines.append(texts.DETAILS_LINK.format(url=self.batch_urls[index]))
        file = self.table.item(row, 5).data(Qt.ItemDataRole.UserRole)
        if file:
            lines.append(texts.DETAILS_SAVED_AS.format(file=file))
        details = '\n'.join(lines)
        action = None
        if logic.is_sign_in_problem(details):
            action = (texts.OPEN_SETTINGS, lambda: self.ctx.bus.show_tool.emit('settings'))
        return show_details(self, texts.DETAILS_TITLE, f'{title}: {status.text() if status else ""}', details, action)

    # ----- playing -----
    def _playable(self, row: int) -> list[str]:
        """The files (or the album folder) a row stands for that exist now: its own File cell, or, for a
        playlist's or link's own row, the File cells of its songs, in the playlist's order."""
        def cell_path(r):
            cell = self.table.item(r, 5)
            path = cell.data(Qt.ItemDataRole.UserRole) if cell else None
            return path if path and Path(path).exists() else None
        link = rows.link_of(self.table, row)
        if link is not None and self.batch_kinds[link] == 'artwork':      # pictures are never played
            return []
        own = cell_path(row)
        if own:
            return [own]
        if rows.own_link(self.table, row) is None:
            return []
        songs = range(row + 1, row + 1 + len(self.song_order.get(link, [])))
        return [p for p in (cell_path(r) for r in songs) if p]

    def _add_play_button(self, row: int):
        """A Play button in the last column, once a song of the row was saved. Whether it is still there is looked up
        when it is pressed: looking for every song after each one made long playlists stutter (v.8.10.0)."""
        if self.table.cellWidget(row, PLAY_COLUMN) is None:
            play = button(texts.PLAY_BUTTON, lambda _=False, row_item=self.table.item(row, 0): self.play_row(
                self.table.row(row_item), True), 'ghost', texts.PLAY_BUTTON_TIP, icon='play')
            play.setAccessibleName(texts.PLAY_BUTTON_NAME.format(title=self.table.item(row, 0).text().strip(' ↳')))
            play.setProperty('cell', True)               # lower, so it fits the lower rows of some skins
            self.table.setCellWidget(row, PLAY_COLUMN, play)

    def play_row(self, row: int, now: bool = True):
        paths = self._playable(row)
        if not paths:
            self._say(texts.NOT_ON_DISK)
            return
        self._say(play_note(paths, self.ctx.bus.play_files(paths, now=now), now=now))

    def start_album(self):
        """Ask which tracks make the album (and its name and cover), then download them into Albums."""
        urls = logic.parse_urls(self.urls.toPlainText())
        if not urls:
            self._say(texts.PASTE_ALBUM_FIRST, error=True)
            return
        dialog = AlbumDialog(self, self.ctx, urls, playlist=self.playlist.currentData(),
                             audio_rule=self.rule.currentData(), audio_quality=self.audio_quality.currentData())
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        album = dataclasses.replace(dialog.album(), tidy=self.tidy.isChecked())
        left = self._take_links()
        self._run([album.name], [album], fetch, texts.JOB_ALBUM.format(name=album.name, count=len(album.tracks)),
                  texts.MSG_ALBUM.format(name=album.name) + left)

    def start_artwork(self) -> bool:
        """Get the artwork of the links in the artwork window; True when it started (the window then closes)."""
        if self.running:
            return False
        urls = logic.parse_urls(self.art_urls.text())
        if not urls:
            self._say(texts.PASTE_SOUNDCLOUD_FIRST, error=True)
            return False
        other = [u for u in urls if not logic.is_soundcloud(u)]
        urls = [u for u in urls if logic.is_soundcloud(u)]
        if not urls:
            self._say(texts.ARTWORK_ONLY_SOUNDCLOUD, error=True)
            return False
        self.art_urls.clear()
        if other:
            self.ctx.log(f'Skipped {len(other)} non-SoundCloud link(s) for artwork.')
        self._run(urls, urls, lambda url, guard, **kw: logic.artwork(url, guard, **kw),
                  texts.JOB_ARTWORK.format(count=len(urls)), texts.MSG_ARTWORK, kind='artwork')
        return True

    # ----- More options and the artwork window (redesign step 5) -----
    def toggle_more(self):
        self.set_more_open(not self._more_open)

    def set_more_open(self, open_: bool):
        """Fold More options out or in (remembered between starts): it opens by height over ``motion.NORMAL``, or at
        once with Reduce Motion or the Animations setting off; pressing again half-way turns round from there."""
        show = bool(open_)
        if show == self._more_open:
            return
        self._more_open = show
        logic.save_options(more_open=show)
        self.more_button.set_open(show)
        unfold(self, self.more_fold, show)

    def artwork_dialog(self) -> ArtworkDialog:
        """The SoundCloud artwork window, made the first time it is needed."""
        if self._artwork is None:
            self._artwork = ArtworkDialog(self, self.start_artwork,
                                          lambda: open_folder(self.ctx.guard().folder(safety.ARTWORK), self),
                                          lambda: self.summary.text())
            self._artwork.get_button.setEnabled(not self.running)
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
        """While downloads run: Get artwork and Clear list are greyed out, Cancel shows, and Download adds the links in the
        box to the others (greyed out while there are none)."""
        self._busy = busy
        self.clear_button.setEnabled(not busy)
        self.start_button.setText(texts.ADD_TO_DOWNLOADS if busy else texts.DOWNLOAD)
        self.start_button.setToolTip(texts.ADD_TO_DOWNLOADS_TIP if busy else '')
        self._update_start_button()
        if self._artwork is not None:
            self._artwork.get_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy or bool(self._counting))
        self.buttons.fit()

    def _update_start_button(self):
        ready = not self._busy or bool(logic.parse_urls(self.urls.toPlainText()))
        for widget in (self.start_button, self.download_arrow, self.album_action):
            widget.setEnabled(ready)

    def _run(self, urls, requests, run_one, name: str, message: str, kind: str = 'download'):
        """Put the links in the list and download them; while others are downloading they join those (``run.Run``)."""
        base = len(self.batch_urls)
        added = range(base, base + len(urls))
        self.batch_urls.extend(urls)
        self.batch_kinds.extend('album' if isinstance(request, logic.Album) else kind for request in requests)
        for index, url, request in zip(added, urls, requests):
            if kind == 'download':
                self.requests[index] = request
            self.tasks[index] = (url, request, run_one)
            self.tokens[index] = LinkToken()
            self.url_rows[index] = self._add_row(url, texts.STATUS_WAITING, bold=True)
        if not self.running:
            self.run_links, self.run_kind, self.run_done, self.run_stopped = [], kind, set(), set()
            self.run_counts = {'saved': 0, 'skipped': 0, 'failed': 0}
        self.run_links.extend(added)
        if kind == 'download':
            self.run_kind = kind
        if not self.running:
            self._start_job(added, name)
        elif self.run.add(added):
            self.job.title = texts.JOB_DOWNLOAD.format(count=len(self.run_links))       # (all of them, in Activity)
            self.job.changed.emit()
        else:                               # the last link ended this very moment: ``_job_finished`` starts them
            self._next.extend(added)
        self._set_busy(True)
        self._say(message)
        self._update_force_button(busy=True)
        self._keep_links()
        self._offer_clipboard()

    def _start_job(self, links, name: str):
        """One job that sees to these links and to those added while it runs."""
        run = self.run = Run()
        run.add(links)
        guard = self.ctx.guard()
        relay, tasks, tokens = self.relay, self.tasks, self.tokens

        def work(job):
            def one(index):
                url, request, run_one = tasks[index]
                job.report(message=texts.JOB_PROGRESS.format(number=index - first + 1, total=run.finished()[1], url=url))
                shown = 0.0                 # when this link last moved the overall bar

                def on_update(item):
                    nonlocal shown
                    relay.item.emit(index, id(item), dataclasses.replace(item))
                    now = time.monotonic()
                    if item.progress is not None and (item.progress >= 100 or now - shown >= UPDATE_EVERY):
                        shown = now
                        job.report(run.progress(index, item.progress))

                try:
                    tokens[index].run = job.token
                    tokens[index].check()
                    result = run_one(request, guard, on_update=on_update, log=job.log, cancel=tokens[index])
                except logic.Stopped as stopped:
                    result = stopped.result         # the songs that were saved before Cancel
                except Cancelled:
                    result = logic.Result(url, cancelled=True)
                except (MultitoolError, OSError) as error:      # disk full, access denied…: only this link fails
                    problem = explain(error) or any_file_problem(error)
                    result = logic.Result(url, errors=[str(problem)])
                except Exception as error:          # a bug: the other links go on, and the log has the details
                    job.log(traceback.format_exc())
                    result = logic.Result(url, errors=[texts.UNEXPECTED.format(error=error or type(error).__name__)])
                relay.url_done.emit(index, result)
                finished, total = run.finished()
                job.report(run.progress(index, 100), texts.JOB_LINKS_FINISHED.format(finished=finished, count=total))
            run.work(one, job.token)
            job.token.check()
            return True
        first = links[0]
        self.running = True
        # on_done is connected before the job starts, so a job that ends at once still re-enables the buttons.
        self.job = self.ctx.jobs.submit(name, 'Download', work, on_done=self._job_finished)

    def _say(self, text: str, error: bool = False):
        """The line at the bottom right: red only for a problem (a run where nothing could be saved)."""
        self.summary.setText(text)
        set_role(self.summary, 'error' if error else 'dim')

    def _link_box_edited(self, *_):
        """A red "paste a link first" note goes back to the quiet style as soon as a link box gets text (v.8.5.3).
        Only those notes: the red result of a failed run stays until the next message."""
        paste_notes = (texts.PASTE_FIRST, texts.PASTE_ALBUM_FIRST, texts.PASTE_SOUNDCLOUD_FIRST,
                       texts.ARTWORK_ONLY_SOUNDCLOUD)
        if self.summary.text() in paste_notes and self.summary.property('role') == 'error':
            set_role(self.summary, 'dim')
        if self._busy:
            self._update_start_button()

    def cancel(self):
        for _requests, job in self._counting:
            job.cancel()
        if self.job is not None:
            self.job.cancel()

    def _job_finished(self, _result):
        self._show_waiting()
        state = self.job.state if self.job else ''
        if state == 'Done' and self._next:          # links that were added while the last one ended
            links, self._next = self._next, []
            self._start_job(links, texts.JOB_DOWNLOAD.format(count=len(links)))
            return
        self.running, self._next = False, []
        self._set_busy(False)
        never_done = [index for index in self.run_links if index in self.run_stopped
                      or (state != 'Done' and index not in self.run_done)]
        if state != 'Done':
            self._mark_cancelled()
            self.unfinished_links.update(index for index in never_done if index in self.requests)
        self._links_changed()
        self._update_force_button(busy=False)
        counts = self.run_counts
        unfinished = len(never_done)
        text = logic.run_summary(counts['saved'], counts['skipped'], counts['failed'],
                                 artwork=self.run_kind == 'artwork', unfinished=unfinished)
        notes = [self.results[i].playlist_note for i in self.run_links if i in self.results]
        text = ' '.join([text, *filter(None, notes)])
        if state == 'Failed' and self.job.error:
            text += f' {self.job.error.splitlines()[0]}'
        if counts['failed'] or state == 'Failed':
            text += texts.RIGHT_CLICK_FOR_DETAILS
            errors = [error for index in self.run_links if index in self.results for error in self.results[index].errors]
            if self._hint_ytdlp and logic.update_may_help(errors):
                self._look_at_ytdlp()
        self._say(text, error=bool(counts['failed'] or state == 'Failed') and not counts['saved'])

    def _mark_cancelled(self, only: int | None = None):
        """After Cancel, every row (or those of the link ``only``) that was still waiting or mid-way says so; finished
        rows keep their result."""
        for row in range(self.table.rowCount()):
            status = self.table.item(row, 1)
            if status is None or (only is not None and rows.link_of(self.table, row) != only):
                continue
            link = rows.own_link(self.table, row)
            if link is not None and link not in self.single:
                unfinished = status.text() in (texts.STATUS_WAITING, texts.STATUS_WORKING)
            else:
                text = status.data(Qt.ItemDataRole.UserRole) or status.text()
                unfinished = (not text.startswith(finished_statuses())
                              and not status.text().startswith(texts.STATUS_FAILED))
            if unfinished:
                status.setText(texts.STATUS_CANCELLED)
                status.setToolTip(texts.STATUS_CANCELLED)
                status.setData(Qt.ItemDataRole.UserRole, texts.STATUS_CANCELLED)
                status.setData(STATUS_ROLE, None)
                progress.stop(self.table.item(row, PROGRESS_COLUMN))       # a "busy" bar stops sliding
                for column in (3, 4):
                    self.table.item(row, column).setText('')

    # ----- table -----
    def _add_row(self, title: str, status: str, bold=False, indent=False, at: int | None = None) -> int:
        """A new row at the end, or at row ``at``; the rows the owner is looking at stay where they are."""
        row = self.table.rowCount() if at is None else at
        above = row < self.table.rowAt(0)
        self.table.insertRow(row)
        if above:
            bar = self.table.verticalScrollBar()
            pixels = self.table.verticalScrollMode() == QAbstractItemView.ScrollMode.ScrollPerPixel
            bar.setValue(bar.value() + (self.table.rowHeight(row) if pixels else 1))
        self.table.setItem(row, 0, QTableWidgetItem(('    ↳ ' if indent else '') + title))
        self.table.item(row, 0).setToolTip(title)
        if bold:
            self._name_link(row, title)
        self.table.setItem(row, 1, QTableWidgetItem(status))
        bar = QTableWidgetItem('')
        progress.set_value(bar, 0)
        self.table.setItem(row, PROGRESS_COLUMN, bar)
        for column in (3, 4, 5):
            self.table.setItem(row, column, QTableWidgetItem(''))
        return row

    def _name_link(self, row: int, title: str):
        cell = self.table.item(row, 0)
        font = cell.font()
        font.setBold(True)
        cell.setFont(font)
        cell.setToolTip(title)

    def _on_report(self, index: int, key, item: logic.Item):
        """A report from the download thread. A downloading song's progress waits (``_show_waiting``), at most
        ``UPDATE_EVERY`` seconds; the rest shows at once, and replaces a waiting report of the same song."""
        if ((index, key) in self.rows and item.status == texts.STATUS_DOWNLOADING and not item.error
                and not item.file):
            self._waiting[(index, key)] = item
            if not self._waiting_timer.isActive():
                self._waiting_timer.start()
            return
        self._waiting.pop((index, key), None)
        self._on_item(index, key, item)

    def _show_waiting(self):
        """Show the progress reports that waited (each song's newest); also before a link's or the run's end."""
        self._waiting_timer.stop()
        waiting, self._waiting = self._waiting, {}
        for (index, key), item in waiting.items():
            self._on_item(index, key, item)

    def _on_item(self, index: int, key, item: logic.Item):
        url_row = self.url_rows.get(index)
        if url_row is not None and self.table.item(url_row, 1).text() == texts.STATUS_WAITING:
            self.table.item(url_row, 1).setText(texts.STATUS_WORKING)
        row = self.rows.get((index, key))
        if row is None:
            row = self._row_for_song(index, key, item)
            url_row = self.url_rows.get(index)
        if index in self.single:
            self.single[index] = (key, item)
        self.table.item(row, 1).setText(item.error or item.status)
        self.table.item(row, 1).setToolTip(item.error or ' · '.join(filter(None, (item.status, item.speed))))
        self.table.item(row, 1).setData(Qt.ItemDataRole.UserRole, item.status)
        failed = bool(item.error) or item.status.startswith(texts.STATUS_FAILED)
        if failed and item.progress in (None, 100):         # a failed song keeps the bar it had
            progress.stop(self.table.item(row, PROGRESS_COLUMN))
        else:
            progress.set_value(self.table.item(row, PROGRESS_COLUMN), item.progress)
        finished = item.status.startswith((texts.STATUS_DONE, texts.STATUS_SKIPPED, texts.STATUS_FAILED))
        self.song_progress.setdefault(index, {})[key] = (
            100 if finished else max(0, min(100, int(item.progress or 0))))
        self.table.item(row, 3).setText(item.speed)
        self.table.item(row, 4).setText(item.eta)
        self.table.item(row, 1).setForeground(QColor(theme.ERROR) if failed else QColor(theme.LIST_TEXT))
        self.table.item(row, 1).setData(STATUS_ROLE, 'failed' if failed else 'done' if item.status.startswith(
            (texts.STATUS_DONE, texts.STATUS_DOWNLOADED)) else None)
        if url_row is not None and url_row != row:
            self._update_header(index, url_row, item.n_entries)
        if item.file and item.archive_id and item.archive_id not in self.saved_ids.setdefault(index, []):
            self.saved_ids[index].append(item.archive_id)
            self._links_changed()
        place = item.file or item.there             # (a skipped song: where an earlier download put it)
        if place:
            if item.there:
                self.table.item(row, 1).setToolTip(f'{item.status}\n{place}')
            cell = self.table.item(row, 5)
            cell.setText(Path(place).name)
            cell.setToolTip(place)
            cell.setData(Qt.ItemDataRole.UserRole, place)
            if self.batch_kinds[index] != 'artwork':        # pictures are never played
                self._add_play_button(row)
                if url_row is not None and url_row != row:
                    self._add_play_button(url_row)

    def _row_for_song(self, index: int, key, item: logic.Item) -> int:
        """The row of a new song: under its link, where the playlist has it. A link that is just one song shows it in its
        own row; should a second one turn up, both go under the link."""
        url_row = self.url_rows.get(index)
        if index in self.single:
            self._no_longer_single(index, url_row)
        elif (url_row is not None and index not in self.song_order and item.playlist_index is None
              and not item.n_entries and self.batch_kinds[index] == 'download'):
            self.single[index] = (key, item)
            self.rows[(index, key)] = url_row
            if item.title and item.title != item.id:        # (else the address says more)
                cell = self.table.item(url_row, 0)
                cell.setText(item.title)
                cell.setToolTip(f'{item.title}\n{self.batch_urls[index]}')
            return url_row
        title = item.title or item.id or texts.ROW_TITLE_DEFAULT
        if item.playlist_index and item.n_entries:
            title = f'{item.playlist_index}/{item.n_entries}  {title}'
        order = self.song_order.setdefault(index, [])
        number = item.playlist_index or math.inf
        place = bisect_right(order, number)
        order.insert(place, number)
        row = self._add_row(title, item.status, indent=True, at=None if url_row is None else url_row + 1 + place)
        self.rows[(index, key)] = row
        return row

    def _no_longer_single(self, index: int, url_row: int):
        key, item = self.single.pop(index)
        del self.rows[(index, key)]
        self.song_order[index] = []
        url = self.batch_urls[index]
        for column, text in enumerate((url, texts.STATUS_WORKING, '', '', '', '')):
            if column != PROGRESS_COLUMN:
                self.table.setItem(url_row, column, QTableWidgetItem(text))
        self._name_link(url_row, url)
        self.url_rows[index] = url_row
        self.table.removeCellWidget(url_row, PLAY_COLUMN)
        self._on_item(index, key, item)

    def _update_header(self, index: int, url_row: int, n_entries):
        """A playlist's own row shows overall progress across its items (finished ones count 100)."""
        values = self.song_progress.get(index, {})
        total = max(n_entries or 0, len(values)) or 1
        progress.set_value(self.table.item(url_row, PROGRESS_COLUMN), sum(values.values()) / total)

    def _on_url_done(self, index: int, result: logic.Result):
        self._show_waiting()                    # its songs' last progress first, so nothing older lands after this
        row = self.url_rows.get(index)
        files = [p for p in result.files if p.is_file()]
        artwork = result.kind == 'artwork'
        if artwork:
            self.artwork_count += len(files)
        else:
            self.link_files[index] = files
        stopped = result.cancelled and bool(result.missing or result.kind != 'album')     # (an album can be complete)
        if stopped:
            self._mark_cancelled(index)
            if index in self.requests:
                self.unfinished_links.add(index)
        if index in self.run_links:
            (self.run_stopped if stopped else self.run_done).add(index)
            self.run_counts['saved'] += len(files)
            self.run_counts['skipped'] += result.skipped
            self.run_counts['failed'] += len(result.errors)
            self._links_changed()
        self._update_send_button()
        parts = [(texts.RESULT_ARTWORK_SAVED if artwork else texts.RESULT_DOWNLOADED).format(count=len(files))]
        self.results[index] = result
        if result.already:
            parts.append(texts.RESULT_EARLIER_RUN.format(count=result.already))
        if result.skipped:
            parts.append((texts.RESULT_DUPLICATE if artwork else texts.RESULT_DOWNLOADED_BEFORE)
                         .format(count=result.skipped))
            if result.kind == 'download' and not stopped:       # (Continue sees to a link that was cancelled)
                self.skipped_links.add(index)
        if result.errors:
            parts.append(texts.RESULT_FAILED.format(count=len(result.errors)))
            if (result.kind == 'download' or result.missing) and index in self.requests and not stopped:
                self.failed_links.add(index)
        if row is not None:
            status = self.table.item(row, 1)
            text = ', '.join(parts)
            if stopped:
                text = (texts.RESULT_CANCELLED.format(saved=text) if files or result.skipped or result.errors
                        else texts.STATUS_CANCELLED)
                progress.stop(self.table.item(row, PROGRESS_COLUMN))
            elif result.errors and not files and not result.skipped:    # nothing worked: no full bar beside "Failed"
                if index in self.single:
                    progress.stop(self.table.item(row, PROGRESS_COLUMN))
                else:
                    progress.set_value(self.table.item(row, PROGRESS_COLUMN), 0)
            else:
                progress.set_value(self.table.item(row, PROGRESS_COLUMN), 100)
            song = self.single[index][1] if index in self.single else None
            if song is None or not song.status.startswith(finished_statuses()):      # its one song has said it already
                status.setText(text)
                status.setToolTip(text)
            if result.errors:
                status.setToolTip('\n'.join(result.errors))
            if len(result.items) <= 1 and result.errors and not files:
                status.setText(texts.STATUS_FAILED_WITH.format(error=result.errors[0]))
            status.setData(STATUS_ROLE, ('warning' if files else 'failed') if result.errors else 'done' if files
                           else None)
            if result.kind == 'album' and files:
                folder = files[0].parent
                cell = self.table.item(row, 5)
                cell.setText(str(Path(safety.ALBUMS, folder.name)))
                cell.setToolTip(str(folder))
                cell.setData(Qt.ItemDataRole.UserRole, str(folder))
            if files and not artwork:
                self._add_play_button(row)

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
        if self.running:      # the button is greyed out meanwhile; this is for safety
            self._say(texts.WAIT_BEFORE_CLEARING)
            return
        self._waiting_timer.stop()
        self._waiting.clear()
        self.table.setRowCount(0)
        self.rows.clear()
        self.song_progress.clear()
        self.song_order.clear()
        self.single.clear()
        self.url_rows.clear()
        self.link_files.clear()
        self._update_send_button()
        self.batch_urls.clear()
        self.batch_kinds.clear()
        self.skipped_links.clear()
        self.failed_links.clear()
        self.unfinished_links.clear()
        self.requests.clear()
        self.results.clear()
        self.tasks.clear()
        self.tokens.clear()
        self.saved_ids.clear()
        self.run_links = []
        self._links_changed()                   # what was cancelled is not wanted any more
        self._update_force_button(busy=False)

    # ----- results shown in the list (UX-02) -----

    def _row_files(self, row: int) -> list[Path]:
        """The downloaded files a row stands for: a link's row, every file of that link; a song's row, its file.
        Artwork is never sent to Library."""
        index = rows.link_of(self.table, row)
        if index is None or self.batch_kinds[index] == 'artwork':
            return []
        if rows.own_link(self.table, row) is not None:
            return list(self.link_files.get(index, []))
        cell = self.table.item(row, 5)
        path = cell.data(Qt.ItemDataRole.UserRole) if cell else None
        return [Path(path)] if path else []

    def result_paths(self) -> tuple[list[Path], bool]:
        """The files Send to Library uses: the selected rows' files when they have any, else those of every link in
        the list, still on disk, each once; and whether that is the selection. Cleared rows never come back."""
        chosen = self._selected_files()
        if chosen:
            return chosen, True
        return self._files_of(self.url_rows.values()), False

    def _files_of(self, chosen) -> list[Path]:
        found = {}
        for row in sorted(chosen):
            for path in self._row_files(row):
                found.setdefault(str(path), path)
        return [path for path in found.values() if path.exists()]

    def _selected_files(self) -> list[Path]:
        return self._files_of({index.row() for index in self.table.selectedIndexes()})

    def _update_send_button(self):
        paths, selection = self.result_paths()
        count = f' ({len(paths)})' if paths else ''
        self.buttons.say(self.send_button, (texts.SEND_SELECTED if selection else texts.SEND_ALL).format(count=count),
                         texts.SEND_SHORT.format(count=count))
        self.send_button.setEnabled(bool(paths))
        self.buttons.fit()

    def send_to_library(self):
        files, _selection = self.result_paths()
        if files:
            refusal = self.ctx.bus.send('library', files)
            if refusal:
                self._say(refusal, error=True)

    def send_selected(self, target: str):
        """Hand the downloaded files of the selected rows to another tool."""
        self._say(send_files(self.ctx.bus, target, self._selected_files()))

    # ----- an old yt-dlp (its version is a date) -----
    def _look_at_ytdlp(self):
        """After a failed download: when yt-dlp is old, say so. Its version is asked for only when none was noted."""
        version = programs.seen_version('yt-dlp')
        if version is not None:
            self._mention_old_ytdlp(version)
            return

        def done(found):
            if found:
                programs.note_version('yt-dlp', found)
                self._mention_old_ytdlp(found)
        if programs.find('yt-dlp') is not None:
            self.ctx.jobs.submit(texts.JOB_YTDLP_AGE, 'Download', lambda job: proc.version('yt-dlp'), on_done=done,
                                 on_failed=self.ctx.log, ask_before_close=False)

    def _mention_old_ytdlp(self, version: str):
        days = programs.age_days(version)
        if self._hint_ytdlp and days is not None and days >= programs.OLD_DAYS:
            self.old_ytdlp.say(texts.OLD_YTDLP.format(age=programs.age_text(days)), version)

    def _stop_ytdlp_hint(self):
        self._hint_ytdlp = False
        self.old_ytdlp.say('')

    def update_ytdlp(self):
        if self.running:            # its files cannot be replaced while it works
            self._say(texts.WAIT_FOR_DOWNLOADS)
            return
        self.old_ytdlp.do_button.setEnabled(False)

        def ended(message, problem):        # the app's own installer (message: '' after Cancel)
            self.old_ytdlp.do_button.setEnabled(True)
            if message and not problem:
                self._stop_ytdlp_hint()
            self._say(message, error=problem)
        if self.ctx.update_program is not None and self.ctx.update_program('yt-dlp', ended):
            self._say(texts.UPDATING_YTDLP)
            return

        def work(job):
            job.report(None, texts.UPDATING_YTDLP)
            return logic.update_ytdlp(log=job.log, cancel=job.token)

        def done(message):
            self.old_ytdlp.do_button.setEnabled(True)
            if message:                     # (None after Cancel)
                self._stop_ytdlp_hint()
                self._say(texts.YTDLP_SAYS.format(message=message))

        def failed(error):
            self.old_ytdlp.do_button.setEnabled(True)
            self._say(error, error=True)

        self.ctx.jobs.submit(texts.JOB_UPDATE_YTDLP, 'Download', work, on_done=done, on_failed=failed)

    def can_close(self) -> bool:
        return True
