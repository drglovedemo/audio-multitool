"""Settings tab: output folder, external programs, and the log of files the app created."""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit,
                               QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core import motion, parallel, proc, programs, safety, system
from core.details import job_text, show_details
from core.errors import MultitoolError
from core.jobs import CANCELLED
from core.toolkit import Context
from core.settings import STATUS_BAR
from core.widgets import (EmptyHint, FoldRow, SettingGroup, SettingRow, Switch, button, label, open_folder, page,
                          set_role, shortcut_text, show_file, style_table)

from . import autostart, fileassoc, selftest, tray
from .activity import ACTIVITY_KEYS
from .setup import runner as setup_runner
from .setup import sources as setup_sources
from .setup import texts as setup_texts
from .update.panel import UpdatesBox
from .update.runner import Updates

COLUMN_WIDTH = 860         # px: the page's one column (redesign step 4)
PATH_WIDTH = 220           # px: a program's path box
TABLE_HEIGHT = 220         # px: the list of created files when folded out
STATUS_BAR_NOTE = ('The bar at the bottom with messages and Activity. When it’s off, messages pop up briefly in the '
                   'corner; Activity opens with {keys}')

# What the "Open audio files with Audio Multitool" group says (V5.1).
OPEN_WITH_WINDOWS_ABOUT = ('Adds Audio Multitool to "Open with" for audio files (not videos). Windows then lets you '
                           'choose it; nothing changes until you do.')
OPEN_WITH_WINDOWS_DONE = ('Set up. To use it: right-click an audio file → Open with → Choose another app → '
                          'Audio Multitool → Always. Set up again if you move this folder.')
OPEN_WITH_MOVED = 'Set up for another folder or Python. Press Set up again.'
OPEN_WITH_MAC_ABOUT = ('Adds Audio Multitool to "Open with" for audio files (not videos). Nothing changes until you '
                       'choose it.')
OPEN_WITH_MAC_DONE = ('Set up. To use it: select an audio file in Finder, press ⌘I, choose Audio Multitool under '
                      '"Open with", then Change All…. Set up again if you move this folder.')


def program_report() -> dict[str, tuple[bool, str]]:
    """Version (or error) of every external program, plus whether deno is installed.

    Each program is started at the same time: yt-dlp alone can take a second or more
    to answer (it unpacks itself on every start), so this never runs on the GUI thread.
    """
    def one(name):
        try:
            return name, (True, proc.version(name)[:70])
        except MultitoolError as error:
            return name, (False, str(error))

    with ThreadPoolExecutor(max_workers=len(proc.TOOLS)) as pool:
        report = dict(pool.map(one, proc.TOOLS))
    report['deno'] = (programs.find('deno') is not None, '')
    return report


class SettingsPage(QWidget):
    programs_checked = Signal(int, object)      # check number, program_report()

    def __init__(self, ctx: Context):
        super().__init__()
        page(self)
        self.ctx = ctx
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
        layout.setSpacing(24)
        self.groups: dict[str, SettingGroup] = {}

        def group(title: str) -> SettingGroup:
            made = SettingGroup(title)
            self.groups[title] = made
            layout.addWidget(made)
            return made

        # ===== Files =====
        files = group('Files')
        self.output = QLineEdit(ctx.settings.get('output_root'))
        self.output.setAccessibleName('Output folder')
        self.output.editingFinished.connect(self.save_output)
        open_button = button('Open', lambda: open_folder(self.ctx.guard().folder(), self), 'ghost')
        open_button.setAccessibleName('Open the output folder')
        choose = button('Choose…', self.pick_output)
        choose.setAccessibleName('Choose the output folder')
        row = files.add(SettingRow('Output folder', 'Everything the app makes goes into this folder. Your originals '
                                   'are never changed.', open_button, choose, buddy=self.output))
        row.add_below(self.output)
        # What a change means, or why a typed folder cannot be used (UX-17)
        self.output_note = row.add_below(label('', 'dim', True))
        self.output_note.setVisible(False)
        # Files created by the app (folded: the list fills when the page is first shown)
        self.created_count = label('', 'dim', True)
        self.created_row = files.add(FoldRow('Files created in this output folder', self.created_count))
        self.table = QTableWidget(0, 4)
        self.table.setAccessibleName('Files created in this output folder')
        self.table.setHorizontalHeaderLabels(['Time', 'Kind', 'File (inside the output folder)', 'From'])
        style_table(self.table)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setToolTip(f'Double-click a file to show it in {system.FILE_MANAGER}.')
        self.table.setMinimumHeight(TABLE_HEIGHT)
        EmptyHint(self.table, 'Nothing yet. Files you download, save, convert or export will be listed here.')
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
        refresh = button('Refresh', self.refresh, 'ghost')
        refresh.setAccessibleName('Refresh the list of created files')
        bar.addWidget(refresh)
        inner.addLayout(bar)
        self.created_row.body_layout.addWidget(holder)

        # ===== Programs: one summary row folding out to each program =====
        programs_group = group('Programs')
        self.programs_summary = label('', 'dim', True)
        check = button('Check again', self.check_programs, 'ghost')
        check.setAccessibleName('Check the programs again')
        self.programs_row = programs_group.add(FoldRow('ffmpeg, ffprobe, yt-dlp and deno',
                                                       self.programs_summary, check))
        self.paths: dict[str, QLineEdit] = {}
        self.status: dict[str, object] = {}
        self.program_rows: dict[str, SettingRow] = {}
        configured = ctx.settings.get('tool_paths') or {}
        # Install (V7.3): shown for a program that is missing and that this computer can download.
        self.install_buttons = {}
        for name in programs.NEEDED:
            unit = setup_sources.unit_of(name)
            install = button(setup_texts.BUTTON_INSTALL, lambda _=False, u=unit: self.press_install(u))
            recipe = setup_sources.recipe(unit)
            if recipe is not None:
                install.setToolTip(setup_texts.INSTALL_TIP.format(unit=setup_texts.UNIT_NAMES[unit],
                                                                  publisher=recipe.publisher))
            self.install_buttons[name] = install
        for name in proc.TOOLS:
            edit = QLineEdit(configured.get(name, ''))
            edit.setAccessibleName(f'{name} program path')
            edit.setPlaceholderText('Found automatically')
            edit.setToolTip('Leave empty to use the installed copy. Only set a path to use a different one.')
            edit.setFixedWidth(PATH_WIDTH)
            edit.editingFinished.connect(self.save_paths)
            self.paths[name] = edit
            browse = button('Browse…', lambda _=False, n=name: self.pick_exe(n), 'ghost')
            browse.setAccessibleName(f'Browse for {name}')
            status = label('', 'dim', True)
            self.status[name] = status
            self.program_rows[name] = SettingRow(name, status, edit, browse, self.install_buttons[name], buddy=edit,
                                                 sub=True)
            self.programs_row.body_layout.addWidget(self.program_rows[name])
        self.deno = label('', 'dim', True)
        self.program_rows['deno'] = SettingRow('deno', self.deno, self.install_buttons['deno'], sub=True)
        self.programs_row.body_layout.addWidget(self.program_rows['deno'])
        setup = button(setup_texts.RUN_SETUP_AGAIN, self.open_setup, None, setup_texts.RUN_SETUP_AGAIN_TIP)
        self.programs_row.body_layout.addWidget(SettingRow('Setup', setup_texts.RUN_SETUP_AGAIN_TIP, setup, sub=True))
        for install in self.install_buttons.values():
            install.setVisible(False)                     # only once they are in the page (docs/lessons.md)

        # ===== Downloads =====
        downloads = group('Downloads')
        self.cookies_browser = QComboBox()
        self.cookies_browser.addItem('None', '')
        for name, shown in system.COOKIE_BROWSERS:
            self.cookies_browser.addItem(shown, name)
        self.cookies_browser.setCurrentIndex(max(0, self.cookies_browser.findData(ctx.settings.get('cookies_browser'))))
        self.cookies_browser.setToolTip('For sites that only work when you are signed in, for example '
                                        'age-restricted YouTube videos. Sign in to the site in that browser first.')
        self.cookies_browser.setAccessibleName('Use sign-in from browser')
        self.cookies_browser.currentIndexChanged.connect(
            lambda: self.ctx.settings.set('cookies_browser', self.cookies_browser.currentData()))
        downloads.add(SettingRow('Use sign-in from browser', 'The app lets yt-dlp read this browser’s sign-in only '
                                 'while it downloads, and stores nothing but the browser’s name.',
                                 self.cookies_browser, buddy=self.cookies_browser))
        self.parallel_downloads = QSpinBox()
        self.parallel_downloads.setRange(1, 8)
        self.parallel_downloads.setAccessibleName('Downloads at once')
        self.parallel_downloads.setValue(parallel.download_workers())
        self.parallel_downloads.setToolTip('How many links are downloaded at the same time (each one in order).')
        self.parallel_downloads.valueChanged.connect(
            lambda value: self.ctx.settings.set('parallel_downloads', value))
        downloads.add(SettingRow('Downloads at once', 'Lower it if a site starts refusing downloads.',
                                 self.parallel_downloads, buddy=self.parallel_downloads))

        # ===== App =====
        app_group = group('App')
        # Updates (V7.45): the packaged app updates itself; the source version is updated with git
        self.updates = Updates(ctx, self)
        self.updates_box = app_group.add(UpdatesBox(self.updates))
        self.parallel_files = QSpinBox()
        self.parallel_files.setRange(0, parallel.MAX_WORKERS)
        self.parallel_files.setSpecialValueText(f'Automatic ({parallel.auto_files()})')
        self.parallel_files.setAccessibleName('Files at once')
        self.parallel_files.setValue(int(ctx.settings.get('parallel_files') or 0))
        self.parallel_files.setToolTip('Automatic uses half of this computer’s processor threads (2 to 8).')
        self.parallel_files.valueChanged.connect(lambda value: self.ctx.settings.set('parallel_files', value))
        app_group.add(SettingRow('Files at once', 'How many files are tagged, exported, converted or read at the '
                                 'same time.', self.parallel_files, buddy=self.parallel_files))
        # Status bar (redesign step 4): off hides the bottom bar; messages then pop up in the corner (app/window.py)
        self.status_bar = Switch(checked=ctx.settings.get(STATUS_BAR) is not False)
        self.status_bar.setAccessibleName('Status bar')
        self.status_bar.toggled.connect(lambda on: self.ctx.settings.set(STATUS_BAR, on))
        app_group.add(SettingRow('Status bar', STATUS_BAR_NOTE.format(keys=shortcut_text(ACTIVITY_KEYS)),
                                 self.status_bar))
        # Animations (V5.2)
        self.animations = Switch(checked=ctx.settings.get(motion.SETTING) is not False)
        self.animations.setAccessibleName('Use animations')
        self.animations.toggled.connect(lambda on: self.ctx.settings.set(motion.SETTING, on))
        row = app_group.add(SettingRow('Animations', 'Short, quiet movements when something appears or moves, for '
                                       'example Activity opening. Off: everything changes at once.', self.animations))
        self.reduced_motion = row.add_note(label('Your computer asks for less motion, so nothing moves.', 'dim', True))
        self.reduced_motion.setVisible(motion.system_reduces_motion())
        # Start and close (V7.05)
        self.close_to_tray = Switch(checked=bool(ctx.settings.get(tray.SETTING)))
        self.close_to_tray.setAccessibleName('Close button keeps the app running in the tray')
        self.close_to_tray.toggled.connect(lambda on: self.ctx.settings.set(tray.SETTING, on))
        self.close_to_tray.setEnabled(tray.available())
        tray_row = app_group.add(SettingRow('Close button keeps the app running in the tray', 'The window hides '
                                            'instead of closing, so songs you open later play at once. Click the tray '
                                            'icon to show it; choose Quit in its menu to close the app.',
                                            self.close_to_tray))
        self.start_with_windows = Switch()
        self.start_with_windows.setAccessibleName('Start with Windows')
        start_row = app_group.add(SettingRow('Start with Windows', 'Starts hidden in the tray when you sign in to '
                                             'Windows, so the first song you open plays at once.',
                                             self.start_with_windows))
        self.start_note = (start_row if system.IS_WINDOWS else tray_row).add_note(label('', 'dim', True))
        self._show_start_state()
        self.start_with_windows.toggled.connect(self.set_start_with_windows)
        # Only once they are in the page: showing a widget that has no parent yet makes it a window of its own for a
        # moment, which cost ~30 ms of every start on a Mac (V6.15).
        start_row.setVisible(system.IS_WINDOWS)
        self.start_note.setVisible(bool(self.start_note.text()))
        # Opening audio files from Explorer / Finder (V5.1)
        self.open_with_note = label('', 'dim', True)
        self.open_with_remove = button('Remove', self.remove_open_with, 'ghost',
                                       'Take Audio Multitool off "Open with" again. Other apps are not changed.')
        self.open_with_remove.setAccessibleName('Remove Audio Multitool from Open with')
        self.open_with_setup = button('Set up', self.set_up_open_with, None,
                                      'Add Audio Multitool to "Open with" for audio files (not videos).')
        self.open_with_setup.setAccessibleName('Set up opening audio files with Audio Multitool')
        self.open_with_box = app_group.add(SettingRow('Open audio files with Audio Multitool', self.open_with_note,
                                                      self.open_with_remove, self.open_with_setup))
        self.open_with_remove.setVisible(system.IS_WINDOWS)
        self._show_open_with_state()
        self.open_with_box.setVisible(system.IS_WINDOWS or system.IS_MAC)

        # ===== Advanced (folded): the app's own tests =====
        advanced = group('Advanced')
        self.tests_row = advanced.add(FoldRow('Run tests', 'Run the app’s automatic tests to check that the tools '
                                              'work on this computer. They use test sounds in a temporary folder: your '
                                              'settings, music and output folder are never touched.'))
        self.test_suite = QComboBox()
        self.test_suite.setAccessibleName('Which tests to run')
        self.test_suite.addItems(list(selftest.SUITES))
        self.tests_row.body_layout.addWidget(SettingRow(
            'Test', 'Which tool to test. "App and shared parts" covers the window, tags, safety and encoding used by '
            'every tool.', self.test_suite, buddy=self.test_suite, sub=True))
        self.test_online = Switch()
        self.test_online.setAccessibleName('Include online tests')
        self.tests_row.body_layout.addWidget(SettingRow(
            'Include online tests', 'Also download a short clip from the internet to test the Download tool.',
            self.test_online, sub=True))
        self.test_result = label('', 'dim', True)
        self.test_details = button('Details…', self.show_test_details, 'ghost',
                                   'Which tests failed and why, as text you can copy.')
        self.test_details.setAccessibleName('Details of the test results')
        self.test_button = button('Run tests', self.run_tests)
        self.tests_row.body_layout.addWidget(SettingRow('', self.test_result, self.test_details, self.test_button,
                                                        sub=True))
        self.test_details.setVisible(False)
        self.test_job = None
        if selftest.unavailable():                 # a packaged build (V7.15): no Python or test files inside it
            for control in (self.test_suite, self.test_online, self.test_button):
                control.setEnabled(False)
            self.test_result.setText(selftest.unavailable())
        layout.addStretch(1)
        for made in self.groups.values():
            made.line_up()
        # Programs are checked and the file list is filled the first time the page is shown
        # (showEvent), so neither slows down starting the app.

    # ----- output folder -----
    def pick_output(self):
        folder = QFileDialog.getExistingDirectory(self, 'Choose the output folder', self.output.text())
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
            self.output_note.setText(f'{problem} The output folder is still {self.ctx.settings.get("output_root")}.')
            set_role(self.output_note, 'error')
            self.output_note.setVisible(True)
            return
        self.output.setText(str(folder))
        if str(folder) == self.ctx.settings.get('output_root'):
            return
        self.ctx.settings.set('output_root', str(folder))
        self.ctx.log(f'Output folder set to {folder}')
        self.output_note.setText('New jobs will use this folder. Files already made stay where they are (nothing is '
                                 'moved), and jobs already running finish in the old folder.')
        set_role(self.output_note, 'dim')
        self.output_note.setVisible(True)
        self.refresh()

    # ----- programs -----
    def pick_exe(self, name):
        path, _ = QFileDialog.getOpenFileName(self, f'Locate {name}', '', 'Programs (*.exe);;All files (*)' if system.IS_WINDOWS else 'All files (*)')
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
            widget.setText('Checking…')
            set_role(widget, 'dim')
        for name, widget in {**self.status, 'deno': self.deno}.items():
            widget.setAccessibleName(f'{name}: checking')
        self.programs_summary.setText('Checking…')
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
        for name in proc.TOOLS:
            ok, text = report[name]
            self.status[name].setText(f'✓ {text}' if ok else f'✗ {text}')
            self.status[name].setAccessibleName(f'{name}: {"found, " if ok else "problem: "}{text}')
            set_role(self.status[name], 'ok' if ok else 'error')
        found = report['deno'][0]
        hint = (setup_texts.DENO_MISSING_INSTALL if setup_runner.can_install('deno') else
                setup_texts.DENO_MISSING_MANUAL.format(command=system.DENO_INSTALL))
        self.deno.setText(setup_texts.DENO_FOUND if found else hint)
        self.deno.setAccessibleName('deno: found' if found else f'deno: not found. {self.deno.text()[2:]}')
        set_role(self.deno, 'ok' if found else 'error')
        self.show_install_buttons()
        # The summary row (redesign step 4): "All four found", or what's missing; then it folds out by itself.
        missing = [name for name in proc.TOOLS if not report[name][0]] + ([] if found else ['deno'])
        self.programs_summary.setText(f'Missing or not working: {", ".join(missing)}' if missing
                                      else 'All four found')
        set_role(self.programs_summary, 'error' if missing else 'ok')
        if missing:
            self.programs_row.set_open(True)

    # ----- installing programs (V7.3) -----
    def show_install_buttons(self):
        """Install next to each missing program this computer can download; Cancel while its group installs."""
        for name, install in self.install_buttons.items():
            unit = setup_sources.unit_of(name)
            running = self.installs.running(unit)
            wanted = running or (setup_runner.can_install(unit) and programs.find(name) is None)
            install.setVisible(wanted)
            text = setup_texts.BUTTON_CANCEL if running else setup_texts.BUTTON_INSTALL
            install.setText(text)
            name_text = setup_texts.CANCEL_NAME if running else setup_texts.INSTALL_NAME
            install.setAccessibleName(name_text.format(unit=name))

    def press_install(self, unit: str):
        if self.installs.running(unit):
            self.installs.cancel(unit)
        else:
            self.installs.start(unit)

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

    def open_setup(self):
        """The setup window (Run setup again; at start-up when a program is missing): made once, then shown again."""
        if self.setup_window is None:
            from .setup.window import SetupWindow
            self.setup_window = SetupWindow(self.installs, self.window())
        self.setup_window.refresh()
        self.setup_window.show()
        self.setup_window.raise_()
        self.setup_window.activateWindow()
        return self.setup_window

    def show_updates(self):
        """Scroll to Settings → Updates (the bottom bar's update note)."""
        self.scroll.ensureWidgetVisible(self.updates_box)

    # ----- opening audio files (V5.1) -----
    def _say_open_with(self, text: str, role: str = 'dim'):
        self.open_with_note.setText(text)
        set_role(self.open_with_note, role)

    def _show_open_with_state(self):
        """Windows: say whether it is set up for this folder. (A Mac has nothing to read back.)"""
        if system.IS_MAC:
            self._say_open_with(OPEN_WITH_MAC_ABOUT)
        elif system.IS_WINDOWS:
            try:
                state = fileassoc.windows_state()
            except OSError:
                state = 'off'
            self._say_open_with({'off': OPEN_WITH_WINDOWS_ABOUT, 'on': OPEN_WITH_WINDOWS_DONE,
                                 'moved': OPEN_WITH_MOVED}[state], 'warning' if state == 'moved' else 'dim')

    # ----- start and close (V7.05) -----
    def _show_start_state(self):
        if not tray.available():
            self.start_note.setText('This computer shows no tray area, so the app cannot hide there.')
        if not system.IS_WINDOWS:
            return
        try:
            state = autostart.state()
        except OSError as error:
            state = 'off'
            self.start_note.setText(f'Could not read the Windows start-up list: {error}')
        self.start_with_windows.setChecked(state != 'off')
        if state == 'moved':
            self.start_note.setText('Start with Windows was set up for another copy of the app or Python. Turn it '
                                    'off and on again to use this one.')

    def set_start_with_windows(self, on: bool):
        try:
            autostart.turn_on() if on else autostart.turn_off()
        except OSError as error:
            self.start_note.setText(f'Could not change the Windows start-up list: {error}')
            self.start_note.setVisible(True)
            return
        self.start_note.setText('')
        self.start_note.setVisible(False)

    def set_up_open_with(self):
        self.open_with_setup.setEnabled(False)
        self._say_open_with('Setting up…')
        work = fileassoc.set_up_mac if system.IS_MAC else fileassoc.set_up_windows
        self.ctx.jobs.submit('Set up opening audio files', 'settings', lambda job: work() or True,
                             on_done=self._open_with_set_up, on_failed=self._open_with_failed,
                             ask_before_close=False)

    def _open_with_set_up(self, result):
        self.open_with_setup.setEnabled(True)
        if result is None:                       # it failed (``_open_with_failed`` says why) or was cancelled
            return
        if system.IS_MAC:
            self._say_open_with(OPEN_WITH_MAC_DONE, 'ok')
            return
        self._say_open_with(OPEN_WITH_WINDOWS_DONE, 'ok')
        QDesktopServices.openUrl(QUrl(fileassoc.default_apps_link()))

    def _open_with_failed(self, error):
        self.open_with_setup.setEnabled(True)
        self._say_open_with(f'That did not work: {error}', 'error')

    def remove_open_with(self):
        try:
            fileassoc.remove_windows()
        except OSError as error:
            self._say_open_with(f'That did not work: {error}', 'error')
            return
        self._say_open_with('Removed. Audio Multitool is no longer offered in "Open with". Other apps were not changed.')

    # ----- advanced: tests -----
    def run_tests(self):
        suite, online = self.test_suite.currentText(), self.test_online.isChecked()
        self.test_button.setEnabled(False)
        self.test_details.setVisible(False)
        self.test_result.setText(f'Testing {suite}… Progress is shown in the bottom bar and under Activity.')
        set_role(self.test_result, 'dim')
        job = self.ctx.jobs.submit(f'Test: {suite}', 'settings', lambda job: selftest.run(job, suite, online),
                                   start=False)
        job.finished.connect(lambda result, job=job: self.tests_finished(job, result))
        job.start()

    def tests_finished(self, job, result):
        self.test_button.setEnabled(True)
        self.test_job = job
        self.test_details.setVisible(result is None and job.state != CANCELLED)
        if result is not None:
            self.test_result.setText(f'✓ All tests passed: {result.summary}')
            set_role(self.test_result, 'ok')
        elif job.state == CANCELLED:
            self.test_result.setText('Tests cancelled.')
            set_role(self.test_result, 'dim')
        else:
            self.test_result.setText(f'✗ {job.error}')
            set_role(self.test_result, 'error')

    def show_test_details(self):
        """The failed tests and pytest's short explanation of each, in a window (not only in Activity → Log)."""
        if self.test_job is not None:
            summary, details = job_text(self.test_job)
            return show_details(self, 'Test results', summary, details)
        return None

    # ----- manifest -----
    def refresh(self):
        guard = self.ctx.guard()
        entries = guard.entries()
        count = len(entries)
        self.created_count.setText('None yet' if not count else
                                   f'{count} file{"s" if count != 1 else ""} made by the app, newest first')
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
        self.refresh()
