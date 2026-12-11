"""Player tab: a list of songs to play, with play/pause, previous/next, seek, volume, shuffle and repeat.

Playing only reads files. The sound engine (``output``, which loads Qt Multimedia on its own thread) is
created by ``warm_up`` once the window is up (V6.05), or at the first Play, so the Player costs nothing
before the window appears. The page never waits for sound: decoding and output run on their own threads,
and what happens arrives here as signals.
"""
from __future__ import annotations

import threading
from collections import deque
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QScrollArea, QSlider,
                               QStyle, QToolTip, QVBoxLayout, QWidget)

from core import icons, media, motion, startlog, tags, theme
from core.folders import folder_title, natural_key
from core.foldertree import FolderTree, GroupItem, folder_icon
from core.toolkit import Context
from core.widgets import EmptyHint, add_shortcut, button, label, page, set_role, shortcut_text

from . import logic
from . import mini_texts
from core.columns import Columns

from .eq_ui import EqPanel
from .nowplaying import CoverView, LinesLabel

COLUMNS = ['Title', 'Artist', 'Album', 'Length']
TITLE, ARTIST, ALBUM, LENGTH = range(len(COLUMNS))      # the play mark is the icon in the Title cell
SKIP_SECONDS = 5                    # Left / Right
PAGE_SECONDS = 30                   # Page Up / Page Down on the seek bar
RESTART_AFTER = 3.0                 # Previous restarts the song when it has played longer than this
COVER_SIZE = 96
LIST_MIN_HEIGHT = 170                # px: about five songs and the header
NO_SONGS = 'Add songs to the list first.'
BIG_VIEW_KEYS = 'Ctrl+B'            # ⌘B on a Mac: the big "now playing" view and back
MINI_KEYS = 'Ctrl+Shift+M'          # ⇧⌘M on a Mac (as Apple Music's "Switch to MiniPlayer"): the mini player


def icon(name: str, colour: str = theme.TEXT, size: int = 20) -> QIcon:
    """A transport icon drawn in code (core.icons), in one colour; greyed when disabled."""
    result = QIcon()
    result.addPixmap(icons.line_icon(name, colour, size), QIcon.Mode.Normal)
    result.addPixmap(icons.line_icon(name, theme.PALETTE['faint'], size), QIcon.Mode.Disabled)
    return result


class SeekSlider(QSlider):
    """A seek bar: a click jumps there, dragging moves, and hovering shows the time you would jump to.
    Positions are milliseconds. ``sought(ms)`` is emitted when the mouse is let go, or after a key: Left/Right
    (and Down/Up) move 5 seconds, Page Down/Page Up 30 seconds, Home goes to the start. A screen reader is told
    the time ("1:05 of 3:40") instead of the raw milliseconds."""
    sought = Signal(int)

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)    # the Tab key only: a mouse click leaves no outline behind
        self.setSingleStep(SKIP_SECONDS * 1000)
        self.setPageStep(PAGE_SECONDS * 1000)
        self._spoken = ''
        self.valueChanged.connect(self._describe)
        self.rangeChanged.connect(self._describe)
        self.setRange(0, 0)

    def _describe(self, *_):
        text = (f'{logic.time_text(self.value() / 1000)} of {logic.time_text(self.maximum() / 1000)}'
                if self.maximum() > 0 else '')
        if text != self._spoken:                    # changes once a second, not with every little movement
            self._spoken = text
            self.setAccessibleDescription(text)

    def keyPressEvent(self, event):
        key = event.key()
        moves = {Qt.Key.Key_Left: -SKIP_SECONDS, Qt.Key.Key_Down: -SKIP_SECONDS, Qt.Key.Key_Right: SKIP_SECONDS,
                 Qt.Key.Key_Up: SKIP_SECONDS, Qt.Key.Key_PageDown: -PAGE_SECONDS, Qt.Key.Key_PageUp: PAGE_SECONDS}
        if self.maximum() <= 0 or not (key in moves or key == Qt.Key.Key_Home):
            event.ignore()                          # End is left out on purpose: it would jump past the last second
            return
        at = 0 if key == Qt.Key.Key_Home else min(max(self.value() + moves[key] * 1000, 0), self.maximum())
        self.setValue(at)
        self.sought.emit(at)
        event.accept()

    def _value_at(self, x: float) -> int:
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x), max(1, self.width()))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.maximum() > 0:
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()

    def mouseMoveEvent(self, event):
        if self.maximum() <= 0:
            return
        at = self._value_at(event.position().x())
        if self.isSliderDown():
            self.setSliderPosition(at)
        QToolTip.showText(event.globalPosition().toPoint(), logic.time_text(at / 1000), self)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown():
            self.setSliderDown(False)
            self.sought.emit(self.sliderPosition())
            event.accept()


class _Content(QWidget):
    """The page inside its scroll area. Once something on the page wraps (the equalizer's header row, the now-playing
    text), the scroll area sizes the page by its *preferred* height for the width, so the list could not give up the room
    it prefers (192 px) down to its minimum (170 px) and the page scrolled on a small window (2 px on Windows' taller
    controls). This makes the page ask only for the height its parts need at their minimum."""

    def heightForWidth(self, width: int) -> int:
        return self.layout().totalMinimumHeightForWidth(width)


class _Relay(QObject):
    cover = Signal(object, object)          # the song, the picture bytes (or None)


class PlayerTab(QWidget):
    sidebar_menu_label = 'Recent folders'       # the ▾ next to the Player in the sidebar (see sidebar_menu)
    # (song title, playing?) while a song is playing or paused, ('', False) otherwise: the window shows a small
    # Pause/Play + Open Player control on every other page (UX-18). The window connects it; no tool imports the Player.
    now_playing = Signal(str, bool)
    # The mini player (V7.55, mini.py) follows these: what is shown changed (song, cover, Play/Pause, buttons), and
    # the position in seconds. full_window_wanted: its "full window" button; the window shows itself and this page.
    shown = Signal()
    position_shown = Signal(float)
    full_window_wanted = Signal()
    mini_player_text = mini_texts.TRAY          # the tray menu's entry (the window asks; no import of the Player)
    MINI_KEYS = MINI_KEYS

    def __init__(self, ctx: Context):
        super().__init__()
        page(self)
        self.ctx = ctx
        self.queue = logic.Queue()
        self.audio = None                   # AudioOutput, created by warm_up or on the first Play
        self.mini = None                    # the mini player, built the first time it is opened (V7.55)
        self.state = 'stopped'
        self._failures = 0                  # songs in a row that could not be played
        self._failed: dict[int, str] = {}   # id(song) -> why it could not be played
        self._folder_rows = []
        self._tail = (None, {})             # the last run of songs shown: its folder and folder rows (see _add_rows)
        self._open_folders: set = set()     # folders the person opened in the list, kept when the list is redrawn
        self._open_requests = deque()
        self._opened: list = []             # the songs of the last selection opened from Explorer/Finder (V5.3)
        self._volume_timer = QTimer(self)
        self._volume_timer.setSingleShot(True)
        self._volume_timer.setInterval(400)
        self._volume_timer.timeout.connect(self._save_volume)
        self._eq_timer = QTimer(self)
        self._eq_timer.setSingleShot(True)
        self._eq_timer.setInterval(400)
        self._eq_timer.timeout.connect(self._save_eq)
        self.relay = _Relay()
        self.relay.cover.connect(self._show_cover)
        saved = logic.options()

        # When the equalizer and the list cannot both fit (a small window), the page scrolls instead of squeezing the
        # list down to its header (UX-11); the list keeps room for about five songs.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = _Content()
        self.scroll.setWidget(content)
        outer.addWidget(self.scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 8, 28, 16)
        layout.setSpacing(12)

        self.add_row = QWidget()                    # hidden in the big view while the list has songs
        top = QHBoxLayout(self.add_row)
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.add_files_button = button('Add files…', self.add_files)
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        top.addWidget(self.add_files_button)
        self.add_folder_button = button('Add folder…', self.add_folder)
        top.addWidget(self.add_folder_button)
        self.remove_button = button('Remove', self.remove_selected, 'ghost', 'Take the selected songs off the list.')
        top.addWidget(self.remove_button)
        self.clear_button = button('Clear', self.clear_list, 'ghost', 'Empty the list and stop. Nothing is deleted.')
        top.addWidget(self.clear_button)
        top.addStretch()
        layout.addWidget(self.add_row)

        # now playing
        now = QHBoxLayout()
        now.setSpacing(16)
        self.cover = CoverView()                    # scaled from the full-size picture, cross-fades (V5.2)
        self.cover.setFixedSize(COVER_SIZE, COVER_SIZE)
        now.addWidget(self.cover)
        self.now_words = QWidget()                  # the small cover and these words give way to the big view
        words = QVBoxLayout(self.now_words)
        words.setContentsMargins(0, 0, 0, 0)
        words.setSpacing(2)
        # one line each, ending in "…" when too long (a long name used to push the page wider than the window)
        # the title starts at the top, level with Edit tags / Big view / Mini player (redesign step 2)
        self.title_label = LinesLabel('title', 1, 'Song playing', Qt.AlignmentFlag.AlignLeft)
        words.addWidget(self.title_label)
        self.detail_label = LinesLabel('dim', 1, 'Artist and album', Qt.AlignmentFlag.AlignLeft)
        words.addWidget(self.detail_label)
        words.addStretch()
        now.addWidget(self.now_words, 1)
        now.addStretch()                            # takes the room when the words are hidden (big view)
        acts = QHBoxLayout()                        # three quiet buttons, close together
        acts.setSpacing(4)
        now.addLayout(acts)
        now.setAlignment(acts, Qt.AlignmentFlag.AlignTop)
        self.edit_button = button('Edit tags', self.edit_tags, 'ghost',
                                  'Open this song in Library & Tags to change its tags or cover.')
        acts.addWidget(self.edit_button)
        self.view_button = button('Big view', self.toggle_big_view, 'ghost')
        add_shortcut(self, BIG_VIEW_KEYS, self.toggle_big_view)
        acts.addWidget(self.view_button)
        self.mini_button = button(mini_texts.OPEN, self.toggle_mini_player, 'ghost',
                                  f'{mini_texts.OPEN_TIP}\nShortcut: {shortcut_text(MINI_KEYS)}')
        self.mini_button.setAccessibleName(mini_texts.OPEN)
        add_shortcut(self, MINI_KEYS, self.toggle_mini_player)
        acts.addWidget(self.mini_button)
        layout.addLayout(now)

        # the big view: the cover as large as the room allows, then title, artist and album on lines of their own
        self.big_panel = QWidget()
        big = QVBoxLayout(self.big_panel)
        big.setContentsMargins(0, 0, 0, 0)
        big.setSpacing(4)
        self.big_cover = CoverView()
        big.addWidget(self.big_cover, 1)
        big.addSpacing(8)
        self.big_title = LinesLabel('big_title', 2, 'Song playing')
        self.big_artist = LinesLabel('big', 2, 'Artist')
        self.big_album = LinesLabel('big_dim', 2, 'Album')
        for widget in (self.big_title, self.big_artist, self.big_album):
            big.addWidget(widget)
        self.big_panel.setVisible(False)
        layout.addWidget(self.big_panel, 1)
        self._cover_image = QImage()            # the full-size cover of the song playing (both views scale from it)

        # transport
        transport = QHBoxLayout()
        transport.setSpacing(4)
        self.shuffle_button = self._icon_button('shuffle', 'Shuffle', self.toggle_shuffle)
        self.previous_button = self._icon_button('previous', 'Previous song', self.previous)
        self.play_button = button('', self.toggle_play, 'primary')
        self.play_button.setFixedWidth(56)
        self.play_button.setIconSize(QSize(20, 20))
        self.play_button.setAccessibleName('Play')
        self.next_button = self._icon_button('next', 'Next song', self.next)
        self.repeat_button = self._icon_button('repeat', 'Repeat', self.cycle_repeat)
        transport.addStretch()
        for widget in (self.shuffle_button, self.previous_button, self.play_button, self.next_button,
                       self.repeat_button):
            transport.addWidget(widget)
        transport.addStretch()
        self.volume_icon = QLabel()
        self.volume_icon.setPixmap(icons.line_icon('speaker', theme.DIM, 18))
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setFixedWidth(110)
        self.volume_slider.setAccessibleName('Volume')
        self.volume_slider.setToolTip('Volume of the Player. Your computer\'s own volume still applies.')
        self.volume_slider.setValue(saved['volume'])
        self.volume_slider.valueChanged.connect(self._volume_changed)
        transport.addWidget(self.volume_icon)
        transport.addWidget(self.volume_slider)
        layout.addLayout(transport)

        # seek bar
        seek = QHBoxLayout()
        seek.setSpacing(10)
        self.elapsed_label = label('0:00', 'dim')
        self.elapsed_label.setMinimumWidth(52)
        self.elapsed_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.elapsed_label.setAccessibleName('Time played')
        self.seek_slider = SeekSlider()
        self.seek_slider.setAccessibleName('Position in the song')
        self.seek_slider.sliderMoved.connect(lambda ms: self.elapsed_label.setText(logic.time_text(ms / 1000)))
        self.seek_slider.sought.connect(lambda ms: self.seek(ms / 1000))
        self.total_label = label('', 'dim')
        self.total_label.setMinimumWidth(52)
        self.total_label.setAccessibleName('Length of the song')
        seek.addWidget(self.elapsed_label)
        seek.addWidget(self.seek_slider, 1)
        seek.addWidget(self.total_label)
        layout.addLayout(seek)

        # equalizer
        remembered = logic.eq_options()
        self.eq_panel = EqPanel(remembered['gains'], remembered['on'], freqs=remembered['freqs'],
                                limiter=remembered['limiter'])
        self.eq_panel.changed.connect(self._eq_changed)
        layout.addWidget(self.eq_panel)

        # the list
        self.table = FolderTree(COLUMNS, 'Songs to play')
        self.columns = Columns(self.table, COLUMNS, widths={ARTIST: 200, LENGTH: 80}, identity=(TITLE,), fill=ALBUM,
                               key=('player', 'hidden_columns'))
        self.table.setMinimumHeight(LIST_MIN_HEIGHT)  # below this the page scrolls instead (UX-11)
        self.table.setIconSize(QSize(14, 14))
        self.table.itemDoubleClicked.connect(self._double_clicked)
        for keys in ('Return', 'Enter'):             # Enter plays the focused song (Qt on a Mac would rename it)
            add_shortcut(self.table, keys, self._play_current).setContext(Qt.ShortcutContext.WidgetShortcut)
        self.table.itemExpanded.connect(self._folder_toggled)
        self.table.itemCollapsed.connect(self._folder_toggled)
        EmptyHint(self.table, 'Add songs to play them — or drop them on this window.')
        layout.addWidget(self.table, 1)

        self.status = label('', 'dim')
        layout.addWidget(self.status)

        add_shortcut(self, 'Space', self.toggle_play)
        add_shortcut(self, 'Left', lambda: self.skip(-SKIP_SECONDS))
        add_shortcut(self, 'Right', lambda: self.skip(SKIP_SECONDS))
        add_shortcut(self, 'Delete', self.remove_selected)

        self.queue.set_shuffle(saved['shuffle'])
        self.queue.set_repeat(saved['repeat'])
        self.big_view = saved['big_view']
        self._show_now_playing(None)
        self._apply_view(animate=False)             # never animate at start-up

    # ----- small builders -----
    def _icon_button(self, name, text, slot):
        widget = button('', slot, 'icon', text)
        widget.setAccessibleName(text)
        widget.setIconSize(QSize(20, 20))
        widget.setProperty('icon_name', name)
        widget.setIcon(icon(name, theme.DIM))
        return widget

    def _say(self, text: str, error: bool = False):
        self.status.setText(text)
        set_role(self.status, 'error' if error else 'dim')

    # ----- adding songs -----
    def accept_files(self, paths):
        self.load(paths)

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, 'Add songs', '',
            'Audio and video files (' + ' '.join('*' + e for e in sorted(media.MEDIA_EXTENSIONS)) + ');;All files (*.*)')
        if files:
            self.load(files)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, 'Add the songs in this folder (and subfolders)')
        if folder:
            self.load([folder])

    def play_files(self, paths, now: bool = True):
        """From another tool's Play / Add to queue button (through the Bus). ``now``: the songs go
        right after the one playing and the first one starts; otherwise they join the end of the list."""
        self.load(paths, play_now=now)

    def open_files(self, paths, more: bool = False):
        """Songs the computer asked the app to open (Explorer/Finder; through the window, V5.1). The first plays at once
        and the rest queue after it. ``more``: the rest of the same selection, arriving late (V5.3): they join that
        selection's songs in name order and never interrupt the one playing."""
        self._open_requests.append((paths, more))
        if len(self._open_requests) == 1:
            self._read_next_open()

    def _read_next_open(self):
        paths, more = self._open_requests[0]
        if more and self._opened:
            self.load(paths, opened='more')
        else:
            self._opened = []
            self.load(paths, play_now=True, opened='first')

    def load(self, paths, play_now: bool = False, opened: str | None = None):
        """Read the songs in the background, then put them in the list (at the end, or, with
        ``play_now``, right after the playing song, and start the first of them)."""
        self._say('Reading songs…')

        def finished(found):
            if opened and not self._open_requests:  # the window closed during the read
                return
            self._loaded(found, play_now, opened)
            next_open()

        def failed(error):
            self._say(str(error), error=True)
            next_open()

        def next_open():
            """An opened request is finished (read or failed): start the next one, so a failure never blocks later opens."""
            if opened and self._open_requests:
                self._open_requests.popleft()
                if self._open_requests:
                    self._read_next_open()

        self.ctx.jobs.submit(f'Add {len(paths)} item(s) to the Player', 'Player',
                             lambda job: logic.load_many(paths, job.token),
                             on_done=finished, on_failed=failed, ask_before_close=False)

    def _loaded(self, found, play_now: bool = False, opened: str | None = None):
        if found is None:
            return
        tracks, notes = found
        if opened == 'more' and tracks:
            self.queue.add_to_group(self._opened, tracks, key=lambda track: natural_key(track.path))
            self._opened.extend(tracks)
            play_now = False
            self._refill()
            self._say(f'Added {len(tracks)} more song{"" if len(tracks) == 1 else "s"}.')
            return
        if opened == 'first':
            self._opened = list(tracks)
        if play_now and tracks:
            self.queue.play_next(tracks)
            self._refill()
        else:
            self.queue.add(tracks)
            self._append_rows(tracks)
        if play_now and tracks:
            self.play_row(next(i for i, t in enumerate(self.queue.tracks) if t is tracks[0]))
        if tracks:
            self._say(f'Added {len(tracks)} song{"" if len(tracks) == 1 else "s"}.'
                      + (f' Not added: {"; ".join(notes[:3])}' if notes else ''), error=bool(notes))
        else:
            self._say('Nothing to play was found. ' + '; '.join(notes[:3]), error=True)
        logic.remember_folders(track.folder for track in tracks if track.folder is not None)

    # ----- the list -----
    def _refill(self):
        """Redraw the whole list from the queue: songs added through a folder sit under one folder row
        (a run of songs from the same folder; another tool's Play can split a folder in two)."""
        self._folder_rows.clear()
        self.table.clear_all()
        self._tail = (None, {})
        self._add_rows(self.queue.tracks)
        self._open_folders.intersection_update(group.folder for group in self._folder_rows)
        for group in self._folder_rows:
            group.setExpanded(group.folder in self._open_folders)
        self._mark_folders()
        self._update_buttons()

    def _append_rows(self, tracks):
        """Rows for songs just added at the end of the queue, without redrawing the others (V6.2, performance audit
        P4: the whole list took ~60 ms at 2,000 songs and ~150 ms at 5,000). The same rows ``_refill`` would make:
        a song from the same folder as the last one joins its folder row."""
        known = len(self._folder_rows)
        self._add_rows(tracks)
        for group in self._folder_rows[known:]:
            group.setExpanded(group.folder in self._open_folders)
        self._mark_folders()
        self._update_buttons()

    def _add_rows(self, tracks):
        """Add song rows (and the folder rows they need) at the end of the list, carrying on from ``_tail``: the
        folder of the last song shown and the rows of that run of songs (``_refill`` starts it afresh)."""
        folder, by_path = self._tail
        for track in tracks:
            if track.folder != folder:
                folder = track.folder
                by_path = {}     # a Play request may split an imported folder into separate queue runs
                if folder is not None:
                    by_path[folder] = self.table.add_group(folder)
                    self._folder_rows.append(by_path[folder])
            group = by_path.get(folder)
            if folder is not None:
                directory = folder
                parts = track.path.parent.relative_to(folder).parts if track.path.is_relative_to(folder) else ()
                for part in parts:
                    directory = directory / part
                    if directory not in by_path:
                        by_path[directory] = self.table.add_group(directory, group)
                        self._folder_rows.append(by_path[directory])
                    group = by_path[directory]
            song = self.table.add_song([track.title, track.artist, track.album, logic.time_text(track.length)],
                                       track, group)
            song.setTextAlignment(LENGTH, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._mark_song(song, track)
        self._tail = (folder, by_path)

    def _folder_toggled(self, item):
        if isinstance(item, GroupItem):
            (self._open_folders.add if item.isExpanded() else self._open_folders.discard)(item.folder)

    def _mark_song(self, song, track):
        playing = track is self.queue.current
        song.setIcon(TITLE, icon('play', theme.PRIMARY, 14) if playing else QIcon())
        why = self._failed.get(id(track))
        for column in range(len(COLUMNS)):
            font = song.font(column)
            font.setBold(playing)
            song.setFont(column, font)
            song.setForeground(column, QColor(theme.ERROR if why and column == TITLE else
                                              theme.DIM if column != TITLE and not playing else theme.TEXT))
        song.setToolTip(TITLE, why or str(track.path))

    def _mark_folders(self):
        """A folder row shows the play mark while the playing song is inside it (it may be closed)."""
        ancestors = set()
        item = self.table.song_for(self.queue.current)
        while item is not None:
            ancestors.add(id(item))
            item = item.parent()
        for group in self._folder_rows:
            inside = id(group) in ancestors
            group.setIcon(0, icon('play', theme.PRIMARY, 14) if inside else folder_icon())

    def _mark_all(self):
        for song in self.table.songs():
            self._mark_song(song, song.payload)
        self._mark_folders()

    def _selected_indexes(self) -> list[int]:
        """Positions in the queue of the selected songs (a selected folder counts as all its songs)."""
        position = {id(track): i for i, track in enumerate(self.queue.tracks)}
        return sorted(position[id(track)] for track in self.table.selected_payloads())

    def _double_clicked(self, item, _column=0):
        if not isinstance(item, GroupItem):             # a folder row opens and closes
            self.play_track(item.payload)

    def _play_current(self):
        """Enter in the list: play the focused song; on a folder row, open or close it."""
        item = self.table.currentItem()
        if isinstance(item, GroupItem):
            item.setExpanded(not item.isExpanded())
        elif item is not None:
            self.play_track(item.payload)

    def remove_selected(self):
        rows = self._selected_indexes()
        if not rows:
            return
        if self.queue.remove(rows):         # the playing song went: stop and show nothing (as before)
            self._stop()
            self._refill()
            self._show_now_playing(None)
            return
        self._refill()                      # another song went: the playing one keeps its title, cover and place
        self._update_buttons()

    def clear_list(self):
        self._stop()
        self.queue.clear()
        self._failed.clear()
        self._open_folders.clear()
        self._refill()
        self._show_now_playing(None)
        self._say('')

    # ----- playing -----
    def warm_up(self):
        """Get the sound engine ready before the first Play (V6.05, performance audit P2): its sound thread loads Qt
        Multimedia in the background, and the equalizer's maths start loading too, but only while the EQ is on
        (numpy and scipy take ~50 MB). The output device itself is not opened: that waits for a song, so Bluetooth
        headphones are not woken and the output is not kept busy. The window calls this after it appears."""
        audio = self._ensure_output()
        if self.eq_panel.on():
            audio.preload_eq()

    def _ensure_output(self):
        """The sound engine, created by ``warm_up`` or on the first Play (it loads Qt Multimedia, so not before the
        window is up)."""
        if self.audio is None:
            self.audio = self._create_output()
            self.audio.state_changed.connect(self._state_changed)
            self.audio.position_changed.connect(self._position_changed)
            self.audio.ended.connect(self._song_ended)
            self.audio.error.connect(self._error)
            self.audio.device_changed.connect(self._device_changed)
            self.audio.rate_changed.connect(self.eq_panel.set_output_rate)
            self.audio.set_volume(self.volume_slider.value() / 100)
            self._send_eq()
            QApplication.instance().aboutToQuit.connect(self.shutdown)
        return self.audio

    def _create_output(self):
        from .output import AudioOutput
        return AudioOutput(self, log=self._engine_log, preload_eq=False)    # the page decides when (see warm_up)

    def _engine_log(self, text: str):
        """Notes from the sound thread (output changes, dropouts) for the app's log. Thread-safe: the log
        is shown through a Qt signal."""
        try:
            self.ctx.log(f'Player: {text}')
        except RuntimeError:                    # the window is closing
            pass

    def play_row(self, row: int):
        if 0 <= row < len(self.queue):
            self._failures = 0
            self.queue.select(row)
            self._start()

    def play_track(self, track):
        """Play this song of the list (a double-click)."""
        for row, other in enumerate(self.queue.tracks):
            if other is track:
                self.play_row(row)
                return

    def _start(self, start: float = 0.0):
        """Play the queue's current song from ``start`` seconds."""
        track = self.queue.current
        if track is None:
            return
        audio = self._ensure_output()
        audio.preload_eq()                      # from the first Play on, so switching the EQ on later never waits
        audio.play(track.path, start)
        self._show_now_playing(track)
        self._position_changed(start)
        self._mark_all()
        self._update_buttons()

    def toggle_play(self):
        if not len(self.queue):
            self._say(NO_SONGS)
            return
        if self.state == 'playing':
            self.audio.pause()
        elif self.state == 'paused':
            self.audio.resume()
        elif self.queue.current is not None:
            self._failures = 0
            self._start()
        else:
            self._failures = 0
            if self.queue.next() is not None:
                self._start()

    def next(self):
        if not len(self.queue):
            return
        self._failures = 0
        if self.queue.next() is None:
            self._say('That was the last song.')
            return
        self._start()

    def previous(self):
        """Back to the start of the song if it has played a while, otherwise the song before."""
        if not len(self.queue):
            return
        self._failures = 0
        playing_a_while = self.audio is not None and self.audio.position > RESTART_AFTER
        if not (self.queue.current is not None and playing_a_while):
            self.queue.previous()               # at the very first song it stays: that song starts again
        self._start()

    def seek(self, seconds: float):
        track = self.queue.current
        if track is None or self.state not in ('playing', 'paused'):
            return
        if track.length:
            seconds = min(seconds, max(0.0, track.length - 0.5))
        self.audio.seek(max(0.0, seconds))
        self._position_changed(seconds)

    def skip(self, seconds: float):
        if self.audio is not None and self.state in ('playing', 'paused'):
            self.seek(self.audio.position + seconds)

    def _stop(self):
        if self.audio is not None:
            self.audio.stop()
        self._position_changed(0.0)

    # ----- what the engine tells us -----
    def _state_changed(self, state: str):
        self.state = state
        if state == 'playing':
            startlog.finish('first sound')     # only after a start with songs; once
            if self.status.text().startswith('Connecting'):
                self._say('')
        elif state == 'connecting':
            self._say('Connecting to the sound output…')
        self._update_buttons()

    def _device_changed(self, name: str):
        if self.state == 'connecting':
            self._say(f'Connecting to “{name}”…')

    def _position_changed(self, seconds: float):
        if not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(int(seconds * 1000))
            self.elapsed_label.setText(logic.time_text(seconds) or '0:00')
        self.position_shown.emit(seconds)

    def _song_ended(self, path):
        track = self.queue.current
        if track is None or path != track.path:
            return                              # an older song's end, arriving just after Next was pressed
        self._failures = 0                      # a song played right to its end: the run of failures is over
        if self.queue.song_ended() is None:
            self._position_changed(0.0)
            self._say('')
            self._update_buttons()
            return
        self._start()

    def _error(self, message: str):
        self._say(message, error=True)
        self.ctx.log(f'Player: {message}')
        track = self.queue.current
        if track is None or not message.startswith(f'“{track.path.name}”'):
            return                              # the sound output or ffmpeg is the problem (skipping would not help),
                                                # or an older song's error arriving just after Next was pressed
        self._failed[id(track)] = message
        self._failures += 1
        self._mark_all()
        if self._failures >= len(self.queue) or self.queue.next() is None:
            return
        self._start()

    # ----- what is shown -----
    def _show_now_playing(self, track):
        same = track is not None and track is getattr(self, '_shown_track', None)
        self._shown_track = track
        if not same:                            # the same song again (repeat one, Previous) keeps its cover
            self._cover_image = QImage()
            if track is None or not track.has_cover:
                for view in (self.cover, self.big_cover):
                    view.set_image(None, animate=track is not None)
            # a cover being read: the old one stays until it arrives, then they cross-fade (V5.2, _show_cover)
        self.big_title.set_full_text(track.title if track is not None else 'Nothing playing')
        self.big_artist.set_full_text(track.artist if track is not None else '')
        self.big_album.set_full_text(track.album if track is not None else '')
        self.big_artist.setVisible(bool(self.big_artist.full_text()))
        self.big_album.setVisible(bool(self.big_album.full_text()))
        if track is None:
            self.title_label.set_full_text('Nothing playing')
            self.detail_label.set_full_text('')
            self.total_label.setText('')
            self.seek_slider.setRange(0, 0)
            self.elapsed_label.setText('0:00')
        else:
            self.title_label.set_full_text(track.title)
            self.detail_label.set_full_text(' · '.join(part for part in (track.artist, track.album) if part))
            self.total_label.setText(logic.time_text(track.length))
            self.seek_slider.setRange(0, int((track.length or 0) * 1000))
            if not same and track.has_cover:
                self._load_cover(track)
        self._update_buttons()

    def _load_cover(self, track):
        def work():
            try:
                found = tags.read_cover(track.path)
            except Exception:
                found = None
            try:
                self.relay.cover.emit(track, found[0] if found else None)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=work, name='player-cover', daemon=True).start()

    def _show_cover(self, track, data):
        if track is not self.queue.current:
            return
        image = QImage.fromData(data) if data else QImage()
        self._cover_image = image
        for view in (self.cover, self.big_cover):
            view.set_image(image, animate=True)     # the old cover (or the quiet square) cross-fades to this one
        self.shown.emit()

    @property
    def cover_image(self) -> QImage:
        """The full-size cover of the song playing (a null image while there is none or it is being read)."""
        return self._cover_image

    def _update_buttons(self):
        playing = self.state in ('playing', 'connecting')
        self.play_button.setIcon(icon('pause' if playing else 'play', theme.PALETTE['on_primary']))
        self.play_button.setAccessibleName('Pause' if playing else 'Play')
        self.play_button.setToolTip(('Pause' if playing else 'Play') + '\nShortcut: Space')
        has_songs = bool(len(self.queue))
        for widget in (self.play_button, self.previous_button, self.next_button, self.remove_button,
                       self.clear_button):
            widget.setEnabled(has_songs)
        self.edit_button.setEnabled(self.queue.current is not None)
        self.add_row.setVisible(not self.big_view or not has_songs)     # the big view never hides how to add songs
        self.seek_slider.setEnabled(self.queue.current is not None and self.seek_slider.maximum() > 0)
        self._style_toggle(self.shuffle_button, self.queue.shuffle)
        self._style_toggle(self.repeat_button, self.queue.repeat != logic.REPEAT_OFF,
                           'repeat_one' if self.queue.repeat == logic.REPEAT_ONE else 'repeat')
        self.shuffle_button.setToolTip('Shuffle: ' + ('on' if self.queue.shuffle else 'off'))
        self.repeat_button.setToolTip({logic.REPEAT_OFF: 'Repeat: off', logic.REPEAT_ALL: 'Repeat: the whole list',
                                       logic.REPEAT_ONE: 'Repeat: this song'}[self.queue.repeat])
        self.shuffle_button.setAccessibleName('Shuffle, ' + ('on' if self.queue.shuffle else 'off'))
        current = self.queue.current
        shown = (current.title, playing) if current is not None and self.state != 'stopped' else ('', False)
        if shown != getattr(self, '_announced_playing', None):
            self._announced_playing = shown
            self.now_playing.emit(*shown)
        self.repeat_button.setAccessibleName(
            {logic.REPEAT_OFF: 'Repeat, off', logic.REPEAT_ALL: 'Repeat, whole list',
             logic.REPEAT_ONE: 'Repeat, this song'}[self.queue.repeat])
        self.shown.emit()

    def _style_toggle(self, widget, on, name=None):
        widget.setIcon(icon(name or widget.property('icon_name'), theme.PRIMARY if on else theme.DIM))

    # ----- the big "now playing" view -----
    def toggle_big_view(self):
        self.set_big_view(not self.big_view)

    def set_big_view(self, big: bool):
        """The big view (cover as large as the room allows, the list and the equalizer hidden) or the normal one.
        Remembered between runs. The add buttons stay while the list is empty, so an empty big view is never a trap."""
        self.big_view = bool(big)
        logic.save_options(big_view=self.big_view)
        self._apply_view(animate=True)

    def _apply_view(self, animate: bool = True):
        big = self.big_view
        for widget in (self.cover, self.now_words, self.eq_panel, self.table):
            widget.setVisible(not big)
        self.big_panel.setVisible(big)
        if animate:                                 # what just appeared fades in (V5.2); the rest is already there
            for widget in ((self.big_panel,) if big else (self.cover, self.now_words, self.eq_panel, self.table)):
                motion.fade_in(widget, duration=motion.NORMAL)
        text = 'List view' if big else 'Big view'
        tip = ('Show the song list and the equalizer again.' if big else
               'Show the cover large and hide the song list and the equalizer.')
        self.view_button.setText(text)
        self.view_button.setAccessibleName(text)
        self.view_button.setToolTip(f'{tip}\nShortcut: {shortcut_text(BIG_VIEW_KEYS)}')
        self._update_buttons()

    # ----- the mini player (V7.55) -----
    def toggle_mini_player(self):
        if self.mini is not None and self.mini.isVisible():
            self.mini.close()
        else:
            self.show_mini_player()

    def show_mini_player(self):
        """Open the mini player (built now the first time: nothing of it exists before)."""
        if self.mini is None:
            from .mini import MiniPlayer
            self.mini = MiniPlayer(self)
        self.mini.open()

    # ----- shuffle, repeat, volume -----
    def toggle_shuffle(self):
        self.queue.set_shuffle(not self.queue.shuffle)
        logic.save_options(shuffle=self.queue.shuffle)
        self._update_buttons()

    def cycle_repeat(self):
        modes = logic.REPEAT_MODES
        self.queue.set_repeat(modes[(modes.index(self.queue.repeat) + 1) % len(modes)])
        logic.save_options(repeat=self.queue.repeat)
        self._update_buttons()

    def _volume_changed(self, value: int):
        if self.audio is not None:
            self.audio.set_volume(value / 100)
        self._volume_timer.start()              # saved a moment after the slider stops moving

    def _save_volume(self):
        logic.save_options(volume=self.volume_slider.value())

    # ----- equalizer -----
    def _eq_changed(self, _gains, _on):
        if self.audio is not None:
            self._send_eq()
        self._eq_timer.start()                  # saved a moment after the sliders stop moving

    def _send_eq(self):
        panel = self.eq_panel
        self.audio.set_eq(panel.gains(), panel.on(), panel.freqs(), panel.limiter())

    def _save_eq(self):
        panel = self.eq_panel
        logic.save_eq(panel.on(), panel.gains(), panel.freqs(), panel.limiter())

    # ----- other tools -----
    def edit_tags(self):
        track = self.queue.current
        if track is None:
            return
        if not Path(track.path).is_file():
            self._say(f'“{track.path.name}” is not there any more.', error=True)
            return
        refusal = self.ctx.bus.send('library', [track.path])
        if refusal:
            self._say(refusal, error=True)

    # ----- the sidebar's list of recent folders -----
    def sidebar_menu(self):
        """What the ▾ next to the Player in the sidebar lists: (text, tooltip, what to do); nothing to do = greyed."""
        folders = logic.recent_folders()
        if not folders:
            return [('No folders added yet', 'Folders you add in the Player show up here.', None)]
        return [(folder_title(folder), str(folder), lambda folder=folder: self.open_recent_folder(folder))
                for folder in folders]

    def open_recent_folder(self, folder):
        """Add a recently used folder to the list again."""
        folder = Path(folder)
        if not folder.is_dir():
            logic.forget_folder(folder)
            self._say(f'The folder “{folder_title(folder)}” is not there any more, so it was taken off the list.',
                      error=True)
            return
        self.load([folder])

    # ----- closing -----
    def shutdown(self):
        """Stop the sound and end ffmpeg (the window calls this when it closes)."""
        self._open_requests.clear()
        self._volume_timer.stop()
        self._eq_timer.stop()
        self._save_volume()
        self._save_eq()
        if self.mini is not None:                   # a window of its own: it would outlive the main window
            self.mini.close()
            self.mini.deleteLater()
            self.mini = None
        if self.audio is not None:
            self.audio.close()

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
