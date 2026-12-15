"""The BPM & Key page's layout (redesign step 6): BPM range on the right of the toolbar, Camelot codes as small
outlined tags, unsure tempos in the warning colour, Copy / CSV dimmed until there are results, "Analyze 4 songs"."""
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QMessageBox

from core import theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from core.widgets import TagDelegate
from tools.analyzer import logic, texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch):      # every test runs in English and in Spanish
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', lambda self, ids: None)       # rows only; results are made up
    widget = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1000, 600)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


@pytest.fixture
def listed(qtbot, tab, tmp_path):
    for name in ('a.wav', 'b.wav', 'c.wav', 'd.wav'):
        (tmp_path / name).write_bytes(b'RIFF')
    tab.load([tmp_path / n for n in ('a.wav', 'b.wav', 'c.wav', 'd.wav')])
    qtbot.waitUntil(lambda: not tab.busy() and len(tab.entries) == 4, timeout=20000)
    return tab


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def result(path: Path, bpm, code, alternative=None):
    return logic.Result(path, bpm=bpm, bpm_alternative=alternative, beat_strength=0.9, key='A minor', camelot=code,
                        key_score=0.9, key_margin=0.9)


def test_bpm_range_sits_on_the_right_of_the_toolbar(tab):
    box = place(tab.range_box, tab)
    assert tab.width() - box.right() < 60
    assert box.left() - place(tab.clear_button, tab).right() > 60      # a gap (v.8.5.0: buttons with icons are wider)


def test_results_show_tags_and_unsure_tempos_in_the_warning_colour(qtbot, listed):
    tab = listed
    assert tab.start_button.text() == texts.ANALYZE_COUNT.format(count=4)
    assert not tab.copy_button.isEnabled() and not tab.save_button.isEnabled()      # dimmed: nothing to copy yet
    entries = list(tab.entries.values())
    tab._show_result(entries[0].id, result(entries[0].path, 128, '8A'))
    tab._show_result(entries[1].id, result(entries[1].path, 150, '12A', alternative=75))
    assert tab.copy_button.isEnabled() and tab.save_button.isEnabled()
    assert tab.start_button.text() == texts.ANALYZE_COUNT.format(count=2)
    sure, unsure = (next(s for s in tab.table.songs() if s.payload is e) for e in entries[:2])
    assert sure.foreground(ui.BPM).color() == QColor(theme.TEXT)
    assert unsure.foreground(ui.BPM).color() == QColor(theme.WARNING)
    assert unsure.foreground(ui.NOTES).color() == QColor(theme.WARNING) and texts.NOTE_ALSO_BPM.format(bpm=75) in unsure.text(ui.NOTES)
    assert isinstance(tab.table.itemDelegateForColumn(ui.CAMELOT), TagDelegate)
    qtbot.wait(20)
    image = tab.table.viewport().grab().toImage()
    ratio = image.width() / tab.table.viewport().width()
    cell = tab.table.visualItemRect(sure)
    left = tab.table.columnViewportPosition(ui.CAMELOT)
    edge = QColor(theme.BORDER)
    outline = [QColor(image.pixel(round(x * ratio), round(y * ratio)))
               for x in range(left, left + 40) for y in range(cell.top(), cell.bottom())]
    assert any(abs(c.red() - edge.red()) + abs(c.green() - edge.green()) + abs(c.blue() - edge.blue()) < 20
               for c in outline)                                  # the tag's outline
    tab.table.songs()[2].setSelected(True)
    assert tab.start_button.text() == texts.ANALYZE_SELECTED.format(count=1)
    assert tab.table.headerItem().text(ui.CAMELOT) == 'Camelot'
    assert sure.text(ui.CAMELOT) == '8A' and sure.textAlignment(ui.CAMELOT) in (0, int(Qt.AlignmentFlag.AlignLeft))


def test_added_songs_fade_in(qtbot, tab, tmp_path, monkeypatch):
    """v.8.2.0: the rows of added songs fade in (core.widgets.RowFadeIn), with the Camelot tags kept."""
    from PySide6.QtCore import QObject
    from core import motion, widgets
    monkeypatch.setenv(motion.ENV, 'on')
    monkeypatch.setattr(widgets, 'ROW_FADE_QUIET', 0.0)
    [fade] = tab.table.findChildren(QObject, 'RowFadeIn')
    began = []
    tab.table.model().rowsInserted.connect(lambda *_: began.append(motion.running(fade, 'rows') is not None))
    for name in ('a.wav', 'b.wav'):
        (tmp_path / name).write_bytes(b'RIFF')
    tab.load([tmp_path / 'a.wav', tmp_path / 'b.wav'])
    qtbot.waitUntil(lambda: not tab.busy() and len(tab.entries) == 2, timeout=20000)
    assert len(began) == 2 and all(began)
    qtbot.waitUntil(lambda: fade._veil is None)
