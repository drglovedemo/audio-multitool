"""Adding and removing songs in Convert and BPM & Key (v.8.10.0): what the page says when nothing came, the box with the
files left out that nothing waits for (CROSS-3, CROSS-9), the Delete key (CROSS-7), and results shown together (CONV-10)."""
import threading
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from core import intake, texts
from core.bus import Bus
from core.errors import MultitoolError
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.analyzer import logic as bpm_logic
from tools.analyzer import memory
from tools.analyzer import ui as bpm_ui
from tools.converter import logic as convert_logic
from tools.converter import ui as convert_ui


@pytest.fixture(params=['analyzer', 'converter'])
def page(request, qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(memory.logic, 'analyze', lambda path, **k: bpm_logic.Result(Path(path), bpm=120.0, beat_strength=1.0))
    ui = {'analyzer': bpm_ui.AnalyzerTab, 'converter': convert_ui.ConverterTab}[request.param]
    widget = ui(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    widget.collector = {'analyzer': bpm_logic, 'converter': convert_logic}[request.param]
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitUntil(lambda: not widget.busy(), timeout=20000)
    return widget


def ready(qtbot, page):
    qtbot.waitUntil(lambda: not page.busy(), timeout=20000)


def names(page):
    return [song.payload.path.name for song in page.table.songs()]


def test_a_long_list_of_skipped_files_says_how_many_more(in_language):
    text = intake.skipped_text([f'{n}.xyz' for n in range(43)])
    assert text.count('.xyz') == 40 and '43' in text and text.endswith(texts.INTAKE_MORE.format(count=3))
    assert intake.skipped_text(['a.xyz']) == texts.INTAKE_SKIPPED.format(count=1, listing='a.xyz')


@pytest.mark.gui
def test_the_skipped_box_does_not_hold_anything_up(qtbot, page, sources):
    page.load([sources / 'tone.mp3', sources / 'gone.mp3'])
    assert page.status.text() == texts.INTAKE_READING
    qtbot.waitUntil(lambda: page.findChild(QMessageBox) is not None, timeout=20000)
    ready(qtbot, page)                              # BPM & Key: analyzed while the box is still open
    box = page.findChild(QMessageBox)
    assert box.isVisible() and 'gone.mp3' in box.text() and names(page) == ['tone.mp3']
    if isinstance(page, bpm_ui.AnalyzerTab):
        assert page.table.songs()[0].text(bpm_ui.BPM) == '120'
    box.close()


@pytest.mark.gui
def test_adding_that_fails_or_is_cancelled_is_said(qtbot, page, sources, monkeypatch):
    def broken(*a, **k):
        raise MultitoolError('the drive is gone')

    go_on = threading.Event()

    def slow(*a, **k):
        go_on.wait(10)
        return [sources / 'tone.mp3'], []

    monkeypatch.setattr(page.collector, 'collect', broken)
    page.load([sources])
    ready(qtbot, page)
    assert 'the drive is gone' in page.status.text() and page.status.text().startswith('Adding files failed')
    monkeypatch.setattr(page.collector, 'collect', slow)
    page.load([sources])
    page.cancel()
    go_on.set()
    ready(qtbot, page)
    assert page.status.text() == texts.INTAKE_CANCELLED and names(page) == []


@pytest.mark.gui
def test_the_delete_key_removes_the_selected_songs(qtbot, page, sources):
    page.load([sources / f'tone.{fmt}' for fmt in ('mp3', 'flac', 'wav')])
    ready(qtbot, page)
    page.table.setFocus()
    page.table.setCurrentItem(page.table.songs()[0])
    page._set_busy(True)
    qtbot.keyClick(page.table, Qt.Key.Key_Delete)
    assert len(names(page)) == 3                    # not while it works on them
    page._set_busy(False)
    qtbot.keyClick(page.table, Qt.Key.Key_Delete)
    assert names(page) == ['tone.flac', 'tone.wav']
    assert page.table.selectedItems() == []         # so the main button means all that are left
    assert page.start_button.text() in ('Convert 2 files', 'Analyze')       # (all of them have a result)
    assert (sources / 'tone.mp3').is_file() and 'Delete' in page.remove_button.toolTip()
    page.table.setCurrentItem(page.table.songs()[0])
    page.add_files_button.setFocus()
    qtbot.keyClick(page.add_files_button, Qt.Key.Key_Delete)        # only the list's own key
    assert names(page) == ['tone.flac', 'tone.wav']


@pytest.mark.gui
def test_results_during_an_analysis_are_shown_together(qtbot, isolated_settings, sources, monkeypatch):
    monkeypatch.setattr(bpm_ui.AnalyzerTab, 'analyze', lambda self, ids: None)
    tab = bpm_ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    tab.load([sources / f'tone.{fmt}' for fmt in ('mp3', 'flac', 'wav')])
    ready(qtbot, tab)
    sorted_again = []
    real = tab._refresh_rows
    monkeypatch.setattr(tab, '_refresh_rows', lambda ids=None: sorted_again.append(set(ids)) or real(ids))
    tab._set_busy(True)
    for entry in tab.entries.values():
        tab._show_result(entry.id, bpm_logic.Result(entry.path, bpm=120.0, beat_strength=1.0))
    assert sorted_again == []
    qtbot.waitUntil(lambda: bool(sorted_again), timeout=3000)
    assert sorted_again == [set(tab.entries)] and [s.text(bpm_ui.BPM) for s in tab.table.songs()] == ['120'] * 3
    first = next(iter(tab.entries.values()))
    tab._show_result(first.id, bpm_logic.Result(first.path, bpm=90.0, beat_strength=1.0))
    tab._analyzed((1, 0), 1)                        # the end does not wait for the timer
    assert '90' in [s.text(bpm_ui.BPM) for s in tab.table.songs()] and not tab._refresh.isActive()
