"""The setup's options step and the Start menu's switch (v.8.18.0). conftest.py gives every test its own Start menu folder and
registry."""
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QToolTip

from app import autostart, launch, rightclick, startmenu, texts
from app.setup import texts as setup_texts
from core import system
from core.settings import ASK_ORIGINALS, SAVE_TO_ORIGINALS

pytestmark = [pytest.mark.gui, pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')]


@pytest.fixture
def packaged(monkeypatch):
    """As the packaged app: one program, no script."""
    monkeypatch.setattr(launch, 'program', lambda: (Path(sys.executable), None))


@pytest.fixture
def page(qtbot, isolated_settings, packaged):
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    made = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(made)
    return made


def options(page):
    setup = page.open_setup()
    setup.language_continue.click()
    setup.look_continue.click()
    setup.layout_step.continue_button.click()
    return setup, setup.options_step


def test_the_shortcut_is_made_read_and_taken_out(qtbot, packaged, fake_start_menu, monkeypatch):
    assert startmenu.state() == 'off'
    startmenu.turn_off()                                    # nothing there: nothing to do
    startmenu.turn_on()
    assert startmenu.state() == 'on' and [p.name for p in fake_start_menu.iterdir()] == ['Audio Multitool.lnk']
    here = Path(sys.executable)
    monkeypatch.setattr(launch, 'program', lambda: (here.with_name('elsewhere.exe'), None))
    assert startmenu.state() == 'moved'
    monkeypatch.setattr(launch, 'program', lambda: (here, None))
    startmenu.turn_on()                                     # again: the old one is replaced
    assert startmenu.state() == 'on'
    startmenu.turn_off()
    assert startmenu.state() == 'off' and not list(fake_start_menu.iterdir())


def test_from_source_the_shortcut_starts_run_pyw(qtbot, fake_start_menu):
    startmenu.turn_on()
    assert startmenu.state() == 'on'
    assert 'run.pyw'.encode('utf-16-le') in (fake_start_menu / startmenu.NAME).read_bytes()


def test_the_first_time_only_the_start_menu_starts_on_and_continue_does_it(page):
    setup, step = options(page)
    assert setup.windowTitle() == setup_texts.OPTIONS_TITLE and step.continue_button.isDefault()
    on = [switch.accessibleName() for switch in step.switches if switch.isChecked()]
    assert on == [texts.START_MENU, texts.REOPEN_LIST]
    assert startmenu.state() == 'off'                       # nothing changes before Continue
    step.right_click.click()
    step.close_to_tray.setChecked(True)
    assert rightclick.state() == 'off'
    step.continue_button.click()
    assert setup.options_step is None and setup.programs_step.isVisible()
    assert startmenu.state() == 'on' and page.start_menu.isChecked()
    assert rightclick.state() != 'off' and page.right_click.isChecked() and page.close_to_tray.isChecked()
    assert autostart.state() == 'off'


def test_closing_the_step_changes_nothing_and_a_no_is_remembered(page):
    setup, step = options(page)
    setup.close()
    assert startmenu.state() == 'off'
    setup, step = options(page)
    assert step.start_menu.isChecked()                      # not answered yet
    step.start_menu.setChecked(False)
    step.continue_button.click()
    setup, step = options(page)
    assert not step.start_menu.isChecked() and startmenu.state() == 'off'


def test_what_fails_is_said_once_and_does_not_hold_the_setup(page, monkeypatch):
    def fail():
        raise OSError('no room')
    monkeypatch.setattr(startmenu, 'turn_on', fail)
    setup, step = options(page)
    step.continue_button.click()
    said = [problem.text() for _, problem in step.switches.values() if problem.isVisible()]
    assert setup.options_step is step and said == [texts.START_MENU_FAILED.format(error='no room')]
    step.continue_button.click()
    assert setup.programs_step.isVisible()


def test_open_audio_files_is_a_switch_and_windows_page_waits_for_the_end(qtbot, page, monkeypatch):
    from app import fileassoc
    chosen = []
    monkeypatch.setattr(page, 'choose_in_windows', lambda: chosen.append(fileassoc.windows_state()))
    monkeypatch.setattr(fileassoc, 'windows_paths', lambda: (*fileassoc.launch.program(), 'app.ico'))
    page.window().show()
    setup, step = options(page)
    assert not step.open_with.isChecked()
    step.open_with.setChecked(True)
    assert fileassoc.windows_state() == 'off'               # nothing before Continue
    step.continue_button.click()
    qtbot.waitUntil(lambda: fileassoc.windows_state() == 'on' and page.open_with_setup.isEnabled(), timeout=5000)
    qtbot.wait(250)
    assert setup.programs_step.isVisible() and chosen == []
    setup.close()
    qtbot.waitUntil(lambda: chosen == ['on'], timeout=5000)
    setup, step = options(page)
    assert step.open_with.isChecked()
    step.continue_button.click()                            # as it was: nothing is asked again
    setup.close()
    qtbot.wait(250)
    assert chosen == ['on']
    setup, step = options(page)
    step.open_with.setChecked(False)
    step.continue_button.click()
    assert fileassoc.windows_state() == 'off'


def test_settings_repairs_a_shortcut_to_another_place(page, monkeypatch):
    page.start_menu.setChecked(True)
    here = launch.program()[0]
    monkeypatch.setattr(launch, 'program', lambda: (here.with_name('python.exe' if here.name != 'python.exe' else 'pythonw.exe'), None))
    page.start_menu.blockSignals(True)
    page._show_start_menu_state()
    page.start_menu.blockSignals(False)
    assert not page.start_menu.isChecked() and page.start_menu_note.text() == texts.START_MENU_MOVED
    page.start_menu.setChecked(True)
    assert startmenu.state() == 'on' and page.start_menu_note.text() == ''


def test_saving_into_the_originals_can_be_chosen_in_setup_and_follows_in_settings(page):
    _setup, step = options(page)
    assert not step.save_originals.isChecked()              # the safe way unless chosen
    step.save_originals.click()
    assert page.ctx.settings.get(SAVE_TO_ORIGINALS) is False                # not before Continue
    step.continue_button.click()
    assert page.ctx.settings.get(SAVE_TO_ORIGINALS) is True and page.save_originals.isChecked()
    assert page.ask_originals.isChecked()
    page.ctx.settings.set(ASK_ORIGINALS, False)             # "Don't ask again" in Library & Tags
    assert not page.ask_originals.isChecked()
    page.ask_originals.click()
    assert page.ctx.settings.get(ASK_ORIGINALS) is True


def test_the_visualizer_can_be_switched_in_setup_and_keeps_its_shape(page):
    player = lambda: page.ctx.settings.section('player')    # noqa: E731
    page.ctx.settings.update_section('player', visualizer_shape='wave')
    _setup, step = options(page)
    assert step.visualizer.isChecked()                      # on, as in the app
    step.where.click()
    assert QToolTip.text() == step.where.toolTip() and texts.LAYOUT_CHOICES['side'] in QToolTip.text()
    step.visualizer.click()
    assert page.visualizer.on()                             # not before Continue
    step.continue_button.click()
    assert player()['visualizer'] is False and page.visualizer.shape.currentData() == 'off'
    _setup, step = options(page)
    assert not step.visualizer.isChecked()
    step.visualizer.click()
    step.continue_button.click()
    assert player()['visualizer'] is True and page.visualizer.shape.currentData() == 'wave'
