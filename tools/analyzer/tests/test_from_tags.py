"""BPM and key that a song's own tags already hold: read when it is added, shown dim and named as such until the app has
its own result (v.8.10.0)."""
import pytest
from mutagen import id3
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QMessageBox

from core import theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.analyzer import logic, tagging, texts, ui


@pytest.mark.parametrize('text, key, code', [
    ('Am', 'A minor', '8A'), ('8A', 'A minor', '8A'), ('08a', 'A minor', '8A'), ('1m', 'A minor', '8A'),
    ('A min', 'A minor', '8A'), ('C', 'C major', '8B'), ('1d', 'C major', '8B'), ('CM', 'C major', '8B'),
    ('F#m', 'F# minor', '11A'), ('Gbm', 'F# minor', '11A'), ('Dbmaj', 'Db major', '3B'), ('Bb', 'Bb major', '6B'),
    ('12B', 'E major', '12B'), ('6m', 'G# minor', '1A'), ('Cb', 'B major', '1B'),
    ('', '', ''), ('13A', '', ''), ('off-key', '', ''), ('Am; C', '', '')])
def test_a_key_is_read_whichever_way_it_was_written(text, key, code):
    assert tagging.parse_key(text) == (key, code)


def test_every_key_the_app_finds_is_read_back_in_both_styles():
    for tonic in range(12):
        for minor in (True, False):
            key, code = logic.key_name(tonic, minor), logic.camelot(tonic, minor)
            assert tagging.parse_key(key) == tagging.parse_key(code) == (key, code)


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', lambda self, ids: None)       # as listed, before any analysis
    widget = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    return widget


@pytest.mark.gui
def test_the_list_shows_them_dim_and_says_where_they_are_from(qtbot, tab, sources):
    for name, bpm, key in (('a.mp3', '127.5', 'F#m'), ('b.mp3', '90', 'strange')):
        (sources / name).write_bytes((sources / 'tone.mp3').read_bytes())
        tag = id3.ID3()
        tag.add(id3.TBPM(encoding=3, text=[bpm]))
        tag.add(id3.TKEY(encoding=3, text=[key]))
        tag.save(sources / name)
    tab.load([sources / name for name in ('a.mp3', 'b.mp3', 'tone.flac')])
    qtbot.waitUntil(lambda: not tab.busy() and len(tab.entries) == 3, timeout=20000)
    a, b, none = tab.table.songs()
    assert [a.text(c) for c in (ui.BPM, ui.KEY, ui.CAMELOT)] == ['127.5', 'F# minor', '11A']
    assert [b.text(c) for c in (ui.BPM, ui.KEY, ui.CAMELOT)] == ['90', 'strange', '']
    assert [none.text(c) for c in (ui.BPM, ui.KEY, ui.CAMELOT)] == ['', '', '']
    assert a.text(ui.NOTES) == f'{texts.STATUS_NOT_DONE} · {texts.FROM_TAGS}' and none.text(ui.NOTES) == texts.STATUS_NOT_DONE
    assert a.foreground(ui.BPM).color() == QColor(theme.LIST_DIM) and a.toolTip(ui.KEY) == texts.FROM_TAGS_TIP
    tab.table.sortByColumn(ui.BPM, Qt.SortOrder.AscendingOrder)
    assert [song.text(ui.FILE) for song in tab.table.songs()] == ['b.mp3', 'a.mp3', 'tone.flac']
    assert not tab.copy_button.isEnabled()                              # they are no results of the app

    entry = a.payload
    tab._show_result(entry.id, logic.Result(entry.path, bpm=128.0, beat_strength=0.9, key='A minor', camelot='8A',
                                            key_score=0.9, key_margin=0.9))
    assert a.text(ui.BPM) == '128' and a.text(ui.NOTES) == '' and a.toolTip(ui.KEY) == ''
    dialog = tab.show_row_details(a)
    assert 'In its tags: 127.5 BPM, F#m' in dialog.text()
    dialog.close()
