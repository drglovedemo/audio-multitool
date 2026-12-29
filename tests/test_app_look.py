"""The app's own screens in the "Hi-fi silver" look (v.8.5.0): status words with their sign, the problem look of rows,
the display strip's states, the title bar's window buttons, the error page of a tool that failed to load, and the
window's questions with Lucide icons. Looks only: the behaviour tests live beside each part.

Hidden or off-screen windows only; nothing waits for an answer.
"""
import pytest
from PySide6.QtCore import QEvent, QPointF
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPlainTextEdit

from app import parts, titlebar
from app.window import MainWindow, ToolError
from core import jobs, theme

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def test_status_words_get_a_sign_by_their_role_and_stay_plain_text(qtbot):
    status = parts.StatusLabel('Found', 'ok')
    qtbot.addWidget(status)
    assert status.text() == 'Found' and status.icon_key() == 'check' and status.contentsMargins().left() > 0
    from core.widgets import set_role
    for role, key in (('error', 'error'), ('warning', 'warning'), ('dim', None)):
        set_role(status, role)
        assert status.icon_key() == key
        assert (status.contentsMargins().left() > 0) == (key is not None)     # no empty room without a sign
    checking = parts.StatusLabel('Checking…', 'dim', idle=('dim', 'refresh'))
    qtbot.addWidget(checking)
    assert checking.icon_key() == 'refresh'


def test_a_missing_program_gets_the_problem_look_and_words_without_glyphs(qtbot, window):
    page = window.settings_page
    report = {'ffmpeg': (True, 'ffmpeg 7.1'), 'ffprobe': (True, 'ffprobe 7.1'), 'yt-dlp': (False, 'not found'),
              'deno': (False, '')}
    page.show_programs(page._check_number, report)
    assert page.program_rows['yt-dlp'].property('problem') is True
    assert not page.program_rows['ffmpeg'].property('problem')
    assert page.program_rows['deno'].property('problem') is True
    assert page.status['ffmpeg'].text() == 'ffmpeg 7.1' and page.status['ffmpeg'].icon_key() == 'check'
    assert page.status['yt-dlp'].icon_key() == 'error'
    assert not [t for t in (page.deno.text(), page.programs_summary.text()) if t[:1] in '✓✗']
    page.show_programs(page._check_number, {name: (True, '1.0') for name in report})
    assert not page.program_rows['yt-dlp'].property('problem')


def test_the_display_strip_shows_problems_with_a_sign_and_progress_with_its_number(qtbot, window):
    bar = window.bottom_bar
    assert bar.height() == 28 and not bar.button.icon().isNull()
    bar.show_message('Something broke', error=True)
    assert bar.sign.isVisibleTo(bar) and bar.text.property('role') == 'error'
    bar.show_message('Ready', announce=False)
    assert not bar.sign.isVisibleTo(bar)
    job = window.jobs.submit('Convert 3 files', 'converter', lambda job: None, start=False, ask_before_close=False)
    job.state, job.progress = jobs.RUNNING, 42
    job.changed.emit()
    assert bar.percent.isVisibleTo(bar) and bar.percent.text() == '42%'
    job.progress = None
    job.changed.emit()
    assert not bar.percent.isVisibleTo(bar)                  # busy without a number: only the moving bar
    job.state = jobs.DONE
    job.changed.emit()


def test_the_message_pop_up_shows_a_sign_instead_of_a_dot(qtbot, window):
    window.popup.show_message('Saved 3 files.')
    assert not window.popup.sign.pixmap().isNull()
    window.popup.close_now()


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='Windows draws its own window buttons')
def test_window_buttons_are_46_by_32_and_close_lights_its_sign_under_the_mouse(qtbot, window):
    assert titlebar.HEIGHT == 32
    assert all((b.width(), b.height()) == (46, 32) for b in window.title_bar.buttons.values())
    close = window.title_bar.buttons['close']
    dark = close.icon().pixmap(16, 16).toImage()
    QApplication.sendEvent(close, QEnterEvent(QPointF(4, 4), QPointF(4, 4), QPointF(4, 4)))
    assert close.icon().pixmap(16, 16).toImage() != dark
    QApplication.sendEvent(close, QEvent(QEvent.Type.Leave))
    assert close.icon().pixmap(16, 16).toImage() == dark


def test_a_tool_that_failed_to_load_shows_the_problem_block_and_its_details(qtbot):
    page = ToolError('Convert', 'Traceback: boom')
    qtbot.addWidget(page)
    assert page.findChild(parts.ProblemBlock) is not None
    details = page.findChild(QPlainTextEdit)
    assert details.objectName() == 'Details' and details.toPlainText() == 'Traceback: boom' and details.isReadOnly()


def test_setup_rows_with_a_missing_program_get_the_problem_look(qtbot, window, monkeypatch):
    from app.setup import runner
    from app.setup.window import SetupWindow
    monkeypatch.setattr(runner, 'missing_programs', lambda unit: ['deno'] if unit == 'deno' else [])
    monkeypatch.setattr(runner, 'can_install', lambda unit: True)
    setup = SetupWindow(window.settings_page.installs, None)
    qtbot.addWidget(setup)
    assert setup.rows['deno'].frame.property('problem') is True
    assert not setup.rows['ffmpeg'].frame.property('problem')
    assert setup.rows['ffmpeg'].status.icon_key() == 'check' and setup.rows['deno'].status.icon_key() == 'error'


def test_questions_use_a_lucide_sign_instead_of_the_systems(qtbot):
    box = QMessageBox(QMessageBox.Icon.Question, 'Title', 'Restart now?')
    qtbot.addWidget(box)
    parts.box_icon(box, 'refresh')
    assert box.icon() == QMessageBox.Icon.NoIcon and not box.iconPixmap().isNull()
    assert 'vfd_alert' in theme.PALETTE


def test_settings_and_the_player_agree_on_the_covers_place(qtbot, window):     # v.8.15.0
    window.show_tool('player')
    sizes, choice = window.tool_widgets['player'].cover_size, window.settings_page.cover_place
    assert choice.currentData() == sizes.wanted_place == 'centre'
    for place in ('right', 'left', 'centre'):
        choice.setCurrentIndex(choice.findData(place))
        assert sizes.wanted_place == place
    sizes.choose_place('right')                             # dragged there
    sizes.save()
    assert choice.currentData() == 'right'
