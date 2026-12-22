"""Simpler Convert options, BPM & Key scope, and the output folder (UX-15, UX-16, UX-17 of the V3.85 UI audit)."""
import os

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from app.window import MainWindow
from core import safety
from tools.analyzer import logic as analyzer_logic
from tools.converter import logic as converter_logic

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    warnings = []
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: warnings.append(a))
    win = MainWindow()
    win.warnings = warnings
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


@pytest.fixture
def convert(qtbot, window):
    tab = window.tool_widgets['converter']
    window.show_tool('converter')
    qtbot.waitUntil(lambda: tab.engine is not None and not tab.busy(), timeout=20000)
    return tab


def choose(combo, text):
    index = combo.findText(text)
    assert index >= 0, text
    combo.setCurrentIndex(index)
    combo.activated.emit(index)


def shown(tab):
    return {key for key, (holder, _name, _control) in tab.fields.items() if holder.isVisibleTo(tab)} | (
        {'advanced'} if tab.advanced.isVisibleTo(tab) else set())


# ---------- UX-15: Convert ----------

def test_each_preset_shows_only_the_controls_that_apply(qtbot, convert):
    choose(convert.preset, 'FLAC')
    assert shown(convert) == {'preset', 'rate', 'channels'}
    choose(convert.preset, 'WAV / PCM')
    assert shown(convert) == {'preset', 'bits', 'rate', 'channels'}
    choose(convert.preset, 'MP3')
    assert shown(convert) == {'preset', 'mode', 'amount', 'rate', 'channels'}      # v.8.10.0: starts at 320 kbps
    choose(convert.mode, converter_logic.DEFAULT)
    assert shown(convert) == {'preset', 'mode', 'rate', 'channels'}          # the encoder default needs no number
    choose(convert.mode, converter_logic.BITRATE_MODE)
    assert shown(convert) == {'preset', 'mode', 'amount', 'rate', 'channels'}
    assert convert.fields['amount'][1].text() == 'Bitrate (kbps)'           # not "Value"
    choose(convert.mode, converter_logic.QUALITY_MODE)
    assert convert.fields['amount'][1].text() == 'Quality (0 to 9, lower is better)'
    choose(convert.preset, converter_logic.ADVANCED)                          # everything ffmpeg offers is still there
    assert {'advanced', 'encoder', 'muxer', 'extension'} <= shown(convert)


def test_a_wrong_number_is_pointed_at_in_the_form(qtbot, convert, sources):
    convert.load([sources / 'tone.wav'])
    qtbot.waitUntil(lambda: not convert.busy(), timeout=20000)
    choose(convert.preset, 'MP3')
    choose(convert.mode, converter_logic.BITRATE_MODE)
    convert.amount.setText('lots')
    convert.start()
    assert convert.note.text() == 'Bitrate must be a number (or Preserve), not “lots”.'
    assert convert.note.property('role') == 'error' and convert.amount.hasFocus()
    assert window_warnings(convert) == [] and not convert.busy()


def window_warnings(tab):
    return tab.window().warnings


def test_field_problems_name_their_field():
    with pytest.raises(converter_logic.FieldProblem) as problem:
        converter_logic.build_settings(converter_logic.Choice(preset='MP3', rate='fast'))
    assert problem.value.field == 'rate'
    with pytest.raises(converter_logic.FieldProblem) as problem:
        converter_logic.build_settings(converter_logic.Choice(preset=converter_logic.ADVANCED, encoder='flac',
                                                              muxer='flac', extension=''))
    assert problem.value.field == 'extension'


def test_check_ffmpeg_again_is_offered_when_ffmpeg_could_not_be_checked(qtbot, convert):
    assert convert.recheck_button.isHidden()
    convert._discovered(None)
    assert not convert.recheck_button.isHidden() and 'Check FFmpeg again' in convert.status.text()


# ---------- UX-16: BPM & Key ----------

def test_scope_note_says_what_copy_and_csv_leave_out():
    assert analyzer_logic.scope_note(12, 2, 0) == ('Copy and CSV include the 12 songs with a result; 2 that could not '
                                                   'be analyzed are left out.')
    assert analyzer_logic.scope_note(1, 1, 1) == ('Copy and CSV include the 1 song with a result; 1 that could not be '
                                                  'analyzed and 1 not analyzed yet are left out.')
    assert analyzer_logic.scope_note(3, 0, 0) == ''


# ---------- UX-17: the output folder ----------

def test_output_folder_checks(tmp_path):
    assert safety.check_output_folder('')[0] is None
    assert safety.check_output_folder('Music/Out')[1].startswith('Type the whole path')
    afile = tmp_path / 'notes.txt'
    afile.write_bytes(b'x')
    assert safety.check_output_folder(str(afile)) == (None, '“notes.txt” is a file, not a folder.')
    new = tmp_path / 'New output' / 'Inside'
    assert safety.check_output_folder(str(new) + os.sep) == (new, '')           # made when first used
    assert not new.exists()


def test_output_folder_problems_are_in_the_apps_language(tmp_path, monkeypatch):
    from core import language
    afile = tmp_path / 'notes.txt'
    afile.write_bytes(b'x')
    try:
        language.use(language.SPANISH)
        assert safety.check_output_folder('')[1].startswith('Escribe una carpeta')
        assert safety.check_output_folder('Music/Out')[1].startswith('Escribe la ruta completa')
        assert safety.check_output_folder(str(afile))[1] == '“notes.txt” es un archivo, no una carpeta.'
        monkeypatch.setattr(safety.os, 'access', lambda *a, **k: False)
        assert safety.check_output_folder(str(tmp_path / 'New'))[1].startswith('Esta app no tiene permiso')
    finally:
        language.use(language.ENGLISH)


def test_a_typed_folder_is_checked_and_the_change_explained(qtbot, window, isolated_settings, tmp_path):
    page = window.settings_page
    window.show_tool('settings')
    before = isolated_settings.get('output_root')
    page.output.setText('relative/folder')
    page.save_output()
    assert isolated_settings.get('output_root') == before                       # not used
    assert page.output_note.property('role') == 'error' and 'whole path' in page.output_note.text()
    target = tmp_path / 'B'
    page.output.setText(str(target))
    page.save_output()
    assert isolated_settings.get('output_root') == str(target)
    assert page.output_note.text().startswith('New jobs will use this folder. Files already made stay where they are')


def test_open_folder_opens_where_the_results_really_went(qtbot, convert, sources, isolated_settings, tmp_path,
                                                          monkeypatch):
    from tools.converter import ui
    old_root = isolated_settings.get('output_root')
    made = safety.current_guard().folder(safety.CONVERTED) / 'tone.flac'
    made.write_bytes(b'flac')
    convert.load([sources / 'tone.wav'])
    qtbot.waitUntil(lambda: not convert.busy(), timeout=20000)
    convert.items[0].output = made                                              # a job that finished in folder A
    isolated_settings.set('output_root', str(tmp_path / 'B'))                   # future output moved to B
    opened = []
    monkeypatch.setattr(ui, 'open_folder', lambda path, parent=None: opened.append(path))
    convert.open_results_folder()
    assert opened == [made.parent] and str(made.parent).startswith(old_root)
    convert.clear_list()
    convert.open_results_folder()                                               # nothing in the list: B's folder
    assert opened[-1] == safety.current_guard().folder(safety.CONVERTED) and str(opened[-1]).startswith(str(tmp_path / 'B'))
