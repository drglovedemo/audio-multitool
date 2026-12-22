"""Start with Windows (app/autostart.py, a fake registry from conftest.py) and the tray icon (app/tray.py) (V7.05)."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from app import autostart, texts, titlebar, tray
from app.settings_page import SettingsPage
from app.window import MainWindow


# ----- Start with Windows -----
def test_start_with_windows_on_off_and_moved(fake_run_registry):
    assert autostart.state() == 'off'
    autostart.turn_on()
    command = fake_run_registry.get(autostart.RUN_KEY, autostart.NAME)
    assert command.endswith('run.pyw" --background') and 'python' in command.lower()   # pythonw.exe on Windows
    assert autostart.state() == 'on'
    fake_run_registry.values[(autostart.RUN_KEY, autostart.NAME)] = r'"C:\old\pythonw.exe" "C:\old\run.pyw" --background'
    assert autostart.state() == 'moved'
    autostart.turn_off()
    assert autostart.state() == 'off' and not fake_run_registry.values


def test_command_quotes_paths_with_spaces():
    assert autostart.command(Path(r'C:\A B\pythonw.exe'), Path(r'C:\A B\run.pyw')) == \
        r'"C:\A B\pythonw.exe" "C:\A B\run.pyw" --background'


def test_settings_switch_changes_the_start_up_list(qtbot, fake_run_registry):
    window = MainWindow()
    qtbot.addWidget(window)
    page = window.findChild(SettingsPage)
    assert not page.start_with_windows.isChecked()
    page.start_with_windows.setChecked(True)
    assert autostart.state() == 'on'
    page.start_with_windows.setChecked(False)
    assert autostart.state() == 'off'


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='only Windows starts it this way')
def test_a_start_switched_off_in_task_manager_is_said_and_left_alone(qtbot, fake_run_registry):
    autostart.turn_on()
    where, off, on = (autostart.APPROVED_KEY, autostart.NAME), b'\x03' + bytes(11), b'\x02' + bytes(11)
    assert not autostart.switched_off_in_windows()              # Windows notes nothing until it was switched once
    fake_run_registry.values[where] = off
    window = MainWindow()
    qtbot.addWidget(window)
    page = window.findChild(SettingsPage)
    note = page.start_note
    assert page.start_with_windows.isChecked() and note.text() == texts.START_SWITCHED_OFF and not note.isHidden()
    page.start_with_windows.setChecked(False)
    assert note.isHidden()
    page.start_with_windows.setChecked(True)                    # still switched off in Windows, so still said
    assert note.text() == texts.START_SWITCHED_OFF and not note.isHidden()
    assert fake_run_registry.values[where] == off               # the user's choice in Windows is never changed
    fake_run_registry.values[where] = on                        # switched on again there
    window.show()
    window.tabs.setCurrentWidget(page)
    assert page.isVisible() and note.text() == '' and note.isHidden()


# ----- tray -----
def tray_window(qtbot, monkeypatch, close_to_tray=True):
    monkeypatch.setattr(tray, 'available', lambda: True)
    window = MainWindow()
    qtbot.addWidget(window)
    window.ctx.settings.set(tray.SETTING, close_to_tray)
    return window


def test_close_to_tray_setting_adds_and_removes_the_icon(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch)
    assert window.tray is not None
    assert not QApplication.instance().quitOnLastWindowClosed()
    assert window.hides_on_close(spontaneous=True)
    assert not window.hides_on_close(spontaneous=False)        # Cmd+Q, signing out: really close
    page = window.findChild(SettingsPage)
    page.close_to_tray.setChecked(True)
    page.close_to_tray.setChecked(False)
    assert window.tray is None
    assert QApplication.instance().quitOnLastWindowClosed()
    assert not window.hides_on_close(spontaneous=True)


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='Windows draws its own Close button')
@pytest.mark.parametrize('close_to_tray', [True, False])
def test_title_bar_close_button_respects_close_to_tray(qtbot, monkeypatch, close_to_tray):
    window = tray_window(qtbot, monkeypatch, close_to_tray)
    assert window.start_hidden()
    icon = window.tray
    monkeypatch.setattr(QApplication, 'quit', lambda *_: None)
    window.show()

    qtbot.mouseClick(window.title_bar.buttons['close'], Qt.MouseButton.LeftButton)

    assert not window.isVisible()
    assert window.tray is (icon if close_to_tray else None)
    if close_to_tray:
        window.quit_app()


def test_hidden_start_keeps_the_icon_but_the_close_button_follows_the_setting(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch, close_to_tray=False)
    assert window.tray is None
    assert window.start_hidden()
    assert window.tray is not None and not window.isVisible()
    assert not window.hides_on_close(spontaneous=True)
    window.tray.remove()
    window.tray = None


def test_hidden_start_without_a_tray_shows_the_window(qtbot, monkeypatch):
    monkeypatch.setattr(tray, 'available', lambda: False)
    window = MainWindow()
    qtbot.addWidget(window)
    assert not window.start_hidden() and window.tray is None


def test_quit_from_the_tray_closes_a_hidden_window_and_ends_the_app(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch)
    quits = []
    monkeypatch.setattr(QApplication, 'quit', lambda *_: quits.append(1))
    window.show()
    window.hide()
    window.quit_app()
    assert quits == [1]
    assert window.tray is None
    assert QApplication.instance().quitOnLastWindowClosed()


def test_the_tray_menu_opens_the_mini_player_and_its_button_brings_the_window_back(qtbot, monkeypatch):
    window = tray_window(qtbot, monkeypatch)
    window.show()
    window.hide()                                           # closed to the tray
    entries = {action.text(): action for action in window.tray.menu.actions()}
    entries['Mini player'].trigger()                        # (V7.55)
    player = window.tool_widgets['player']
    qtbot.waitExposed(player.mini)
    assert player.mini.isVisible() and not window.isVisible()
    player.mini.full_button.click()
    assert window.isVisible() and window.tabs.currentWidget() is player and not player.mini.isVisible()
    assert window.focusWidget() in (None, window)            # no button with a keyboard ring
    window.tray.remove()
    window.tray = None
