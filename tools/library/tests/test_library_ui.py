"""Library & Tags tab in a hidden window: load, batch edit, reorder, save, export."""
import shutil
import time

import pytest
from PySide6.QtWidgets import QMessageBox, QPushButton

from conftest import snapshot
from core import safety, tags
from core import texts as core_texts
from core.bus import Bus
from core.details import DetailsDialog
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui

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


def select_tracks(tab, tracks):
    from PySide6.QtCore import QItemSelection, QItemSelectionModel
    selection = QItemSelection()
    for track in tracks:
        selection.select(tab.model.index_of(track, 0), tab.model.index_of(track, len(ui.COLUMNS) - 1))
    tab.view.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect)


def test_load_edit_and_save_copies(qtbot, tab, sources):
    before = snapshot(sources)
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.wma'])
    assert len(tab.model.tracks) == 3
    # Make two tracks differ, then select all: the artist box is empty and says "Multiple values — unchanged".
    tab.model.tracks[0].current['artist'] = 'Someone Else'
    select_rows(tab, [0, 1, 2])
    assert tab.boxes['artist'].text() == '' and tab.boxes['artist'].placeholderText() == texts.MIXED_SHORT
    assert tab.boxes['artist'].toolTip() == texts.MIXED_TEXT
    assert tab.boxes['album'].text() == 'Fixture Album'
    # Typing a title applies it to every selected track.
    tab.boxes['title'].selectAll()
    qtbot.keyClicks(tab.boxes['title'], 'Batch')
    assert {t.current['title'] for t in tab.model.tracks} == {'Batch'}
    # Explicit applies only where the format can hold it (not WMA).
    tab.explicit_box.setCurrentText('Explicit')
    tab.explicit_chosen(0)
    assert [t.current['explicit'] for t in tab.model.tracks] == ['Explicit', 'Explicit', '']
    [preset] = [a for a in tab.genre_presets.menu.actions() if a.text().replace('&&', '&') == logic.GENRES[2]]
    preset.trigger()                                        # picked from the small list beside Genre
    assert {t.current['genre'] for t in tab.model.tracks} == {logic.GENRES[2]}
    assert '3 unsaved' in tab.counts.text()

    tab.save(tab.model.tracks)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    assert snapshot(sources) == before
    tagged = current_guard().root / safety.TAGGED
    assert sorted(p.name for p in tagged.iterdir() if p.is_file()) == ['tone.flac', 'tone.mp3', 'tone.wma']
    assert all(not t.changed and t.path.parent == tagged for t in tab.model.tracks)
    assert tags.read_tags(tagged / 'tone.flac').fields['title'] == 'Batch'
    assert 'unsaved' not in tab.counts.text()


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
    select_tracks(tab, [tab.model.tracks[2]])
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
    assert tab.cover_caption.text() == texts.COVER_NEW_CAPTION and not tab.cover_preview.pixmap().isNull()
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    tab.clear_metadata()
    track = tab.model.tracks[0]
    assert track.clear_all and track.cover is None and tab.boxes['title'].text() == ''
    tab.revert_selected()
    assert not track.changed and tab.boxes['title'].text() == 'Fixture Title'


class FakeExportDialog:
    """Stands in for the export window: records what it was shown and answers with ``answer``."""
    shown = []
    answer = None

    keep = None             # a test can untick tracks: only those for which keep(track) is true are exported
    unsaved_when_shown = []

    def __init__(self, parent, ctx, target, tracks, *, explicit=False, **_naming):
        FakeExportDialog.shown.append((target, list(tracks), explicit))
        FakeExportDialog.unsaved_when_shown = [t.changed for t in tracks]
        self.tracks = [t for t in tracks if FakeExportDialog.keep is None or FakeExportDialog.keep(t)]

    def exec(self):
        return ui.QDialog.DialogCode.Accepted if FakeExportDialog.answer else ui.QDialog.DialogCode.Rejected

    def choice(self):
        name, cover, explicit = FakeExportDialog.answer
        return ui.ExportChoice(name, self.tracks, cover, explicit)


@pytest.fixture
def fake_dialog(monkeypatch):
    FakeExportDialog.shown = []
    FakeExportDialog.answer = None
    FakeExportDialog.keep = None
    monkeypatch.setattr(ui, 'ExportDialog', FakeExportDialog)
    return FakeExportDialog


def export_and_wait(qtbot, tab, target):
    tab.export(target)
    qtbot.waitUntil(lambda: not tab.busy() and 'export' not in tab.status.text().lower()
                    or 'exported' in tab.status.text() or 'cancelled' in tab.status.text(), timeout=60000)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)


def test_spotify_export_saves_first_then_exports_into_a_new_folder(qtbot, tab, sources, fake_dialog, fixture_dir):
    before = snapshot(sources)
    load(qtbot, tab, [sources / 'tone.flac', sources / 'tone.mp3'])
    tab.model.tracks[0].current['title'] = 'Edited'
    cover = (fixture_dir / 'red.jpg').read_bytes()
    fake_dialog.answer = ('My EP', cover, True)
    export_and_wait(qtbot, tab, logic.SPOTIFY)
    # The window opened first (the edit still unsaved); after it was confirmed the edit was saved, then exported.
    tagged = current_guard().root / safety.TAGGED
    target, shown, explicit = fake_dialog.shown[0]
    assert target is logic.SPOTIFY and not explicit and fake_dialog.unsaved_when_shown == [True, False]
    assert [t.path.parent for t in shown] == [tagged, sources] and not any(t.changed for t in shown)
    assert tags.read_tags(tagged / 'tone.flac').fields['title'] == 'Edited'
    folder = current_guard().root / safety.SPOTIFY / 'My EP'
    assert sorted(p.name for p in folder.iterdir()) == ['tone (1).mp3', 'tone.mp3']
    first = tags.read_tags(folder / 'tone.mp3')
    assert first.fields['title'] == 'Edited' and first.fields['explicit'] == 'Explicit'
    assert first.fields['album'] == 'Fixture Album' and first.cover_count == 1
    assert list((current_guard().root / safety.SPOTIFY).glob('*report*.txt'))
    assert 'exported 2' in tab.status.text() and 'My EP' in tab.status.text()
    assert tab.explicit_choice is True
    assert snapshot(sources) == before


def test_every_export_gets_its_own_folder(qtbot, tab, sources, fake_dialog):
    load(qtbot, tab, [sources / 'tone.m4a'])
    fake_dialog.answer = ('Single', None, False)
    export_and_wait(qtbot, tab, logic.APPLE)
    export_and_wait(qtbot, tab, logic.APPLE)
    apple = current_guard().root / safety.APPLE
    assert sorted(p.name for p in apple.iterdir() if p.is_dir()) == ['Single', 'Single (1)']
    assert [p.name for p in (apple / 'Single (1)').iterdir()] == ['tone.m4a']
    assert fake_dialog.shown[1][2] is False


def test_closing_the_export_window_saves_and_exports_nothing(qtbot, tab, sources, fake_dialog):
    """UX-01: Cancel means nothing was saved: the edit is still pending and no file was written anywhere."""
    load(qtbot, tab, [sources / 'tone.flac'])
    tab.model.tracks[0].current['genre'] = 'Jazz'
    export_and_wait(qtbot, tab, logic.APPLE)
    assert len(fake_dialog.shown) == 1 and tab.model.tracks[0].changed
    assert tab.model.tracks[0].current['genre'] == 'Jazz' and tab.model.tracks[0].path.parent == sources
    for folder in (safety.APPLE, safety.TAGGED):
        made = current_guard().root / folder
        assert not made.exists() or not any(made.iterdir())
    assert tab.status.text() == texts.EXPORT_CANCELLED_EDITS.format(target='Apple Music', count=1)


def test_unticked_tracks_are_not_saved_by_an_export(qtbot, tab, sources, fake_dialog):
    load(qtbot, tab, [sources / 'tone.flac', sources / 'tone.mp3'])
    for track in tab.model.tracks:
        track.current['genre'] = 'Jazz'
    fake_dialog.answer = ('Only FLAC', None, False)
    fake_dialog.keep = lambda track: track.path.suffix == '.flac'      # the MP3 is unticked in the window
    export_and_wait(qtbot, tab, logic.SPOTIFY)
    flac, mp3 = tab.model.tracks
    assert not flac.changed and flac.path.parent == current_guard().root / safety.TAGGED
    assert mp3.changed and mp3.path.parent == sources                  # untouched, edit still pending
    assert [p.name for p in (current_guard().root / safety.SPOTIFY / 'Only FLAC').iterdir()] == ['tone.mp3']


def test_a_file_that_cannot_be_saved_is_not_exported(qtbot, tab, sources, fake_dialog, monkeypatch):
    load(qtbot, tab, [sources / 'tone.flac', sources / 'tone.mp3'])
    tab.model.tracks[0].current['track'] = 'not a number'
    tab.model.tracks[1].current['title'] = 'Fine'
    asked = []
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: asked.append(a[2]) or False)
    fake_dialog.answer = ('Partial', None, False)
    export_and_wait(qtbot, tab, logic.SPOTIFY)          # the failure is named before anything is exported
    assert asked and 'tone.flac' in asked[0] and not (current_guard().root / safety.SPOTIFY).exists()
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    export_and_wait(qtbot, tab, logic.SPOTIFY)
    assert [t.path.name for t in fake_dialog.shown[1][1]] == ['tone.flac', 'tone.mp3']
    folder = current_guard().root / safety.SPOTIFY / 'Partial'
    assert [p.name for p in folder.iterdir()] == ['tone.mp3']


def test_export_window(qtbot, tab, sources, fixture_dir):
    from tools.library.export_ui import ExportDialog
    load(qtbot, tab, [sources / 'tone.flac', sources / 'tone.mp3'])
    tracks = tab.model.tracks
    dialog = ExportDialog(tab, tab.ctx, logic.APPLE, tracks, explicit=True)
    qtbot.addWidget(dialog)
    assert dialog.name.text() == 'Fixture Album' and dialog.explicit.isChecked()
    assert dialog.name.accessibleName() == 'Album or folder name' and dialog.tracks.accessibleName() == 'Tracks to export'
    names = {b.accessibleName() for b in dialog.findChildren(QPushButton) if b.accessibleName()}
    assert {'Select all tracks to export', 'Select no tracks to export'} <= names     # UX-08
    assert dialog.ok_button.isEnabled() and dialog.status.text() == '2 of 2 selected'
    assert str(current_guard().root / safety.APPLE / 'Fixture Album') in dialog.where.text()
    assert not dialog.album_note.isVisible() and dialog.album_note.text() == ''
    tracks[1].current['album'] = ''
    dialog._update()
    assert '1 song has no Album tag' in dialog.album_note.text()
    (current_guard().root / safety.APPLE / 'Fixture Album').mkdir(parents=True)
    dialog._update()
    assert 'Fixture Album (1)' in dialog.where.text() and 'already exists' in dialog.where.text()
    dialog.tracks.item(0).setCheckState(ui.Qt.CheckState.Unchecked)
    assert dialog.selected_tracks() == [tracks[1]]
    assert dialog.cover_picker.set_cover((fixture_dir / 'blue.png').read_bytes())
    dialog.explicit.setChecked(False)
    choice = dialog.choice()
    assert (choice.name, choice.tracks, choice.explicit) == ('Fixture Album', [tracks[1]], False) and choice.cover
    dialog.name.setText('  ')
    assert not dialog.ok_button.isEnabled()
    dialog.name.setText('X')
    dialog._check_all(False)
    assert not dialog.ok_button.isEnabled()


def test_export_name_suggestions(sources):
    one = logic.load_track(sources / 'tone.flac')
    assert logic.default_export_name([one]) == 'Fixture Album'
    one.current['album'] = ''
    assert logic.default_export_name([one]) == 'Fixture Title'
    one.current['title'] = ''
    assert logic.default_export_name([one]) == 'tone'
    two = logic.load_track(sources / 'tone.mp3')
    assert logic.default_export_name([one, two]) == ''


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


def test_disk_full_on_one_file_keeps_the_others_saved(qtbot, tab, sources, monkeypatch):
    import errno
    from pathlib import Path
    real = safety.OutputGuard.copy_in

    def copy_in(self, source, workspace, cancel=None):
        if Path(source).suffix == '.flac':
            raise OSError(errno.ENOSPC, 'No space left on device', str(workspace / Path(source).name))
        return real(self, source, workspace, cancel)

    monkeypatch.setattr(safety.OutputGuard, 'copy_in', copy_in)
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.m4a'])
    for t in tab.model.tracks:
        t.current['title'] = 'Saved?'
    tab.save(tab.model.tracks)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    mp3, flac, m4a = tab.model.tracks
    tagged = current_guard().root / safety.TAGGED
    assert mp3.path.parent == tagged and m4a.path.parent == tagged and not mp3.changed and not m4a.changed
    assert flac.status == texts.STATUS_FAILED and flac.changed and flac.path.parent == sources
    # v.8.10.0: the reason stays with the song (its tooltip, and Details…) until it is edited or saved
    why = tab.model.data(tab.model.index_of(flac, ui.STATUS_COLUMN), ui.Qt.ItemDataRole.ToolTipRole)
    assert flac.problem and why == f'{texts.STATUS_FAILED}: {flac.problem}'
    menu = tab.row_menu(flac)
    [details] = [a for a in menu.actions() if a.text() == core_texts.DETAILS_MENU]
    details.trigger()
    dialog = tab.findChild(DetailsDialog)
    assert flac.problem in dialog.text() and str(flac.path) in dialog.text() and 'Title: Saved?' in dialog.text()
    dialog.reject()
    with tab.editing([flac], 'Title'):
        flac.current['title'] = 'Again'
    assert flac.problem == '' and not flac.status
    assert texts.SAVE_RESULT.format(count=3, done=2, folder=safety.TAGGED, failed=1) == tab.status.text()


def test_play_sends_the_saved_file_and_mentions_unsaved_edits(qtbot, tab, sources):
    load(qtbot, tab, [sources / 'tone.mp3'])
    got = []
    tab.ctx.bus.play.connect(lambda paths, now: got.append((paths, now)))
    tab.play_selected()
    assert got == [] and tab.status.text() == texts.SELECT_TO_PLAY
    select_rows(tab, [0])
    tab.model.tracks[0].current['title'] = 'Changed but not saved'
    tab.play_selected(True)
    assert got == [([str(sources / 'tone.mp3')], True)]
    assert texts.PLAY_UNSAVED.format(count=1) in tab.status.text()
    tab.play_selected(False)
    assert got[-1] == ([str(sources / 'tone.mp3')], False)
    remove_when_free(sources / 'tone.mp3')
    tab.play_selected()
    assert len(got) == 2 and 'could not be found' in tab.status.text()


def remove_when_free(path, seconds=10):
    """Delete a test file. On Windows, a scanner or indexer can hold a new file for a moment ("in use by another
    process"), which failed this test now and then on GitHub. Wait for it to let go; if it never does, still fail."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            path.unlink()
            return
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


def make_album(folder, names):
    folder.mkdir()
    for name, source in names:
        shutil.copy(source, folder / name)
    return folder


def test_an_added_folder_is_one_closed_row_that_opens_to_its_tracks(qtbot, tab, sources):
    folder = make_album(sources / 'Album One', [('b.mp3', sources / 'tone.mp3'), ('a.flac', sources / 'tone.flac')])
    load(qtbot, tab, [folder, sources / 'tone.m4a'])
    model = tab.model
    assert model.rowCount() == 2                                   # the folder, and the file added by itself
    group = model.groups()[0]
    folder_index = model.index_of(group)
    assert model.data(folder_index) == 'Album One  ·  2 tracks'
    assert not tab.view.isExpanded(folder_index)                   # tracks are hidden until the arrow is clicked
    assert model.rowCount(folder_index) == 2 and [t.path.name for t in group.tracks] == ['a.flac', 'b.mp3']
    assert [t.path.name for t in model.tracks] == ['a.flac', 'b.mp3', 'tone.m4a']
    assert model.data(model.index(1, 0)) == 'tone.m4a' and model.parent(model.index(1, 0)).isValid() is False
    tab.view.expand(folder_index)
    child = model.index(0, 0, folder_index)
    assert model.data(child) == 'a.flac' and model.parent(child) == folder_index
    assert '3 tracks' in tab.counts.text()


def test_one_odd_file_does_not_keep_the_others_out(qtbot, tab, sources, monkeypatch):
    real = logic.load_track

    def load_track(path):
        if path.suffix == '.ogg':
            raise ValueError('odd')
        return real(path)
    monkeypatch.setattr(logic, 'load_track', load_track)
    load(qtbot, tab, [sources / 'tone.ogg', sources / 'tone.flac'])
    assert [t.path.name for t in tab.model.tracks] == ['tone.flac'] and 'Skipped 1' in tab.status.text()


def test_adding_a_folder_again_after_saving_does_not_bring_the_old_files_back(qtbot, tab, sources):
    """v.8.10.0: a saved row stands for its copy in Tagged and for the file it came from."""
    folder = make_album(sources / 'New', [('a.mp3', sources / 'tone.mp3'), ('b.flac', sources / 'tone.flac')])
    load(qtbot, tab, [folder])
    for track in tab.model.tracks:
        track.current['title'] = 'Clean'
    tab.save(tab.model.tracks)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    shutil.copy(sources / 'tone.ogg', folder / 'c.ogg')            # a new download in the same folder
    load(qtbot, tab, [folder])
    assert [t.path.name for t in tab.model.tracks] == ['a.mp3', 'b.flac', 'c.ogg']
    assert '2 already in the list' in tab.status.text()
    tab.accept_files([str(folder / 'b.flac')])                     # Edit tags in the Player, with the old file playing
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    assert tab.selected() == [tab.model.tracks[1]] and tab.model.tracks[1].current['title'] == 'Clean'


def test_choosing_a_folder_chooses_all_its_tracks_and_edits_reach_them(qtbot, tab, sources):
    folder = make_album(sources / 'Album One', [('x.mp3', sources / 'tone.mp3'), ('y.flac', sources / 'tone.flac')])
    load(qtbot, tab, [folder, sources / 'tone.m4a'])
    group = tab.model.groups()[0]
    tab.view.selectionModel().select(tab.model.index_of(group, 0),
                                     ui.QItemSelectionModel.SelectionFlag.ClearAndSelect | ui.QItemSelectionModel.SelectionFlag.Rows)
    assert [t.path.name for t in tab.selected()] == ['x.mp3', 'y.flac']
    assert tab.editor_heading.text() == 'Editing 2 songs'
    tab.boxes['title'].selectAll()
    qtbot.keyClicks(tab.boxes['title'], 'Whole folder')
    assert {t.current['title'] for t in group.tracks} == {'Whole folder'}
    assert tab.model.tracks[2].current['title'] != 'Whole folder'          # the file added by itself is untouched
    assert tab.model.data(tab.model.index_of(group, 0), ui.Qt.ItemDataRole.BackgroundRole) is not None
    assert tab.model.data(tab.model.index_of(group, 0)) == 'Album One  ·  2 tracks  ·  2 unsaved'   # seen although closed
    assert tab.view.isFirstColumnSpanned(0, ui.QModelIndex())


def test_removing_a_folder_removes_its_row_and_open_folders_stay_open(qtbot, tab, sources):
    one = make_album(sources / 'One', [('a.mp3', sources / 'tone.mp3'), ('b.flac', sources / 'tone.flac')])
    two = make_album(sources / 'Two', [('c.ogg', sources / 'tone.ogg'), ('d.m4a', sources / 'tone.m4a')])
    load(qtbot, tab, [one, two])
    first, second = tab.model.groups()
    tab.view.expand(tab.model.index_of(second))
    select_tracks(tab, [first.tracks[0]])
    tab.remove_selected()
    assert [t.path.name for t in tab.model.tracks] == ['b.flac', 'c.ogg', 'd.m4a']
    assert tab.view.isExpanded(tab.model.index_of(second)) and not tab.view.isExpanded(tab.model.index_of(first))
    select_tracks(tab, [first.tracks[0]])
    tab.remove_selected()
    assert tab.model.groups() == [second] and tab.model.rowCount() == 1
    tab.clear_list()
    assert tab.model.rowCount() == 0 and tab.model.tracks == []


def test_reordering_stays_inside_a_folder(qtbot, tab, sources):
    one = make_album(sources / 'One', [('a.mp3', sources / 'tone.mp3'), ('b.flac', sources / 'tone.flac'),
                                       ('c.ogg', sources / 'tone.ogg')])
    two = make_album(sources / 'Two', [('d.m4a', sources / 'tone.m4a')])
    load(qtbot, tab, [one, two, sources / 'tone.wav'])
    names = lambda: [t.path.name for t in tab.model.tracks]
    start = names()
    tab.reorder_button.setChecked(True)
    tab.toggle_reorder()
    mover = tab.model.groups()[0].tracks[0]
    select_tracks(tab, [mover])
    tab.move_selected_to(len(start))                           # the end of the whole list: another folder's place
    assert names() == start and 'inside their own folder' in tab.status.text()
    tab.move_selected_to(3)                                    # the end of its own folder
    assert [t.path.name for t in tab.model.groups()[0].tracks][-1] == mover.path.name
    assert tab.model.groups()[1].tracks[0].path.name == 'd.m4a' and names()[-1] == 'tone.wav'
    select_tracks(tab, [tab.model.groups()[0].tracks[0]])
    tab.move_selected_by(-1)                                   # already first in its folder: nothing happens
    before = names()
    tab.move_selected_by(-1)
    assert names() == before


def test_moving_a_song_numbers_only_its_own_album_in_its_own_folder(qtbot, tab, sources):
    one = make_album(sources / 'One', [('a.mp3', sources / 'tone.mp3'), ('b.flac', sources / 'tone.flac')])
    two = make_album(sources / 'Two', [('c.mp3', sources / 'tone.mp3'), ('d.flac', sources / 'tone.flac')])
    load(qtbot, tab, [one, two, sources / 'tone.wma'])
    first, second = (g.tracks for g in tab.model.groups())
    for track, number in zip([*first, *second], ('1/2', '2/2', '4/20', '9/20')):    # the same album in two folders
        track.current['track'] = track.original['track'] = number
    single = tab.model.tracks[-1]
    single.current.update(album='', track='')
    single.original.update(album='', track='')
    select_tracks(tab, [first[1]])
    tab.move_selected_by(-1)
    assert [t.current['track'] for t in tab.model.tracks] == ['1/2', '2/2', '4/20', '9/20', '']
    assert sum(t.changed for t in tab.model.tracks) == 2
    assert tab.status.text() == 'Moved 1 song. 2 track numbers changed. Save to write them.'


def test_sorting_keeps_each_folder_together(qtbot, tab, sources):
    one = make_album(sources / 'One', [('b.mp3', sources / 'tone.mp3'), ('a.flac', sources / 'tone.flac')])
    load(qtbot, tab, [sources / 'tone.wav', one, sources / 'tone.m4a'])
    tab.model.sort(0, ui.Qt.SortOrder.DescendingOrder)          # by file name, Z to A
    assert [n.path.name if not isinstance(n, ui.Group) else 'folder' for n in tab.model.nodes] == \
        ['tone.wav', 'folder', 'tone.m4a']
    assert [t.path.name for t in tab.model.groups()[0].tracks] == ['b.mp3', 'a.flac']
    tab.sort_by_album()
    assert [t.path.name for t in tab.model.groups()[0].tracks] == ['a.flac', 'b.mp3']


def test_a_cancelled_export_says_cancelled_and_counts_what_was_kept(qtbot, tab, sources, fake_dialog, monkeypatch):
    """UX-03: the files finished before Cancel are kept and counted, not reported as a failure."""
    load(qtbot, tab, [sources / 'tone.flac', sources / 'tone.wav', sources / 'tone.ogg'])
    fake_dialog.answer = ('Half done', None, False)
    folder = current_guard().folder('Spotify Export', 'Half done')
    kept = folder / 'tone.mp3'
    kept.write_bytes(b'mp3')
    report = folder / 'report.txt'
    report.write_bytes(b'report')

    def cancelled_export(tracks, target, guard, *, cancel=None, **kw):
        cancel.cancel()                 # the person pressed Cancel after the first file
        return [logic.Exported(tracks[0].path, path=kept)], report

    monkeypatch.setattr(logic, 'export_many', cancelled_export)
    export_and_wait(qtbot, tab, logic.SPOTIFY)
    text = tab.status.text()
    assert text.startswith('Spotify export cancelled: 1 exported') and '2 not exported' in text
    assert 'failed (see Activity)' not in text


def test_export_window_says_when_edits_will_be_saved(qtbot, tab, sources):
    from PySide6.QtCore import Qt
    from tools.library.export_ui import ExportDialog
    load(qtbot, tab, [sources / 'tone.flac', sources / 'tone.mp3'])
    tab.model.tracks[0].current['title'] = 'Edited'
    dialog = ExportDialog(tab, tab.ctx, logic.SPOTIFY, list(tab.model.tracks))
    qtbot.addWidget(dialog)
    assert dialog.ok_button.text() == 'Save edits and export' and not dialog.save_note.isHidden()
    assert dialog.save_note.text().startswith('1 ticked track has unsaved edits')
    dialog.tracks.item(0).setCheckState(Qt.CheckState.Unchecked)       # the edited one is unticked
    assert dialog.ok_button.text() == 'Export for Spotify' and dialog.save_note.isHidden()


def test_details_of_a_folder_name_its_failed_songs(qtbot, tab, sources):
    """v.8.10.0, Ctrl+I: a closed folder hides its rows, so its own Details say which songs failed and why."""
    folder = make_album(sources / 'Album One', [('x.mp3', sources / 'tone.mp3'), ('y.flac', sources / 'tone.flac')])
    load(qtbot, tab, [folder])
    tab.show_row_details()
    assert tab.status.text() == texts.SELECT_FOR_DETAILS and tab.findChild(DetailsDialog) is None
    bad = tab.model.tracks[1]
    bad.status, bad.problem = texts.STATUS_FAILED, 'the disk is full'
    tab.refresh()
    tab.view.setCurrentIndex(tab.model.index(0, 0))
    tab.show_row_details()
    dialog = tab.findChild(DetailsDialog)
    assert 'y.flac: the disk is full' in dialog.text() and 'x.mp3' not in dialog.text() and str(folder) in dialog.text()
    dialog.reject()
