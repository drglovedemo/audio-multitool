"""settings.json is held by another program for a moment (a virus scanner, a backup), v.8.10.0: no error, nothing lost, and
the app still closes."""
import json
import os
import threading
import time

import pytest

from core import settings
from core.settings import Settings


@pytest.fixture
def busy(monkeypatch):
    """While ``busy.on`` is true, Windows refuses to replace the settings file."""
    real = os.replace

    class Busy:
        on, tries = True, 0
    state = Busy()

    def replace(source, target):
        if state.on and str(target).endswith('settings.json'):
            state.tries += 1
            raise PermissionError(13, 'Access is denied', str(target))
        return real(source, target)
    monkeypatch.setattr(settings.os, 'replace', replace)
    monkeypatch.setattr(settings, 'RETRY_STEP_S', 0.02)
    return state


def saved(path):
    return json.loads(path.read_text('utf-8'))


def wait_until(condition, seconds=5):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        time.sleep(0.01)
    assert condition()


def test_a_busy_file_is_no_error_and_is_saved_a_moment_later(tmp_path, busy):
    store, heard, failures = Settings(tmp_path / 'settings.json'), [], []
    store.on_change(heard.append)
    store.save_failed = failures.append
    begun = time.monotonic()
    store.set('status_bar', False)                      # used to raise, and the switch did nothing
    store.update_section('player', volume=40)
    assert time.monotonic() - begun < 1                 # the window waits for it
    assert heard == ['status_bar', 'player'] and store.get('status_bar') is False
    busy.on = False
    wait_until(lambda: (tmp_path / 'settings.json').exists() and store._retry is None)
    assert saved(store.path)['status_bar'] is False and saved(store.path)['player'] == {'volume': 40}
    assert failures == []


def test_it_is_said_once_when_saving_keeps_failing(tmp_path, busy, monkeypatch):
    monkeypatch.setattr(settings, 'RETRY_S', 0.1)
    store, failures = Settings(tmp_path / 'settings.json'), []
    store.save_failed = failures.append
    store.set('skin', 'mono')
    wait_until(lambda: failures and store._retry is None)
    store.set('skin', 'jukebox')
    wait_until(lambda: store._retry is None)
    assert len(failures) == 1 and isinstance(failures[0], PermissionError)
    busy.on = False
    store.set('parallel_files', 2)                      # the next change saves everything
    assert saved(store.path)['skin'] == 'jukebox' and saved(store.path)['parallel_files'] == 2
    busy.on = True
    store.set('parallel_files', 3)                      # a new problem is said again
    wait_until(lambda: len(failures) == 2)


def test_closing_saves_what_could_not_be_saved_yet(tmp_path, busy, monkeypatch):
    monkeypatch.setattr(settings, 'RETRY_S', 0.0)
    store = Settings(tmp_path / 'settings.json')
    store.save_failed = lambda error: None
    store.set('skin', 'mono')
    wait_until(lambda: store._retry is None)
    assert store.flush(0.05) is False
    threading.Timer(0.1, lambda: setattr(busy, 'on', False)).start()
    assert store.flush(5) is True and saved(store.path)['skin'] == 'mono'
    tries = busy.tries
    assert store.flush(5) is True and busy.tries == tries       # nothing waiting: nothing written


@pytest.mark.gui
def test_the_app_ends_even_when_a_page_fails_while_closing(qtbot, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from app import tray
    from app.window import MainWindow
    monkeypatch.setattr(tray, 'available', lambda: True)
    window = MainWindow()
    qtbot.addWidget(window)
    window.settings.set(tray.SETTING, True)
    quits, lines, player = [], [], window.tool_widget('player')
    window.sink.line.connect(lines.append)
    monkeypatch.setattr(QApplication, 'quit', lambda *_: quits.append(1))
    with monkeypatch.context() as patch:
        def fails():
            raise PermissionError(13, 'Access is denied')
        patch.setattr(player, 'shutdown', fails)
        window.show()
        window.hide()
        assert window.quit_app() is True
    assert quits == [1] and window.tray is None
    assert any('A step of closing the app failed' in line for line in lines)


@pytest.mark.gui
def test_the_window_says_that_settings_are_not_saved(qtbot, busy, monkeypatch):
    from app import texts
    from app.window import MainWindow
    monkeypatch.setattr(settings, 'RETRY_S', 0.0)
    window = MainWindow()
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: not window.jobs.active(), timeout=5000)
    window.settings.set('status_bar', True)
    qtbot.waitUntil(lambda: window.bottom_bar._message == texts.SETTINGS_NOT_SAVED, timeout=5000)
    busy.on = False
