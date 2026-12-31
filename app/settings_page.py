"""The Settings page: every setting, sorted into the sections of its overview (``settings_overview.py``, v.8.29.0)."""
from __future__ import annotations

import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit,
                               QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import shown_version
from core import texts as core_texts
from core import applog, language, motion, parallel, proc, programs, safety, system, theme
from core.details import job_text, show_details
from core.errors import MultitoolError, ToolNotFound
from core.jobs import CANCELLED
from core.toolkit import Context
from core.settings import ASK_ORIGINALS, COVER_CENTRE, MEDIA_KEYS, REOPEN_LIST, SAVE_TO_ORIGINALS, STATUS_BAR
from core.skinpicker import SkinPicker
from core.stepper import Stepper
from core.widgets import (EmptyHint, FoldRow, SettingGroup, SettingRow, Switch, button, file_manager_name, label,
                          open_folder, page, set_icon, set_role, shortcut_text, show_file, style_table)

from .visualizer_settings import VisualizerSettings
from . import autostart, fileassoc, focus, keys_window, rightclick, selftest, startmenu, texts, tray
from .rightclick_row import RightClickRow
from .layout_rows import LayoutRows
from .moving import texts as moving_texts
from .moving.mover import Mover
from .moving.panel import MoveRow
from .openwith import standard
from .parts import StatusLabel, set_problem
from .settings_overview import Overview
from .setup import runner as setup_runner
from .setup import sources as setup_sources
from .setup import texts as setup_texts
from .update.panel import UpdatesBox, setting_rows
from .update.runner import Updates

COLUMN_WIDTH = 860         # px: the page's one column (redesign step 4)
PATH_WIDTH = 220           # px: a program's path box
TABLE_HEIGHT = 220         # px: the list of created files when folded out
# Every text of the page is in app/texts.py (v.8.4.0: English and Spanish).


def program_report() -> dict[str, tuple[bool, str]]:
    """Version (or error) of every external program.

    Each program is started at the same time: yt-dlp alone can take a second or more
    to answer (it unpacks itself on every start), so this never runs on the GUI thread.
    """
    def one(name):
        try:
            version = proc.version(name)[:70]
            return name, (True, version.removeprefix('deno ').split(' (')[0])     # "deno 2.5.4 (stable, …)"
        except ToolNotFound:    # the row's own Install and Browse… buttons are right beside this text
            installable = setup_runner.can_install(setup_sources.unit_of(name))
            text = texts.NOT_FOUND_INSTALL if installable else texts.NOT_FOUND_BROWSE
            return name, (False, text.format(install=setup_texts.BUTTON_INSTALL, browse=texts.BUTTON_BROWSE))
        except MultitoolError as error:
            return name, (False, str(error))

    if programs.find('deno') is None:           # its row has words of its own for this
        return {**_together(one, proc.TOOLS), 'deno': (False, '')}
    return _together(one, programs.NEEDED)


def _together(one, names) -> dict:
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        return dict(pool.map(one, names))


class SettingsPage(QWidget):
    programs_checked = Signal(int, object)      # check number, program_report()
    restart_wanted = Signal()                   # Restart now (a new language, v.8.4.0): the window restarts the app

    mac_looked = Signal(object)                 # a Mac said which types open with the app
    open_with_said = Signal(str, str)           # what the row "Open audio files" says now, and its role (setup shows it too)
    shortcuts_wanted = Signal()                 # the list of keyboard shortcuts (v.8.10.0): the window shows it

    def __init__(self, ctx: Context, parent=None):
        super().__init__(parent)      # the window builds it inside its page stack (v.8.6.1)
        page(self)
        self.ctx = ctx
        self.built_language = language.current()    # the language this page (and the window) was built in
        self._check_number = 0
        self._checked_once = False
        self.programs_checked.connect(self.show_programs)
        # Install buttons and the setup window (V7.3) share one set of install jobs.
        self.installs = setup_runner.Installs(ctx, self)
        self.installs.changed.connect(self._installs_changed)
        self._installing: set[str] = set()
        self.setup_window = None
        # Redesign step 4: one column (at most COLUMN_WIDTH), groups with short headings, each setting a row with its
        # title, a short note and its control on the right; rarely needed parts fold out. The page is taller than a
        # small screen: it scrolls instead of squeezing the groups together.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        self.scroll = scroll
        across = QHBoxLayout(content)
        across.setContentsMargins(28, 8, 28, 24)
        column = QWidget()
        column.setMaximumWidth(COLUMN_WIDTH)
        across.addWidget(column, 1)
        across.addStretch(0)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        # The overview, its sections and the search (v.8.29.0, settings_overview.py). Until then one long list.
        self.mover = Mover(ctx, self)                # the app moves itself to Programs (app/moving)
        self.overview = overview = Overview(scroll)
        layout.addWidget(overview)
        self._make_general(*overview.add_section('general', texts.GROUP_GENERAL, 'info', self._general_now, texts.GROUP_GENERAL))
        self._make_look(*overview.add_section('look', texts.GROUP_LOOK, 'palette', self._look_now, texts.GROUP_LOOK))
        self._make_player(*overview.add_section('player', texts.GROUP_PLAYER, 'player', self._player_now, texts.GROUP_PLAYER))
        self._make_files(*overview.add_section('files', texts.GROUP_FILES, 'folder', self._files_now, texts.GROUP_FILES,
                                               texts.GROUP_DOWNLOADS))
        self._make_computer(*overview.add_section(
            'computer', texts.GROUP_WINDOWS if system.IS_WINDOWS else texts.GROUP_MAC if system.IS_MAC else texts.GROUP_COMPUTER,
            'monitor', self._computer_now, texts.GROUP_OPENING, texts.GROUP_STARTING))
        self._make_advanced(*overview.add_section('advanced', texts.GROUP_ADVANCED, 'settings', self._advanced_now,
                                                  texts.GROUP_ADVANCED))
        for row, words in ((self.language_row, 'language'), (self.updates_box, 'updates'), (self.skin_row, 'skin'),
                           (self.appearance_row, 'appearance'), (self.output_row, 'output'), (self.sign_in_row, 'sign_in'),
                           (self.tray_row, 'tray'), (self.open_with_box, 'open_with'), (self.right_click_row, 'right_click'), (self.programs_row, 'programs'),
                           *zip(self.visualizer.rows, ('visualizer', 'visualizer_colour', 'visualizer_speed', 'visualizer_low'))):
            overview.also_found_by(row, texts.FIND_WORDS[words])
        for control, words in ((self.cover_place, 'cover_place'), (self.folder_rows, 'folder_rows'), (self.reopen_list, 'reopen_list'),
                               (self.media_keys, 'media_keys'), (self.status_bar, 'status_bar'), (self.animations, 'animations'),
                               (self.save_originals, 'originals'), (self.start_menu, 'start_menu'),
                               (self.start_with_windows, 'start'), (self.bring_forward, 'bring_forward'),
                               (self.parallel_downloads, 'downloads_at_once'), (self.parallel_files, 'files_at_once')):
            overview.also_found_by(control.parentWidget(), texts.FIND_WORDS[words])     # (the row it stands in)
        if self.move_row is not None:
            overview.also_found_by(self.move_row, moving_texts.ROW_WORDS)
        if self.tours_row is not None:
            overview.also_found_by(self.tours_row, texts.FIND_WORDS['tours'])
        for row in self.update_rows:
            overview.also_found_by(row, texts.FIND_WORDS['updates'])
        overview.finish()
        overview.refresh()
        ctx.settings.on_change(self._setting_changed)
        self.programs_checked.connect(self._show_state)
        self.updates.changed.connect(self._show_state)
        # Programs are checked and the file list is filled the first time the page is shown
        # (showEvent), so neither slows down starting the app.

    # ----- the settings, section by section -----
    def _make_general(self, group):
        """Language, updates, shortcuts, the first questions again."""
        ctx = self.ctx
        # Language (v.8.4.0): the choice is saved at once and used from the next start; Restart now offers that
        self.language = QComboBox()
        for code, name in language.LANGUAGES.items():       # each name in its own language
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(language.current())))
        self.language.setAccessibleName(texts.LANGUAGE)
        self.language.currentIndexChanged.connect(lambda: self.set_language(self.language.currentData()))
        self.language_row = group.add(SettingRow(texts.LANGUAGE, StatusLabel(texts.LANGUAGE_NOTE), self.language,
                                                     buddy=self.language))
        self.language_restart = button(texts.BUTTON_RESTART, self.restart_wanted.emit, 'primary', texts.RESTART_TIP)
        self.language_restart_line = QWidget()
        restart_line = QHBoxLayout(self.language_restart_line)
        restart_line.setContentsMargins(0, 0, 0, 0)
        restart_line.addWidget(self.language_restart)
        restart_line.addStretch()
        self.language_row.add_below(self.language_restart_line)
        for widget in (self.language_restart, self.language_restart_line):
            widget.setVisible(False)                         # only once they are in the page (docs/lessons.md)
        # Updates (V7.45): the packaged app updates itself; the source version is updated with git
        self.updates = Updates(ctx, self)
        self.updates_box = group.add(UpdatesBox(self.updates))
        self.update_rows = [group.add(row) for row in setting_rows(self.updates)]
        self.shortcuts_button = button(texts.SHORTCUTS_SHOW, self.shortcuts_wanted.emit)
        group.add(SettingRow(texts.SHORTCUTS, texts.SHORTCUTS_SETTING_NOTE.format(key=shortcut_text(keys_window.KEY)),
                                 self.shortcuts_button))
        # The first questions again (until v.8.29.0 under Programs)
        setup = button(setup_texts.RUN_SETUP_AGAIN, self.open_setup, None, setup_texts.RUN_SETUP_AGAIN_TIP)
        group.add(SettingRow(texts.SETUP, setup_texts.RUN_SETUP_AGAIN_TIP, setup))
        # The guided tours (v.8.41.0): the app's, then each tool's own
        self.tour_buttons = {key: button(name, lambda _=False, key=key: ctx.tours.start(key))
                             for key, name in (ctx.tours.names() if ctx.tours is not None else ())}
        self.tours_row = group.add(SettingRow(texts.TOURS, '', *self.tour_buttons.values())) if self.tour_buttons else None

    def _make_look(self, group):
        """Light or dark, where the buttons are, what moves, the skins last: they are the tallest."""
        ctx = self.ctx
        # Appearance (v.8.6.0): System / Light / Dark, applied at once (core.theme)
        self.appearance = QComboBox()
        for key, name in texts.APPEARANCE_CHOICES.items():
            self.appearance.addItem(name, key)
        saved_mode = ctx.settings.get('appearance')
        self.appearance.setCurrentIndex(max(0, self.appearance.findData(saved_mode)))
        self.appearance.setAccessibleName(texts.APPEARANCE)
        self.appearance.currentIndexChanged.connect(lambda: self.set_appearance(self.appearance.currentData()))
        self.appearance_row = group.add(SettingRow(texts.APPEARANCE, '', self.appearance, buddy=self.appearance))
        # Button layout (v.8.16.0)
        self.layout_rows = LayoutRows(group, ctx.settings)
        # Animations (V5.2)
        self.animations = Switch(checked=ctx.settings.get(motion.SETTING) is not False)
        self.animations.setAccessibleName(texts.ANIMATIONS_NAME)
        self.animations.toggled.connect(lambda on: self.ctx.settings.set(motion.SETTING, on))
        row = group.add(SettingRow(texts.ANIMATIONS, '', self.animations))
        self.reduced_motion = row.add_note(label(texts.REDUCED_MOTION, 'dim', True))
        self.reduced_motion.setVisible(motion.system_reduces_motion())
        # Status bar (redesign step 4): off hides the bottom bar; messages then pop up in the corner (app/window.py)
        self.status_bar = Switch(checked=ctx.settings.get(STATUS_BAR) is not False)
        self.status_bar.setAccessibleName(texts.STATUS_BAR)
        self.status_bar.toggled.connect(lambda on: self.ctx.settings.set(STATUS_BAR, on))
        group.add(SettingRow(texts.STATUS_BAR, '', self.status_bar))
        # Skin (v.8.9.0): a card per skin, applied at once (core/skinpicker.py)
        self.skins = SkinPicker(ctx.settings)
        self.skins.setMaximumWidth(800)         # small pictures are enough: the row stays below half a window
        self.skin_row = skin_row = SettingRow(texts.SKIN)
        skins_line = QHBoxLayout()              # keeps the row as high as the cards at their real width
        skins_line.addWidget(self.skins, 1)
        skins_line.addStretch()
        skin_row.outer.addLayout(skins_line)
        group.add(skin_row)

    def choose_rows(self, rows: str):
        """Compact or roomy rows, also when the grip in the list gave them another size (v.8.33.0)."""
        self.ctx.settings.update_section('player', folder_rows=rows, row_cover=None)

    def _make_player(self, group):
        """What only concerns the Player."""
        ctx = self.ctx
        # The Player's cover: left, centre or right (v.8.15.0); dragging the cover there changes it too
        self.cover_place = QComboBox()
        for key, name in texts.COVER_PLACE_CHOICES.items():
            self.cover_place.addItem(name, key)
        self.cover_place.setAccessibleName(texts.COVER_PLACE)
        self._show_cover_place()
        self.cover_place.currentIndexChanged.connect(
            lambda: self.ctx.settings.update_section('player', cover_place=self.cover_place.currentData()))
        ctx.settings.on_change(lambda key: self._show_cover_place() if key == 'player' else None)
        group.add(SettingRow(texts.COVER_PLACE, '', self.cover_place, buddy=self.cover_place))
        # The rows of the Player's list: compact or roomy (v.8.23.0)
        self.folder_rows = QComboBox()
        for key, name in texts.FOLDER_ROWS_CHOICES.items():
            self.folder_rows.addItem(name, key)
        self.folder_rows.setAccessibleName(texts.FOLDER_ROWS)
        self.folder_rows.setCurrentIndex(max(0, self.folder_rows.findData(ctx.settings.section('player').get('folder_rows'))))
        for chosen in (self.folder_rows.currentIndexChanged, self.folder_rows.activated):    # (the one shown can be chosen again)
            chosen.connect(lambda: self.choose_rows(self.folder_rows.currentData()))
        group.add(SettingRow(texts.FOLDER_ROWS, '', self.folder_rows, buddy=self.folder_rows))
        # The bars beside the cover (v.8.35.0): their shape, color, size and movement, with a preview (v.8.37.0)
        self.visualizer = VisualizerSettings(ctx.settings)
        for row in self.visualizer.rows:
            group.add(row)
        # The Player goes on with its last list (v.8.10.0, tools/player/reopen.py; on unless switched off)
        self.reopen_list = Switch(checked=ctx.settings.get(REOPEN_LIST) is not False)
        self.reopen_list.setAccessibleName(texts.REOPEN_LIST)
        self.reopen_list.toggled.connect(lambda on: self.ctx.settings.set(REOPEN_LIST, on))
        group.add(SettingRow(texts.REOPEN_LIST, '', self.reopen_list))
        # The keyboard's media keys (v.8.10.0, tools/player/mediakeys.py; on unless switched off, Windows only)
        self.media_keys = Switch(checked=ctx.settings.get(MEDIA_KEYS) is not False)
        self.media_keys.setAccessibleName(texts.MEDIA_KEYS)
        self.media_keys.toggled.connect(lambda on: self.ctx.settings.set(MEDIA_KEYS, on))
        self.media_keys_row = group.add(SettingRow(texts.MEDIA_KEYS, '', self.media_keys))
        self.media_keys_row.setVisible(system.IS_WINDOWS)

    def _make_files(self, files, downloads):
        """Where files go, the originals, what was made; and downloading."""
        ctx = self.ctx
        self.output = QLineEdit(ctx.settings.get('output_root'))
        self.output.setAccessibleName(texts.OUTPUT_FOLDER)
        self.output.editingFinished.connect(self.save_output)
        open_button = button(texts.BUTTON_OPEN, lambda: open_folder(self.ctx.guard().folder(), self), 'ghost',
                             icon='folder_open')
        open_button.setAccessibleName(texts.OPEN_NAME)
        choose = button(texts.BUTTON_CHOOSE, self.pick_output, icon='folder')
        choose.setAccessibleName(texts.CHOOSE_NAME)
        self.output_row = row = files.add(SettingRow(texts.OUTPUT_FOLDER, '', open_button, choose,
                                   buddy=self.output))
        row.add_below(self.output)
        # What a change means, or why a typed folder cannot be used (UX-17)
        self.output_note = row.add_below(StatusLabel())
        self.output_note.setVisible(False)
        # Library & Tags: into the songs themselves, and the question before it (v.8.22.0; "Don't ask again" changes it too)
        self.save_originals = Switch(checked=ctx.settings.get(SAVE_TO_ORIGINALS) is True)
        self.save_originals.setAccessibleName(texts.SAVE_ORIGINALS)
        self.save_originals.toggled.connect(lambda on: self.ctx.settings.set(SAVE_TO_ORIGINALS, on))
        files.add(SettingRow(texts.SAVE_ORIGINALS, texts.SAVE_ORIGINALS_NOTE, self.save_originals))
        self.ask_originals = Switch(checked=ctx.settings.get(ASK_ORIGINALS) is not False)
        self.ask_originals.setAccessibleName(texts.ASK_ORIGINALS)
        self.ask_originals.toggled.connect(lambda on: self.ctx.settings.set(ASK_ORIGINALS, on))
        ctx.settings.on_change(lambda key: self._show_ask_originals() if key == ASK_ORIGINALS else None)
        files.add(SettingRow(texts.ASK_ORIGINALS, '', self.ask_originals))
        # Files created by the app (folded: the list fills when it is opened, and again only when it changed)
        self.created_count = label('', 'dim', True)
        self.created_row = files.add(FoldRow(texts.CREATED, self.created_count))
        self.created_row.opening.connect(self.refresh)
        self._listed = None                     # what the table shows: (output folder, its entries)
        self.table = QTableWidget(0, 4)
        self.table.setAccessibleName(texts.CREATED)
        self.table.setHorizontalHeaderLabels(list(texts.CREATED_COLUMNS))
        style_table(self.table)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setToolTip(texts.CREATED_TIP.format(manager=file_manager_name()))
        self.table.setMinimumHeight(TABLE_HEIGHT)
        EmptyHint(self.table, texts.CREATED_EMPTY)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.doubleClicked.connect(self.reveal)
        holder = QWidget()
        inner = QVBoxLayout(holder)
        inner.setContentsMargins(32, 10, 16, 10)
        inner.addWidget(self.table)
        bar = QHBoxLayout()
        bar.addStretch()
        refresh = button(texts.BUTTON_REFRESH, self.refresh, 'ghost', icon='refresh')
        refresh.setAccessibleName(texts.REFRESH_NAME)
        bar.addWidget(refresh)
        inner.addLayout(bar)
        self.created_row.body_layout.addWidget(holder)

        self.cookies_browser = QComboBox()
        self.cookies_browser.addItem(texts.SIGN_IN_NONE, '')
        for name, shown in system.COOKIE_BROWSERS:
            self.cookies_browser.addItem(shown, name)
        self.cookies_browser.setCurrentIndex(max(0, self.cookies_browser.findData(ctx.settings.get('cookies_browser'))))
        self.cookies_browser.setToolTip(texts.SIGN_IN_TIP)
        self.cookies_browser.setAccessibleName(texts.SIGN_IN)
        self.cookies_browser.currentIndexChanged.connect(
            lambda: self.ctx.settings.set('cookies_browser', self.cookies_browser.currentData()))
        self.sign_in_row = downloads.add(SettingRow(texts.SIGN_IN, '', self.cookies_browser, buddy=self.cookies_browser))
        self.parallel_downloads = Stepper()
        self.parallel_downloads.setRange(1, 8)
        self.parallel_downloads.setAccessibleName(texts.DOWNLOADS_AT_ONCE)
        self.parallel_downloads.setValue(parallel.download_workers())
        self.parallel_downloads.setToolTip(texts.DOWNLOADS_AT_ONCE_TIP)
        self.parallel_downloads.valueChanged.connect(
            lambda value: self.ctx.settings.set('parallel_downloads', value))
        downloads.add(SettingRow(texts.DOWNLOADS_AT_ONCE, '', self.parallel_downloads,
                                 buddy=self.parallel_downloads))

    def _make_computer(self, opening, starting):
        """How the app and Windows (or macOS) work together."""
        ctx = self.ctx
        self.move_row = None                # the app moves itself to Programs (app/moving): only in a copy that is not there
        if self.mover.offered:
            self.move_row = opening.add(MoveRow(self.mover))
        # Opening audio files from Explorer / Finder (V5.1)
        self.open_with_note = StatusLabel()
        self.open_with_state, self.open_with_now = 'off', None      # registered? and which types open with the app (``openwith.standard.Now``)
        self.mac_looked.connect(self._mac_says)
        self.open_with_remove = button(texts.BUTTON_REMOVE, self.remove_open_with, 'ghost', texts.REMOVE_TIP)
        self.open_with_remove.setAccessibleName(texts.REMOVE_NAME)
        self.open_with_setup = button(texts.BUTTON_SET_UP, lambda: self.set_up_open_with(), None, texts.SET_UP_TIP)
        self.open_with_setup.setAccessibleName(texts.SET_UP_NAME)
        self.open_with_box = opening.add(SettingRow(texts.OPEN_WITH, self.open_with_note, self.open_with_remove,
                                                      self.open_with_setup))
        self.open_with_remove.setVisible(system.IS_WINDOWS)
        self._show_open_with_state()
        self.open_with_box.setVisible(system.IS_WINDOWS or system.IS_MAC)
        # Explorer's right-click menu (v.8.7.0, a line per page v.8.42.0; Windows only)
        self.right_click_row = opening.add(RightClickRow(ctx.settings, system.IS_WINDOWS))
        self.right_click_row.placed()
        self.right_click_row.setVisible(system.IS_WINDOWS)
        self.right_click = self.right_click_row.switches[rightclick.QUEUE_ID]      # setup offers this one

        # Bring the window forward when songs are opened from Explorer / Finder (v.8.7.1; on unless switched off)
        self.bring_forward = Switch(checked=focus.enabled(ctx.settings))
        self.bring_forward.setAccessibleName(texts.BRING_FORWARD)
        self.bring_forward.toggled.connect(lambda on: self.ctx.settings.set(focus.SETTING, on))
        opening.add(SettingRow(texts.BRING_FORWARD, '', self.bring_forward))
        # Start and close (V7.05)
        self.close_to_tray = Switch(checked=bool(ctx.settings.get(tray.SETTING)))
        self.close_to_tray.setAccessibleName(texts.TRAY)
        self.close_to_tray.toggled.connect(lambda on: self.ctx.settings.set(tray.SETTING, on))
        self.close_to_tray.setEnabled(tray.available())
        self.tray_row = starting.add(SettingRow(texts.TRAY, texts.TRAY_NOTE, self.close_to_tray))
        # In the Start menu and so in Windows' search (v.8.18.0, Windows only)
        self.start_menu = Switch()
        self.start_menu.setAccessibleName(texts.START_MENU)
        self.start_menu_row = starting.add(SettingRow(texts.START_MENU, '', self.start_menu))
        self.start_menu_note = self.start_menu_row.add_note(StatusLabel())
        self._show_start_menu_state()
        self.start_menu.toggled.connect(self.set_start_menu)
        self.start_menu_row.setVisible(system.IS_WINDOWS)
        self.start_menu_note.setVisible(bool(self.start_menu_note.text()))
        self.start_with_windows = Switch()
        self.start_with_windows.setAccessibleName(texts.START_WITH_WINDOWS)
        start_row = starting.add(SettingRow(texts.START_WITH_WINDOWS, '', self.start_with_windows))
        self.start_note = (start_row if system.IS_WINDOWS else self.tray_row).add_note(StatusLabel())
        self._show_start_state()
        self.start_with_windows.toggled.connect(self.set_start_with_windows)
        # Only once they are in the page: showing a widget that has no parent yet makes it a window of its own for a
        # moment, which cost ~30 ms of every start on a Mac (V6.15).
        start_row.setVisible(system.IS_WINDOWS)
        self.start_note.setVisible(bool(self.start_note.text()))

    def _make_advanced(self, advanced):
        """The programs, how much at once, the app's own tests."""
        ctx = self.ctx
        self.programs_summary = StatusLabel(idle=('dim', 'refresh'))
        check = button(texts.BUTTON_CHECK_AGAIN, self.check_programs, 'ghost', icon='refresh')
        check.setAccessibleName(texts.CHECK_AGAIN_NAME)
        self.programs_row = advanced.add(FoldRow(texts.PROGRAMS, self.programs_summary, check))
        self.paths: dict[str, QLineEdit] = {}
        self.status: dict[str, object] = {}
        self.program_rows: dict[str, SettingRow] = {}
        configured = ctx.settings.get('tool_paths') or {}
        # Install (V7.3): shown for a program that is missing and that this computer can download.
        self.install_buttons = {}
        for name in programs.NEEDED:
            install = button(setup_texts.BUTTON_INSTALL, lambda _=False, n=name: self.press_install(n), icon='install')
            self.install_buttons[name] = install
        for name in proc.TOOLS:
            edit = QLineEdit(configured.get(name, ''))
            edit.setAccessibleName(texts.PATH_NAME.format(name=name))
            edit.setPlaceholderText(texts.PATH_PLACEHOLDER)
            edit.setToolTip(texts.PATH_TIP)
            edit.setFixedWidth(PATH_WIDTH)
            edit.editingFinished.connect(self.save_paths)
            self.paths[name] = edit
            browse = button(texts.BUTTON_BROWSE, lambda _=False, n=name: self.pick_exe(n), 'ghost', icon='folder')
            browse.setAccessibleName(texts.BROWSE_NAME.format(name=name))
            status = StatusLabel(idle=('dim', 'refresh'))
            self.status[name] = status
            self.program_rows[name] = SettingRow(name, status, edit, browse, self.install_buttons[name], buddy=edit,
                                                 sub=True)
            self.programs_row.body_layout.addWidget(self.program_rows[name])
        self.deno = StatusLabel(idle=('dim', 'refresh'))
        self.program_rows['deno'] = SettingRow('deno', self.deno, self.install_buttons['deno'], sub=True)
        self.programs_row.body_layout.addWidget(self.program_rows['deno'])
        for install in self.install_buttons.values():
            install.setVisible(False)                     # only once they are in the page (docs/lessons.md)

        self.parallel_files = Stepper()
        self.parallel_files.setRange(0, parallel.MAX_WORKERS)
        self.parallel_files.setSpecialValueText(texts.AUTOMATIC.format(count=parallel.auto_files()))
        self.parallel_files.setAccessibleName(texts.FILES_AT_ONCE)
        self.parallel_files.setValue(int(ctx.settings.get('parallel_files') or 0))
        self.parallel_files.setToolTip(texts.FILES_AT_ONCE_TIP)
        self.parallel_files.valueChanged.connect(lambda value: self.ctx.settings.set('parallel_files', value))
        advanced.add(SettingRow(texts.FILES_AT_ONCE, '', self.parallel_files,
                                 buddy=self.parallel_files))
        # The app's own tests (folded)
        self.tests_row = advanced.add(FoldRow(texts.RUN_TESTS, texts.RUN_TESTS_NOTE))
        self.test_suite = QComboBox()
        self.test_suite.setAccessibleName(texts.TEST_NAME)
        for suite in selftest.SUITES:                       # shown in the language in use; the item's data is the key
            self.test_suite.addItem(texts.SUITES.get(suite, suite), suite)
        self.tests_row.body_layout.addWidget(SettingRow(texts.TEST, '', self.test_suite,
                                                        buddy=self.test_suite, sub=True))
        self.test_online = Switch()
        self.test_online.setAccessibleName(texts.ONLINE)
        self.tests_row.body_layout.addWidget(SettingRow(texts.ONLINE, '', self.test_online, sub=True))
        self.test_result = StatusLabel()
        self.test_details = button(texts.BUTTON_DETAILS, self.show_test_details, 'ghost', texts.DETAILS_TIP, icon='info')
        self.test_details.setAccessibleName(texts.DETAILS_NAME)
        self.test_button = button(texts.RUN_TESTS, self.run_tests, icon='health')
        self.tests_row.body_layout.addWidget(SettingRow('', self.test_result, self.test_details, self.test_button,
                                                        sub=True))
        self.test_details.setVisible(False)
        self.test_job = None
        if selftest.unavailable():                 # a packaged build (V7.15): no Python or test files inside it
            for control in (self.test_suite, self.test_online, self.test_button):
                control.setEnabled(False)
            self.test_result.setText(selftest.unavailable())

    # ----- how things stand, for the overview -----
    def _show_state(self, *_):
        try:
            self.overview.refresh()
        except RuntimeError:                        # the window is gone
            pass

    def _setting_changed(self, _key: str):
        if self.isVisible():                        # (else: when the page is shown)
            self._show_state()

    def _general_now(self) -> tuple[str, str]:
        parts = [language.LANGUAGES[language.current()], shown_version()]
        note, role = self.updates.note, self.updates.note_role
        return ' · '.join(parts + ([note] if note else [])), role if note else 'dim'

    def _look_now(self) -> tuple[str, str]:
        settings = self.ctx.settings
        moves = settings.get(motion.SETTING) is not False
        return ' · '.join((core_texts.SKIN_NAMES[theme.skin().key], texts.APPEARANCE_NOW.get(settings.get('appearance'), texts.APPEARANCE_NOW['system']),
                           texts.ANIMATIONS_NOW[moves])), 'dim'

    def _player_now(self) -> tuple[str, str]:
        return ' · '.join((texts.COVER_PLACE_NOW[self.cover_place.currentData()],
                           texts.REOPEN_LIST_NOW[self.reopen_list.isChecked()])), 'dim'

    def _files_now(self) -> tuple[str, str]:
        return f"{self.ctx.settings.get('output_root')} · {texts.SAVE_ORIGINALS_NOW[self.save_originals.isChecked()]}", 'dim'

    def _computer_now(self) -> tuple[str, str]:
        on = [words for switch, words in ((self.start_menu, texts.START_MENU_NOW),
                                          (self.start_with_windows, texts.START_NOW), (self.close_to_tray, texts.TRAY_NOW))
              if switch.isChecked()]
        if self.right_click_row.on():
            on.insert(0, texts.RIGHT_CLICK_NOW)
        text = ' · '.join(on) or texts.COMPUTER_NOW
        return text[:1].upper() + text[1:], 'dim'

    def _advanced_now(self) -> tuple[str, str]:
        return self.programs_summary.text(), self.programs_summary.property('role')

    # ----- output folder -----
    def pick_output(self):
        folder = QFileDialog.getExistingDirectory(self, texts.CHOOSE_NAME, self.output.text())
        if folder:
            self.output.setText(folder)
            self.save_output()

    def save_output(self):
        """Use a typed or chosen folder for new jobs, once it is checked (a whole path, not a file, writable). Jobs
        already running keep the folder they started with, and files already made are not moved: the note says so."""
        text = self.output.text().strip()
        if text == self.ctx.settings.get('output_root'):
            return
        folder, problem = safety.check_output_folder(text)
        if folder is None:
            self.output_note.setText(texts.OUTPUT_PROBLEM.format(problem=problem,
                                                                 folder=self.ctx.settings.get('output_root')))
            set_role(self.output_note, 'error')
            self.output_note.setVisible(True)
            return
        self.output.setText(str(folder))
        if str(folder) == self.ctx.settings.get('output_root'):
            return
        self.ctx.settings.set('output_root', str(folder))
        self.ctx.log(texts.LOG_OUTPUT_SET.format(folder=folder))
        self.output_note.setText(texts.OUTPUT_CHANGED)
        set_role(self.output_note, 'dim')
        self.output_note.setVisible(True)
        self.refresh()

    # ----- programs -----
    def pick_exe(self, name):
        kinds = f'{texts.FILTER_PROGRAMS};;{texts.FILTER_ALL}' if system.IS_WINDOWS else texts.FILTER_ALL
        path, _ = QFileDialog.getOpenFileName(self, texts.LOCATE.format(name=name), '', kinds)
        if path:
            self.paths[name].setText(path)
            self.save_paths()

    def save_paths(self):
        values = {name: edit.text().strip() for name, edit in self.paths.items()}
        if values != (self.ctx.settings.get('tool_paths') or {}):
            self.ctx.settings.set('tool_paths', values)
            self.check_programs()

    def check_programs(self):
        """Ask every program for its version in the background; show_programs() fills in the answers."""
        self._checked_once = True
        self._check_number += 1
        number = self._check_number
        for widget in [*self.status.values(), self.deno]:
            widget.setText(texts.CHECKING)
            set_role(widget, 'dim')
        for name, widget in {**self.status, 'deno': self.deno}.items():
            widget.setAccessibleName(texts.CHECKING_NAME.format(name=name))
        self.programs_summary.setText(texts.CHECKING)
        set_role(self.programs_summary, 'dim')

        def work():
            report = program_report()
            try:
                self.programs_checked.emit(number, report)
            except RuntimeError:        # the window was closed while the programs were answering
                pass

        threading.Thread(target=work, name='multitool-program-check', daemon=True).start()

    def show_programs(self, number: int, report: dict):
        if number != self._check_number:        # an older check finished after a newer one started
            return
        self.installs.set_broken(name for name in programs.NEEDED
                                 if not report[name][0] and programs.find(name) is not None)
        old = ''                                # yt-dlp's age in words, when it is worth an update
        for name in proc.TOOLS:
            ok, text = report[name]
            role = 'ok' if ok else 'error'
            if ok:
                programs.note_version(name, text)
            if ok and name == 'yt-dlp':
                text, old = self._with_age(text)
                role = 'warning' if old else 'ok'
            self.status[name].setText(text)
            self.status[name].setAccessibleName((texts.FOUND_NAME if ok else texts.PROBLEM_NAME).format(name=name,
                                                                                                         text=text))
            set_role(self.status[name], role)
            set_problem(self.program_rows[name], not ok)
        found, text = report['deno']
        if found:
            programs.note_version('deno', text)
            self.deno.setText(setup_texts.DENO_VERSION.format(version=text) if text else setup_texts.DENO_FOUND)
        else:
            self.deno.setText(text or (setup_texts.DENO_MISSING_INSTALL if setup_runner.can_install('deno') else
                                       setup_texts.DENO_MISSING_MANUAL.format(command=system.DENO_INSTALL)))
        self.deno.setAccessibleName(texts.DENO_FOUND_NAME if found else
                                    texts.PROBLEM_NAME.format(name='deno', text=text) if text else
                                    texts.DENO_MISSING_NAME.format(text=self.deno.text()))
        set_role(self.deno, 'ok' if found else 'error')
        set_problem(self.program_rows['deno'], not found)
        self.show_install_buttons()
        # The summary row (redesign step 4): "All four found", or what's missing; then it folds out by itself.
        missing = [name for name in proc.TOOLS if not report[name][0]] + ([] if found else ['deno'])
        self.programs_summary.setText(texts.PROGRAMS_MISSING.format(names=', '.join(missing)) if missing else
                                      texts.PROGRAMS_OLD.format(age=old) if old else texts.PROGRAMS_ALL_FOUND)
        set_role(self.programs_summary, 'error' if missing else 'warning' if old else 'ok')
        if missing:
            self.programs_row.set_open(True)

    def _with_age(self, version: str) -> tuple[str, str]:
        """yt-dlp's version with its age in words (v.8.10.0), and that age when it is old enough to say so (never for
        a copy that just turned out to be the newest one there is)."""
        days = programs.age_days(version)
        if 'yt-dlp' in self.installs.newest:
            return texts.VERSION_NEWEST.format(version=version), ''
        if days is None:
            return version, ''
        age = programs.age_text(days)
        old = days >= programs.OLD_DAYS
        if old and self.installs.offer('yt-dlp') != setup_runner.UPDATE:
            return texts.VERSION_AGE_ELSEWHERE.format(version=version, age=age), age
        return f'{version} · {age}', age if old else ''

    # ----- installing programs (V7.3) -----
    def show_install_buttons(self):
        """Install next to each missing program this computer can download, Reinstall next to a copy of the app's own
        that does not start, Update next to one that works (v.8.10.0; ffmpeg and ffprobe come together, so one Update
        for both); Cancel while its group installs."""
        updating = set()
        for name, install in self.install_buttons.items():
            unit = setup_sources.unit_of(name)
            offer = 'cancel' if self.installs.running(unit) else self.installs.offer(name)
            if offer == setup_runner.UPDATE and (unit in updating or self.installs.needed(unit)):
                offer = ''
            install.setVisible(bool(offer))
            if not offer:
                continue
            text, icon, name_text, tip = {
                'cancel': (setup_texts.BUTTON_CANCEL, 'close', setup_texts.CANCEL_NAME, ''),
                setup_runner.INSTALL: (setup_texts.BUTTON_INSTALL, 'install', setup_texts.INSTALL_NAME,
                                       setup_texts.INSTALL_TIP),
                setup_runner.REINSTALL: (setup_texts.BUTTON_REINSTALL, 'refresh', setup_texts.REINSTALL_NAME,
                                         setup_texts.REINSTALL_TIP),
                setup_runner.UPDATE: (setup_texts.BUTTON_UPDATE, 'install', setup_texts.UPDATE_NAME,
                                      setup_texts.UPDATE_TIP if programs.installed(name)
                                      else setup_texts.UPDATE_OTHER_TIP)}[offer]
            shown = setup_texts.UNIT_NAMES[unit]
            if offer == setup_runner.UPDATE:
                updating.add(unit)
            recipe = setup_sources.recipe(unit)
            install.setText(text)
            set_icon(install, icon)
            install.setAccessibleName(name_text.format(unit=shown if offer == setup_runner.UPDATE else name))
            install.setToolTip(tip.format(unit=shown, publisher=setup_sources.shown(recipe.publisher))
                               if tip and recipe else '')

    def press_install(self, name: str):
        unit = setup_sources.unit_of(name)
        if self.installs.running(unit):
            self.installs.cancel(unit)
        else:
            self.installs.start(unit, update=self.installs.offer(name) == setup_runner.UPDATE)

    def _installs_changed(self):
        """An install started or ended: update the buttons; after an end, check the programs again (a path that no
        longer existed may have been cleared, so the boxes are read from the settings again)."""
        running = {unit for unit in setup_sources.UNITS if self.installs.running(unit)}
        ended = self._installing - running
        self._installing = running
        self.show_install_buttons()
        if ended:
            configured = self.ctx.settings.get('tool_paths') or {}
            for name, edit in self.paths.items():
                edit.setText(configured.get(name, ''))
            self.check_programs()

    def open_setup(self, language_step: bool = True, look_step: bool = False, goes_on=None):
        """The setup window (Run setup again; at start-up when a program is missing or no language was chosen yet):
        made once, then shown again. ``language_step``: start with the language (v.8.4.0), else with the programs;
        ``look_step``: with the skin (the first start, v.8.42.0). ``goes_on``: the app has just moved, or could not (a ``moving.note.Note``)."""
        if self.setup_window is None:
            from .setup.window import SetupWindow
            self.setup_window = SetupWindow(self.installs, self.window(), self.built_language, page=self)
            self.setup_window.language_chosen.connect(self.language_chosen)
            self.setup_window.restart_wanted.connect(self.restart_wanted)
            self.setup_window.choose_wanted.connect(lambda: QTimer.singleShot(100, self, self._choose_when_set_up))
            if self.ctx.tours is not None:      # (its last step says already that a new language needs a restart)
                self.setup_window.tour_wanted.connect(lambda: self.ctx.tours.start(restart=True))
        self.setup_window.begin(language_step, look_step, goes_on)
        self.setup_window.show()
        self.setup_window.raise_()
        self.setup_window.activateWindow()
        return self.setup_window

    def _show_ask_originals(self):
        on = self.ctx.settings.get(ASK_ORIGINALS) is not False
        if self.ask_originals.isChecked() != on:
            self.ask_originals.setChecked(on)

    def _show_cover_place(self):
        saved = self.ctx.settings.section('player').get('cover_place')
        index = self.cover_place.findData(saved)
        try:
            self.cover_place.setCurrentIndex(index if index >= 0 else self.cover_place.findData(COVER_CENTRE))
        except RuntimeError:                        # the window is gone
            pass

    def set_appearance(self, mode: str):
        """Save the look chosen here and switch the whole app to it now (no restart)."""
        self.ctx.settings.set('appearance', mode)
        theme.apply(mode)

    # ----- language (v.8.4.0) -----
    def set_language(self, code: str):
        """Save the language chosen here; it is used from the next start. Restart now shows while it differs from the
        language the window was built in."""
        self.ctx.settings.set(language.SETTING, code)
        self.show_language_state(code)

    def language_chosen(self, code: str):
        """The setup window's language step saved a language: show it here too (without saving it again)."""
        self.language.blockSignals(True)
        self.language.setCurrentIndex(max(0, self.language.findData(code)))
        self.language.blockSignals(False)
        self.show_language_state(code)

    def show_language_state(self, code: str):
        changed = code != self.built_language
        note = self.language_row.note_labels[0]
        note.setText(texts.LANGUAGE_RESTART.format(language=language.LANGUAGES[code]) if changed
                     else texts.LANGUAGE_NOTE)
        set_role(note, 'warning' if changed else 'dim')
        for widget in (self.language_restart, self.language_restart_line):
            widget.setVisible(changed)

    def show_updates(self):
        """Settings → General → Updates (the bottom bar's update note)."""
        self.overview.go_to(self.updates_box)

    # ----- opening audio files (V5.1) -----
    def _say_open_with(self, text: str, role: str = 'dim'):
        self.open_with_note.setText(text)
        set_role(self.open_with_note, role)
        self.open_with_said.emit(text, role)

    def _show_open_with_state(self):
        """How things really are: which types open with the app now (v.8.42.0). (A Mac needs a moment to answer: beside the window.)"""
        if system.IS_MAC:
            if self.open_with_now is None:
                self._say_open_with(texts.OPEN_WITH_MAC_ABOUT)
            self._look_on_a_mac()
        elif system.IS_WINDOWS:
            try:
                self.open_with_state = fileassoc.windows_state()
                self.open_with_now = standard.now() if self.open_with_state == 'on' else None
            except OSError:
                self.open_with_state, self.open_with_now = 'off', None
            if self.open_with_state == 'moved':
                self._say_open_with(texts.OPEN_WITH_MOVED, 'warning')
            else:
                self._say_open_with(standard.sentence(self.open_with_now) if self.open_with_now else texts.OPEN_WITH_WINDOWS_ABOUT)

    def _look_on_a_mac(self):
        def look():
            try:
                found = standard.now()
            except Exception as error:              # noqa: BLE001 (it only costs the sentence)
                applog.write(f'macOS did not say which app opens audio files: {error!r}')
                return
            try:
                self.mac_looked.emit(found)
            except RuntimeError:                    # the window closed meanwhile
                pass
        threading.Thread(target=look, name='open-with-look', daemon=True).start()

    def _mac_says(self, now):
        self.open_with_now, self.open_with_state = now, 'on' if now.ours else 'off'
        if self.open_with_setup.isEnabled():        # not over what is being said about a press
            self._say_open_with(standard.sentence(now) if now.ours else texts.OPEN_WITH_MAC_ABOUT)

    # ----- the Start menu (v.8.18.0) -----
    def _say_start_menu(self, text: str, role: str = 'dim'):
        self.start_menu_note.setText(text)
        set_role(self.start_menu_note, role)
        self.start_menu_note.setVisible(bool(text))

    def _show_start_menu_state(self):
        """A shortcut to another place shows as off: turning it on puts it right."""
        if system.IS_WINDOWS:
            state = startmenu.state()
            self.start_menu.setChecked(state == 'on')
            self._say_start_menu(texts.START_MENU_MOVED if state == 'moved' else '', 'warning')

    def set_start_menu(self, on: bool):
        try:
            startmenu.turn_on() if on else startmenu.turn_off()
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            self._say_start_menu(texts.START_MENU_FAILED.format(error=error), 'error')
            return
        self._say_start_menu('')

    def option_problem(self, switch: Switch) -> str:
        """What went wrong when this switch was last used ('': nothing), for setup's options step."""
        notes = {self.start_menu: (self.start_menu_note, texts.START_MENU_FAILED),
                 self.right_click: (self.right_click_row.note, texts.RIGHT_CLICK_FAILED),
                 self.start_with_windows: (self.start_note, texts.START_CHANGE_FAILED)}
        note, failed = notes.get(switch, (None, ''))
        return note.text() if note is not None and note.text().startswith(failed.split('{')[0]) else ''

    # ----- start and close (V7.05) -----
    def _show_start_state(self):
        if not tray.available():
            self.start_note.setText(texts.NO_TRAY)
        if not system.IS_WINDOWS:
            return
        try:
            state = autostart.state()
        except OSError as error:
            state = 'off'
            self.start_note.setText(texts.START_READ_FAILED.format(error=error))
        self.start_with_windows.setChecked(state != 'off')
        if state == 'moved':
            self.start_note.setText(texts.START_MOVED)
        self._show_switched_off()

    def _show_switched_off(self):
        """Says so when Windows itself has the start switched off (Task Manager; v.8.10.0). Never changes that."""
        try:
            off = self.start_with_windows.isChecked() and autostart.switched_off_in_windows()
        except OSError:
            return                              # nothing to say: the list itself is read, and reported, separately
        set_role(self.start_note, 'warning' if off or self.start_note.text() == texts.START_MOVED else 'dim')
        if off:
            self.start_note.setText(texts.START_SWITCHED_OFF)
        elif self.start_note.text() == texts.START_SWITCHED_OFF:
            self.start_note.setText('')

    def set_start_with_windows(self, on: bool):
        try:
            autostart.turn_on() if on else autostart.turn_off()
        except OSError as error:
            self.start_note.setText(texts.START_CHANGE_FAILED.format(error=error))
            self.start_note.setVisible(True)
            return
        self.start_note.setText('')
        self._show_switched_off()
        self.start_note.setVisible(bool(self.start_note.text()))

    def set_up_open_with(self, choose: bool = True):
        """Register everything; then Windows' own page (``choose``: False in setup, which opens it when it is over)."""
        self.open_with_setup.setEnabled(False)
        self._say_open_with(texts.OPEN_WITH_SETTING_UP)

        def work(job):
            fileassoc.make_standard_mac(lambda: job.token.cancelled) if system.IS_MAC else fileassoc.set_up_windows()
            return True
        self.ctx.jobs.submit(texts.OPEN_WITH_JOB, 'settings', work, on_done=lambda result: self._open_with_set_up(result, choose),
                             on_failed=self._open_with_failed, ask_before_close=False)

    def _open_with_set_up(self, result, choose: bool):
        self.open_with_setup.setEnabled(True)
        if result is None:                       # it failed (``_open_with_failed`` says why) or was cancelled
            return
        self._show_open_with_state()
        if choose:
            self.choose_in_windows()

    def choose_in_windows(self):
        """Windows' own page, where only the person can choose, and the small window beside it that counts along (``app/openwith``). Not when nothing is
        left to choose."""
        if system.IS_WINDOWS and self.open_with_state == 'on' and not (self.open_with_now and self.open_with_now.all):
            from .openwith import beside
            beside.show().finished.connect(self._show_open_with_state)

    def _choose_when_set_up(self):
        """Setup is over. The registering may still be on its way, and a tour comes first."""
        tours = self.ctx.tours
        if not self.open_with_setup.isEnabled() or tours is not None and tours.running:
            QTimer.singleShot(500, self, self._choose_when_set_up)
        elif self.window().isVisible():             # (not while the app closes to begin again in a new language)
            self.choose_in_windows()

    def _open_with_failed(self, error):
        self.open_with_setup.setEnabled(True)
        self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')

    def remove_open_with(self):
        try:
            fileassoc.remove_windows()
        except OSError as error:
            self._say_open_with(texts.OPEN_WITH_FAILED.format(error=error), 'error')
            return
        self.open_with_state, self.open_with_now = 'off', None
        self._say_open_with(texts.OPEN_WITH_REMOVED)

    # ----- advanced: tests -----
    def run_tests(self):
        suite, shown = self.test_suite.currentData(), self.test_suite.currentText()
        online = self.test_online.isChecked()
        self.test_button.setEnabled(False)
        self.test_details.setVisible(False)
        self.test_result.setText(texts.TESTING.format(suite=shown))
        set_role(self.test_result, 'dim')
        job = self.ctx.jobs.submit(texts.TEST_JOB.format(suite=shown), 'settings',
                                   lambda job: selftest.run(job, suite, online), start=False)
        job.finished.connect(lambda result, job=job: self.tests_finished(job, result))
        job.start()

    def tests_finished(self, job, result):
        self.test_button.setEnabled(True)
        self.test_job = job
        self.test_details.setVisible(result is None and job.state != CANCELLED)
        if result is not None:
            self.test_result.setText(texts.TESTS_PASSED.format(summary=result.summary))
            set_role(self.test_result, 'ok')
        elif job.state == CANCELLED:
            self.test_result.setText(texts.TESTS_CANCELLED)
            set_role(self.test_result, 'dim')
        else:
            self.test_result.setText(job.error)
            set_role(self.test_result, 'error')

    def show_test_details(self):
        """The failed tests and pytest's short explanation of each, in a window (not only in Activity → Log)."""
        if self.test_job is not None:
            summary, details = job_text(self.test_job)
            return show_details(self, texts.TEST_RESULTS, summary, details)
        return None

    # ----- manifest -----
    def refresh(self):
        guard = self.ctx.guard()
        entries = guard.entries()
        count = len(entries)
        self.created_count.setText(texts.CREATED_COUNT.format(count=count) if count else texts.CREATED_NONE)
        if not self.created_row.is_open() or self._listed == (guard.root, entries):
            return                              # ~120 ms at 5,000 files, on every visit to this page
        self._listed = (guard.root, entries)
        self.table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            values = [entry.get('time', '').replace('T', ' '), entry.get('kind', ''), entry.get('path', ''),
                      entry.get('source') or '']
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if column == 2:
                    item.setData(Qt.ItemDataRole.UserRole, str(guard.root / entry.get('path', '')))
                self.table.setItem(row, column, item)

    def reveal(self, index):
        item = self.table.item(index.row(), 2)
        if item:
            show_file(item.data(Qt.ItemDataRole.UserRole), self)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._checked_once:
            self.check_programs()
        self._show_switched_off()                  # it may have been changed in Task Manager meanwhile
        self.start_note.setVisible(bool(self.start_note.text()))
        if self.move_row is not None:
            self.move_row.shown()
        self.refresh()
        self._show_state()
