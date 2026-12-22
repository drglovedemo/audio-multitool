""""Send to ▸" in the lists' right-click menus (core/sendto.py, v.8.10.0, PRODUCT-4)."""
import sys

import pytest
from PySide6.QtWidgets import QMenu, QMessageBox, QWidget

from app.window import MainWindow
from core import sendto, texts
from core.bus import Bus, busy_note


def words(menu):
    return [action.text() for action in menu.actions()]


@pytest.mark.gui
def test_the_menu_names_the_other_tools(qtbot, in_language):
    parent = QWidget()
    qtbot.addWidget(parent)
    menu, bus, chosen = QMenu(parent), Bus(), []
    submenu = sendto.add_send_menu(menu, bus, 'analyzer', chosen.append)
    assert words(menu) == [texts.SEND_TO]
    assert words(submenu) == [texts.SEND_TARGETS['converter'], texts.SEND_TARGETS['library'].replace('&', '&&')]
    submenu.actions()[1].trigger()
    assert chosen == ['library']
    bus.offers = lambda target: target == 'converter'                    # Library & Tags did not load
    assert words(sendto.add_send_menu(QMenu(parent), bus, 'analyzer', chosen.append)) == [texts.SEND_TARGETS['converter']]
    assert sendto.add_send_menu(QMenu(parent), bus, 'converter', chosen.append) is None
    assert not sendto.add_send_menu(QMenu(parent), Bus(), 'library', chosen.append, enabled=False).isEnabled()


def test_what_was_sent_is_said(tmp_path):
    song, gone = tmp_path / 'a.mp3', tmp_path / 'gone.mp3'
    song.write_bytes(b'x')
    bus, taken = Bus(), []
    bus.receiver = lambda target, paths: taken.append((target, paths))
    assert sendto.send_files(bus, 'converter', [song]) == 'Sent 1 file to Convert.'
    assert sendto.send_files(bus, 'library', [song, gone]) == (
        'Sent 1 file to Library & Tags. gone.mp3 could not be found (moved or deleted).')
    assert taken == [('converter', [str(song)]), ('library', [str(song)])]
    assert sendto.send_files(bus, 'library', [gone]) == 'gone.mp3 could not be found (moved or deleted).'
    assert sendto.send_files(bus, 'library', []) == texts.SEND_NOTHING and len(taken) == 2
    bus.receiver = lambda target, paths: busy_note('Convert')
    assert sendto.send_files(bus, 'converter', [song]) == busy_note('Convert')


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    win = MainWindow()
    qtbot.addWidget(win)
    qtbot.waitUntil(lambda: not win.tool_widgets['converter'].busy(), timeout=20000)
    return win


def right_click(page, monkeypatch):
    """The right-click menu of the first row, as {entry of "Send to": its action}."""
    shown = {}

    class Menu(QMenu):
        def exec(self, *_):                 # (patching QMenu.exec itself does not reach the page: the menu would open and wait)
            send = next((a.menu() for a in self.actions() if a.text() == texts.SEND_TO), None)
            shown.update({a.text().replace('&&', '&'): a for a in (send.actions() if send else [])})
            shown['menu'] = self

    monkeypatch.setattr(sys.modules[type(page).__module__], 'QMenu', Menu)
    row = page.table.songs()[0]
    page.table.setCurrentItem(row)
    page._context_menu(page.table.visualItemRect(row).center())
    return shown


@pytest.mark.gui
def test_songs_go_from_bpm_and_key_to_convert_and_the_results_back(qtbot, window, sources, monkeypatch):
    analyzer, converter = window.tool_widgets['analyzer'], window.tool_widgets['converter']
    monkeypatch.setattr(type(analyzer), 'analyze', lambda self, ids: None)
    window.show_tool('analyzer')
    analyzer.load([sources / 'tone.flac', sources / 'tone.wav'])
    qtbot.waitUntil(lambda: not analyzer.busy(), timeout=20000)
    right_click(analyzer, monkeypatch)['Convert'].trigger()
    qtbot.waitUntil(lambda: not converter.busy() and bool(converter.items), timeout=20000)
    assert [item.path.name for item in converter.items] == ['tone.flac'] and window.stack.currentWidget() is converter
    assert analyzer.status.text() == 'Sent 1 file to Convert.'

    assert 'BPM & Key' not in right_click(converter, monkeypatch)       # nothing converted yet
    converter.items[0].output = sources / 'tone.mp3'                    # as if made
    right_click(converter, monkeypatch)['BPM & Key'].trigger()
    qtbot.waitUntil(lambda: not analyzer.busy() and len(analyzer.entries) == 3, timeout=20000)
    assert [e.path.name for e in analyzer.entries.values()][-1] == 'tone.mp3'

    analyzer._set_busy(True)
    window.show_tool('converter')
    right_click(converter, monkeypatch)['BPM & Key'].trigger()
    assert converter.status.text() == busy_note('BPM & Key', 'songs') and window.stack.currentWidget() is converter


@pytest.mark.gui
def test_a_tool_that_did_not_load_is_not_offered(window):
    assert window.bus.offers('library') and not window.bus.offers('nothing')
    window.tool_widgets['library'] = QWidget()                          # what stands in for a page that failed
    assert not window.bus.offers('library')
    window._waiting['library'] = (None, None)                           # not built yet: offered, and not built by asking
    assert window.bus.offers('library')
    del window._waiting['library']
