"""Save playlist… in BPM & Key (v.8.10.0, PRODUCT-6). The file itself is tested in tests/test_playlist.py."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QMessageBox

from conftest import snapshot
from core import playlist, safety
from core.bus import Bus
from core.errors import Cancelled
from core.jobs import CancelToken, JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.analyzer import logic, tagging, texts, ui


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch, sources):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', lambda self, ids: None)
    widget = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.load([sources / f'tone.{fmt}' for fmt in ('mp3', 'flac', 'wav')])
    qtbot.waitUntil(lambda: not widget.busy() and len(widget.entries) == 3, timeout=20000)
    return widget


@pytest.mark.gui
def test_the_songs_shown_are_saved_in_the_order_shown(qtbot, tab, sources):
    before = snapshot(sources)
    for entry, (bpm, key, code) in zip(tab.entries.values(), ((128.0, 'A minor', '8A'), (124.0, 'E minor', '9A'))):
        tab._show_result(entry.id, logic.Result(entry.path, bpm=bpm, beat_strength=0.9, key=key, camelot=code,
                                                key_score=0.9, key_margin=0.9))
    tab.table.sortByColumn(ui.BPM, Qt.SortOrder.AscendingOrder)
    tab.playlist_button.click()
    dialog = tab.findChild(QInputDialog)
    dialog.setTextValue('Set 1')
    dialog.accept()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    made = current_guard().root / safety.PLAYLISTS / 'Set 1.m3u8'
    assert playlist.read(made).files == [sources / f'tone.{fmt}' for fmt in ('flac', 'mp3', 'wav')]
    assert tab.status.text() == 'Saved 3 songs as “Set 1.m3u8” in Playlists, in the order shown.'
    assert tab.last_saved == made and snapshot(sources) == before

    first = next(entry for entry in tab.entries.values() if entry.path.suffix == '.mp3')
    tab.mix_bar.show_for(first)                         # only the songs that mix; the same name gets a number
    tab.save_playlist('Set 1')
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    assert playlist.read(made.with_name('Set 1 (1).m3u8')).files == [sources / 'tone.flac', sources / 'tone.mp3']
    assert tab.status.text().endswith(texts.SAVED_SHOWN)


@pytest.mark.gui
def test_nothing_to_save_and_a_busy_page_are_said(tab):
    tab._set_busy(True)
    assert not tab.playlist_button.isEnabled()
    tab.save_playlist('x')
    assert tab.status.text() == texts.PLAYLIST_NOT_SAVED + texts.TRY_LATER
    tab._set_busy(False)
    tab.clear_list()
    assert not tab.playlist_button.isEnabled()
    assert not (current_guard().root / safety.PLAYLISTS).exists()


def test_each_song_brings_its_name_and_length(sources, guard):
    with guard.workspace('Made') as workspace:
        song = guard.copy_in(sources / 'tone.mp3', workspace)
        tagging.tags.write_tags(song, guard, {'artist': 'Bonobo', 'title': 'Kerala'})
        gone = sources / 'gone.mp3'
        lines = tagging.playlist_lines([song, gone])
    assert lines[0][:3] == (song, 'Bonobo', 'Kerala') and lines[0][3] > 0 and lines[1] == (gone, '', 'gone', None)
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):
        tagging.playlist_lines([gone], token)
