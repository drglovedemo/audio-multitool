"""The log on disk (v.8.10.0, core/applog.py) and the Log tab's times and buttons."""
import re
import sys
import threading
import time

import pytest

from app import texts
from core import applog
from core.applog import AppLog


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(applog.faulthandler, 'enable', lambda file: None)       # pytest's own stays in place
    monkeypatch.setattr(applog.faulthandler, 'disable', lambda: None)
    monkeypatch.setattr(applog, 'GATHER_S', 0.01)
    made = AppLog(tmp_path / 'settings')
    made.start()
    yield made
    made.stop()


def test_lines_are_kept_with_date_and_time_across_runs(log, tmp_path):
    log.write('first')
    log.write('two\nlines: ñ')
    log.stop()
    again = AppLog(tmp_path / 'settings')
    again.start()
    again.write('next day')
    again.stop()
    text = (tmp_path / 'settings' / applog.LOG).read_text('utf-8')
    assert re.fullmatch(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)  first\n\d.{18}  two\nlines: ñ\n\d.{18}  next day\n', text)


def test_two_files_of_limited_size(log, monkeypatch):
    monkeypatch.setattr(applog, 'MAX_BYTES', 300)
    for number in range(40):
        log.write(f'line {number:02d} ' + 'x' * 20)
        log.flush()
    new, old = log.path, log.path.with_name(applog.OLD)
    assert new.stat().st_size <= 300 and old.stat().st_size <= 300
    assert 'line 39' in new.read_text('utf-8')
    assert sorted(p.name for p in new.parent.glob('*.log')) == [applog.LOG, applog.OLD, applog.CRASH]


def test_a_locked_file_holds_nobody_up_and_loses_nothing(log, monkeypatch):
    real, blocked = AppLog._append, [True]
    monkeypatch.setattr(AppLog, '_append', lambda self, lines: False if blocked[0] else real(self, lines))
    begun = time.monotonic()
    for number in range(200):
        log.write(f'line {number}')
    assert time.monotonic() - begun < 1
    assert log.flush(0.05) is False
    blocked[0] = False
    assert log.flush(5)
    lines = log.path.read_text('utf-8').splitlines()
    assert [line.split('  ')[1] for line in lines] == [f'line {n}' for n in range(200)]


def test_what_a_crash_left_is_in_the_log_of_the_next_start(tmp_path, monkeypatch):
    monkeypatch.setattr(applog.faulthandler, 'enable', lambda file: None)
    monkeypatch.setattr(applog.faulthandler, 'disable', lambda: None)
    (tmp_path / applog.CRASH).write_text('Fatal Python error: Segmentation fault', 'utf-8')
    log = AppLog(tmp_path)
    log.start()
    log.stop()
    text = log.path.read_text('utf-8')
    assert applog.CRASH_NOTE in text and 'Segmentation fault' in text
    assert (tmp_path / applog.CRASH).read_bytes() == b''


def test_nothing_is_written_until_the_app_starts_it(isolated_settings):
    applog.write('from a test')
    assert applog.file() is None and not list(isolated_settings.path.parent.glob('*.log'))


@pytest.mark.gui
def test_the_window_and_jobs_write_to_it_and_background_errors_too(qtbot, log, monkeypatch):
    from app.window import MainWindow, install_excepthook
    monkeypatch.setattr(applog, '_current', log)
    monkeypatch.setattr(sys, 'excepthook', sys.excepthook)
    monkeypatch.setattr(threading, 'excepthook', threading.excepthook)
    window = MainWindow()
    qtbot.addWidget(window)
    install_excepthook(window)
    window.jobs.submit('Read', 'Library', lambda job: job.log('one song'), ask_before_close=False).thread.join(5)

    def broken():
        raise ValueError('nobody saw this before')
    thread = threading.Thread(target=broken, name='reader')
    thread.start()
    thread.join(5)
    assert log.flush(5)
    text = log.path.read_text('utf-8')
    assert '[Read] one song' in text and 'background (reader)' in text and 'nobody saw this before' in text
    late = window.jobs.submit('Late', 'Library', lambda job: None, start=False, ask_before_close=False)
    window.jobs.stop(1)
    late.log('said while closing')
    assert log.flush(5) and '[Late] said while closing' in log.path.read_text('utf-8')


@pytest.mark.gui
def test_the_log_tab_has_times_and_its_two_buttons(qtbot, log, monkeypatch):
    from app import activity
    from app.activity import ActivityDrawer, LogView
    from core.jobs import JobManager
    drawer = ActivityDrawer(JobManager(), LogView())
    qtbot.addWidget(drawer)
    drawer.show()
    assert drawer.copy_log.isHidden() and drawer.open_log.isHidden()
    drawer.tabs.setCurrentWidget(drawer.log_view)
    assert drawer.copy_log.isVisible() and drawer.open_log.isVisible()
    drawer.log_view.append_line('hello')
    copied = []
    monkeypatch.setattr(activity.QGuiApplication, 'clipboard',
                        lambda: type('Clip', (), {'setText': lambda self, text: copied.append(text)})())
    drawer.copy_log.click()
    assert re.fullmatch(r'\d\d:\d\d:\d\d  hello', copied[0]) and drawer.copy_log.text() == texts.LOG_COPIED

    opened = []
    monkeypatch.setattr(activity.QDesktopServices, 'openUrl', lambda url: opened.append(url.toLocalFile()) or True)
    drawer.open_log.click()
    assert opened == [] and texts.LOG_NO_FILE in drawer.log_view.toPlainText()
    monkeypatch.setattr(applog, '_current', log)
    log.write('x')
    drawer.open_log.click()
    assert [path.rsplit('/', 1)[-1] for path in opened] == [applog.LOG]
    drawer.tabs.setCurrentWidget(drawer.panel)
    assert drawer.copy_log.isHidden()
