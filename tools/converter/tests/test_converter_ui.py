"""Convert tab in a hidden window."""
import shutil

import pytest
from PySide6.QtWidgets import QMessageBox

from conftest import ffmpeg, snapshot
from core import media, safety
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.converter import logic, texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    bus = Bus()
    ctx = Context(isolated_settings, JobManager(), bus, lambda line: None, current_guard)
    widget = ui.ConverterTab(ctx)
    qtbot.addWidget(widget)
    qtbot.waitUntil(lambda: widget.engine is not None and not widget.busy(), timeout=20000)
    return widget


def wait(qtbot, tab):
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)


def choose(combo, text):
    index = combo.findText(text)
    assert index >= 0, text
    combo.setCurrentIndex(index)
    combo.activated.emit(index)


def test_presets_drive_the_form(tab):
    assert tab.preset.currentText() == 'FLAC' and not tab.encoder.isEnabled()
    choose(tab.preset, 'MP3')
    assert (tab.encoder.currentText(), tab.muxer.currentText(), tab.extension.text()) == ('libmp3lame', 'mp3', 'mp3')
    assert [tab.mode.itemText(i) for i in range(tab.mode.count())] == logic.modes_for('libmp3lame')
    choose(tab.mode, logic.BITRATE_MODE)
    assert tab.amount.isEnabled()
    choose(tab.preset, 'WAV / PCM')
    assert tab.bits.isEnabled() and tab.mode.currentText() == logic.DEFAULT
    choose(tab.bits, '24')
    assert tab.encoder.currentText() == 'pcm_s24le'
    choose(tab.preset, logic.ADVANCED)
    assert tab.encoder.isEnabled() and tab.muxer.isEnabled() and tab.extension.isEnabled()
    assert logic.options()['preset'] == logic.ADVANCED


def test_each_format_remembers_its_own_bitrate(qtbot, tab):
    choose(tab.preset, 'MP3')
    assert (tab.mode.currentText(), tab.amount.text()) == (logic.BITRATE_MODE, '320')
    tab.amount.setText('256')
    tab.amount.textEdited.emit('256')
    choose(tab.preset, 'Opus')
    assert tab.amount.text() == '160'
    choose(tab.mode, logic.DEFAULT)
    choose(tab.preset, 'MP3')
    assert (tab.mode.currentText(), tab.amount.text()) == (logic.BITRATE_MODE, '256')
    choose(tab.mode, logic.QUALITY_MODE)
    assert tab.amount.text() == '0'                             # not the bitrate's number
    choose(tab.mode, logic.BITRATE_MODE)
    assert tab.amount.text() == '256'
    again = logic.options()
    assert logic.rate_for(again['rates'], 'MP3', 'libmp3lame') == (logic.BITRATE_MODE, '256')
    assert logic.rate_for(again['rates'], 'Opus', 'libopus')[0] == logic.DEFAULT      # still a choice


def test_convert_selected_stream_and_send_to_library(qtbot, tab, sources, tmp_path):
    before = snapshot(sources)
    multi = tmp_path / 'two.mka'
    ffmpeg('-i', sources / 'tone.wav', '-f', 'lavfi', '-i', 'sine=sample_rate=48000:duration=1',
           '-map', '0:a', '-map', '1:a', '-c:a', 'flac', multi)
    bad = tmp_path / 'notes.txt'
    bad.write_text('x')
    tab.load([sources / 'tone.flac', multi, bad])
    wait(qtbot, tab)
    assert len(tab.table.songs()) == 2 and '(+1 more)' in tab.table.songs()[1].text(1)
    tab.table.setCurrentItem(tab.table.songs()[1])
    assert tab.stream_box.count() == 2
    tab.stream_box.setCurrentIndex(1)
    tab._stream_chosen(1)
    tab.table.clearSelection()
    choose(tab.preset, 'MP3')
    choose(tab.mode, logic.BITRATE_MODE)
    tab.amount.setText('128')
    tab.amount.textEdited.emit('128')
    tab.start()
    wait(qtbot, tab)
    outputs = [item.output for item in tab.items]
    assert all(o and o.parent == current_guard().root / safety.CONVERTED for o in outputs)
    second = media.first_audio(media.probe(outputs[1]))
    assert second['codec_name'] == 'mp3' and second['sample_rate'] == '48000'
    assert tab.table.songs()[0].text(2).startswith('Done →')
    assert snapshot(sources) == before
    received = []
    tab.ctx.bus.files.connect(lambda target, paths: received.append((target, paths)))
    tab.send_to_library()
    assert received and received[0][0] == 'library' and len(received[0][1]) == 2


def test_many_finished_files_do_not_redo_the_buttons_one_by_one(qtbot, tab, sources, monkeypatch):
    tab.load([sources / 'tone.flac'])
    wait(qtbot, tab)
    calls = []
    real = tab.result_paths
    monkeypatch.setattr(tab, 'result_paths', lambda *a, **k: calls.append(1) or real(*a, **k))
    for _ in range(200):
        tab._output_made((tab.items[0], None, False), sources / 'tone.flac')
    assert not calls
    qtbot.waitUntil(lambda: tab.send_button.isEnabled(), timeout=2000)
    assert len(calls) == 1


def test_bad_combination_is_reported_per_file(qtbot, tab, sources):
    tab.load([sources / 'tone.wav'])
    wait(qtbot, tab)
    choose(tab.preset, logic.ADVANCED)
    tab.encoder.setCurrentText('flac')
    tab.muxer.setCurrentText('mp3')
    tab.extension.setText('mp3')
    tab.start()
    wait(qtbot, tab)
    assert tab.table.songs()[0].text(2).startswith('Failed')
    assert '1 failed' in tab.status.text()


def test_play_only_after_converting_and_sends_the_converted_files(qtbot, tab, sources):
    got = []
    tab.ctx.bus.play.connect(lambda paths, now: got.append((paths, now)))
    tab.accept_files([sources / 'tone.mp3'])
    wait(qtbot, tab)
    assert not tab.play_button.isEnabled()
    tab.play_outputs()
    assert got == [] and 'Convert the files first' in tab.status.text()
    tab.start()
    wait(qtbot, tab)
    assert tab.play_button.isEnabled()
    made = tab.items[0].output
    tab.play_outputs(True)
    tab.play_outputs(False)
    assert got == [([str(made)], True), ([str(made)], False)]
    made.unlink()                                       # moved or deleted afterwards: a plain message
    tab.play_outputs()
    assert len(got) == 2 and 'could not be found' in tab.status.text()


def test_an_added_folder_is_one_closed_row_that_opens_to_its_songs(qtbot, tab, sources, tmp_path):
    folder = tmp_path / 'Album One'
    folder.mkdir()
    for name in ('tone.mp3', 'tone.flac'):
        shutil.copy(sources / name, folder / name)
    tab.load([folder, sources / 'tone.wav'])
    wait(qtbot, tab)
    tree = tab.table
    assert tree.topLevelItemCount() == 2 and len(tree.groups()) == 1
    group = tree.groups()[0]
    assert group.text(0) == 'Album One  ·  2 songs' and not group.isExpanded()
    assert [song.text(0) for song in group.songs()] == ['tone.flac', 'tone.mp3']
    assert tree.topLevelItem(1).text(0) == 'tone.wav'             # a file added by itself is not in a folder
    tree.setCurrentItem(group)                                     # choosing the folder chooses all its songs
    assert tab._selected_rows() == [0, 1]
    tab.remove_selected()
    assert [item.path.name for item in tab.items] == ['tone.wav'] and tree.topLevelItemCount() == 1
    assert tree.groups() == []                                     # the emptied folder row goes too


def test_a_warning_status_is_shown_in_the_readable_warning_colour_not_the_dark_edit_tint(qtbot, tab, sources):
    from core import theme
    tab.load([sources / 'tone.wav'])
    wait(qtbot, tab)
    song = tab.table.songs()[0]
    tab._row_status(0, f'{texts.STATUS_WARNING} → tone.mp3: output is shorter than the original')
    assert song.foreground(2).color().name() == theme.WARNING
    assert song.foreground(2).color().name() != theme.CHANGED     # CHANGED is a background tint (1.5:1 on the table)
    tab._row_status(0, 'Failed: x')
    assert song.foreground(2).color().name() == theme.ERROR



def test_a_long_error_is_readable_in_details_without_hovering(qtbot, tab, sources, monkeypatch):
    """UX-09: right-click → Details… (or ⌘I / Ctrl+I) shows the whole status, where it went and the notes."""
    from core import details
    tab.load([sources / 'tone.wav'])
    wait(qtbot, tab)
    long = 'Failed: ffmpeg said: ' + 'Invalid data found when processing input. ' * 6
    tab._row_status(0, long)
    tab.items[0].notices.append('Cover art dropped: this format cannot hold one.')
    dialog = tab.show_row_details(tab.table.songs()[0])
    text = dialog.text()
    assert long.strip() in text and str(sources / 'tone.wav') in text and 'Cover art dropped' in text
    assert dialog.summary.text().startswith('tone.wav: Failed')
    assert isinstance(dialog, details.DetailsDialog)
    dialog.close()


def test_files_with_names_that_only_look_alike_are_both_listed(qtbot, tab, sources):
    pair = [sources / 'Masse.mp3', sources / 'Maße.mp3']
    for path in pair:
        path.write_bytes((sources / 'tone.mp3').read_bytes())
        tab.load([path])
        wait(qtbot, tab)
    assert [i.path for i in tab.items] == pair
