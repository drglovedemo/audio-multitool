"""Window shell, background jobs and tool isolation (hidden windows; no mouse or keyboard)."""
import time

import pytest

from app import registry
from app.window import MainWindow, ToolError
from core.errors import MultitoolError
from core.jobs import CANCELLED, DONE, FAILED, JobManager

pytestmark = pytest.mark.gui


def test_job_runs_and_reports(qtbot):
    manager = JobManager()

    def work(job):
        for i in range(5):
            job.report(i * 20, f'step {i}')
        return 'result'

    job = manager.submit('test', 'tests', work, start=False)
    with qtbot.waitSignal(job.finished, timeout=5000) as blocker:
        job.start()     # listen first: a quick job could otherwise finish before the wait begins
    assert blocker.args == ['result'] and job.state == DONE and job.progress == 100


def test_finished_jobs_have_no_cancel_in_activity_even_after_the_list_is_laid_out(qtbot):
    """v.8.1.0: Activity's list showed every row widget again whenever it laid out its rows, so a finished job's
    Cancel came back as soon as Activity was opened."""
    import threading
    from app.activity import ActivityDrawer, LogView
    manager = JobManager()
    drawer = ActivityDrawer(manager, LogView())
    qtbot.addWidget(drawer)
    release = threading.Event()
    quick = manager.submit('Quick job', 'tests', lambda job: True, start=False, ask_before_close=False)
    slow = manager.submit('Slow job', 'tests', lambda job: release.wait(10), start=False, ask_before_close=False)
    with qtbot.waitSignal(quick.finished, timeout=5000):
        quick.start()
    slow.start()
    drawer.resize(800, 300)
    drawer.show()
    qtbot.waitExposed(drawer)
    qtbot.wait(50)                              # the list lays its rows out
    assert quick.state == DONE and drawer.panel.cancel_button(quick).isHidden()
    assert drawer.panel.cancel_button(slow).isVisible()
    with qtbot.waitSignal(slow.finished, timeout=5000):
        release.set()
    drawer.resize(820, 320)                     # laid out again
    qtbot.wait(50)
    assert drawer.panel.cancel_button(slow).isHidden()


def test_job_failure_and_cancel(qtbot):
    manager = JobManager()

    def fails(job):
        raise MultitoolError('nope')

    job = manager.submit('fail', 'tests', fails)
    qtbot.waitUntil(lambda: job.state == FAILED, timeout=5000)
    assert job.error == 'nope'

    def slow(job):
        while True:
            job.token.check()
            time.sleep(0.01)

    job = manager.submit('slow', 'tests', slow)
    qtbot.waitUntil(lambda: job.state == 'Running', timeout=5000)
    job.cancel()
    qtbot.waitUntil(lambda: job.state == CANCELLED, timeout=5000)


def test_window_loads_tools_and_settings(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]
    assert titles[-1] == 'Settings'
    assert not [i for i in range(window.tabs.count()) if isinstance(window.tabs.widget(i), ToolError)], titles


def test_broken_tool_does_not_break_others(qtbot, monkeypatch):
    real = registry.discover

    def with_broken():
        return real() + [registry.LoadedTool('broken', None, 'Traceback: boom')]

    monkeypatch.setattr(registry, 'discover', with_broken)
    window = MainWindow()
    qtbot.addWidget(window)
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]
    assert 'broken' in titles and 'Settings' in titles
    broken = window.tabs.widget(titles.index('broken'))
    assert isinstance(broken, ToolError)
    assert not window.tabs.buttons[titles.index('broken')].icon().isNull()     # the warning sign beside its name


def test_player_load_failure_leaves_sidebar_navigation_working(qtbot, monkeypatch):
    original = registry.widget_class

    def load(spec):
        if spec.id == 'player':
            raise ImportError('Player unavailable')
        return original(spec)

    monkeypatch.setattr(registry, 'widget_class', load)
    window = MainWindow()
    qtbot.addWidget(window)
    assert isinstance(window.tool_widgets['player'], ToolError)
    assert window.player_panel is None
    window.show_tool('settings')
    assert window.stack.currentWidget() is window.settings_page


def test_speed_settings(qtbot, isolated_settings):
    from app.settings_page import SettingsPage
    from core import parallel
    window = MainWindow()
    qtbot.addWidget(window)
    page = window.findChild(SettingsPage)
    assert page.parallel_files.value() == 0
    assert page.parallel_files.text() == f'Automatic ({parallel.auto_files()})'
    page.parallel_files.setValue(5)
    page.parallel_downloads.setValue(2)
    assert isolated_settings.get('parallel_files') == 5 and parallel.file_workers() == 5
    assert parallel.download_workers() == 2


def test_warm_up_readies_every_tool_once_and_a_failing_one_is_only_logged(qtbot, monkeypatch):
    """V6.05 (docs/performance-audit.md P2): app.main calls MainWindow.warm_up; tools that have warm_up() get ready early."""
    win = MainWindow()
    qtbot.addWidget(win)
    calls, lines = [], []

    class Ready:
        def warm_up(self):
            calls.append('ready')

    class Broken:
        def warm_up(self):
            raise RuntimeError('no sound card')

    monkeypatch.setattr(win, 'tool_widgets', {'broken': Broken(), 'ready': Ready(), 'plain': object()})
    monkeypatch.setattr(win.sink, 'write', lines.append)
    win.warm_up()
    win.warm_up()                                       # the timer, the first song and the command line may all ask
    assert calls == ['ready']
    assert len(lines) == 1 and 'broken could not get ready early' in lines[0] and 'no sound card' in lines[0]


def test_no_part_of_the_window_is_shown_as_a_window_of_its_own_while_it_is_built(qtbot):
    """V6.15: showing a widget before it is put into the page makes it a separate window for a moment (the Settings
    page's "Open audio files" group did, costing ~30 ms of every start on a Mac; on Windows its Remove button too)."""
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QApplication, QWidget

    stray = []

    class Spy(QObject):
        def eventFilter(self, watched, event):
            if (event.type() == QEvent.Type.Show and isinstance(watched, QWidget) and watched.isWindow()
                    and watched.windowType().name not in ('ToolTip', 'Popup')):
                stray.append(f'{type(watched).__name__} {watched.objectName()!r}')
            return False

    spy = Spy()
    QApplication.instance().installEventFilter(spy)
    try:
        win = MainWindow()
        qtbot.addWidget(win)
    finally:
        QApplication.instance().removeEventFilter(spy)
    assert stray == []
