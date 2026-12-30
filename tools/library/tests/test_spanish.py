"""Library & Tags in Spanish (v.8.4.0): what the code keeps apart from the words it shows. The 960×600 layout of the
page in both languages is in tests/test_layout.py and test_page_layout.py."""
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from core import settings
from core.bus import Bus, busy_note, intake_note
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1200, 800)
    widget.show()
    return widget


@pytest.fixture
def loaded(qtbot, tab, sources):
    tab.load([sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.m4a'])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    return tab


def test_hidden_columns_are_remembered_by_their_english_name_in_both_languages(tab):
    year = tab.columns.names.index(texts.FIELD_LABELS['date'])
    tab.columns.set_shown(year, False)
    assert settings.current().section('library')['hidden_columns'] == ['Album Artist', 'Disc', 'Year', 'Comment',
                                                                      'BPM', 'Key', 'Explicit', 'Cover', 'Format']
    assert tab.view.isColumnHidden(year)


def test_the_explicit_box_holds_the_tag_value_whatever_it_shows(qtbot, loaded):
    tab = loaded
    [song] = [t for t in tab.model.tracks if t.takes_explicit]          # the M4A
    tab.view.selectionModel().select(tab.model.index_of(song),
                                     tab.view.selectionModel().SelectionFlag.ClearAndSelect
                                     | tab.view.selectionModel().SelectionFlag.Rows)
    box = tab.explicit_box
    assert [box.itemData(i) for i in range(box.count())] == ['', 'Explicit', 'Clean']
    assert [box.itemText(i) for i in range(box.count())] == [texts.NONE_TEXT, texts.EXPLICIT_NAMES['Explicit'],
                                                             texts.EXPLICIT_NAMES['Clean']]
    box.setCurrentIndex(2)
    tab.explicit_chosen(2)
    assert song.current['explicit'] == 'Clean'
    assert tab.model.text(song, 'explicit') == texts.EXPLICIT_NAMES['Clean']


def test_a_failed_track_is_recognised_by_its_status_word(tab):
    track = logic.Track(path=Path('x.mp3'), format='MP3', kind='id3', can_explicit=True,
                        original={}, current={})
    track.status = texts.STATUS_FAILED
    group = ui.Group(track.path.parent)
    group.tracks = [track]
    group.recount()
    assert group.failed == 1
    assert texts.FAILED_COUNT.format(count=1) in group.title()


def test_the_notes_after_adding_files_follow_the_language(in_language):
    assert intake_note(3, 0, 0).startswith('Added' if in_language == 'en' else 'Se agregaron')
    assert texts.TOOL_NAME in busy_note(texts.TOOL_NAME)
