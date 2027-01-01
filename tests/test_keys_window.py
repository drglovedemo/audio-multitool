"""v.8.10.0: F1 and Settings → General open a list of every keyboard shortcut, read from the window's own shortcuts
(app/keys_window.py). Off-screen windows only."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QPushButton, QWidget

from app import keys_window, texts
from app.window import MainWindow
from core import language
from core.widgets import add_shortcut, shortcut_text

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    yield win
    language.use(language.ENGLISH)


def listed(window) -> dict[str, dict[str, str]]:
    return {name: {what: keys for keys, what in lines} for name, lines in keys_window.groups(window)}


def test_every_shortcut_of_the_window_has_words(window):
    """A new shortcut needs ``what=`` or ``shown_on=`` (core.widgets.add_shortcut), or F1's list would miss it."""
    keys_window.groups(window)                  # builds the mini player too
    mini = window.tool_widgets['player'].mini
    without = [f'{type(key.parent()).__name__}: {key.key().toString()}'
               for key in [*window.findChildren(QShortcut), *mini.findChildren(QShortcut)] if not key.whatsThis()]
    assert without == []


def test_the_list_goes_page_by_page(window):
    found = listed(window)
    assert list(found) == [texts.SHORTCUTS_EVERYWHERE, 'Player', 'Download', 'Library & Tags', 'Convert', 'BPM & Key',
                           'Settings', 'Activity', 'Mini player']
    everywhere = found[texts.SHORTCUTS_EVERYWHERE]
    assert everywhere['Library & Tags'] == shortcut_text('Ctrl+3') and everywhere['Settings'] == shortcut_text('Ctrl+6')
    assert everywhere['Activity'] == shortcut_text('Ctrl+J') and everywhere[texts.SHORTCUTS] == 'F1'
    assert found['Library & Tags'] == {'Add files…': shortcut_text('Ctrl+O'), 'Remove from list': shortcut_text('Delete'),
                                       'Save all changes': shortcut_text('Ctrl+S'), 'Undo': shortcut_text('Ctrl+Z'),
                                       'Redo': f"{shortcut_text('Ctrl+Y')} / {shortcut_text('Ctrl+Shift+Z')}",
                                       'Next song, same box (while editing)': shortcut_text('Ctrl+Down'),
                                       'Previous song, same box (while editing)': shortcut_text('Ctrl+Up'),
                                       'Move the selected songs up (Reorder)': shortcut_text('Alt+Up'),
                                       'Move the selected songs down (Reorder)': shortcut_text('Alt+Down'),
                                       'Details of the selected row': shortcut_text('Ctrl+I'),
                                       'Paste a copied picture as the cover': shortcut_text('Ctrl+V'),
                                       'Find in the list': shortcut_text('Ctrl+F'),
                                       'Find: go to the songs found': shortcut_text('Down'),
                                       'Close Find and show every song': shortcut_text('Escape')}
    # keys that do the same share one row
    assert found['Player']['Play the selected song'] == f"{shortcut_text('Return')} / {shortcut_text('Enter')}"
    assert found['Player']['Back 5 seconds'] == shortcut_text('Left')
    assert found['Mini player']['Volume up'] == shortcut_text('Up')
    assert not window.tool_widgets['player'].mini.isVisible()           # only built, never shown


def test_a_new_shortcut_is_in_the_list_by_itself(window):
    page = window.tool_widgets['converter']
    add_shortcut(page, 'Ctrl+K', lambda: None, what='Karaoke')
    shown = QPushButton('  Fish && chips', page)
    add_shortcut(page, 'Ctrl+L', lambda: None, shown_on=shown)
    assert listed(window)['Convert']['Karaoke'] == shortcut_text('Ctrl+K')
    assert listed(window)['Convert']['Fish & chips'] == shortcut_text('Ctrl+L')


def test_f1_opens_it_and_esc_closes_it(qtbot, window):
    window.activateWindow()
    qtbot.keyClick(window, Qt.Key.Key_F1)
    dialog = window.findChild(keys_window.ShortcutsDialog)
    assert dialog.isVisible() and dialog.tree.topLevelItemCount() == 9
    assert dialog.width() <= 960 and dialog.height() <= 600
    qtbot.keyClick(dialog, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: window.findChild(keys_window.ShortcutsDialog) is None)


def test_the_settings_row_opens_it(qtbot, window):
    window.show_tool('settings')
    qtbot.mouseClick(window.settings_page.shortcuts_button, Qt.MouseButton.LeftButton)
    dialog = window.findChild(keys_window.ShortcutsDialog)
    assert dialog is not None
    dialog.reject()


def test_a_tool_whose_list_fails_does_not_stop_the_others(window, monkeypatch):
    def broken():
        raise RuntimeError('no list')
    monkeypatch.setattr(window.tool_widgets['player'], 'shortcut_windows', broken)
    assert 'Player' in listed(window) and 'Mini player' not in listed(window)


def test_the_list_is_in_spanish_too(qtbot):
    language.use(language.SPANISH)
    try:
        win = MainWindow()
        qtbot.addWidget(win)
        found = listed(win)
        assert 'Actividad' in found and found['Reproductor']['Reproducir o pausar'] == shortcut_text('Space')
        dialog = keys_window.ShortcutsDialog(win, keys_window.groups(win))
        assert dialog.windowTitle() == 'Atajos de teclado'
    finally:
        language.use(language.ENGLISH)


def test_shortcuts_without_words_are_left_out(qtbot):
    holder = QWidget()
    qtbot.addWidget(holder)
    assert keys_window.rows([add_shortcut(holder, 'Ctrl+K', lambda: None)]) == []
