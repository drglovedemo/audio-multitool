"""The Tidy names… window and what the page does with its answer (v.8.10.0)."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QMessageBox

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui
from tools.library.tidy_ui import ARTIST_NEW, OTHERS, TITLE_NEW, TidyDialog

pytestmark = pytest.mark.gui


def song(name: str, **fields) -> logic.Track:
    values = {key: '' for key in logic.FIELD_KEYS} | fields
    return logic.Track(path=Path('Music', name), format='MP3', kind='id3', can_explicit=True,
                       original=dict(values), current=dict(values))


@pytest.fixture
def songs():
    return [song('a.mp3', title='Zoé - Soñé (Official Video)', artist='ZoéVEVO'),
            song('b.mp3', title='Bonobo - Kerala', artist='Some Label'),
            song('Zoé - Luna.mp3'),
            song('d.mp3', title='Fine', artist='Fine')]


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch, songs):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(ui.LibraryTab, 'update_cover', lambda self, chosen: None)      # there are no files to read
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.model.add(songs)
    widget.update_editor()
    return widget


def titles(dialog) -> list[tuple[str, str, bool]]:
    return [(item.text(TITLE_NEW), item.text(ARTIST_NEW), item.checkState(0) == Qt.CheckState.Checked)
            for item in dialog._rows()]


def test_only_songs_that_would_change_are_listed_and_a_guess_has_no_tick(qtbot, tab, songs):
    dialog = TidyDialog(tab, songs)
    qtbot.addWidget(dialog)
    assert titles(dialog) == [('Soñé', 'Zoé', True), ('Kerala', 'Bonobo', False), ('Luna', 'Zoé', True)]
    assert dialog.ok_button.text() == texts.TIDY_APPLY.format(count=2)
    assert texts.TIDY_GUESSES.format(count=1) in dialog.status.text()
    dialog._rows()[0].setCheckState(0, Qt.CheckState.Unchecked)
    dialog.switches['capitals'].setChecked(True)                    # a tick set by hand stays
    assert [ticked for *_names, ticked in titles(dialog)] == [False, False, True]
    dialog.none_button.click()
    assert not dialog.ok_button.isEnabled() and dialog.chosen() == []
    dialog.all_button.click()
    assert len(dialog.chosen()) == 3
    for box in dialog.switches.values():
        box.setChecked(False)
    assert dialog._rows() == [] and dialog.empty.isVisibleTo(dialog)
    assert all(not track.changed for track in songs)                # the window itself changes nothing


def test_find_and_replace_is_shown_before_enter_accepts_it(qtbot, tab, songs):
    dialog = TidyDialog(tab, songs[3:])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.find.setText('fine')
    dialog.replace.setText('Good')
    dialog.where.setCurrentIndex(dialog.where.findData('artist'))
    dialog.replace.setText('Better')
    dialog.accept()                                                 # typed a moment ago: shown first, not taken unseen
    assert dialog.isVisible() and titles(dialog) == [('', 'Better', True)]
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted and dialog.chosen() == [(songs[3], {'artist': 'Better'})]


def test_accepting_makes_unsaved_edits_that_undo_and_revert_take_back(tab, songs, monkeypatch):
    def run(self, answer=QDialog.DialogCode.Accepted):
        return answer
    monkeypatch.setattr(TidyDialog, 'exec', lambda self: QDialog.DialogCode.Rejected)
    tab.tidy_action.trigger()
    assert not any(track.changed for track in songs)
    monkeypatch.setattr(TidyDialog, 'exec', run)
    tab.tidy_action.trigger()                                       # nothing selected: all songs
    assert [t.current['title'] for t in songs] == ['Soñé', 'Bonobo - Kerala', 'Luna', 'Fine']
    assert [t.changed for t in songs] == [True, False, True, False]
    assert tab.status.text() == texts.TIDIED.format(count=2)
    tab.undo()
    assert not any(track.changed for track in songs)
    tab.view.select_nodes([songs[2]])
    tab.tidy_action.trigger()                                       # only the selected song
    assert [t.changed for t in songs] == [False, False, True, False] and tab.boxes['title'].text() == 'Luna'
    tab.revert_selected()
    assert songs[2].current['title'] == ''


def test_the_menu_waits_for_songs(tab, songs):
    assert tab.names_button.isEnabled()
    tab.set_busy(True)
    assert not tab.names_button.isEnabled()
    tab.set_busy(False)
    tab.model.remove(songs)
    tab.update_counts()
    assert not tab.names_button.isEnabled()


def test_albums_are_numbered_with_a_preview_and_one_undo(qtbot, tab, songs, monkeypatch):
    for track in songs:
        track.current['album'] = track.original['album'] = 'Disco'

    def answer(dialog):
        switches = dialog.switches
        for name in ('extras', 'split', 'fill'):
            switches[name].setChecked(False)
        assert not switches['totals'].isEnabled() and dialog._rows() == []
        switches['number'].setChecked(True)
        switches['totals'].setChecked(True)
        assert '1/4' in dialog._rows()[0].text(OTHERS)
        assert not any(track.changed for track in songs)
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(TidyDialog, 'exec', answer)
    tab.tidy_names()
    assert [track.current['track'] for track in songs] == ['1/4', '2/4', '3/4', '4/4']
    tab.undo()
    assert not any(track.changed for track in songs)


def test_no_numbering_while_find_hides_songs(qtbot, tab, songs):
    dialog = TidyDialog(tab, songs[:2], all_shown=False)
    qtbot.addWidget(dialog)
    assert not dialog.switches['number'].isEnabled() and not dialog.switches['totals'].isEnabled()
    assert dialog.switches['number'].toolTip() == texts.TIDY_NUMBER_FINDING
