"""Safe "Show in Finder/Explorer" and the shared Details window (UX-05 and UX-09 of the V3.85 UI audit).

Nothing here opens a real Finder or Explorer window: the launch is replaced by a list that records the command.
Message boxes and Details windows do not wait (``open``), so a hidden window never hangs a test.
"""
import subprocess
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem, QTreeWidgetItem

from app.window import MainWindow
from core import details, jobs, system, widgets
from core.errors import MultitoolError, ToolMissing

pytestmark = pytest.mark.gui


@pytest.fixture
def launched(monkeypatch):
    calls = []
    monkeypatch.setattr(system, 'IS_MAC', True)
    monkeypatch.setattr(subprocess, 'Popen', lambda args, *a, **k: calls.append(args))
    return calls


def open_boxes(kind=QMessageBox):
    return [w for w in QApplication.topLevelWidgets() if isinstance(w, kind) and w.isVisible()]


def close_all(kind):
    for box in open_boxes(kind):
        box.close()


def everything_in(folder: Path) -> set:
    return {p.relative_to(folder) for p in folder.rglob('*')}


# ---------- UX-05: showing a file never creates anything ----------

def test_a_missing_file_is_explained_and_nothing_is_created(qtbot, tmp_path, launched):
    folder = tmp_path / 'Converted'
    folder.mkdir()
    before = everything_in(tmp_path)
    assert widgets.show_file(folder / 'song.mp3') is False
    assert everything_in(tmp_path) == before and launched == []      # no "song.mp3" folder, no Finder
    [box] = open_boxes()
    assert '“song.mp3” was moved or deleted' in box.text() and str(folder) in box.text()
    containing = next(b for b in box.buttons() if b.text() == 'Open containing folder')
    containing.click()
    assert launched == [['open', str(folder)]]                         # the folder it was in, which exists
    assert everything_in(tmp_path) == before


def test_no_open_containing_folder_when_that_folder_is_gone_too(qtbot, tmp_path, launched):
    gone = tmp_path / 'Gone' / 'song.mp3'
    widgets.show_file(gone)
    [box] = open_boxes()
    assert 'gone too' in box.text()
    assert [b.text() for b in box.buttons() if b.text() == 'Open containing folder'] == []
    box.close()
    assert not (tmp_path / 'Gone').exists() and launched == []


def test_opening_a_missing_folder_does_not_make_it(qtbot, tmp_path, launched):
    assert widgets.open_folder(tmp_path / 'Albums') is False
    [box] = open_boxes()
    assert 'The folder “Albums” was moved or deleted' in box.text()
    box.close()
    assert not (tmp_path / 'Albums').exists() and launched == []


def test_an_existing_file_and_folder_are_shown_as_before(qtbot, tmp_path, launched):
    song = tmp_path / 'song.mp3'
    song.write_bytes(b'x')
    assert widgets.show_file(song) and widgets.open_folder(tmp_path)
    assert launched == [['open', '-R', str(song)], ['open', str(tmp_path)]] and open_boxes() == []


def test_settings_created_files_list_with_a_deleted_file(qtbot, isolated_settings, launched, guard, fixture_dir):
    """The exact case from the audit: a file in "Files created by the app" that was deleted since."""
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.safety import current_guard
    from core.toolkit import Context
    import shutil

    folder = guard.folder('Converted')
    with guard.workspace('Converted') as work:
        temp = work / 'tone.mp3'
        shutil.copyfile(fixture_dir / 'tone.mp3', temp)
        published = guard.finalize(temp, folder, 'tone.mp3', source='test', kind='convert')
    published.unlink()                                  # moved or deleted outside the app
    page = SettingsPage(Context(isolated_settings, jobs.JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    page.created_row.set_open(True)                     # fills the list
    before = everything_in(guard.root)
    page.reveal(page.table.model().index(0, 2))
    assert everything_in(guard.root) == before and not published.exists()
    [box] = open_boxes()
    assert '“tone.mp3” was moved or deleted' in box.text()
    box.close()


# ---------- UX-09: the Details window ----------

def test_details_window_shows_everything_selectable_and_copies_it(qtbot):
    long_error = 'Could not copy the browser’s sign-in data. ' * 8
    dialog = details.show_details(None, 'Download details', 'song: Failed', long_error)
    qtbot.addWidget(dialog)
    assert dialog.isVisible() and dialog.windowTitle() == 'Download details'
    assert dialog.body.toPlainText() == long_error and dialog.body.isReadOnly()
    assert dialog.body.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByKeyboard
    assert dialog.body.accessibleName() == 'Details' and dialog.focusWidget() is dialog.body
    dialog.copy_button.click()
    assert QGuiApplication.clipboard().text() == f'song: Failed\n\n{long_error.strip()}'
    assert dialog.copy_button.text() == 'Copied'
    qtbot.keyClick(dialog.body, Qt.Key.Key_Escape)                  # Esc closes, like any window
    assert not dialog.isVisible()


def test_details_window_fix_button_closes_it_and_runs_the_fix(qtbot):
    ran = []
    dialog = details.show_details(None, 'Job details', 'Failed', 'ffmpeg was not found.',
                                  action=('Open Settings', lambda: ran.append(True)))
    qtbot.addWidget(dialog)
    assert dialog.action_button.text() == 'Open Settings'
    dialog.action_button.click()
    assert ran == [True] and not dialog.isVisible()


def test_row_text_uses_the_full_message_from_the_tooltip(qtbot):
    item = QTreeWidgetItem(['song.flac', '', 'Failed: ffmpeg…'])
    item.setToolTip(0, '/music/song.flac')
    item.setToolTip(2, 'Failed: ffmpeg said: Invalid data found when processing input')
    assert details.tree_item_text(item, ['Source file', 'Audio stream', 'Status / output']) == (
        'Source file: /music/song.flac\nStatus / output: Failed: ffmpeg said: Invalid data found when processing input')
    table = QTableWidget(1, 3)
    qtbot.addWidget(table)
    table.setHorizontalHeaderLabels(['Title', 'Status', ''])
    status = QTableWidgetItem('Failed')
    status.setToolTip('Private video\nMembers-only')
    for column, cell in enumerate((QTableWidgetItem('Song'), status, QTableWidgetItem('hidden'))):
        table.setItem(0, column, cell)
    assert details.table_row_text(table, 0) == 'Title: Song\nStatus:\nPrivate video\nMembers-only'


def test_a_job_keeps_its_log_lines_and_why_it_failed(qtbot):
    def work(job):
        job.log('Checking ffmpeg')
        raise ToolMissing('ffmpeg was not found. Install it, or set its path in Settings → Programs.')

    job = jobs.Job('Convert 2 file(s)', 'Convert', work)
    job._run()
    assert job.state == jobs.FAILED and isinstance(job.problem, ToolMissing)
    summary, text = details.job_text(job)
    assert summary == 'Convert 2 file(s): Failed'
    assert text.startswith('ffmpeg was not found.') and 'Checking ffmpeg' in text
    assert job.lines()[0] == 'Checking ffmpeg'


def test_a_job_keeps_only_its_last_lines(qtbot):
    job = jobs.Job('Many lines', 'Test', lambda job: None)
    for number in range(jobs.KEPT_LINES + 10):
        job.log(f'line {number}')
    assert len(job.lines()) == jobs.KEPT_LINES and job.lines()[-1] == f'line {jobs.KEPT_LINES + 9}'


# ---------- Activity and Settings in the real window ----------

@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    win.activateWindow()
    qtbot.waitExposed(win)
    yield win
    close_all(details.DetailsDialog)


def failed_job(window, error):
    def work(job):
        job.log('first step')
        raise error
    job = window.jobs.submit('Check programs', 'Convert', work, start=False, ask_before_close=False)
    job._run()
    window.drawer.panel.update_job(job)
    return job


def test_activity_shows_a_failed_job_in_full_with_enter_and_the_details_key(qtbot, window):
    long = 'The output folder is on a drive that is full. ' * 6
    job = failed_job(window, MultitoolError(long))
    panel = window.drawer.panel
    window.toggle_drawer()
    panel.tree.setCurrentItem(panel.items[job])
    panel.tree.setFocus()
    qtbot.keyClick(panel.tree, Qt.Key.Key_Return)
    [dialog] = open_boxes(details.DetailsDialog)
    assert dialog.summary.text() == 'Check programs: Failed'
    assert long.strip() in dialog.body.toPlainText() and 'first step' in dialog.body.toPlainText()
    assert dialog.action_button is None                     # nothing in Settings fixes a full drive
    dialog.close()
    panel.tree.setFocus()
    qtbot.keyClick(panel.tree, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyRelease(window, Qt.Key.Key_Control)
    assert len(open_boxes(details.DetailsDialog)) == 1


def test_a_missing_program_offers_open_settings(qtbot, window):
    job = failed_job(window, ToolMissing('ffmpeg was not found.'))
    dialog = window.drawer.panel.show_details(window.drawer.panel.items[job])
    assert dialog.action_button.text() == 'Open Settings'
    dialog.action_button.click()
    assert window.stack.currentWidget() is window.settings_page


def test_failed_tests_in_settings_have_a_details_button_instead_of_pointing_at_the_log(qtbot, window):
    page = window.settings_page
    job = failed_job(window, MultitoolError('2 tests failed: test_a, test_b'))
    page.tests_finished(job, None)
    assert '2 tests failed' in page.test_result.text() and 'Activity' not in page.test_result.text()
    assert page.test_result.property('role') == 'error' and page.test_result.icon_key() == 'error'   # sign + words
    assert not page.test_details.isHidden()
    dialog = page.show_test_details()
    assert '2 tests failed: test_a, test_b' in dialog.body.toPlainText()
    assert 'first step' in dialog.body.toPlainText()
    dialog.close()
    passed = window.jobs.submit('Test: All tools', 'settings', lambda job: None, start=False, ask_before_close=False)
    page.tests_finished(passed, type('Outcome', (), {'summary': '5 passed'})())
    assert page.test_details.isHidden()
