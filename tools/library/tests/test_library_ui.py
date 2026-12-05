"""Library & Tags tab in a hidden window: load, batch edit, reorder, save, export."""
import shutil

import pytest
from PySide6.QtWidgets import QMessageBox

from conftest import snapshot
from core import safety, tags
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    widget = ui.LibraryTab(ctx)
    qtbot.addWidget(widget)
    widget.resize(1300, 800)
    return widget


def load(qtbot, tab, paths):
    tab.load(paths)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)


def select_rows(tab, rows):
    from PySide6.QtCore import QItemSelection, QItemSelectionModel
    selection = QItemSelection()
    for row in rows:
        selection.select(tab.model.index(row, 0), tab.model.index(row, len(ui.COLUMNS) - 1))
    tab.view.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect)


def test_load_edit_and_save_copies(qtbot, tab, sources):
    before = snapshot(sources)
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.wma'])
    assert len(tab.model.tracks) == 3
    # Make two tracks differ, then select all: the artist box shows <keep>.
    tab.model.tracks[0].current['artist'] = 'Someone Else'
    select_rows(tab, [0, 1, 2])
    assert tab.boxes['artist'].text() == logic.KEEP_TEXT
    assert tab.boxes['album'].text() == 'Fixture Album'
    # Typing a title applies it to every selected track.
    tab.boxes['title'].selectAll()
    qtbot.keyClicks(tab.boxes['title'], 'Batch')
    assert {t.current['title'] for t in tab.model.tracks} == {'Batch'}
    # Explicit applies only where the format can hold it (not WMA).
    tab.explicit_box.setCurrentText('Explicit')
    tab.explicit_chosen(0)
    assert [t.current['explicit'] for t in tab.model.tracks] == ['Explicit', 'Explicit', '']
    tab.genre_presets.setCurrentIndex(3)
    tab.genre_preset(3)
    assert {t.current['genre'] for t in tab.model.tracks} == {logic.GENRES[2]}
    assert 'UNSAVED' in tab.counts.text() and '3 UNSAVED' in tab.counts.text()

    tab.save(tab.model.tracks)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    assert snapshot(sources) == before
    tagged = current_guard().root / safety.TAGGED
    assert sorted(p.name for p in tagged.iterdir() if p.is_file()) == ['tone.flac', 'tone.mp3', 'tone.wma']
    assert all(not t.changed and t.path.parent == tagged for t in tab.model.tracks)
    assert tags.read_tags(tagged / 'tone.flac').fields['title'] == 'Batch'
    assert '0 UNSAVED' in tab.counts.text()


def test_folder_loads_in_album_order_and_reorder_renumbers(qtbot, tab, sources):
    folder = sources / 'Album'
    folder.mkdir()
    for name, number in (('x.mp3', '2'), ('y.flac', '1'), ('z.ogg', '3')):
        shutil.copy(sources / f'tone{name[1:]}', folder / name)
    load(qtbot, tab, [folder])
    # Fixtures all say track 3/12, so the order falls back to the path; give them real numbers.
    for track, number in zip(tab.model.tracks, ('2/3', '1/3', '3/3')):
        track.current['track'] = number
    tab.sort_by_album()
    assert [t.path.name for t in tab.model.tracks] == ['y.flac', 'x.mp3', 'z.ogg']
    tab.reorder_button.setChecked(True)
    tab.toggle_reorder()
    select_rows(tab, [2])
    tab.move_selected_by(-1)
    assert [t.path.name for t in tab.model.tracks] == ['y.flac', 'z.ogg', 'x.mp3']
    assert [t.current['track'] for t in tab.model.tracks] == ['1/3', '2/3', '3/3']
    assert tab.selected()[0].path.name == 'z.ogg'
    tab.move_selected_to(0)
    assert [t.path.name for t in tab.model.tracks] == ['z.ogg', 'y.flac', 'x.mp3']
    tab.number_tracks()   # only the selected row
    assert tab.model.tracks[0].current['track'] == '1/3'


def test_cover_and_clear_metadata_queue_until_save(qtbot, tab, sources, monkeypatch):
    load(qtbot, tab, [sources / 'tone.flac'])
    select_rows(tab, [0])
    logic.set_cover(tab.selected(), (sources / 'red.jpg').read_bytes())
    tab.update_cover(tab.selected())
    assert tab.cover_caption.text() == 'New cover (unsaved)' and not tab.cover_preview.pixmap().isNull()
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    tab.clear_metadata()
    track = tab.model.tracks[0]
    assert track.clear_all and track.cover is None and tab.boxes['title'].text() == ''
    tab.revert_selected()
    assert not track.changed and tab.boxes['title'].text() == 'Fixture Title'


def test_spotify_export_from_tab(qtbot, tab, sources):
    before = snapshot(sources)
    load(qtbot, tab, [sources / 'tone.flac', sources / 'tone.mp3'])
    tab.explicit_export.setChecked(True)
    tab.export(logic.SPOTIFY)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)
    folder = current_guard().root / safety.SPOTIFY
    mp3s = sorted(p.name for p in folder.glob('*.mp3'))
    assert mp3s == ['tone (1).mp3', 'tone.mp3'] and list(folder.glob('*report*.txt'))
    assert 'exported 2, failed 0' in tab.status.text()
    assert snapshot(sources) == before


def test_unsaved_changes_ask_before_closing(qtbot, tab, sources, monkeypatch):
    assert tab.can_close()
    load(qtbot, tab, [sources / 'tone.mp3'])
    tab.model.tracks[0].current['title'] = 'x'
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: False)
    assert not tab.can_close()


def test_send_to_library_from_the_window(qtbot, sources, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    window = MainWindow()
    qtbot.addWidget(window)
    window.bus.send('library', [str(sources / 'tone.ogg')])
    library = window.tool_widgets['library']
    assert window.tabs.currentWidget() is library
    qtbot.waitUntil(lambda: len(library.model.tracks) == 1 and not library.busy(), timeout=20000)
