"""Player tab: a list of songs to play, with play/pause, previous/next, seek, volume, shuffle and repeat.

Playing only reads files. The sound engine (``output``, which loads Qt Multimedia on its own thread) is
created by ``warm_up`` once the window is up (V6.05), or at the first Play, so the Player costs nothing
before the window appears. The page never waits for sound: decoding and output run on their own threads,
and what happens arrives here as signals.
"""
from __future__ import annotations

import gc
import os
import sys
import threading
from collections import deque
from pathlib import Path

from PySide6.QtCore import QEvent, QItemSelectionModel, QModelIndex, QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QIcon, QImage
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QMenu, QScrollArea, QVBoxLayout, QWidget)

from core import media, motion, playlist, startlog, system, tags, theme
from core import texts as core_texts
from core.folders import folder_title, natural_key
from core.flow import FlowRow
from core.foldertree import GroupItem, folder_icon
from core.rowshift import shifts
from core.sendto import send_files
from core.toolkit import Context
from core.widgets import (EmptyState, add_shortcut, button, divider, drop_menu, file_manager_name, label, opens_menu, page, set_icon,
                          set_role, shortcut_text, show_file)

from . import fileinfo, logic, look, mediakeys
from . import mini_texts, texts
from . import mini_texts as T
from core.columns import Columns

from .compact import SKIP_SECONDS, SeekSlider, VolumeSlider, icon
from .coversize import CoverSize
from .covers import Thumbs, decode_cover
from .dragging import RowDrag
from .eq_ui import EqPanel, name_dialog
from .find import KEYS as FIND_KEYS, FindBox
from .follow import Follower
from .layouts import PlayerLayout
from .levels import LEVEL_ROLE, LevelClock, LevelDelegate, still_icon
from .listhead import ListHead
from .listmenu import DOWN_KEYS, UNDO_KEYS, UP_KEYS, ListMenu
from .nowplaying import CoverView, LinesLabel
from .reopen import LastList
from .rowbuttons import RowButtons
from .rowlook import QueueTree, SongDelegate, text_growth
from .rowsize import RowSize
from .sleep import SleepTimer
from .visualizer import Visualizer
from .coverflight import CoverFlight

COLUMN_KEYS = ['Title', 'Artist', 'Album', 'Length']     # remembered under these, whatever the language
TITLE, ARTIST, ALBUM, LENGTH = range(len(COLUMN_KEYS))      # the play mark is the icon in the Title cell
RESTART_AFTER = 3.0                 # Previous restarts the song when it has played longer than this
LONG_STATUS = 80                    # characters: a longer message is also in the status line's tooltip
BIG_LOAD = 500                      # songs added at once from which Python stops re-checking them (see _show_added)
MANY_ROWS = 200                     # removing more songs than this at once redraws the list (faster than one by one)
LIST_MIN_HEIGHT = 170                # px: about five songs and the header, while the equalizer's sliders are open
LIST_LOW_HEIGHT = 124                # px: about three songs: with the sliders closed the smallest window needs no scrolling
MUTE_KEYS = 'Meta+M' if system.IS_MAC else 'Ctrl+M'     # ⌃M on a Mac, where ⌘M is for minimizing windows
BIG_VIEW_KEYS = 'Ctrl+B'            # ⌘B on a Mac: the big "now playing" view and back
MINI_KEYS = 'Ctrl+Shift+M'          # ⇧⌘M on a Mac (as Apple Music's "Switch to MiniPlayer"): the mini player
COVER_LIMIT = 1024                  # px: covers are kept at most this big, or the biggest screen's height if larger


class _Content(QWidget):
    """The page inside its scroll area. Once something on the page wraps (the equalizer's header row, the now-playing
    text), the scroll area sizes the page by its *preferred* height for the width, so the list could not give up the room
    it prefers (192 px) down to its minimum (170 px) and the page scrolled on a small window (2 px on Windows' taller
    controls). This makes the page ask only for the height its parts need at their minimum."""

    placed = None           # called when everything on the page has its new place, before any of it is drawn

    def heightForWidth(self, width: int) -> int:
        return self.layout().totalMinimumHeightForWidth(width)

    def event(self, event):
        done = super().event(event)
        if self.placed is not None and event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self.layout().activate()
            self.placed()
        return done


class _Relay(QObject):
    cover = Signal(object, object)          # the song, its cover as a QImage (None: none or unreadable)


OUTPUT_LABEL_CHARS = 28        # the output key shows at most this much of an output's name (then "…")


def cover_limit() -> int:
    """The biggest cover side worth keeping, in device pixels: the big view's cover is a square inside the window, so
    never bigger than the largest screen's shorter side (at least ``COVER_LIMIT``). Asked on the window's thread."""
    sides = [round(min(screen.geometry().width(), screen.geometry().height()) * screen.devicePixelRatio())
             for screen in QGuiApplication.screens()]
    return max([COVER_LIMIT] + sides)


class PlayerTab(QWidget):
    @property
    def sidebar_menu_label(self) -> str:
        return texts.SIDEBAR_RECENT             # the ▾ next to the Player in the sidebar (see sidebar_menu)

    # (song title, playing?) for listeners that only need the playback summary.
    now_playing = Signal(str, bool)
    # The mini player (V7.55, mini.py) follows these: what is shown changed (song, cover, Play/Pause, buttons), and
    # the position in seconds. full_window_wanted: its "full window" button; the window shows itself and this page.
    shown = Signal()
    position_shown = Signal(float)
    silence_shown = Signal()                    # ``silent`` may have changed: the compact views' speaker follows
    full_window_wanted = Signal()
    @property
    def mini_player_text(self) -> str:
        return mini_texts.TRAY                  # the tray menu's entry (the window asks; no import of the Player)

    MINI_KEYS = MINI_KEYS

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)      # the window builds it inside its page stack (v.8.6.1)
        page(self)
        self.setStyleSheet(look.page_sheet())      # the transport keys, times and EQ numbers ("Hi-fi silver", look.py)
        self.ctx = ctx
        self.queue = logic.Queue()
        self.audio = None                   # AudioOutput, created by warm_up or on the first Play
        self.mini = None                    # the mini player, built the first time it is opened (V7.55)
        self.state = 'stopped'
        self._wanted: str | None = None     # 'playing' or 'paused': what was asked for, until the engine is there
        self._failures = 0                  # songs in a row that could not be played
        self._ahead = None                  # the song the engine was told follows this one without a gap
        self._ahead_token = 0               # its number: one more each time the engine is told
        self._stale_token = 0               # an answer about this number or a lower one is about an earlier song
        self._asked: float | None = None    # the place last asked for (a start or a seek), until the engine is there
        self._held: float | None = None     # the current song waits here, paused, without being loaded (see _hold)
        self._folder_rows = []
        self._tail = (None, {}, {})         # the last run of songs shown: its folder and folder rows (see _add_rows)
        self._marked = None                 # the song whose row shows the play marks (see _mark_playing)
        self._marked_groups: list = []      # the folder rows showing the play mark
        self._open_folders: set = set()     # folders the person opened in the list, kept when the list is redrawn
        self._open_requests = deque()
        self._opened: list = []             # the songs of the last selection opened from Explorer/Finder (V5.3)
        self._set: list = []                # the songs of the DJ set that was sent last (BPM & Key)
        self._volume_timer = QTimer(self)
        self._volume_timer.setSingleShot(True)
        self._volume_timer.setInterval(400)
        self._volume_timer.timeout.connect(self._save_volume)
        self._eq_timer = QTimer(self)
        self._eq_timer.setSingleShot(True)
        self._eq_timer.setInterval(400)
        self._eq_timer.timeout.connect(self._save_eq)
        self.last_list = LastList(self)
        self.media_keys = None              # mediakeys.MediaKeys once the window is up (Windows only)
        self.relay = _Relay()
        self.relay.cover.connect(self._show_cover)
        saved = logic.options()

        # When the equalizer and the list cannot both fit (a small window), the page scrolls instead of squeezing the
        # list down to its header (UX-11); the list keeps room for about five songs.
        # The parts are made here; layouts.py puts them in their places (Settings → Look → Button layout, v.8.17.0).
        across = QHBoxLayout(self)
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setAccessibleName(texts.TOUR_TITLE)         # (Tab stops here, for the keys that scroll)
        content = _Content()
        self.scroll.setWidget(content)
        self.scroll.verticalScrollBar().rangeChanged.connect(lambda *_: QTimer.singleShot(0, self, self._drop_scroll_bar))
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 8, 28, 11)    # 16 px less the 5 px the status line grew by (its Undo button)
        layout.setSpacing(look.ROW_GAP)

        self.add_row = QWidget()                    # hidden in the big view while the list has songs
        FlowRow(self.add_row, spacing=6)
        self.add_files_button = button(texts.ADD_FILES, self.add_files, icon='add_file')
        add_shortcut(self, 'Ctrl+O', self.add_files, shown_on=self.add_files_button)
        self.add_folder_button = button(texts.ADD_FOLDER, self.add_folder, icon='add_folder')
        self.bar_line = divider(vertical=True)
        self.remove_button = button(texts.REMOVE, self.remove_selected, 'ghost', texts.REMOVE_TIP, icon='remove')
        self.clear_button = button(texts.CLEAR, self.clear_list, 'ghost', texts.CLEAR_TIP, icon='clear')
        self.more_button = button('', None, 'icon', texts.MORE_TIP)     # what is not needed every day
        opens_menu(self.more_button, self._show_more)
        set_icon(self.more_button, 'more')
        self.more_button.setAccessibleName(texts.MORE)
        self.more_menu = QMenu(self)
        # on the right three quiet buttons, close together (v.8.15.0: they stood beside the song's name). They drop their
        # words before the add buttons have to wrap
        self.bar_box = _Content()
        self.bar = QHBoxLayout(self.bar_box)
        self.bar.setContentsMargins(0, 0, 0, 0)
        self.bar.setSpacing(4)
        self.edit_button = button(texts.EDIT_TAGS, self.edit_tags, 'ghost', texts.EDIT_TAGS_TIP, icon='edit')
        self.view_button = button(texts.BIG_VIEW, self.toggle_big_view, 'ghost', icon='big_view')
        add_shortcut(self, BIG_VIEW_KEYS, self.toggle_big_view, what=f'{texts.BIG_VIEW} / {texts.LIST_VIEW}')
        self.mini_button = button(mini_texts.OPEN, self.toggle_mini_player, 'ghost',
                                  mini_texts.OPEN_TIP + '\n' + mini_texts.SHORTCUT.format(keys=shortcut_text(MINI_KEYS)),
                                  icon='mini_player')
        self.mini_button.setAccessibleName(mini_texts.OPEN)
        add_shortcut(self, MINI_KEYS, self.toggle_mini_player, what=mini_texts.OPEN)
        # now playing: the cover, the song's name and the transport row
        self.cover = CoverView(blank=look.page_colours)    # scaled from the full-size picture, cross-fades (V5.2)
        self.now_words = QWidget()                  # the small cover and these words give way to the big view
        words = QVBoxLayout(self.now_words)
        words.setSpacing(2)
        # one line each, ending in "…" when too long (a long name used to push the page wider than the window)
        self.title_label = LinesLabel('title', 1, T.SONG, Qt.AlignmentFlag.AlignLeft)
        self.title_label.setObjectName('SongTitle')     # a skin's page titles may be small letters; a song's never are
        words.addWidget(self.title_label)
        self.detail_label = LinesLabel('dim', 1, texts.ARTIST_AND_ALBUM, Qt.AlignmentFlag.AlignLeft)
        words.addWidget(self.detail_label)
        words.addStretch()

        # the big view: the cover as large as the room allows, then title, artist and album on lines of their own
        self.big_panel = QWidget()
        big = QVBoxLayout(self.big_panel)
        big.setContentsMargins(0, 0, 0, 0)
        big.setSpacing(4)
        self.big_cover = CoverView(blank=look.page_colours)
        big.addWidget(self.big_cover, 1)
        big.addSpacing(8)
        self.big_title = LinesLabel('big_title', 2, T.SONG)
        self.big_artist = LinesLabel('big', 2, T.ARTIST)
        self.big_album = LinesLabel('big_dim', 2, texts.ALBUM)
        for widget in (self.big_title, self.big_artist, self.big_album):
            big.addWidget(widget)
        self.big_panel.setVisible(False)
        self._cover_image = QImage()            # the full-size cover of the song playing (both views scale from it)

        # transport
        self.transport_row = QWidget()
        transport = QHBoxLayout(self.transport_row)
        transport.setContentsMargins(0, 0, 0, 0)
        transport.setSpacing(look.KEY_GAP)
        self.shuffle_button = self._icon_button('shuffle', texts.SHUFFLE, self.toggle_shuffle)
        self.previous_button = self._icon_button('previous', T.PREVIOUS, self.previous)
        self.play_button = button('', self.toggle_play, 'primary')     # the black key (tile: .tk.play)
        self.play_button.setProperty('transport', True)
        self.play_button.setFixedSize(look.PLAY_WIDTH, look.KEY)
        self.play_button.setIconSize(QSize(look.ICON, look.ICON))
        self.play_button.setAccessibleName(T.PLAY)
        self.next_button = self._icon_button('next', T.NEXT, self.next)
        self.repeat_button = self._icon_button('repeat', texts.REPEAT, self.cycle_repeat)
        # the buttons sit in the middle of the page (v.8.2.0): the room on one side and the volume part on the other get equal shares (stretch 1 each), so the volume no longer pushes them left
        self.no_volume = QWidget()
        for widget in (self.shuffle_button, self.previous_button, self.play_button, self.next_button,
                       self.repeat_button):
            transport.addWidget(widget)
        self.volume_part = QWidget()
        volume = QHBoxLayout(self.volume_part)
        volume.setContentsMargins(0, 0, 0, 0)
        volume.setSpacing(8)
        # the Player's own sound output (v.8.8.0). v.8.8.1: a quiet key with the speaker and the output's name
        # ("Windows default", "Speakers"), at the right end of the equalizer row under the volume, so it is found
        self.output_button = button('', None, 'ghost', icon='output')
        opens_menu(self.output_button, self._show_outputs)
        self._output_choice = logic.output_choice()     # (id, name), or None: the system default
        self._outputs = None                            # [(id, name)] once the sound thread has listed them
        self.outputs_menu = None
        self.volume_slider = VolumeSlider()
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setAccessibleName(T.VOLUME)
        self.volume_slider.setToolTip(texts.VOLUME_TIP)
        self.volume_slider.setValue(saved['volume'])
        self.volume_slider.valueChanged.connect(self._volume_changed)
        self.muted = False                              # not kept when the app closes
        self._audible = saved['volume'] or logic.DEFAULTS['volume']      # what the speaker brings back from 0
        self.mute_button = button('', self.toggle_mute, 'icon')
        self._show_mute()
        # Ctrl+M: a plain M belongs to the list, where typing letters goes to a song
        add_shortcut(self, MUTE_KEYS, self.toggle_mute, what=f'{texts.MUTE} / {texts.UNMUTE}')
        volume.addWidget(self.mute_button)
        volume.addWidget(self.volume_slider)
        self.head_box = _Content()
        self.head = QGridLayout(self.head_box)
        self.head.setContentsMargins(0, 0, 0, 0)
        self.head.setHorizontalSpacing(0)           # the gap beside the cover belongs to the words
        self.head.setVerticalSpacing(look.ROW_GAP)

        # seek bar
        self.seek_row = QWidget()
        seek = QHBoxLayout(self.seek_row)
        seek.setContentsMargins(0, 0, 0, 0)
        seek.setSpacing(10)
        self.elapsed_label = label('0:00', 'clock')     # Red Hat Mono, so the numbers line up
        self.elapsed_label.setMinimumWidth(52)
        self.elapsed_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)      # level with the page
        self.elapsed_label.setAccessibleName(T.TIME_PLAYED)
        self.seek_slider = SeekSlider()
        self.seek_slider.setObjectName('SeekSlider')
        self.seek_slider.setAccessibleName(T.POSITION)
        self.seek_slider.sliderMoved.connect(lambda ms: self.elapsed_label.setText(logic.time_text(ms / 1000)))
        self.seek_slider.sought.connect(lambda ms: self.seek(ms / 1000))
        self.total_label = label('', 'clock')
        self.total_label.setMinimumWidth(52)
        self.total_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.total_label.setAccessibleName(T.LENGTH)
        seek.addWidget(self.elapsed_label)
        seek.addWidget(self.seek_slider, 1)
        seek.addWidget(self.total_label)

        # equalizer
        remembered = logic.eq_options()
        self.eq_panel = EqPanel(remembered['gains'], remembered['on'], freqs=remembered['freqs'],
                                limiter=remembered['limiter'], own_presets=logic.custom_presets())
        self.eq_panel.changed.connect(self._eq_changed)
        self.eq_panel.presets_changed.connect(logic.save_custom_presets)      # the owner's own presets (v.8.8.0)
        self.sound_row = _Content()             # the equalizer, and on the right where the Player plays
        sound = QHBoxLayout(self.sound_row)
        sound.setContentsMargins(0, 0, 0, 0)
        sound.setSpacing(12)
        sound.addWidget(self.eq_panel, 1)

        # the list
        self.table = QueueTree(list(texts.COLUMNS), texts.LIST_NAME)
        self.table.setItemDelegate(SongDelegate(self.table))
        self.columns = Columns(self.table, list(texts.COLUMNS), widths={ARTIST: 140, ALBUM: 140, LENGTH: self._length_width},
                               identity=(TITLE,), weights={TITLE: 2, ARTIST: 1, ALBUM: 1}, right=(LENGTH,), fill=ALBUM,
                               key=('player', 'hidden_columns'), keys=COLUMN_KEYS)
        self.eq_panel.toggle_button.clicked.connect(self._keep_list_room)
        self._keep_list_room()
        self.table.setIconSize(QSize(14, 14))
        self.thumbs = Thumbs(self.table)             # the small covers beside the titles
        self.levels = LevelClock(self.table, self._playing_cell)     # the playing song's moving level marks
        self.titles = LevelDelegate(self.table, self.levels, self.thumbs)
        self.table.setItemDelegateForColumn(TITLE, self.titles)
        self.row_size = RowSize(self)                # the grip in the header, and compact or roomy rows
        self.table.itemDoubleClicked.connect(self._double_clicked)
        for keys in ('Return', 'Enter'):             # Enter plays the focused song (Qt on a Mac would rename it)
            add_shortcut(self.table, keys, self._play_current, what=texts.PLAY_SELECTED).setContext(
                Qt.ShortcutContext.WidgetShortcut)
        self.table.itemExpanded.connect(self._folder_toggled)
        self.table.itemCollapsed.connect(self._folder_toggled)
        EmptyState(self.table, texts.EMPTY_HINT, 'player')
        self.finder = FindBox(self)
        add_shortcut(self, FIND_KEYS, self.finder.open, what=texts.FIND)
        self.list_menu = ListMenu(self)
        self.row_drag = RowDrag(self)
        self.row_buttons = RowButtons(self)
        self.follower = Follower(self)
        self.list_head = ListHead(self, self.finder, self.follower)     # the search bar; how long the list is
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.list_menu.show)
        info = add_shortcut(self, fileinfo.KEYS, self.list_menu.file_info, what=texts.INFO_TITLE)
        info.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)      # (Activity's list has this key too)
        for keys, step, what in ((UP_KEYS, -1, texts.MENU_UP), (DOWN_KEYS, 1, texts.MENU_DOWN)):
            add_shortcut(self.table, keys, lambda step=step: self.list_menu.move(step), what=what).setContext(
                Qt.ShortcutContext.WidgetShortcut)

        self.foot_row = _Content()                  # the message, and at most one thing to do about it (Undo)
        foot = QHBoxLayout(self.foot_row)
        foot.setContentsMargins(0, 0, 0, 0)
        foot.setSpacing(8)
        self.status = label('', 'dim')
        self.status.setMinimumHeight(look.INLINE_HEIGHT)    # the line keeps its height when the button comes and goes
        self.status.setMinimumWidth(1)              # a long message is cut off (whole in its tooltip), never the page wider
        foot.addWidget(self.status)
        self.status_button = button('', self._do_status_action, 'ghost')
        self.status_button.setProperty('inline', True)
        foot.addWidget(self.status_button)
        foot.addStretch()
        self.sleep = SleepTimer(self)
        foot.addWidget(self.sleep.button)
        foot.addWidget(self.list_head.times)        # how long the list is, under its right end
        self.status_button.setVisible(False)
        self._status_action = None
        self.foot_row.placed = self.list_head.fit_times
        for part in (self.bar_box, self.add_row, self.big_panel, self.cover, self.now_words, self.head_box, self.transport_row,
                     self.no_volume, self.volume_part, self.output_button, self.seek_row, self.sound_row, self.list_head,
                     self.table, self.foot_row, self.add_files_button, self.add_folder_button, self.bar_line,
                     self.remove_button, self.clear_button, self.more_button, self.edit_button, self.view_button,
                     self.mini_button):
            if part.parentWidget() is None:         # none is a window of its own, also not for a moment
                part.setParent(content)
        self.layouts = PlayerLayout(self, across, layout)
        self.flight = None                              # the cover on its way into the big view or back
        self.visualizer = Visualizer(self, content)     # the bars beside the cover
        self._update_output_tip()

        add_shortcut(self, 'Space', self.toggle_play, what=T.KEY_PLAY)
        add_shortcut(self, 'Left', lambda: self.skip(-SKIP_SECONDS), what=T.KEY_BACK.format(seconds=SKIP_SECONDS))
        add_shortcut(self, 'Right', lambda: self.skip(SKIP_SECONDS), what=T.KEY_FORWARD.format(seconds=SKIP_SECONDS))
        add_shortcut(self, 'Delete', self.remove_selected, what=texts.REMOVE_TIP)
        add_shortcut(self, UNDO_KEYS, self.list_menu.undo, what=texts.UNDO_WHAT)

        self.queue.set_shuffle(saved['shuffle'])
        self.queue.set_repeat(saved['repeat'])
        self.big_view = saved['big_view']
        self.tall_list = saved['tall_list']
        self._show_now_playing(None)
        self.cover_size = CoverSize(self, content)
        self._apply_view()                          # never animate at start-up

    # ----- small builders -----
    def retheme(self):
        """A theme switch: this page's own sheet, the icons made from palette colours and the marks in the list."""
        from .levels import forget_icons
        forget_icons()
        self.setStyleSheet(look.page_sheet())
        for widget in (self.previous_button, self.next_button):
            widget.setIcon(icon(widget.property('icon_name'), theme.DIM, look.ICON))
        self.finder.retheme()
        self._update_buttons()
        self._mark_all()

    def _length_width(self) -> int:
        """The Length column: wider for the bigger letters of bigger rows."""
        return round(80 * text_growth(getattr(self.table.itemDelegate(), 'cover', None)))

    def _drop_scroll_bar(self):
        """Take the page's scroll bar away when everything fits without it. Qt keeps it if the page is too tall only
        because the bar's own width makes a row of buttons wrap (v.8.11.0: seen after closing the equalizer's sliders)."""
        room, off = self.scroll.maximumViewportSize(), Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        if (self.scroll.verticalScrollBar().maximum() > 0
                and self.scroll.widget().heightForWidth(room.width()) <= room.height()):
            self.scroll.setVerticalScrollBarPolicy(off)
            self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def _keep_list_room(self):
        """The least height of the list; below it the page scrolls instead (UX-11)."""
        self.table.setMinimumHeight(LIST_MIN_HEIGHT if self.eq_panel.sliders_shown else LIST_LOW_HEIGHT)

    def _icon_button(self, name, text, slot):
        """A transport key: a 32 px quiet square with a Lucide icon (tile: .tk)."""
        widget = button('', slot, 'icon', text)
        widget.setAccessibleName(text)
        widget.setProperty('transport', True)
        widget.setFixedSize(look.KEY, look.KEY)
        widget.setIconSize(QSize(look.ICON, look.ICON))
        widget.setProperty('icon_name', name)
        widget.setIcon(icon(name, theme.DIM, look.ICON))
        return widget

    def _say(self, text: str, error: bool = False, action=None):
        """The status line. ``action``: (words, what to do), a small button beside the message."""
        self.status.setText(text)
        self.status.setToolTip(text if len(text) > LONG_STATUS else '')
        set_role(self.status, 'error' if error else 'dim')
        self._status_action = action
        if action is not None:
            self.status_button.setText(action[0])
            self.status_button.setAccessibleName(action[0])
        self.status_button.setVisible(action is not None)

    def _do_status_action(self):
        if self._status_action is not None:
            self._status_action[1]()

    def _show_more(self):
        self._fill_more_menu()
        drop_menu(self.more_menu, self.more_button)

    def _fill_more_menu(self):
        menu, undos = self.more_menu, self.list_menu.undos
        menu.clear()
        self.layouts.add_lines(menu)                # button layout "Minimal": what is not on the page
        save = menu.addAction(texts.SAVE_LIST)
        save.setEnabled(bool(len(self.queue)))
        save.triggered.connect(lambda: self.ask_playlist_name())
        menu.addMenu(self.sleep.menu)
        menu.addSeparator()
        undo = menu.addAction(self.list_menu.undo_words() + f'\t{shortcut_text(UNDO_KEYS)}')
        undo.setEnabled(bool(undos))
        undo.triggered.connect(lambda: self.list_menu.undo())
        if self.last_list.can_bring_back():
            menu.addAction(texts.BRING_BACK).triggered.connect(lambda: self.last_list.bring_back())

    # ----- adding songs -----
    def accept_files(self, paths):
        self.load(paths)

    def add_files(self):
        extensions = ' '.join('*' + e for e in sorted(media.MEDIA_EXTENSIONS | playlist.SUFFIXES))
        files, _ = QFileDialog.getOpenFileNames(self, texts.ADD_SONGS_TITLE, '',
                                                texts.MEDIA_FILTER.format(extensions=extensions))
        if files:
            self.load(files)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, texts.ADD_FOLDER_TITLE)
        if folder:
            self.load([folder])

    def play_files(self, paths, now: bool = True):
        """From another tool's Play / Add to queue button (through the Bus). ``now``: the first of the songs starts and the
        music goes on with the others, then where it was (``Queue.play_next``); otherwise they join the end of the list."""
        self.load(paths, play_now=now)

    def play_set(self, paths):
        """A DJ set (BPM & Key): plays now, in exactly this order, then the music goes on where it was. It takes the place
        of the set that was sent before, so a set that was changed and played again is not in the list twice."""
        self.load(paths, play_now=True, as_set=True)

    def open_files(self, paths, more: bool = False):
        """Songs the computer asked the app to open (Explorer/Finder; through the window, V5.1). The first plays at once
        and the rest queue after it. ``more``: the rest of the same selection, arriving late (V5.3): they join that
        selection's songs in name order and never interrupt the one playing."""
        self.last_list.opened()
        self._open_requests.append((paths, more))
        if len(self._open_requests) == 1:
            self._read_next_open()

    def queue_files(self, paths):
        """Right-click → Add to queue (v.8.7.0): files and folders join the end of the queue; nothing starts playing."""
        self.load(paths)

    def _read_next_open(self):
        paths, more = self._open_requests[0]
        if more and self._opened:
            self.load(paths, opened='more')
        else:
            self._opened = []
            self.load(paths, play_now=True, opened='first')

    def load(self, paths, play_now: bool = False, opened: str | None = None, as_set: bool = False):
        """Read the songs in the background, then put them in the list (at the end, or, with
        ``play_now``, right after the playing song, and start the first of them)."""
        self._say(texts.READING)

        def finished(found):
            if opened and not self._open_requests:  # the window closed during the read
                return
            self._loaded(found, play_now, opened, as_set)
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

        self.ctx.jobs.submit(texts.JOB_ADD.format(count=len(paths)), 'Player',
                             lambda job: logic.load_many(paths, job.token),
                             on_done=finished, on_failed=failed, ask_before_close=False)

    def _loaded(self, found, play_now: bool = False, opened: str | None = None, as_set: bool = False):
        if found is None:
            return
        tracks, notes = found
        before = self.queue.tracks
        if tracks and not opened:
            self.last_list.added()
        listed = None
        if opened and tracks:                   # songs opened from Explorer/Finder that are already in the list are
            tracks, listed = self._skip_listed(tracks)  # not added again; the first of them plays (v.8.7.2)
        if opened == 'more':
            if tracks:
                self.queue.add_to_group(self._opened, tracks, key=lambda track: natural_key(track.path))
                self._opened.extend(tracks)
                self._show_added(before, tracks)
                self._say(texts.ADDED_MORE.format(count=len(tracks)))
            return
        if opened == 'first':
            self._opened = ([listed] if listed is not None else []) + list(tracks)
        if listed is not None:
            was = self.queue.current
            self.play_track(listed)
            self.queue.play_between(listed, was)
            self._look_ahead()
            message = texts.PLAYED_LISTED.format(title=listed.title)
            if tracks:
                self.queue.play_next(tracks)
                self._show_added(before, tracks)
                message += ' ' + texts.ADDED.format(count=len(tracks))
            self._say(message + (texts.NOT_ADDED.format(notes='; '.join(notes[:3])) if notes else ''), error=bool(notes))
            logic.remember_folders(track.folder for track in tracks if track.folder is not None)
            return
        if play_now and tracks:
            self.queue.play_next(tracks)
            # the play command goes out before the list is redrawn (v.8.6.1: at 2,000 songs the first sound of a song
            # opened from Explorer waited ~0.5 s for the list)
            self.play_row(next(i for i, t in enumerate(self.queue.tracks) if t is tracks[0]))
            if as_set:
                self.queue.keep_in_order(tracks)
                old, self._set = {id(t) for t in self._set}, tracks
                self.queue.remove([i for i, t in enumerate(self.queue.tracks) if id(t) in old])
        else:
            self.queue.add(tracks)
        self._show_added(before, tracks)
        if tracks:
            self._say(texts.ADDED.format(count=len(tracks))
                      + (texts.NOT_ADDED.format(notes='; '.join(notes[:3])) if notes else ''), error=bool(notes))
        else:
            self._say(texts.NOTHING_FOUND.format(notes='; '.join(notes[:3])), error=True)
        logic.remember_folders(track.folder for track in tracks if track.folder is not None)

    # ----- saving the list as a playlist file -----
    def ask_playlist_name(self):
        """⋯ → Save the list as a playlist: ask for its name (tests replace this method)."""
        folders = {track.folder for track in self.queue.tracks}
        only = folders.pop() if len(folders) == 1 else None
        name = folder_title(only) if only is not None else core_texts.PLAYLIST_NAME
        self._name_dialog = name_dialog(self, texts.SAVE_LIST, texts.SAVE_LIST_LABEL, name, texts.SAVE_BUTTON,
                                        self.save_playlist)

    def save_playlist(self, name: str):
        """Every song of the list, in its order (also while Find hides some), as a file in "Playlists"."""
        songs = [(track.path, track.artist, track.title, track.length) for track in self.queue.tracks]
        guard = self.ctx.guard()

        def saved(path):
            self._say(texts.LIST_SAVED.format(count=len(songs), name=path.name),
                      action=(texts.MENU_SHOW.format(manager=file_manager_name()), lambda: show_file(path, self)))

        self.ctx.jobs.submit(texts.JOB_SAVE_LIST, 'Player', lambda _job: playlist.save(guard, name, songs),
                             on_done=saved, on_failed=lambda error: self._say(str(error), error=True))

    def add_tracks(self, tracks):
        """Put songs that are already read at the end of the list."""
        before = self.queue.tracks
        self.queue.add(tracks)
        self._show_added(before, tracks)

    def reopen(self, saved):
        """The list as it was when the app closed (``reopen.LastList``), its song paused where it was. Songs added since
        the start stay after it, and one that plays already goes on playing."""
        busy = self.queue.current is not None
        self.queue.put_first(saved.tracks)
        if not busy and saved.current is not None:
            self.queue.select(saved.current)
            self.queue.finished = saved.finished
            if saved.detour is not None:
                self.queue.set_detour(*saved.detour)
        self._refill()
        self._spare_memory_checks(saved.tracks)
        if not busy and saved.current is not None:
            if saved.finished:
                self._show_now_playing(self.queue.current)
            else:
                self._hold(saved.position)

    def _skip_listed(self, opened):
        """Songs opened from Explorer/Finder, less those already in the list (matched by file path, letter case
        ignored on Windows), and the list's entry for the first opened song if it is already there (the first in list
        order when it is listed more than once), else None."""
        listed = {}
        for track in self.queue.tracks:
            listed.setdefault(os.path.normcase(str(track.path)), track)
        first = listed.get(os.path.normcase(str(opened[0].path)))
        return [t for t in opened if os.path.normcase(str(t.path)) not in listed], first

    # ----- the list -----
    def _refill(self):
        """Redraw the whole list from the queue: songs added through a folder sit under one folder row
        (a run of songs from the same folder; a song dragged into the middle of a folder splits it in two)."""
        place = self.table.verticalScrollBar().value()
        self._folder_rows.clear()
        self.table.clear_all()
        self._tail = (None, {}, {})
        self._marked, self._marked_groups = self.queue.current, []     # the rows that had the marks are gone
        self._add_rows(self.queue.tracks)
        self._open_folders.intersection_update(group.folder for group in self._folder_rows)
        self.restore_open_folders()
        self.finder.apply()
        self._mark_folders()
        self._folder_lengths()
        self._update_buttons()
        self._look_ahead()
        self.follower.redrawn(place)

    def _folder_lengths(self):
        """Each folder row says how long its songs last, under Length."""
        lengths = {}
        for track in self.queue.tracks:
            above = self.table.song_for(track).parent()
            while above is not None:
                lengths[id(above)] = lengths.get(id(above), 0) + (track.length or 0)
                above = above.parent()
        dim = QColor(theme.LIST_DIM)
        for group in self._folder_rows:
            group.setText(LENGTH, logic.time_text(lengths.get(id(group), 0)))
            group.setTextAlignment(LENGTH, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            group.setForeground(LENGTH, dim)

    def folder_rows(self) -> list:
        """Every folder row, each before the folder rows inside it."""
        return list(self._folder_rows)

    def restore_open_folders(self):
        """The folder rows open and closed as the person left them."""
        for group in self._folder_rows:
            group.setExpanded(group.folder in self._open_folders)

    @shifts
    def _show_added(self, before, tracks):
        """Show songs just put in the queue (``before``: the list as it was). Songs that went in at the end get rows
        added after the others; songs put anywhere else (after the playing song, among a selection opened from
        Explorer) redraw the list."""
        now, count = self.queue.tracks, len(before)
        if (len(now) == count + len(tracks) and all(a is b for a, b in zip(before, now))
                and all(a is b for a, b in zip(tracks, now[count:]))):
            self._append_rows(tracks)
        else:
            self._refill()
        self._spare_memory_checks(tracks)

    @staticmethod
    def _spare_memory_checks(tracks):
        if len(tracks) >= BIG_LOAD:
            # Python now and then looks through every object there is for unused ones and holds up the sound thread
            # meanwhile: with 5,000 songs up to 89 ms on a busy PC, and the output holds 40 ms (a tick in the music).
            # What exists now is left out of that from here on; removed songs are still freed at once.
            gc.freeze()

    def _append_rows(self, tracks):
        """Rows for songs just added at the end of the queue, without redrawing the others (V6.2, performance audit
        P4: the whole list took ~60 ms at 2,000 songs and ~150 ms at 5,000). The same rows ``_refill`` would make:
        a song from the same folder as the last one joins its folder row."""
        known = len(self._folder_rows)
        self._add_rows(tracks)
        for group in self._folder_rows[known:]:
            group.setExpanded(group.folder in self._open_folders)
        self.finder.apply()
        self._mark_folders()
        self._folder_lengths()
        self._update_buttons()
        self._look_ahead()

    def _add_rows(self, tracks):
        """Add song rows (and the folder rows they need) at the end of the list, carrying on from ``_tail``: the
        folder of the last song shown and the rows of that run of songs (``_refill`` starts it afresh)."""
        folder, by_path, by_directory = self._tail
        style = self._row_style()
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        with self.table.adding():           # the rows go in together at the end (v.8.6.1)
            for track in tracks:
                if track.folder is not folder and track.folder != folder:     # (the same object: no path maths)
                    folder = track.folder
                    by_path, by_directory = {}, {}  # a song dragged into a folder splits it into separate runs
                    if folder is not None:
                        by_path[folder] = self.table.add_group(folder)
                        self._folder_rows.append(by_path[folder])
                group = by_path.get(folder)
                if folder is not None:
                    # the folder row of the song's own folder, worked out once per folder (path maths per song took
                    # about a third of a redraw)
                    directory = os.path.dirname(str(track.path))
                    if directory not in by_directory:
                        by_directory[directory] = self._group_for(track, folder, by_path)
                    group = by_directory[directory]
                song = self.table.add_song([track.title, track.artist, track.album, logic.time_text(track.length)],
                                           track, group)
                song.setTextAlignment(LENGTH, right)
                self._mark_song(song, track, style, fresh=True)
        self._tail = (folder, by_path, by_directory)

    def _group_for(self, track, folder, by_path):
        """The folder row of ``track``'s folder inside the added ``folder``, made (with the rows above it) if new."""
        group = by_path[folder]
        directory = folder
        parts = track.path.parent.relative_to(folder).parts if track.path.is_relative_to(folder) else ()
        for part in parts:
            directory = directory / part
            if directory not in by_path:
                by_path[directory] = self.table.add_group(directory, group)
                self._folder_rows.append(by_path[directory])
            group = by_path[directory]
        return group

    def _folder_toggled(self, item):
        if isinstance(item, GroupItem) and not self.finder.finding:     # (finding opens folders by itself)
            (self._open_folders.add if item.isExpanded() else self._open_folders.discard)(item.folder)

    @staticmethod
    def _row_style() -> dict:
        """Fonts and colours of song rows, made once per batch of rows (they follow the theme)."""
        bold = QFont()
        bold.setBold(True)
        return {'font': QFont(), 'bold': bold, 'error': QColor(theme.ERROR), 'playing': QColor(theme.PALETTE['playing']),
                'dim': QColor(theme.LIST_DIM), 'text': QColor(theme.LIST_TEXT)}

    def _mark_song(self, song, track, style=None, fresh: bool = False):
        """Show the row as playing, failed or neither. ``fresh``: a row just made (it has no marks to take off)."""
        style = style or self._row_style()
        playing = track is self.queue.current
        if playing or not fresh:
            song.setIcon(TITLE, still_icon() if playing else QIcon())     # LevelDelegate makes the marks move
            song.setData(TITLE, LEVEL_ROLE, True if playing else None)
        why = track.problem
        font = style['bold' if playing else 'font']
        for column in range(len(COLUMN_KEYS)):
            song.setFont(column, font)
            song.setForeground(column, style['error'] if why and column == TITLE else
                               style['playing'] if playing and column == TITLE else
                               style['dim'] if column != TITLE and not playing else style['text'])
        song.setToolTip(TITLE, why or str(track.path))

    def _playing_cell(self) -> QModelIndex:
        """Where the moving marks are: on the playing song, or on the closed folder it is in."""
        row = self.table.shown_playing()
        return self.table.indexFromItem(row, TITLE) if row is not None else QModelIndex()

    def _mark_folders(self, every: bool = False):
        """A folder row shows the play mark while the playing song is inside it (it may be closed). Only the rows whose
        mark changes are touched; ``every``: all of them (a theme switch)."""
        self.table.show_order(self.queue)       # the list draws the playing song's row, or its closed folder's
        inside = []
        item = self.table.song_for(self.queue.current)
        item = item.parent() if item is not None else None
        while item is not None:
            inside.append(item)
            item = item.parent()
        old = self._folder_rows if every else self._marked_groups
        for group in old:
            if not any(group is other for other in inside):
                group.setIcon(0, folder_icon())
        for group in inside:
            if every or not any(group is other for other in self._marked_groups):
                group.setIcon(0, icon('play', theme.PALETTE['playing'], 14))
        self._marked_groups = inside

    def _mark_playing(self):
        """Move the play marks to the playing song: only its row, the row that had them and their folder rows change
        (v.8.6.1: redrawing every row at each song change took ~90 ms at 2,000 songs)."""
        style, another = self._row_style(), self._marked is not self.queue.current
        for track in (self._marked, self.queue.current):
            song = self.table.song_for(track) if track is not None else None
            if song is not None:
                self._mark_song(song, track, style)
        self._marked = self.queue.current
        self._mark_folders()
        if another:
            self.follower.song_changed()

    def _mark_all(self):
        """Every row again (a theme switch changes the colours)."""
        style = self._row_style()
        for song in self.table.songs():
            self._mark_song(song, song.payload, style)
        self._folder_lengths()
        self._marked = self.queue.current
        self._mark_folders(every=True)

    def rows_moved(self):
        """Rows were moved to other places in the list (``ListMenu``), and the queue has the same new order."""
        self._folder_rows = folders = list(self.table.groups())
        for at, group in enumerate(folders):            # grows while it is read: each folder's own folders follow it
            folders[at + 1:at + 1] = [group.child(i) for i in range(group.childCount())
                                      if isinstance(group.child(i), GroupItem)]
        self._tail = self._find_tail()
        self._look_ahead()

    def selected_tracks(self) -> list:
        """The selected songs in the order shown (a selected folder counts as all its songs; while finding, only
        those found)."""
        return self.finder.shown(self.table.selected_payloads())

    def _selected_indexes(self) -> list[int]:
        """Positions in the queue of the selected songs."""
        position = {id(track): i for i, track in enumerate(self.queue.tracks)}
        return sorted(position[id(track)] for track in self.selected_tracks())

    def _double_clicked(self, item, _column=0):
        if not isinstance(item, GroupItem):             # a folder row opens and closes
            self.play_track(item.payload)

    def _play_current(self):
        """Enter in the list: play the focused song; on a folder row, open or close it."""
        item = self.table.currentItem()
        if isinstance(item, GroupItem):
            with self.table.folding(self.table.currentIndex()):
                item.setExpanded(not item.isExpanded())
        elif item is not None:
            self.play_track(item.payload)

    @shifts
    def remove_selected(self):
        rows = self._selected_indexes()
        if not rows:
            return
        tracks = self.queue.tracks
        gone = [tracks[row] for row in rows]
        folders = any(isinstance(item, GroupItem) for item in self.table.selectedItems())
        neighbour = self._neighbour(gone)
        current = self.queue.current
        self.list_menu.remember(tracks, gone, current if any(track is current for track in gone) else None)
        stopped = self.queue.remove(rows)
        if stopped:                         # the playing song went: stop and show nothing (as before)
            self._stop()
        self._take_rows(gone)
        if neighbour is not None:           # so Delete, Delete, Delete works, and the arrow keys go on from there
            self._select_song(neighbour, folder_too=folders)
        if stopped:
            self._show_now_playing(None)    # another song went: the playing one keeps its title, cover and place
        self._say(texts.REMOVED.format(count=len(gone)), action=self.list_menu.undo_action())

    def _neighbour(self, gone):
        """The song to select once ``gone`` are removed: the next one in the same folder row, else the one before
        there, else the next or the one before anywhere. None when no song is left."""
        doomed = {id(track) for track in gone}
        songs = [song for song in self.table.songs() if not song.isHidden()]
        last = max(i for i, song in enumerate(songs) if id(song.payload) in doomed)
        folder = songs[last].parent()
        after = [song for song in songs[last + 1:] if id(song.payload) not in doomed]
        before = [song for song in reversed(songs[:last]) if id(song.payload) not in doomed]
        for songs_left in (after, before):
            for song in songs_left:
                if song.parent() is folder:
                    return song.payload
        return next((song.payload for song in after + before), None)

    def _select_song(self, track, folder_too: bool):
        """Select this song's row, or the closed folder row it is in. A folder row is only made the keyboard's place,
        not selected, unless ``folder_too``: after removing single songs, one more Delete must not take a whole folder."""
        item = self.table.song_for(track)
        above = item.parent()
        while above is not None:
            if not above.isExpanded():
                item = above
            above = above.parent()
        flags = QItemSelectionModel.SelectionFlag
        select = folder_too or not isinstance(item, GroupItem)
        self.table.setCurrentItem(item, TITLE, flags.ClearAndSelect | flags.Rows if select else flags.NoUpdate)

    def _take_rows(self, gone):
        """Take the rows of songs just removed from the queue out of the list, without redrawing the others (a redraw
        took ~250 ms at 5,000 songs). When a redraw would arrange the remaining rows differently, it is redrawn."""
        if len(gone) > MANY_ROWS:
            self._refill()
            return
        self.table.remove_payloads(gone)
        self._folder_rows = [group for group in self._folder_rows if group.song_count]
        if not self._as_redrawn():
            self._refill()
            return
        self._marked_groups = [group for group in self._marked_groups if group.song_count]
        self._marked = self.queue.current
        self._open_folders.intersection_update(group.folder for group in self._folder_rows)
        self.finder.apply()
        self._mark_folders()
        self._tail = self._find_tail()
        self._folder_lengths()
        self._update_buttons()
        self._look_ahead()

    def _as_redrawn(self) -> bool:
        """Are the rows left after a removal arranged as ``_refill`` would arrange them? Not when two runs of songs from
        the same folder now touch (they share one folder row), nor when a subfolder's first song went and the
        subfolder now belongs further down."""
        folder, runs = None, 0
        for track in self.queue.tracks:
            if track.folder is not folder and track.folder != folder:
                folder = track.folder
                runs += folder is not None
        if runs != len(self.table.groups()):
            return False
        position = {id(track): i for i, track in enumerate(self.queue.tracks)}
        for group in self._folder_rows:
            children = [group.child(i) for i in range(group.childCount())]
            if any(isinstance(child, GroupItem) for child in children):
                firsts = [position[id((child.songs()[0] if isinstance(child, GroupItem) else child).payload)]
                          for child in children]
                if firsts != sorted(firsts):
                    return False
        return True

    def _find_tail(self):
        """``_tail`` for the rows as they are: the last run's folder and its folder rows."""
        tracks = self.queue.tracks
        if not tracks or tracks[-1].folder is None:
            return None, {}, {}
        top = self.table.groups()[-1]
        start = next(i for i, group in enumerate(self._folder_rows) if group is top)
        return tracks[-1].folder, {group.folder: group for group in self._folder_rows[start:]}, {}

    @shifts
    def clear_list(self):
        gone = self.queue.tracks
        if gone:
            self.list_menu.remember(gone, gone, self.queue.current)
        self.last_list.own = False
        self._stop()
        self.queue.clear()
        self._open_folders.clear()
        self._refill()
        self._show_now_playing(None)
        self._say(texts.REMOVED.format(count=len(gone)) if gone else '', action=self.list_menu.undo_action() if gone else None)

    # ----- playing -----
    def warm_up(self):
        """Get the sound engine ready before the first Play (V6.05, performance audit P2): its sound thread loads Qt
        Multimedia and numpy (which applies the volume) in the background, and the equalizer's filters start
        loading too, but only while the EQ is on (scipy). The output device itself is not opened: that waits for a song, so Bluetooth
        headphones are not woken and the output is not kept busy. The window calls this after it appears."""
        audio = self._ensure_output()
        if self.eq_panel.on():
            audio.preload_eq()
        self.last_list.start()
        if mediakeys.available():
            self.media_keys = mediakeys.MediaKeys(self)

    @property
    def waiting(self) -> bool:
        """The current song is only shown, paused, and was not loaded yet (see ``_hold``)."""
        return self._held is not None

    def hot_key(self, number: int) -> bool:
        """The window got a media key from Windows. True when it was one of the Player's."""
        return self.media_keys is not None and self.media_keys.pressed(number)

    def _ensure_output(self):
        """The sound engine, created by ``warm_up`` or on the first Play (it loads Qt Multimedia, so not before the
        window is up)."""
        if self.audio is None:
            self.audio = self._create_output()
            self.audio.state_changed.connect(self._state_changed)
            self.audio.position_changed.connect(self._engine_position)
            self.audio.ended.connect(self._song_ended)
            self.audio.joined.connect(self._song_joined)
            self.audio.error.connect(self._error)
            self.audio.device_changed.connect(self._device_changed)
            self.audio.rate_changed.connect(self.eq_panel.set_output_rate)
            self.audio.held_back.connect(self.eq_panel.show_held_back)
            self.audio.outputs_listed.connect(self._outputs_listed)
            self.audio.note.connect(self._output_note)
            if self._output_choice is not None:
                self.audio.set_output(*self._output_choice)     # before the first Play: commands keep their order
            self.audio.list_outputs()                           # on the sound thread; the menu uses the answer
            self.send_volume()
            self._send_eq()
            QApplication.instance().aboutToQuit.connect(self.shutdown)
        return self.audio

    def _create_output(self):
        from core.sound.output import AudioOutput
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
        self._held = None
        self._wanted = 'playing' if self.state != 'playing' else None
        audio = self._ensure_output()
        audio.preload_eq()                      # from the first Play on, so switching the EQ on later never waits
        audio.play(track.path, start)
        self._show_started(start)
        self._asked = start

    def _hold(self, position: float = 0.0):
        """Show the queue's current song paused at ``position`` seconds without loading it: Play starts it there
        (v.8.10.0). The sound output stays closed, so headphones are not woken by a list that only came back."""
        track = self.queue.current
        self._held = self._inside(track, position)
        self._asked = self._wanted = None
        self.state = 'paused'
        self.levels.set_playing(False)
        self.visualizer.set_playing(False)
        self._show_now_playing(track)
        self._position_changed(self._held)
        self._mark_playing()

    @staticmethod
    def _inside(track, seconds: float) -> float:
        """A place in the song at least half a second before its end."""
        if track.length:
            seconds = min(seconds, max(0.0, track.length - 0.5))
        return max(0.0, float(seconds))

    def _show_started(self, start: float = 0.0):
        """The queue's current song has begun: show it, and tell the engine what comes after it."""
        self._ahead, self._stale_token = None, self._ahead_token
        self._asked = None
        self._show_now_playing(self.queue.current)
        self._position_changed(start)
        self._mark_playing()
        self._update_buttons()
        self._look_ahead()

    def _show_order(self):
        """What the list says about the order of play: what is next, the time left, which song plays."""
        self.list_head.refresh()
        self.table.show_order(self.queue)

    def _look_ahead(self):
        """Tell the engine which song follows the one playing, so it can join them without a gap (v.8.10.0). Called
        after everything that may change that: another song, the list, shuffle, repeat."""
        self.last_list.changed()
        self._show_order()
        if self.audio is None:
            return
        track = None if self.sleep.after_song else self.queue.upcoming()
        if track is not self._ahead:
            self._ahead = track
            self._ahead_token += 1
            self.audio.set_next(track.path if track is not None else None, self._ahead_token)

    @property
    def is_playing(self) -> bool:
        """Playing (or about to), counting a press of Play/Pause the engine has not answered yet: its answer comes a
        moment later, and a quick second press must turn the first one round, not repeat it (v.8.14.0)."""
        return (self._wanted or self.state) in ('playing', 'connecting')

    def hush(self):
        """Another part of the app is about to make sound (``Bus.hush``): pause if something plays."""
        if self.is_playing:
            self.toggle_play()

    def toggle_play(self):
        if not len(self.queue):
            self._say(texts.NO_SONGS)
            return
        if self._held is not None:
            self._failures = 0
            self._start(self._held)
        elif self.state != 'stopped' or self._wanted:
            if self.is_playing:                 # connecting: the pause lands as soon as the output is open
                self._wanted = 'paused'
                self.audio.pause()
            else:
                self._wanted = 'playing'
                self.audio.resume()
            self._update_buttons()              # the button answers at once
        elif self.queue.resume() is not None:
            self._failures = 0
            self._start()

    def next(self):
        if not len(self.queue):
            return
        self._failures = 0
        if self.queue.next() is None:
            self._say(texts.LAST_SONG)
            return
        self._start()

    def previous(self):
        """Back to the start of the song if it has played a while, otherwise the song before."""
        if not len(self.queue):
            return
        self._failures = 0
        if self.queue.current is None or self._place() <= RESTART_AFTER:
            self.queue.previous()               # at the very first song it stays: that song starts again
        self._start()

    def seek(self, seconds: float):
        track = self.queue.current
        if track is None or self.state not in ('playing', 'paused'):
            return
        seconds = self._inside(track, seconds)
        if self._held is not None:
            self._held = seconds
        else:
            self._asked = seconds
            self.audio.seek(seconds)
        self._position_changed(seconds)

    def skip(self, seconds: float):
        if self.state in ('playing', 'paused'):
            self.seek(self._place() + seconds)

    def _place(self) -> float:
        """Where the song is: the place just asked for while the engine is still on its way there, so quick presses of
        an arrow key add up (v.8.10.0)."""
        if self._held is not None:
            return self._held
        if self._asked is not None:
            return self._asked
        return self.audio.position if self.audio is not None else 0.0

    def place_to_remember(self) -> float:
        """Where the current song goes on at the next start."""
        return self._place() if self.state != 'stopped' else 0.0

    def _stop(self):
        self._ahead, self._stale_token = None, self._ahead_token
        self._asked = self._wanted = None
        if self._held is not None:              # the engine never had this song: it has no news to send
            self._held, self.state = None, 'stopped'
        elif self.audio is not None:
            self.audio.stop()
        self._position_changed(0.0)

    # ----- what the engine tells us -----
    def _state_changed(self, state: str):
        if self._held is not None:
            return                              # late news about the song before
        self.state = state
        if state in ('stopped', self._wanted):
            self._wanted = None
        if state == 'stopped':
            self._asked = None
        elif state == 'paused':
            self.last_list.changed()            # the place in the song
        self.levels.set_playing(state == 'playing')
        self.visualizer.set_playing(state == 'playing')
        if state == 'playing':
            startlog.finish('first sound')     # only after a start with songs; once
            if self.status.text().startswith(texts.CONNECTING):
                self._say('')
        elif state == 'connecting':
            self._say(texts.CONNECTING_OUTPUT)
        self._update_buttons()

    def _device_changed(self, name: str):
        if self.state == 'connecting':
            self._say(texts.CONNECTING_TO.format(name=name))

    # ----- the Player's own sound output (v.8.8.0) -----
    @staticmethod
    def _system() -> str:
        return 'macOS' if sys.platform == 'darwin' else 'Windows'

    def _update_output_tip(self):
        """The output key's words, tooltip and spoken name: the chosen output (marked when it is not connected) or the
        system default. A very long name is cut with "…" (the tooltip has the whole name)."""
        name = (self._output_choice[1] if self._output_choice is not None
                else texts.OUTPUT_DEFAULT_SHORT.format(system=self._system()))
        short = name if len(name) <= OUTPUT_LABEL_CHARS else name[:OUTPUT_LABEL_CHARS - 1].rstrip() + '…'
        if self._output_choice is None:
            shown = words = texts.OUTPUT_DEFAULT_LABEL.format(system=self._system())
        elif self._outputs is not None and all(i != self._output_choice[0] for i, _ in self._outputs):
            shown, words = texts.OUTPUT_MISSING.format(name=name), texts.OUTPUT_MISSING.format(name=short)
        else:
            shown, words = name, short
        self.layouts.say(self.output_button, words.replace('&', '&&'), texts.OUTPUT_TIP.format(name=name))     # ("&": no shortcut key)
        self.layouts.fit()
        self.output_button.setAccessibleName(f'{texts.OUTPUT_NAME}: {shown}')

    def _show_outputs(self):
        self.show_outputs_at(self.output_button)

    def show_outputs_at(self, under: QWidget):
        """The speaker: a menu with "Follow the Windows default" and every output the sound thread listed (a chosen one
        that is not connected stays in it, ticked). The list is asked for again, so a newly connected output shows up."""
        audio = self._ensure_output()
        audio.list_outputs()
        if self.outputs_menu is None:
            self.outputs_menu = QMenu(self)
        self._fill_outputs_menu()
        drop_menu(self.outputs_menu, under)

    def _fill_outputs_menu(self):
        menu = self.outputs_menu
        menu.clear()
        chosen = self._output_choice[0] if self._output_choice is not None else None
        follow = menu.addAction(texts.OUTPUT_DEFAULT.format(system=self._system()))
        follow.setCheckable(True)
        follow.setChecked(chosen is None)
        follow.triggered.connect(lambda: self.choose_output(None))
        menu.addSeparator()
        if self._outputs is None:
            menu.addAction(texts.OUTPUT_LOOKING).setEnabled(False)
        listed = list(self._outputs or [])
        if chosen is not None and all(device_id != chosen for device_id, _ in listed):
            listed.append((chosen, texts.OUTPUT_MISSING.format(name=self._output_choice[1])))
        for device_id, name in listed:
            action = menu.addAction(name.replace('&', '&&'))           # "Bang & Olufsen": "&" is not a shortcut key
            action.setCheckable(True)
            action.setChecked(device_id == chosen)
            real = self._output_choice[1] if device_id == chosen else name
            action.triggered.connect(lambda _checked=False, i=device_id, n=real: self.choose_output(i, n))

    def _outputs_listed(self, outputs):
        self._outputs = [(bytes(device_id), str(name)) for device_id, name in outputs]
        self._update_output_tip()                   # "(not connected)" appears or goes
        if self.outputs_menu is not None and self.outputs_menu.isVisible():
            self._fill_outputs_menu()

    def choose_output(self, device_id, name: str = ''):
        """Play on this output from now on (``device_id`` None: follow the system default). Remembered."""
        self._output_choice = (bytes(device_id), name) if device_id else None
        logic.save_output_choice(device_id, name)
        self._ensure_output().set_output(device_id, name)
        self._update_output_tip()
        self._say(texts.OUTPUT_CHOSEN.format(name=name) if device_id
                  else texts.OUTPUT_CHOSEN_DEFAULT.format(system=self._system()))

    def _output_note(self, text: str, warning: bool):
        self._say(text, error=warning)

    def _engine_position(self, seconds: float):
        """The engine says how far the song has got. After a start or a seek, places it sent before it got there are
        left out (the bar jumped back for a moment); it always reports the place asked for once it is there."""
        if self._held is not None:
            return
        if self._asked is not None:
            if abs(seconds - self._asked) > 1e-6:
                return
            self._asked = None
        track = self.queue.current
        if track is not None and track.problem and seconds > 0:
            track.problem = ''                  # it is being heard after all: no longer red
            self._mark_playing()
        self._position_changed(seconds)

    def _position_changed(self, seconds: float):
        if not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(int(seconds * 1000))
            self.elapsed_label.setText(logic.time_text(seconds) or '0:00')
        self.position_shown.emit(seconds)

    def _song_ended(self, path):
        track = self.queue.current
        if track is None or path != track.path or self._held is not None:
            return                              # an older song's end, arriving just after Next was pressed
        self._failures = 0                      # a song played right to its end: the run of failures is over
        rest = self.sleep.song_over()
        if self.queue.song_ended() is None:
            self._list_over()
        elif rest:
            self._rest()
        else:
            self._start()

    def _rest(self):
        """The sleep timer: the song is over and the next one waits, paused at its start."""
        self._stop()
        self._hold()
        self._say(texts.SLEEP_PAUSED)

    def _list_over(self):
        self._position_changed(0.0)
        self._say('')
        self._update_buttons()

    def _song_joined(self, token: int):
        """A song ended and the engine went straight on to the one it was told (``_look_ahead``). If something else
        should play by now (the list, shuffle or repeat changed in its last 40 ms), that starts instead."""
        if token <= self._stale_token or self._held is not None:
            return                              # Next, a pick or Stop came just before
        told = self._ahead if token == self._ahead_token else None
        self._failures = 0
        rest = self.sleep.song_over()           # (chosen in those last 40 ms)
        if self.queue.song_ended() is None:
            self._stop()
            self._list_over()
        elif rest:
            self._rest()
        elif self.queue.current is told:
            self._show_started()
        else:
            self._start()

    def _error(self, message: str):
        self._asked = self._wanted = None
        self._say(message, error=True)
        self.ctx.log(f'Player: {message}')
        track = self.queue.current
        if track is None or self._held is not None or not message.startswith(f'“{track.path.name}”'):
            return                              # the sound output or ffmpeg is the problem (skipping would not help),
                                                # or an older song's error arriving just after Next was pressed
        track.problem = message
        self._failures += 1
        self._mark_playing()                    # its row turns red
        if self._failures < len(self.queue):
            if self.queue.next() is not None:
                self._start()
            else:
                self.queue.finished = True      # the last song failed: the list is over all the same

    # ----- what is shown -----
    def _show_now_playing(self, track):
        same = track is not None and track is getattr(self, '_shown_track', None)
        self.visualizer.look_soon()             # a longer name takes more room
        self._shown_track = track
        if not same:                            # the same song again (repeat one, Previous) keeps its cover
            self._cover_image = QImage()
            self.cover_coming = track is not None and track.has_cover
            if track is None or not track.has_cover:
                for view in (self.cover, self.big_cover):
                    view.set_image(None, animate=True)
                self.visualizer.set_cover(None)
            # a cover being read: the old one stays until it arrives, then they cross-fade (V5.2, _show_cover)
        self.big_title.set_full_text(track.title if track is not None else T.NOTHING)
        self.big_artist.set_full_text(track.artist if track is not None else '')
        self.big_album.set_full_text(track.album if track is not None else '')
        self.big_artist.setVisible(bool(self.big_artist.full_text()))
        self.big_album.setVisible(bool(self.big_album.full_text()))
        if track is None:
            self.title_label.set_full_text(T.NOTHING)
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
        """Read and decode the cover on a small thread; the window only shows the finished picture (v.8.6.1)."""
        limit = cover_limit()

        def work():
            try:
                found = tags.read_cover(track.path)
                image = decode_cover(found[0], limit) if found else None
            except Exception:
                image = None
            try:
                self.relay.cover.emit(track, image)
            except RuntimeError:                # the window closed meanwhile
                pass
        threading.Thread(target=work, name='player-cover', daemon=True).start()

    def _show_cover(self, track, image):
        """The cover read on its thread arrives (a QImage, or None)."""
        if track is not self.queue.current:
            return
        image = image if image is not None else QImage()
        self._cover_image, self.cover_coming = image, False
        for view in (self.cover, self.big_cover):
            view.set_image(image, animate=True)     # the old cover (or the quiet square) cross-fades to this one
        self.visualizer.set_cover(image)
        self.shown.emit()

    @property
    def cover_image(self) -> QImage:
        """The cover of the song playing, as read (at most the screen's size, ``cover_limit``); a null image while there
        is none or it is being read."""
        return self._cover_image

    def _update_buttons(self):
        if self.media_keys is not None:
            self.media_keys.update()
        playing = self.is_playing
        self.play_button.setIcon(icon('pause' if playing else 'play', theme.PALETTE['on_primary'], look.ICON))
        self.play_button.setAccessibleName(T.PAUSE if playing else T.PLAY)
        self.play_button.setToolTip((T.PAUSE if playing else T.PLAY) + '\n' + T.SHORTCUT.format(keys=shortcut_text('Space')))
        self._show_order()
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
        self.shuffle_button.setToolTip(texts.SHUFFLE_TIPS[bool(self.queue.shuffle)])
        self.repeat_button.setToolTip(texts.REPEAT_TIPS[self.queue.repeat])
        self.shuffle_button.setAccessibleName(texts.SHUFFLE_NAMES[bool(self.queue.shuffle)])
        current = self.queue.current
        here = current is not None and self.state != 'stopped'
        self.ctx.bus.say_playing(str(current.path) if here else '', here and playing)
        shown = (current.title, playing) if here else ('', False)
        if shown != getattr(self, '_announced_playing', None):
            self._announced_playing = shown
            self.now_playing.emit(*shown)
        self.repeat_button.setAccessibleName(texts.REPEAT_NAMES[self.queue.repeat])
        self.shown.emit()

    def _style_toggle(self, widget, on, name=None):
        """Shuffle and repeat: on = a teal icon on the pale phosphor tint (tile: .tk.on), off = a grey icon."""
        widget.setIcon(icon(name or widget.property('icon_name'), look.TEAL if on else theme.DIM, look.ICON))
        if bool(widget.property('on')) != bool(on):
            widget.setProperty('on', bool(on))
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    # ----- the big "now playing" view -----
    def set_list_view(self):
        if self.big_view:
            self.set_big_view(False)

    def toggle_big_view(self):
        self.set_big_view(not self.big_view)

    def set_big_view(self, big: bool):
        """The big view (cover as large as the room allows, the list and the equalizer hidden) or the normal one.
        Remembered between runs. The add buttons stay while the list is empty, so an empty big view is never a trap."""
        moves = bool(big) != self.big_view and motion.enabled() and self.isVisible()
        flight = CoverFlight(self) if moves else None           # the cover grows into its new place
        self.big_view = bool(big)
        logic.save_options(big_view=self.big_view)
        with motion.blend(self, duration=motion.COVER, moving=flight):     # the rest goes over straight into the other view
            self._apply_view()

    def toggle_tall_list(self):
        """The list takes the room of the cover and the song's name, or gives it back. Remembered between runs."""
        self.tall_list = not self.tall_list
        logic.save_options(tall_list=self.tall_list)
        with motion.blend(self, duration=motion.NORMAL):
            self.layouts.show_parts()
            self.cover_size.fit()
        self.follower.look_soon()

    def _apply_view(self):
        big = self.big_view
        self.layouts.arrange()
        self.layouts.show_parts()
        text = texts.LIST_VIEW if big else texts.BIG_VIEW
        tip = texts.LIST_VIEW_TIP if big else texts.BIG_VIEW_TIP
        set_icon(self.view_button, 'list_view' if big else 'big_view')
        self.layouts.say(self.view_button, text, tip + '\n' + T.SHORTCUT.format(keys=shortcut_text(BIG_VIEW_KEYS)))
        self._update_buttons()
        self.layouts.fit()
        self.cover_size.fit()

    # ----- the mini player (V7.55) -----
    def toggle_mini_player(self):
        if self.mini is not None and self.mini.isVisible():
            self.mini.close()
        else:
            self.show_mini_player()

    def show_mini_player(self):
        """Open the mini player (built now the first time: nothing of it exists before)."""
        self._built_mini().open()

    def _built_mini(self):
        if self.mini is None:
            from .mini import MiniPlayer
            self.mini = MiniPlayer(self)
        return self.mini

    def shortcut_windows(self):
        """Windows of the Player's own that have shortcuts, for the list of them (F1, app/keys_window.py)."""
        return [(mini_texts.WINDOW_TITLE, self._built_mini())]

    # ----- shuffle, repeat, volume -----
    def toggle_shuffle(self):
        self.queue.set_shuffle(not self.queue.shuffle)
        logic.save_options(shuffle=self.queue.shuffle)
        self._update_buttons()
        self._look_ahead()

    def cycle_repeat(self):
        modes = logic.REPEAT_MODES
        self.queue.set_repeat(modes[(modes.index(self.queue.repeat) + 1) % len(modes)])
        logic.save_options(repeat=self.queue.repeat)
        self._update_buttons()
        self._look_ahead()

    def _volume_changed(self, value: int):
        self.muted = False                      # moving the slider is asking for sound
        self._audible = value or self._audible
        self.send_volume()
        self._show_mute()
        self._volume_timer.start()              # saved a moment after the slider stops moving

    def send_volume(self):
        """Tell the engine how loud to play: the slider, softer while the sleep timer ends, nothing while muted."""
        if self.audio is not None:
            self.audio.set_volume(0.0 if self.muted else self.volume_slider.value() / 100, self.sleep.factor)

    def toggle_mute(self):
        """The speaker beside the volume: no sound, and back. The slider and the saved volume stay as they are; at 0 it
        brings back the last volume that could be heard."""
        if not self.volume_slider.value():
            self.volume_slider.setValue(self._audible)
            return
        self.muted = not self.muted
        self.send_volume()
        self._show_mute()

    @property
    def silent(self) -> bool:
        return self.muted or not self.volume_slider.value()

    def _show_mute(self):
        words = texts.UNMUTE if self.silent else texts.MUTE
        set_icon(self.mute_button, 'speaker_off' if self.silent else 'speaker')
        self.mute_button.setAccessibleName(words)
        self.mute_button.setToolTip(words + '\n' + T.SHORTCUT.format(keys=shortcut_text(MUTE_KEYS)))
        self.silence_shown.emit()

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
        if self.queue.current is not None:
            self.send_to_library([self.queue.current])

    def send_to_library(self, tracks):
        """Open these songs in Library & Tags."""
        there = [track.path for track in tracks if track.path.is_file()]
        if not there:
            self._say(texts.FILE_GONE.format(name=tracks[0].path.name), error=True)
            return
        refusal = self.ctx.bus.send('library', there)
        if refusal:
            self._say(refusal, error=True)

    def send_selected(self, target: str):
        """The right-click menu's "Send to"."""
        self._say(send_files(self.ctx.bus, target, [track.path for track in self.selected_tracks()]))

    # ----- the sidebar's list of recent folders -----
    def sidebar_panel(self):
        from .dock import SidebarPanel
        return SidebarPanel(self)

    def sidebar_menu(self):
        """What the ▾ next to the Player in the sidebar lists: (text, tooltip, what to do); nothing to do = greyed."""
        folders = logic.recent_folders()
        if not folders:
            return [(texts.SIDEBAR_NONE, texts.SIDEBAR_NONE_TIP, None)]
        return [(folder_title(folder), str(folder), lambda folder=folder: self.open_recent_folder(folder))
                for folder in folders]

    def open_recent_folder(self, folder):
        """Add a recently used folder to the list again."""
        folder = Path(folder)
        if not folder.is_dir():
            logic.forget_folder(folder)
            self._say(texts.FOLDER_GONE.format(name=folder_title(folder)), error=True)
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
        self.last_list.close()
        self.cover_size.closed = True
        self.visualizer.close()
        self.thumbs.stop()
        self.sleep.close()
        if self.media_keys is not None:
            self.media_keys.close()
            self.media_keys = None
        if self.mini is not None:                   # a window of its own: it would outlive the main window
            self.mini.close()
            self.mini.deleteLater()
            self.mini = None
        if self.audio is not None:
            self.audio.close()

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
