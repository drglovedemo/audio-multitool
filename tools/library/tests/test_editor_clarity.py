"""Mixed values, edit markers, the export preview and reliable covers (UX-13, UX-14, UX-19 of the V3.85 UI audit)."""
import threading

import pytest
from PySide6.QtCore import QItemSelection, QItemSelectionModel, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core.album_form import CoverPicker
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui
from tools.library.export_ui import ExportDialog

pytestmark = pytest.mark.gui


def image_bytes(width, height) -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor('red'))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, 'PNG')
    return bytes(buffer.data())


# ---------- UX-19: the cover picker ----------

def test_an_unusable_image_keeps_the_previous_cover_shown_and_says_so(qtbot, tmp_path, monkeypatch):
    picker = CoverPicker('Cover', 'note')
    qtbot.addWidget(picker)
    good = image_bytes(40, 40)
    assert picker.set_cover(good)
    shown = picker.preview.pixmap().toImage()
    bad = tmp_path / 'notes.png'
    bad.write_bytes(b'not a picture')
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a, **k: (str(bad), ''))
    picker.choose_cover()
    assert picker.cover == good and picker.preview.pixmap().toImage() == shown       # what you see is what is used
    assert picker.message.text() == '“notes.png” is not an image this app can use. The previous cover is still selected.'
    assert picker.message.property('role') == 'error'
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a, **k: (str(tmp_path / 'gone.png'), ''))
    picker.choose_cover()                                       # a file that cannot be read: a message, no crash
    assert picker.message.text().startswith('Couldn’t read “gone.png”') and picker.cover == good


def test_the_spotify_cover_preview_shows_the_square_it_will_be_cropped_to(qtbot):
    picker = CoverPicker('Cover', 'note', square=True)
    qtbot.addWidget(picker)
    picker.set_cover(image_bytes(40, 30))
    assert picker.message.text() == 'Cropped to the centred square (30 × 30 of 40 × 30).'
    shown = picker.preview.pixmap()
    assert shown.width() == shown.height()
    picker.set_cover(image_bytes(1200, 1200))
    assert picker.message.text() == 'Made 1000 × 1000 (it is 1200 × 1200).'


# ---------- the Library page ----------

@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1300, 800)
    return widget


def load(qtbot, tab, paths):
    tab.load(paths)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)


def select(tab, tracks):
    selection = QItemSelection()
    for track in tracks:
        index = tab.model.index_of(track) if hasattr(tab.model, 'index_of') else None
        if index is None:
            row = tab.model.tracks.index(track)
            index = tab.model.index(row, 0)
        selection.select(index, index.siblingAtColumn(len(ui.COLUMNS) - 1))
    tab.view.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect
                                     | QItemSelectionModel.SelectionFlag.Rows)


def test_a_mixed_field_is_empty_says_so_and_changes_nothing_until_typed_in(qtbot, tab, sources):
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    first, second = tab.model.tracks
    first.current['artist'] = 'Someone Else'
    first.original['artist'] = 'Someone Else'           # as if the files really differ
    select(tab, [first, second])
    box = tab.boxes['artist']
    assert box.text() == '' and box.placeholderText() == 'Several values'           # v.8.5.0: short, as in the tile
    assert box.toolTip() == 'Multiple values — unchanged'
    assert 'multiple values' in box.accessibleName() and logic.KEEP_TEXT not in box.text()
    box.setFocus()
    tab.boxes['title'].setFocus()                       # focusing and leaving it changes nothing
    assert [t.current['artist'] for t in (first, second)] == ['Someone Else', 'Fixture Artist']
    assert not first.changed and not second.changed

    qtbot.keyClicks(box, 'Both')                        # typing sets only this field, on both tracks
    assert [t.current['artist'] for t in (first, second)] == ['Both', 'Both']
    assert first.current['title'] == first.original['title']
    assert tab.field_labels['artist'].text() == 'Artist •' and 'edited, not saved' in box.accessibleName()
    assert not tab.keep_actions['artist'].isHidden()           # shown in the box (the page itself is off-screen)
    assert tab.model.text(first, 'status') == texts.STATUS_UNSAVED

    tab.keep_actions['artist'].click()                # Keep individual values: each track gets its own back
    assert [t.current['artist'] for t in (first, second)] == ['Someone Else', 'Fixture Artist']
    assert tab.field_labels['artist'].text() == 'Artist' and tab.keep_actions['artist'].isHidden()

    box.selectAll()
    qtbot.keyClicks(box, 'x')
    qtbot.keyClick(box, Qt.Key.Key_Backspace)           # emptied: that tag is removed on both
    assert [t.current['artist'] for t in (first, second)] == ['', '']


def test_undoing_a_stray_letter_in_a_mixed_box_never_removes_the_field(qtbot, tab, sources):
    """v.8.10.0: Undo back to "Several values" gives every song its own value back; emptying the box still removes the
    tag, and the status line says from how many songs."""
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    first, second = tab.model.tracks
    first.current['title'] = first.original['title'] = 'Another Title'
    select(tab, [first, second])
    box = tab.boxes['title']
    qtbot.keyClicks(box, 'x')
    assert [t.current['title'] for t in (first, second)] == ['x', 'x']
    box.undo()                                          # the box's own Undo (also in its right-click menu)
    assert [t.current['title'] for t in (first, second)] == ['Another Title', 'Fixture Title']
    assert not first.changed and not second.changed and tab.keep_actions['title'].isHidden()

    qtbot.keyClicks(box, 'x')
    qtbot.keyClick(box, Qt.Key.Key_Backspace)           # typed and erased: removed on purpose, and said in words
    assert [t.current['title'] for t in (first, second)] == ['', '']
    assert tab.status.text() == 'Title will be removed from 2 songs when you save.'
    qtbot.keyClicks(box, 'New')
    assert tab.status.text() == ''                      # no longer true, so no longer said


def test_a_number_or_year_the_file_cannot_hold_is_said_while_typing(qtbot, tab, sources):
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    mp3, flac = tab.model.tracks
    select(tab, [mp3])
    box, year = tab.boxes['track'], tab.boxes['date']
    box.selectAll()
    qtbot.keyClicks(box, '3/')                          # only begun: nothing wrong yet
    assert tab.status.text() != texts.BAD_NUMBER.format(field='Track') and not box.property('error')
    qtbot.keyClick(box, Qt.Key.Key_Return)              # but it cannot stay like that
    assert tab.status.text() == 'Track must look like 3 or 3/12. It cannot be saved like this.' and box.property('error')
    qtbot.keyClicks(box, '9')
    assert tab.status.text() == '' and not box.property('error')
    qtbot.keyClicks(year, '20')
    assert not year.property('error')
    qtbot.keyClicks(year, 'x')
    assert year.property('error') and tab.status.text().startswith('Year must look like 2024')
    select(tab, [flac])
    assert not year.property('error')                   # another song: its year is fine
    select(tab, [mp3])
    assert year.property('error')                       # still wrong when coming back
    select(tab, [flac])
    qtbot.keyClicks(year, 'unknown')                    # a FLAC file takes any text as the year
    assert not year.property('error')


def test_revert_says_what_it_reverts(qtbot, tab):
    assert tab.revert_button.text() == 'Revert selected edits'
    assert 'all fields, the cover' in tab.revert_button.toolTip()


def test_a_late_cover_from_the_previous_selection_is_never_shown(qtbot, tab, sources, monkeypatch):
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    first, second = tab.model.tracks
    release = threading.Event()
    real = logic.preview_cover

    def slow_for_mp3(track):
        if track.path.suffix == '.mp3':
            release.wait(5)
            return None, 'MP3 cover'
        return None, 'FLAC cover'

    monkeypatch.setattr(logic, 'preview_cover', slow_for_mp3)
    select(tab, [first])
    assert tab.cover_caption.text() == texts.READING_COVER      # the window did not wait for the file
    select(tab, [second])
    qtbot.waitUntil(lambda: tab.cover_caption.text() == 'FLAC cover', timeout=5000)
    release.set()
    qtbot.wait(200)
    assert tab.cover_caption.text() == 'FLAC cover'
    monkeypatch.setattr(logic, 'preview_cover', real)


# ---------- UX-14: the export preview ----------

def test_export_preview_texts():
    mp3, flac = logic.ExportFacts('mp3'), logic.ExportFacts('flac', ['Lyrics', 'ReplayGain'])
    text = logic.export_preview(logic.SPOTIFY, [mp3, flac, logic.ExportFacts('flac', ['ReplayGain'])])
    assert text == ('1 of 3 are already MP3: they are copied as they are and keep their current quality. The other 2 '
                    'become MP3 320 kbps.\nNot carried over (no place for them in the export): Lyrics (1 song), '
                    'ReplayGain (2 songs).')
    assert logic.export_preview(logic.SPOTIFY, [mp3]).startswith('All 1 are already MP3')
    assert logic.export_preview(logic.APPLE, [flac]).startswith('Not carried over')
    assert logic.export_preview(logic.APPLE, [logic.ExportFacts('flac')]) == ''


def test_the_export_window_previews_copies_before_anything_is_written(qtbot, tab, sources):
    load(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    dialog = ExportDialog(tab, tab.ctx, logic.SPOTIFY, list(tab.model.tracks))
    qtbot.addWidget(dialog)
    qtbot.waitUntil(lambda: dialog.facts is not None, timeout=20000)
    assert dialog.preview.text().startswith('1 of 2 are already MP3: they are copied as they are')
    dialog.tracks.item(0).setCheckState(Qt.CheckState.Unchecked)       # only the FLAC: nothing is copied
    assert 'already MP3' not in dialog.preview.text()
    assert not (current_guard().root / 'Spotify Export').exists()
