"""Scenes of the app's own screens for ``design/shots_qt.py``: Settings, Activity and the bottom bar, the message
pop-up, the setup window, the update screens, the title bar and the error page of a tool that failed to load.

Development only. Every scene starts from the same plain window (``_reset``), uses made-up jobs, programs and
releases, and never opens a modal dialog: windows of their own (setup, the restart question) are built hidden
(``WA_DontShowOnScreen``) and photographed as widgets.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt

from core import __version__

_major, _minor, _patch = (int(n) for n in __version__.split('.'))
NEWER = f'{_major}.{_minor + 1}.0'      # the 'available update' in the pictures is always newer than this copy

FAKE_REPORT = {
    'ffmpeg': (True, 'ffmpeg version 7.1-full_build-www.gyan.dev Copyright (c) 2000-2024'),
    'ffprobe': (True, 'ffprobe version 7.1-full_build-www.gyan.dev'),
    'yt-dlp': (False, 'yt-dlp was not found. Install it in Settings → Advanced, or set its full path there.'),
    'deno': (False, ''),
}
ALL_FOUND = {'ffmpeg': (True, 'ffmpeg version 7.1'), 'ffprobe': (True, 'ffprobe version 7.1'),
             'yt-dlp': (True, '2025.10.22'), 'deno': (True, '')}
LOG_LINES = [
    'Program check: ffmpeg 7.1, ffprobe 7.1, yt-dlp missing, deno missing',
    '[Convert 3 file(s) to MP3] 01 Como Me Quieres.flac → 01 Como Me Quieres.mp3 (320k)',
    '[Convert 3 file(s) to MP3] 02 Lady and Man.flac → 02 Lady and Man.mp3 (320k)',
    '[Analyze 12 songs] Kerala.flac: 124.0 BPM, A minor (8A)',
    '[Download 2 links] ERROR: yt-dlp was not found. Install it in Settings → Advanced.',
    'Created Output/Converted/01 Como Me Quieres.mp3',
]


def _hidden(widget):
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    return widget


def _settle(ms: int = 350):
    from PySide6.QtCore import QEventLoop, QTimer
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def _jobs(window, wanted):
    """Made-up jobs: (title, tool, state, progress, message). They never run."""
    from core import jobs
    made = []
    for title, tool, state, progress, message in wanted:
        job = window.jobs.submit(title, tool, lambda job: None, start=False, ask_before_close=False)
        job.state, job.progress, job.message = getattr(jobs, state), progress, message
        if state == 'FAILED':
            job.error = message
        job.changed.emit()
        made.append(job)
    return made


def _reset(window):
    """Back to a plain window: drawer closed, status bar on, no pop-up, no jobs, Ready."""
    from core import jobs, settings
    for job in list(window.jobs.jobs):
        job.state = jobs.DONE
        job.message = ''
        job.changed.emit()
    window.drawer.panel.clear_finished()
    if window._drawer_open:
        window.toggle_drawer()
    window.settings.set(settings.STATUS_BAR, True)
    window.popup.close_now()
    window.bottom_bar.show_message('Ready', announce=False)
    page = window.settings_page
    page.check_programs = lambda: None          # no real program check: the scenes fill in made-up answers
    page._checked_once = True
    for row in (page.programs_row, page.created_row, page.tests_row):
        row.set_open(False)
    page.overview.home()
    page.scroll.verticalScrollBar().setValue(0)


def _settings(window, report):
    _reset(window)
    window.show_tool('settings')
    page = window.settings_page
    page.show_programs(page._check_number, report)
    return page


def settings_top(window, temp):
    _settings(window, ALL_FOUND)


def _section(key):
    def scene(window, temp):
        """One section of Settings (v.8.29.0)."""
        _settings(window, ALL_FOUND).overview.open(key)
    return scene


settings_general, settings_look, settings_player, settings_files, settings_computer = (
    _section(key) for key in ('general', 'look', 'player', 'files', 'computer'))


def settings_right_click(window, temp):
    """The right-click menu's switches, three of them on. Only shown: nothing is written for Explorer."""
    from app import texts
    from app.rightclick_row import _show
    page = _section('computer')(window, temp) or window.settings_page
    row = window.settings_page.right_click_row
    for key, switch in row.switches.items():
        _show(switch, key in ('queue', 'library', 'converter'))
    _show(row.group, True)
    row.summary.setText(texts.RIGHT_CLICK_ON.format(count=3))
    row.all_off.setEnabled(True)
    row.set_open(True)
    return page if page is not window.settings_page else None


def settings_search(window, temp):
    """Settings with something typed in the search."""
    _settings(window, ALL_FOUND).overview.box.setText('cover')


def settings_search_none(window, temp):
    _settings(window, ALL_FOUND).overview.box.setText('karaoke')


def settings_folded(window, temp):
    """Programs and Files created folded out, a few created files in the list."""
    from PySide6.QtWidgets import QTableWidgetItem
    page = _settings(window, ALL_FOUND)
    page.created_row.set_open(True)
    page.programs_row.set_open(True)
    page.refresh()
    rows = [('2026-12-14 21:04', 'Converted', 'Converted/01 Como Me Quieres.mp3', '01 Como Me Quieres.flac'),
            ('2026-12-14 21:04', 'Converted', 'Converted/02 Lady and Man.mp3', '02 Lady and Man.flac'),
            ('2026-12-14 20:51', 'Download', 'Downloads/Khruangbin - Maria También.m4a', 'youtube.com/watch?v=…'),
            ('2026-12-13 18:12', 'Report', 'Reports/BPM and key 2026-12-13.csv', '')]
    page.table.setRowCount(len(rows))
    for r, values in enumerate(rows):
        for c, value in enumerate(values):
            page.table.setItem(r, c, QTableWidgetItem(value))
    page.created_count.setText(f'{len(rows)} files')
    page.overview.go_to(page.created_row)
    _settle()


def settings_missing(window, temp):
    """A missing program (yt-dlp and deno): the summary, the rows' problem look and their Install buttons."""
    page = _settings(window, FAKE_REPORT)
    for name in ('yt-dlp', 'deno'):
        page.install_buttons[name].setVisible(True)
    page.output_note.setText('That folder cannot be used: it is a file. New files still go to the old folder.')
    from core.widgets import set_role
    set_role(page.output_note, 'error')
    page.output_note.setVisible(True)
    page.overview.go_to(page.program_rows['deno'])
    _settle()


def settings_start(window, temp):
    """Start with Windows on, but switched off in Task Manager (v.8.10.0). Nothing is read or written for it."""
    from app import texts
    from core.widgets import set_role
    page = _settings(window, ALL_FOUND)
    page.start_with_windows.blockSignals(True)          # only the look: the real start-up list is not touched
    page.start_with_windows.setChecked(True)
    page.start_with_windows.blockSignals(False)
    page.start_note.setText(texts.START_SWITCHED_OFF)
    set_role(page.start_note, 'warning')
    page.start_note.setVisible(True)
    page.overview.go_to(page.start_note)
    _settle()


def settings_programs(window, temp):
    """The app's own copies (v.8.10.0): an old yt-dlp with Update, a deno that does not start with Reinstall."""
    from core import programs
    for name in ('yt-dlp', 'deno'):             # stand-in files in the pictures' own programs folder, never started
        path = programs.folder() / programs.file_name(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'')
        path.chmod(0o755)
    page = _settings(window, {**ALL_FOUND, 'yt-dlp': (True, '2025.10.22'),
                              'deno': (False, 'Cannot start deno.exe: the file is damaged and cannot be opened')})
    page.overview.go_to(page.program_rows['deno'])
    _settle()


def settings_advanced(window, temp):
    """Advanced → Run tests folded out after a failed run; the updates row offering a new version."""
    from app.update import releases, runner
    page = _settings(window, ALL_FOUND)
    page.tests_row.set_open(True)
    page.test_result.setText('2 tests failed: test_save_keeps_cover, test_export_spotify')
    from core.widgets import set_role
    set_role(page.test_result, 'error')
    page.test_details.setVisible(True)
    updates = page.updates
    updates.supported = True
    updates.release = releases.Release(NEWER, f'V{NEWER}', f'## v.{NEWER}\n- The Player remembers the last song.\n'
                                       '- Convert can keep the folder structure.', 'x.zip', '', 1, 'a', '')
    updates.state, updates.message, updates.message_role = runner.AVAILABLE, f'Version {NEWER} is available.', 'ok'
    updates.changed.emit()
    page.overview.go_to(page.tests_row)
    _settle()


def update_running(window, temp):
    """Settings → Updates while the update downloads (the row only)."""
    from app.update import releases, runner
    page = _settings(window, ALL_FOUND)
    updates = page.updates
    updates.supported = True
    updates.release = releases.Release(NEWER, f'V{NEWER}', '', 'x.zip', '', 1, 'a', '')
    job = _jobs(window, [(f'Update to {NEWER}', 'Updates', 'RUNNING', 42, 'Downloading: 38 of 91 MB')])[0]
    updates.job, updates.state = job, runner.RUNNING
    updates.changed.emit()
    page.overview.go_to(page.updates_box)
    _settle()
    return page.updates_box.parentWidget()


def restart_strip(window, temp):
    """The quiet question above the bottom bar, for an update made ready in the background; Settings → Updates with its two settings."""
    from types import SimpleNamespace
    from app.update import panel, runner
    page = _settings(window, ALL_FOUND)
    updates = page.updates
    updates.supported = True
    if not page.update_rows:
        page.update_rows = panel.setting_rows(updates)
        layout = page.updates_box.parentWidget().layout()
        for number, row in enumerate(page.update_rows):
            layout.insertWidget(layout.indexOf(page.updates_box) + 1 + number, row)
    updates.prepared = SimpleNamespace(release=SimpleNamespace(version=NEWER))
    updates.state, updates.message, updates.message_role = runner.READY, f'Version {NEWER} is ready.', 'ok'
    updates.changed.emit()
    window.show_restart_strip()
    page.overview.go_to(page.updates_box)
    _settle()


def restart_question(window, temp):
    """The "restart to finish the update?" question, built hidden and photographed."""
    from PySide6.QtWidgets import QMessageBox
    from app.update import panel
    from app.update import releases

    class Prepared:
        release = releases.Release(NEWER, f'V{NEWER}', '', 'x.zip', '', 1, 'a', '')
    updates = window.settings_page.updates
    updates.prepared = Prepared()
    original = QMessageBox.open
    QMessageBox.open = lambda box: (_hidden(box), box.show())
    try:
        box = panel.ask_restart(window, updates)
    finally:
        QMessageBox.open = original
    window._restart_box = box
    return box


def drawer_jobs(window, temp):
    _reset(window)
    window.show_tool('converter')
    _jobs(window, [('Download 2 links', 'downloader', 'FAILED', 0, 'yt-dlp was not found.'),
                   ('Analyze 12 songs', 'analyzer', 'DONE', 100, ''),
                   ('Convert 3 file(s) to MP3', 'converter', 'RUNNING', 64, '2 of 3: 02 Lady and Man.flac'),
                   ('Download 1 link', 'downloader', 'QUEUED', 0, '')])
    window.toggle_drawer()


def drawer_log(window, temp):
    _reset(window)
    window.show_tool('converter')
    window.log_view.clear()
    for line in LOG_LINES:
        window.log_view.append_line(line)
    window.toggle_drawer()
    window.drawer.tabs.setCurrentIndex(1)


def bar_busy(window, temp):
    """The bottom bar while a job runs (the strip only, plus the window's lower part)."""
    _reset(window)
    window.show_tool('converter')
    _jobs(window, [('Convert 3 file(s) to MP3', 'converter', 'RUNNING', 64, '2 of 3: 02 Lady and Man.flac')])
    from app.update import texts as update_texts
    window.bottom_bar.show_note(update_texts.NOTE_AVAILABLE.format(version=NEWER))
    return None


def bar_states(window, temp):
    """The status strip in four states, stacked: Ready, busy without a percentage, an error, one too long."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    from app.activity import BottomBar
    from core.jobs import JobManager
    _reset(window)
    holder = QWidget()
    holder.setObjectName('Page')
    holder.resize(900, 176)
    column = QVBoxLayout(holder)
    column.setContentsMargins(0, 8, 0, 8)
    column.setSpacing(8)
    idle = BottomBar(JobManager())
    idle.show_message('Ready', announce=False)
    busy_jobs = JobManager()
    busy = BottomBar(busy_jobs)
    job = busy_jobs.submit('Analyze 12 songs', 'analyzer', lambda job: None, start=False, ask_before_close=False)
    from core import jobs
    job.state, job.progress, job.message = jobs.RUNNING, None, 'reading Kerala.flac'
    job.changed.emit()
    failed = BottomBar(JobManager())
    failed.show_message('Missing: yt-dlp, deno. Install them in Settings → Advanced.', error=True)
    long = BottomBar(JobManager())              # cut off with "…" (v.8.10.0)
    long.show_message('Your settings file was damaged, so Audio Multitool started with the standard settings. The old '
                      'file was kept as “settings.broken-20261222-031500.json” in the same folder.', error=True)
    for bar in (idle, busy, failed, long):
        column.addWidget(bar)
    _hidden(holder).show()
    window._bars = holder
    return holder


def popup(window, temp):
    _reset(window)
    window.show_tool('library')
    from core import settings
    window.settings.set(settings.STATUS_BAR, False)
    window.popup.show_message('Saved tags of 3 files.')
    _settle(500)


def popup_error(window, temp):
    _reset(window)
    window.show_tool('library')
    from core import settings
    window.settings.set(settings.STATUS_BAR, False)
    window.popup.show_message('Could not save 02 Lady and Man.flac: the file is read-only.', 'error')
    _settle(500)


def _setup(window, missing: dict, installable=True, job=None):
    from app.setup import runner
    from app.setup.window import SetupWindow
    saved = runner.missing_programs, runner.can_install
    runner.missing_programs = lambda unit: missing.get(unit, [])
    runner.can_install = lambda unit: installable
    window._setup_restore = saved
    setup = SetupWindow(window.settings_page.installs, None, page=window.settings_page)
    _hidden(setup)
    setup.resize(600, 420)
    window._setup = setup
    return setup


def _setup_done(window):
    from app.setup import runner
    runner.missing_programs, runner.can_install = window._setup_restore


def setup_language(window, temp):
    _reset(window)
    setup = _setup(window, {})
    setup.begin(True)
    setup.show()
    _settle()
    _setup_done(window)
    return setup


def side_menu(window, temp):
    """The side menu with only its icons, a song playing in its small panel."""
    from design.scenes_player import dock_playing
    dock_playing(window, temp)
    if not window.side_menu.narrow:
        window.side_menu.toggle()


def setup_options(window, temp):
    """The setup window's options step, as on a first start (nothing on this computer is read or changed)."""
    from app import startmenu
    from app.setup.window import SetupWindow
    _reset(window)
    page = window.settings_page
    window.ctx.settings.set(startmenu.OFFERED, None)
    for switch in (page.start_menu, page.close_to_tray, page.start_with_windows, page.right_click):
        switch.blockSignals(True)
        switch.setChecked(False)
        switch.setEnabled(True)
        switch.blockSignals(False)
    setup = SetupWindow(page.installs, None, page=page)
    _hidden(setup)
    setup.resize(600, 420)
    window._setup = setup
    setup.show()
    setup.show_options()
    _settle()
    return setup


def _loose(window):
    """As if this were the packaged app, just unpacked in Downloads (nothing is moved here)."""
    from app.moving import place
    from app.update.where import NAME, Copy, program_in
    mover, folder = window.settings_page.mover, Path('D:/Downloads') / NAME
    mover.copy, mover.standing = Copy(folder, program_in(folder)), place.LOOSE
    return mover


def move_offer(window, temp):
    """The line that offers to move the app to Programs."""
    from app.moving import work
    _reset(window)
    window.show_tool('player')
    _loose(window).tell.emit('offer', work.There(work.NOTHING))


def setup_move(window, temp):
    """Setup's options of a copy that was just unpacked: Move the app comes first."""
    _loose(window)
    return setup_options(window, temp)


def open_audio(window, temp):
    """The small window beside Windows' own page, with a few types done (Windows is neither asked nor opened)."""
    from app.openwith import beside, standard
    _reset(window)
    every = standard.types()
    done = tuple(every[:3])
    made = beside.Beside(ask=lambda: standard.Now(done, tuple(each for each in every if each not in done)), page=lambda: None, open_page=lambda: None)
    _hidden(made)
    made.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
    window._beside = made
    made.begin()
    made.looks.stop()
    _settle()
    return made


def _setup_step(window, show):
    from app.setup.window import SetupWindow
    _reset(window)
    setup = SetupWindow(window.settings_page.installs, None, page=window.settings_page)
    _hidden(setup)
    setup.resize(600, 420)
    window._setup = setup
    setup.show()
    show(setup)
    _settle()
    setup.fit()         # Windows does not pass a new size on to a window that never shows: up to a few px were missing
    _settle()
    return setup


def setup_look(window, temp):
    """The setup's skin step, with light or dark under the cards."""
    return _setup_step(window, lambda setup: setup.show_look())


def setup_layout(window, temp):
    """The setup's button layout step."""
    return _setup_step(window, lambda setup: setup.show_layout())


def settings_skins(window, temp):
    """Settings, the skin cards."""
    page = _settings(window, ALL_FOUND)
    page.overview.go_to(page.skins)
    _settle()


def setup_programs(window, temp):
    _reset(window)
    setup = _setup(window, {'yt-dlp': ['yt-dlp'], 'deno': ['deno']})
    setup.begin(False)
    setup.show()
    _settle()
    _setup_done(window)
    return setup


def setup_installing(window, temp):
    """One group installing (progress), one failed with Try again."""
    from core import jobs
    _reset(window)
    setup = _setup(window, {'yt-dlp': ['yt-dlp'], 'deno': ['deno']})
    setup.begin(False)
    setup.show()
    rows = setup.rows
    running = window.jobs.submit('Install yt-dlp', 'Setup', lambda job: None, start=False, ask_before_close=False)
    running.state, running.progress, running.message = jobs.RUNNING, 37, 'Downloading yt-dlp: 6.1 of 16.4 MB'
    rows['yt-dlp'].show_job(running)
    rows['yt-dlp'].offer('Cancel')
    rows['deno'].say('The download stopped: the connection was lost. Try again.', 'error')
    rows['deno'].offer('Try again')
    setup.fit()
    _settle()
    _setup_done(window)
    return setup


def setup_all_found(window, temp):
    _reset(window)
    setup = _setup(window, {})
    setup.begin(False)
    setup.show()
    _settle()
    _setup_done(window)
    return setup


def tool_error(window, temp):
    from app.window import ToolError
    details = ('Traceback (most recent call last):\n  File "tools/converter/ui.py", line 41, in __init__\n'
               '    self.presets = load_presets()\n  File "tools/converter/presets.py", line 12, in load_presets\n'
               '    return json.loads(text)\njson.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)')
    page = ToolError('Convert', details)
    page.resize(1000, 560)
    _hidden(page).show()
    window._tool_error = page
    return page


def title_bar(window, temp):
    """The top strip with the close button under the mouse (Windows draws its own window buttons)."""
    _reset(window)
    window.show_tool('library')
    bar = window.title_bar
    close = bar.buttons.get('close')
    if close is not None:
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QEnterEvent
        from PySide6.QtWidgets import QApplication
        from core import theme
        QApplication.sendEvent(close, QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))   # its light sign
        # a hidden window has no mouse: the hover colour of the style sheet is copied onto the button for the picture
        close.setStyleSheet(f"background: {theme.PALETTE['caption_close']};")
    _settle(300)
    shot = window.grab(window.rect().adjusted(window.width() - 420, 0, 0, -(window.height() - 90)))
    if close is not None:
        close.setStyleSheet('')
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        QApplication.sendEvent(close, QEvent(QEvent.Type.Leave))

    class Shot:
        def grab(self):
            return shot
    return Shot()


def lost_song(window, temp):
    """What is said when the app was stopped while replacing a song (app/lostsongs.py)."""
    from app import lostsongs
    from core.details import DetailsDialog
    _reset(window)
    lost = [{'path': r'C:\Music\Khruangbin\Maria También.mp3', 'new_version': r'C:\Music\Khruangbin\.multitool-8316e076.mp3',
             'backup': None}]
    real, DetailsDialog.open = DetailsDialog.open, lambda dialog: _hidden(dialog).show()
    try:
        return lostsongs.show(window, lost)
    finally:
        DetailsDialog.open = real


def shortcuts(window, temp):
    """The list of keyboard shortcuts (F1, v.8.10.0), built hidden and photographed."""
    from app import keys_window
    window._shortcuts = _hidden(keys_window.ShortcutsDialog(window, keys_window.groups(window)))
    window._shortcuts.show()
    return window._shortcuts


SCENES = {
    'app-settings-top': settings_top,
    'app-settings-general': settings_general,
    'app-settings-look': settings_look,
    'app-settings-player': settings_player,
    'app-settings-files': settings_files,
    'app-settings-computer': settings_computer,
    'app-settings-right-click': settings_right_click,
    'app-settings-search': settings_search,
    'app-settings-search-none': settings_search_none,
    'app-settings-folded': settings_folded,
    'app-settings-missing': settings_missing,
    'app-settings-start': settings_start,
    'app-settings-advanced': settings_advanced,
    'app-update-running': update_running,
    'app-restart-question': restart_question,
    'app-restart-strip': restart_strip,
    'app-drawer-jobs': drawer_jobs,
    'app-drawer-log': drawer_log,
    'app-bar-busy': bar_busy,
    'app-bar-states': bar_states,
    'app-popup': popup,
    'app-popup-error': popup_error,
    'app-setup-language': setup_language,
    'app-setup-options': setup_options,
    'app-open-audio': open_audio,
    'app-move-offer': move_offer,
    'app-setup-move': setup_move,
    'app-side-menu': side_menu,
    'app-setup-look': setup_look,
    'app-setup-layout': setup_layout,
    'app-settings-skins': settings_skins,
    'app-setup-programs': setup_programs,
    'app-setup-installing': setup_installing,
    'app-setup-all-found': setup_all_found,
    'app-tool-error': tool_error,
    'app-title-bar': title_bar,
    'app-lost-song': lost_song,
    'app-settings-programs': settings_programs,
    'app-shortcuts': shortcuts,
}
