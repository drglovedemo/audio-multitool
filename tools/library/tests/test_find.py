"""The Find box and the chooser over the Library's list (v.8.10.0): only what is shown is ever selected or taken."""
from pathlib import Path

import pytest
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtWidgets import QMessageBox

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import find, logic, texts, ui


def song(name: str, covers: int = 1, **fields) -> logic.Track:
    values = {key: '' for key in logic.FIELD_KEYS} | fields
    return logic.Track(path=Path('Music', name), format='MP3', kind='id3', can_explicit=True, cover_count=covers,
                       original=dict(values), current=dict(values))


def test_what_matches():
    halo = song('01 halo.mp3', title='Halo', artist='Beyoncé', album='I Am')
    bare = song('track.mp3', covers=0)
    ask = lambda track, text='', kind='all': find.matches(track, find.folded(text).split(), kind)
    assert ask(halo, 'BEYONCE halo') and ask(halo, '01') and ask(halo, 'i am') and not ask(halo, 'halo adele')
    assert [ask(bare, kind=kind) for kind in find.KINDS] == [True, False, False, True, True, True, False]
    assert [ask(halo, kind=kind) for kind in find.KINDS] == [True, False, False, False, False, False, False]
    halo.current['album'] = ' '
    halo.cover = None                                               # the cover goes when it is saved
    assert ask(halo, kind='unsaved') and ask(halo, kind='no_album') and ask(halo, kind='no_cover')
    bare.cover = b'new'
    assert not ask(bare, kind='no_cover')
    halo.cover, halo.clear_all = logic.KEEP, True
    assert ask(halo, kind='no_cover')


def test_failed_and_several_with_the_same_title():
    names = ['Halo', 'HALO (Official Video)', 'Halo (Live)', 'Intro', '', '', '夜に駆ける', '夜に駆ける']
    songs = [song(f'{n}.mp3', title=title) for n, title in enumerate(names)]
    assert find.found(songs, [], 'same_title') == [songs[0], songs[1], songs[6], songs[7]]
    assert find.found(songs, ['official'], 'same_title') == [songs[1]]
    assert find.found(songs, [], 'failed') == []
    songs[3].status = texts.STATUS_FAILED
    assert find.found(songs, [], 'failed') == [songs[3]]
    songs[3].edited()                                               # changed since: no longer "failed"
    assert find.found(songs, [], 'failed') == []


pytestmark = pytest.mark.gui


@pytest.fixture
def songs():
    return [song('a.mp3', title='Halo', artist='Beyoncé'), song('b.mp3', title='Kerala', artist='Bonobo'),
            song('c.mp3', title='Cirrus', artist='Bonobo'), song('d.mp3', title='Luna', artist='Zoé'),
            song('e.mp3', title='Migration', artist='Bonobo')]


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch, songs):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(ui.LibraryTab, 'update_cover', lambda self, chosen: None)      # there are no files to read
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.model.add(songs[:3], Path('Music/One'))
    widget.model.add(songs[3:4], Path('Music/Two'))
    widget.model.add(songs[4:])
    widget.update_editor()
    return widget


def look_for(tab, text='', kind='all'):
    tab.find_bar.box.setText(text)
    tab.find_bar.kind.setCurrentIndex(tab.find_bar.kind.findData(kind))
    tab.find_bar._now()


def shown(tab) -> list[str]:
    """The songs' names by the rows the view really has."""
    model, names = tab.model, []
    for row in range(model.rowCount(QModelIndex())):
        index = model.index(row, 0)
        node = index.internalPointer()
        inside = [model.index(n, 0, index) for n in range(model.rowCount(index))]
        assert all(model.parent(child) == index for child in inside)
        names += [child.internalPointer().path.name for child in inside] if isinstance(node, ui.Group) else [node.path.name]
    return names


def test_only_the_songs_found_have_rows_and_the_folders_come_back_as_they_were(tab, songs):
    one, two = tab.model.groups()
    tab.view.expand(tab.model.index_of(one))
    tab.view.collapse(tab.model.index_of(two))
    look_for(tab, 'zoe')
    assert shown(tab) == ['d.mp3'] and tab.view.isExpanded(tab.model.index_of(two))
    look_for(tab, 'bonobo')
    assert shown(tab) == ['b.mp3', 'c.mp3', 'e.mp3'] and len(tab.model.tracks) == 5
    assert texts.SHOWN_COUNT.format(count=2, total=3) in tab.model.data(tab.model.index_of(one), Qt.ItemDataRole.DisplayRole)
    assert texts.SHOWN_COUNT.format(count=3, total=5) in tab.counts.text()
    tab.show_all()
    assert shown(tab) == ['a.mp3', 'b.mp3', 'c.mp3', 'd.mp3', 'e.mp3'] and not tab.finding
    assert tab.view.isExpanded(tab.model.index_of(one)) and not tab.view.isExpanded(tab.model.index_of(two))


def test_a_selection_never_holds_a_hidden_song(tab, songs):
    one = tab.model.groups()[0]
    tab.view.select_nodes(songs[:2])
    look_for(tab, 'bonobo')
    assert tab.selected() == [songs[1]]                             # Beyoncé is out of sight
    tab.view.select_nodes([one])
    assert tab.selected() == songs[1:3]
    tab.view.selectAll()
    assert tab.selected() == [songs[1], songs[2], songs[4]]
    tab.view.select_nodes([one])
    tab.remove_selected()
    assert tab.model.tracks == [songs[0], songs[3], songs[4]] and shown(tab) == ['e.mp3']
    tab.show_all()
    assert shown(tab) == ['a.mp3', 'd.mp3', 'e.mp3']


def test_with_nothing_selected_only_the_shown_songs_are_taken_and_the_buttons_say_how_many(tab, songs):
    with tab.editing([songs[0], songs[1]], 'x'):
        songs[0].current['genre'] = songs[1].current['genre'] = 'New'
    assert tab.wanted() == songs and tab.export_button.text().strip().startswith(texts.EXPORT_FOR)
    look_for(tab, 'bonobo')
    assert tab.wanted() == [songs[1], songs[2], songs[4]]
    say = lambda words, count: texts.WITH_COUNT.format(words=words, count=count)
    assert say(texts.EXPORT_FOR, 3) in tab.export_button.text() and say(texts.SEND_TO_CONVERT, 3) in tab.send_button.text()
    assert say(texts.SAVE_ALL, 2) in tab.save_all_button.text()     # also the hidden one, and it says so
    assert texts.HIDDEN_UNSAVED.format(count=1) in tab.save_all_button.toolTip()
    tab.show_all()
    assert '2' not in tab.save_all_button.text() and texts.HIDDEN_UNSAVED.format(count=1) not in tab.save_all_button.toolTip()


def test_an_edited_song_stays_until_the_next_search(tab, songs):
    look_for(tab, kind='no_album')
    assert len(shown(tab)) == 5
    tab.view.select_nodes([songs[3]])
    with tab.editing([songs[3]], 'x'):
        songs[3].current['album'] = 'Memo Rex'
    tab.update_editor()
    assert len(shown(tab)) == 5 and tab.selected() == [songs[3]]
    look_for(tab, kind='unsaved')
    assert shown(tab) == ['d.mp3']


def test_undo_of_a_hidden_song_shows_it(tab, songs):
    with tab.editing([songs[0]], 'x'):
        songs[0].current['title'] = 'New'
    look_for(tab, 'bonobo')
    tab.undo()
    assert not tab.finding and songs[0].current['title'] == 'Halo' and tab.find_bar.box.text() == ''


def test_next_song_reorder_and_numbering_while_finding(tab, songs):
    tab.reorder_button.click()
    assert tab.view.reorder
    look_for(tab, 'bonobo')
    assert not tab.view.reorder and not tab.reorder_button.isEnabled() and not tab.number_button.isEnabled()
    tab.view.select_nodes([songs[2]])
    assert not tab.number_button.isEnabled()
    tab.edit_next(1, 'title')
    assert tab.selected() == [songs[4]]                             # over the hidden Luna
    tab.edit_next(-1, 'title')
    assert tab.selected() == [songs[2]]
    tab.show_all()
    assert tab.reorder_button.isEnabled() and tab.number_button.isEnabled() and tab.selected() == [songs[2]]


def test_added_songs_are_in_sight(tab, songs):
    look_for(tab, 'zoe')
    new = song('f.mp3', title='Feather')
    tab.model.add([new])
    assert 'f.mp3' in shown(tab) and len(shown(tab)) == 6


def test_the_keys(qtbot, tab, songs):
    tab.show()
    tab.activateWindow()
    qtbot.waitUntil(tab.isActiveWindow, timeout=5000)
    tab.view.setFocus()
    qtbot.keyClick(tab.view, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    assert tab.find_bar.box.hasFocus()
    qtbot.keyClicks(tab.find_bar.box, 'luna')
    qtbot.waitUntil(lambda: shown(tab) == ['d.mp3'])                # by itself, a moment after the last letter
    qtbot.keyClick(tab.find_bar.box, Qt.Key.Key_Down)
    assert tab.view.hasFocus() and tab.selected() == [songs[3]]
    qtbot.keyClick(tab.view, Qt.Key.Key_Escape)
    assert not tab.finding and tab.selected() == [songs[3]] and tab.find_bar.close_button.isHidden()
    look_for(tab, 'nothing like it')
    assert shown(tab) == [] and tab.empty.text() == texts.FIND_NOTHING
    qtbot.keyClick(tab.find_bar.box, Qt.Key.Key_Escape)
    assert len(shown(tab)) == 5 and tab.empty.text() == texts.EMPTY_HINT


def test_the_row_is_only_there_with_songs(tab, songs):
    assert not tab.find_row.isHidden()
    look_for(tab, 'zoe')
    tab.view.select_nodes([songs[3]])
    tab.remove_selected()
    assert shown(tab) == [] and not tab.find_row.isHidden()         # the others are still there, only hidden
    tab.show_all()
    tab.view.selectAll()
    tab.remove_selected()
    assert tab.find_row.isHidden()
