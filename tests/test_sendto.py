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


@pytest.mark.gui
def test_the_players_list_sends_its_selected_songs(qtbot, window, sources, monkeypatch):
    player, sent = window.tool_widgets['player'], []
    player.load([sources / 'tone.flac', sources / 'tone.wav'])
    qtbot.waitUntil(lambda: len(player.queue) == 2, timeout=20000)
    monkeypatch.setattr(window.bus, 'receiver', lambda target, paths: sent.append((target, paths)))
    menu = QMenu(player)
    player.list_menu.fill(menu)
    assert texts.SEND_TO not in words(menu)                             # nothing selected
    player.list_menu.select(player.queue.tracks[:1])
    player.list_menu.fill(menu)
    submenu = next(a.menu() for a in menu.actions() if a.text() == texts.SEND_TO)
    submenu.actions()[1].trigger()
    assert sent == [('converter', [str(player.queue.tracks[0].path)])]
    assert player.status.text() == 'Sent 1 file to Convert.'


@pytest.mark.gui
def test_the_library_asks_about_unsaved_edits_before_it_sends(qtbot, window, sources, monkeypatch):
    library, sent, asked = window.tool_widgets['library'], [], []
    library.load([sources / 'tone.flac', sources / 'tone.wav'])
    qtbot.waitUntil(lambda: not library.busy(), timeout=20000)
    monkeypatch.setattr(window.bus, 'receiver', lambda target, paths: sent.append((target, paths)))
    library.view.setCurrentIndex(library.model.index(0, 0))
    track = library.selected()[0]
    menu = library.row_menu(track)
    submenu = next(a.menu() for a in menu.actions() if a.text() == texts.SEND_TO)
    assert words(submenu) == ['BPM && Key', 'Convert']
    submenu.actions()[0].trigger()
    assert sent == [('analyzer', [str(track.path)])] and library.status.text() == 'Sent 1 file to BPM & Key.'

    track.current['title'] = 'Edited'
    answers = [None, 'as_is']
    monkeypatch.setattr(library, 'ask_unsaved_to_send', lambda count, tool: asked.append((count, tool)) or answers.pop(0))
    library.send_selected('analyzer')
    assert asked == [(1, 'analyzer')] and len(sent) == 1                # Cancel
    library.send_selected('analyzer')
    assert len(sent) == 2 and track.changed
    assert library.status.text() == 'Sent 1 file to BPM & Key. 1 unsaved edit not included.'
    monkeypatch.setattr(window.bus, 'receiver', lambda target, paths: busy_note('BPM & Key', 'songs'))
    answers.append('as_is')
    library.send_selected('analyzer')
    assert library.status.text() == busy_note('BPM & Key', 'songs')     # nothing about edits: nothing went
    library.set_busy(True)
    menu = library.row_menu(track)
    assert not next(a for a in menu.actions() if a.text() == texts.SEND_TO).menu().isEnabled()
    library.set_busy(False)
    track.current['title'] = track.original['title']
