"""Polish (V3.3): keyboard shortcuts, screen-reader names, window size, visual fixes, per-system texts.

Hidden windows only; key presses are sent to the window by the test, never to the real keyboard.
"""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QLabel, QScrollArea

from app.window import MINIMUM_SIZE, MainWindow, default_size
from core import system, theme
from core.widgets import header_width, shortcut_text

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: (opened.append(True) or [], ''))
    opened.clear()
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    win.activateWindow()
    qtbot.waitExposed(win)
    return win


opened = []


def press(qtbot, window, keys):
    from PySide6.QtGui import QKeySequence
    combo = QKeySequence(keys)[0]
    qtbot.keyClick(window, combo.key(), combo.keyboardModifiers())
    # Let go of Ctrl explicitly: otherwise Qt keeps thinking it is held, and later tests that select table
    # rows would toggle the selection instead.
    qtbot.keyRelease(window, Qt.Key.Key_Control)


def test_ctrl_numbers_switch_tools_and_open_settings(qtbot, window):
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]
    press(qtbot, window, 'Ctrl+2')
    assert window.tabs.currentIndex() == 1
    press(qtbot, window, 'Ctrl+4')
    assert window.tabs.currentIndex() == 3
    press(qtbot, window, 'Ctrl+5')
    assert titles[window.tabs.currentIndex()] == 'BPM & Key'
    press(qtbot, window, 'Ctrl+6')
    assert titles[window.tabs.currentIndex()] == 'Settings'
    press(qtbot, window, 'Ctrl+1')
    assert window.tabs.currentIndex() == 0 and titles[0] == 'Player'
    assert shortcut_text('Ctrl+1') in window.tabs.buttons[0].toolTip()
    assert shortcut_text('Ctrl+5') in window.tabs.buttons[4].toolTip()
    assert shortcut_text('Ctrl+6') in window.tabs.buttons[-1].toolTip()
    if system.IS_MAC:
        assert shortcut_text('Ctrl+1') == '⌘1'          # Qt turns Ctrl into the Cmd key on a Mac


@pytest.mark.parametrize('tool', ['library', 'converter', 'analyzer', 'player'])
def test_ctrl_o_adds_files_on_the_page_shown(qtbot, window, tool):
    window.show_tool('downloader')
    press(qtbot, window, 'Ctrl+O')                      # Download has no Ctrl+O: nothing opens
    assert opened == []
    window.show_tool(tool)
    press(qtbot, window, 'Ctrl+O')
    assert opened == [True]


def test_ctrl_s_saves_all_changes_in_library(qtbot, window):
    window.show_tool('library')
    library = window.tool_widgets['library']
    press(qtbot, window, 'Ctrl+S')
    assert library.status.text() == 'Nothing to save.'
    assert shortcut_text('Ctrl+S') in library.save_all_button.toolTip()


def test_controls_have_names_for_screen_readers(window):
    download, library = window.tool_widgets['downloader'], window.tool_widgets['library']
    converter, analyzer = window.tool_widgets['converter'], window.tool_widgets['analyzer']
    assert download.rule.accessibleName() == 'Audio format'
    assert download.urls.accessibleName() == 'Links to download'
    assert library.boxes['album_artist'].accessibleName() == 'Album Artist'
    assert converter.rate.accessibleName() == 'Sample rate (Hz)'
    assert analyzer.range_box.accessibleName() == 'BPM range'


def test_window_fits_a_small_screen():
    width, height = default_size()
    assert width <= 1440 and height <= 900
    assert MINIMUM_SIZE[0] <= 1366 - 16 and MINIMUM_SIZE[1] <= 768 - 40 - 40     # taskbar + title bar


def test_library_headers_are_not_cut_off(window):
    from tools.library.ui import COLUMNS
    view = window.tool_widgets['library'].view
    header = view.header()
    track = [key for key, _, _ in COLUMNS].index('track')
    assert view.columnWidth(track) >= header_width(header, track)


def test_quiet_buttons_have_a_hover_shade():
    assert (f'QPushButton[role="ghost"]:hover, QPushButton[role="icon"]:hover {{ background: {theme.P["hover"]};'
            in theme.QSS)


def test_settings_page_scrolls_instead_of_squeezing(window):
    from app.settings_page import SettingsPage
    page = window.findChild(SettingsPage)
    assert page.findChild(QScrollArea) is not None


def test_texts_fit_the_system(window):
    from app.settings_page import SettingsPage
    page = window.findChild(SettingsPage)
    page.show_programs(page._check_number, {name: (True, '1.0') for name in ('ffmpeg', 'ffprobe', 'yt-dlp')}
                       | {'deno': (False, '')})
    from app.setup import runner
    from app.setup import texts as setup_texts
    if runner.can_install('deno'):                      # Windows, Apple silicon Macs: Install does it (V7.3)
        assert page.deno.text() == setup_texts.DENO_MISSING_INSTALL
    else:                                               # elsewhere: the command to type
        assert system.DENO_INSTALL in page.deno.text()
    assert ('brew install deno' in system.DENO_INSTALL) == system.IS_MAC
    texts = [label.text() for label in page.findChildren(QLabel)]
    assert not [t for t in texts if 'few minutes' in t]


def test_player_keys_work_only_while_the_player_is_shown(qtbot, window):
    player = window.tool_widgets['player']
    window.show_tool('converter')
    press(qtbot, window, 'Space')                       # another page is shown: nothing happens
    assert player.status.text() == ''
    window.show_tool('player')
    press(qtbot, window, 'Space')
    assert player.status.text() == 'Add songs to the list first.'
    from tools.player import logic
    player.queue.add([logic.PlayerTrack(Path('/music/a.mp3'), 'a', length=100.0)])
    player._refill()
    skipped = []
    player.skip = skipped.append
    press(qtbot, window, 'Right')
    press(qtbot, window, 'Left')
    assert skipped == [5, -5]
