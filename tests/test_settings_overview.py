"""Settings opens with an overview and a search (app/settings_overview.py, v.8.29.0)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog

from app import texts
from app.window import MainWindow
from core import motion, settings
from core.system import IS_MAC, IS_WINDOWS

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.settings_page.check_programs = lambda: None          # no program is started
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    win.show_tool('settings')
    return win


@pytest.fixture
def view(window):
    return window.settings_page.overview


def seen(view):
    """The settings that can be seen now."""
    return [row.title.text() for section in view.sections.values() for group in section.groups for row in group.rows
            if row.isVisible()]


def test_it_opens_with_the_six_sections_and_how_things_stand(window, view):
    page = window.settings_page
    assert view.box.isVisible() and view.list.isVisible() and not view.back_line.isVisible() and seen(view) == []
    rows = {key: section.row for key, section in view.sections.items()}
    assert all(row.isVisible() and row.go.accessibleName() for row in rows.values())
    assert all(row.now.text() for key, row in rows.items() if key != 'advanced')           # (its programs are not looked up here)
    assert rows['look'].now.text() == 'Hi-fi silver · follows your computer · animations on'
    page.appearance.setCurrentIndex(page.appearance.findData('dark'))
    page.animations.click()
    assert rows['look'].now.text() == 'Hi-fi silver · always dark · animations off'                 # at once
    assert str(settings.current().get('output_root')) in rows['files'].now.text()
    assert 'copies' in rows['files'].now.text()
    page.save_originals.click()
    assert 'original' in rows['files'].now.text()


def test_a_missing_program_is_seen_in_the_overview(window, view):
    page, row = window.settings_page, view.sections['advanced'].row
    found = {name: (True, '1.0') for name in ('ffmpeg', 'ffprobe', 'yt-dlp')} | {'deno': (True, '')}
    page.show_programs(page._check_number, found)
    view.refresh()
    assert row.now.text() == 'All four found' and not row.property('problem')
    page.programs_checked.emit(page._check_number, {**found, 'yt-dlp': (False, 'not found')})
    assert 'yt-dlp' in row.now.text() and row.now.property('role') == 'error' and row.property('problem')


def test_a_section_opens_and_there_are_three_ways_back(qtbot, window, view):
    row = view.sections['player'].row
    for back in (view.back.click, lambda: qtbot.keyClick(QApplication.focusWidget() or view.back, Qt.Key.Key_Escape),
                 window.tabs.buttons[-1].click):
        qtbot.mouseClick(row, Qt.MouseButton.LeftButton)
        assert view.open_key == 'player' and not view.box.isVisible() and view.back_line.isVisible()
        shown = ['Cover on the Player page', 'Row height in the Player’s list', 'Visualizer beside the cover']
        assert seen(view)[:3] == shown
        back()
        assert view.open_key is None and view.box.isVisible() and seen(view) == []
    row.go.click()                              # Tab reaches the ›
    assert view.open_key == 'player'


def test_another_page_and_back_keeps_the_section(window, view):
    view.open('files')
    window.show_tool('converter')
    window.show_tool('settings')
    assert view.open_key == 'files' and window.settings_page.output.isVisible()


@pytest.mark.parametrize('typed, found', [
    ('cover', ['Cover on the Player page', 'Row height in the Player’s list', 'Visualizer beside the cover', 'Visualizer color']),
    ('gradient', ['Visualizer color']),
    ('dark mode', ['Appearance']),
    ('COOKIES', ['Use sign-in from browser']),
    ('español', ['Language']),
    ('yt-dlp', ['Use sign-in from browser', 'ffmpeg, ffprobe, yt-dlp and deno']),
    ('files tagged', ['Files processed at the same time'])])
def test_the_search_shows_the_settings_themselves(view, typed, found):
    view.box.setText(typed)
    assert set(found) <= set(seen(view)) and len(seen(view)) <= len(found) + 1, seen(view)
    assert not view.list.isVisible() and not view.nothing.isVisible()


def test_a_setting_found_can_be_changed_and_clearing_goes_back(qtbot, window, view):
    view.box.setText('animations')
    window.settings_page.animations.click()
    assert settings.current().get(motion.SETTING) is False
    qtbot.keyClick(view.box, Qt.Key.Key_Escape)
    assert view.box.text() == '' and view.list.isVisible() and seen(view) == []


def test_nothing_found_says_so(view):
    view.box.setText('karaoke <b>')
    assert view.nothing.isVisible() and 'karaoke <b>' in view.nothing.text() and seen(view) == []


def test_settings_this_computer_does_not_have_are_never_found(window, view):
    page = window.settings_page
    view.box.setText('start')
    assert page.start_menu_row.isVisible() == IS_WINDOWS
    view.home()
    view.open('computer')
    assert page.start_menu_row.isVisible() == page.right_click_row.isVisible() == IS_WINDOWS
    assert page.open_with_box.isVisible() == (IS_WINDOWS or IS_MAC)


def test_the_keyboard_finds_the_search(qtbot, window, view):
    view.open('look')
    view.find()                                 # Ctrl+F
    assert view.open_key is None and view.box.isVisible()


def test_the_update_note_leads_to_the_updates(window, view):
    window.show_tool('downloader')
    window.show_updates()
    assert view.open_key == 'general' and window.settings_page.updates_box.isVisible()


def test_every_setting_is_in_a_section_once(view):
    rows = [row for section in view.sections.values() for group in section.groups for row in group.rows]
    assert len(rows) == len(set(map(id, rows))) == 33
    assert all(row.title.text() for row in rows)
    assert set(texts.FIND_WORDS) and len(view._words) == len(texts.FIND_WORDS)


def test_a_section_goes_over_smoothly(window, view, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    view.sections['look'].row.go.click()
    running = motion.running(view.scroll, 'page')
    assert running is not None and running.duration() == motion.PAGE
    running.setCurrentTime(running.duration())
    assert not motion._blends and view.open_key == 'look'
