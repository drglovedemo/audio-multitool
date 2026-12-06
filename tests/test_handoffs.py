"""Handing files between tools and to a busy tool (UX-20 of the V3.85 UI audit).

A refused transfer must never look like a success: the Bus returns the busy tool's reason, the sender shows it, and
nothing is queued for later. Adding files tells apart "added", "already in the list", "nothing usable" and "nothing
found". No dialog waits in these tests (file pickers are replaced and counted).
"""
import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QFileDialog, QMessageBox

from app.window import MainWindow
from core.bus import Bus, busy_note, intake_note

pytestmark = pytest.mark.gui


def test_intake_notes_tell_the_cases_apart():
    assert intake_note(3, 0, 0) == 'Added 3 files.'
    assert intake_note(1, 2, 1) == 'Added 1 file. 2 already in the list. Skipped 1 that could not be used.'
    assert intake_note(0, 2, 0) == 'Those files are already in the list.'
    assert intake_note(0, 1, 0, what='song') == 'That song is already in the list.'
    assert intake_note(0, 0, 2).startswith('Nothing was added: 2 files could not be used')
    assert intake_note(0, 0, 0) == 'Nothing was added: no audio or video files were found there.'
    assert busy_note('Convert') == 'Convert is busy. No files were added; try again when it finishes.'


def test_the_bus_reports_a_refusal_and_does_not_switch_pages():
    bus = Bus()
    shown, taken = [], []
    bus.show_tool.connect(shown.append)
    bus.files.connect(lambda target, paths: taken.append(target))
    bus.receiver = lambda target, paths: busy_note('Convert')
    assert bus.send('converter', ['/a.flac']) == busy_note('Convert') and shown == [] and taken == []
    bus.receiver = lambda target, paths: None
    assert bus.send('converter', ['/a.flac']) is None and shown == ['converter'] and taken == ['converter']


@pytest.fixture
def window(qtbot, monkeypatch):
    pickers = []
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: pickers.append(a) or ([], ''))
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', lambda *a, **k: pickers.append(a) or '')
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    win = MainWindow()
    win.pickers = pickers
    qtbot.addWidget(win)
    return win


def make_busy(page):
    """A tool page in the middle of a job (the job itself is not needed for these checks)."""
    (page.set_busy if hasattr(page, 'set_busy') else page._set_busy)(True)


def test_send_to_a_busy_tool_says_so_in_the_sending_tool(qtbot, window, sources):
    library, converter = window.tool_widgets['library'], window.tool_widgets['converter']
    window.show_tool('library')
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)      # its start-up FFmpeg check
    library.load([sources / 'tone.flac'])
    qtbot.waitUntil(lambda: not library.busy(), timeout=20000)
    make_busy(converter)
    library.send_to_convert()
    assert library.status.text() == busy_note('Convert')
    assert window.stack.currentWidget() is library                   # no switch to a page that took nothing
    assert converter.items == []


def test_a_busy_page_does_not_open_a_file_picker_and_greys_out_its_add_buttons(qtbot, window):
    converter, library = window.tool_widgets['converter'], window.tool_widgets['library']
    analyzer = window.tool_widgets['analyzer']
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)
    for page in (converter, library, analyzer):
        make_busy(page)
        assert not page.add_files_button.isEnabled() and not page.add_folder_button.isEnabled()
        page.add_files()                                              # what Ctrl+O calls
        page.add_folder()
        assert 'is busy' in page.status.text()
    assert window.pickers == []


def test_a_drop_on_a_busy_page_is_reported_in_the_bottom_bar(qtbot, window, sources):
    converter = window.tool_widgets['converter']
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)
    window.show_tool('converter')
    make_busy(converter)
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(sources / 'tone.wav'))])
    event = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier)
    window.dropEvent(event)
    assert window.bottom_bar.currentMessage() == busy_note('Convert') and converter.items == []


def test_adding_only_files_already_in_the_list_or_nothing_usable_says_which(qtbot, window, sources, tmp_path):
    converter = window.tool_widgets['converter']
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)

    def add(paths):
        converter.load(paths)
        qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)
        return converter.status.text()

    assert add([sources / 'tone.wav']).startswith('Added 1 file.')
    assert add([sources / 'tone.wav']).startswith('That file is already in the list.')
    assert add([sources / 'red.jpg']).startswith('Nothing was added: 1 file could not be used')
    empty = tmp_path / 'Empty folder'
    empty.mkdir()
    assert add([empty]).startswith('Nothing was added: no audio or video files were found there.')
