"""Working through the Library's list from the keyboard: removing songs, going from song to song (v.8.10.0)."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from core.bus import Bus, busy_note
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui

pytestmark = pytest.mark.gui


def song(name: str, **fields) -> logic.Track:
    values = {key: '' for key in logic.FIELD_KEYS} | {'title': name} | fields
    return logic.Track(path=Path('Music', f'{name}.mp3'), format='MP3', kind='id3', can_explicit=True,
                       original=dict(values), current=dict(values))


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    """Folder A (a1, a2, a3), the loose songs x and y, folder B (b1, b2)."""
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1300, 800)
    widget.model.add([song('a1'), song('a2'), song('a3')], Path('Music', 'A'))
    widget.model.add([song('x'), song('y')])
    widget.model.add([song('b1'), song('b2')], Path('Music', 'B'))
    widget.show()
    qtbot.waitExposed(widget)
    widget.view.expandAll()
    return widget


def by(tab, *names):
    return [t for t in tab.model.tracks if t.path.stem in names]


def chosen(tab):
    return [t.path.stem for t in tab.selected()]


def current(tab):
    node = tab.model.node_at(tab.view.currentIndex())
    return node.folder.name if isinstance(node, ui.Group) else node.path.stem


@pytest.mark.parametrize('removed, after', [
    (['a1'], 'a2'), (['a2'], 'a3'), (['a3'], 'a2'), (['a1', 'a2'], 'a3'), (['x'], 'y'), (['b2'], 'b1'),
    (['a1', 'a2', 'a3'], 'x')])
def test_after_removing_songs_the_next_one_is_chosen(tab, removed, after):
    tab.view.select_nodes(by(tab, *removed))
    tab.remove_selected()
    assert chosen(tab) == [after] and current(tab) == after


def test_a_folder_is_never_chosen_by_removing_songs(tab):
    tab.view.select_nodes(by(tab, 'x', 'y'))
    tab.remove_selected()
    assert chosen(tab) == [] and current(tab) == 'B'                # Delete again does nothing by accident
    tab.remove_selected()
    assert len(tab.model.tracks) == 5
    tab.view.select_nodes(list(tab.model.tracks))
    tab.remove_selected()
    assert tab.model.tracks == [] and not tab.view.currentIndex().isValid()


def test_a_closed_folder_stays_closed_and_nothing_in_it_is_chosen(tab):
    tab.view.select_nodes(by(tab, 'a1'))
    tab.view.collapse(tab.model.index_of(tab.model.groups()[0]))
    tab.view.select_nodes(by(tab, 'a1'))
    tab.remove_selected()
    assert current(tab) == 'A' and chosen(tab) == [] and not tab.view.isExpanded(tab.view.currentIndex())


def test_nothing_is_removed_while_a_job_runs(tab):
    [first] = by(tab, 'a1')
    tab.view.select_nodes([first])

    def can_remove():
        [action] = [a for a in tab.row_menu(first).actions() if a.text() == texts.MENU_REMOVE]
        return action.isEnabled()
    assert can_remove()
    tab.set_busy(True)
    assert not can_remove()
    tab.remove_selected()
    assert len(tab.model.tracks) == 7 and tab.status.text() == busy_note(texts.TOOL_NAME, 'songs')
    tab.clear_list()
    assert len(tab.model.tracks) == 7
    tab.set_busy(False)
    tab.remove_selected()
    assert len(tab.model.tracks) == 6


def test_ctrl_down_and_up_go_from_song_to_song_in_the_same_box(qtbot, tab):
    ctrl = Qt.KeyboardModifier.ControlModifier
    [last_of_a] = by(tab, 'a3')
    tab.view.collapseAll()
    tab.view.select_nodes([last_of_a])
    box = tab.boxes['title']
    box.setFocus()
    box.selectAll()
    qtbot.keyClicks(box, 'New')
    qtbot.keyClick(box, Qt.Key.Key_Down, ctrl)
    assert chosen(tab) == ['x'] and current(tab) == 'x' and box.hasFocus() and box.selectedText() == 'x'
    qtbot.keyClicks(box, 'Two')                                     # typing replaces the title at once
    for _ in range(2):
        qtbot.keyClick(box, Qt.Key.Key_Down, ctrl)
    assert chosen(tab) == ['b1'] and tab.view.isExpanded(tab.model.index_of(tab.model.groups()[1]))
    assert [t.current['title'] for t in tab.model.tracks] == ['a1', 'a2', 'New', 'Two', 'y', 'b1', 'b2']
    for _ in range(2):
        qtbot.keyClick(box, Qt.Key.Key_Down, ctrl)
    assert chosen(tab) == ['b2'] and tab.status.text() == texts.LAST_SONG
    tab.view.select_nodes(by(tab, 'a1', 'a2'))
    qtbot.keyClick(box, Qt.Key.Key_Up, ctrl)
    assert chosen(tab) == ['a1', 'a2'] and tab.status.text() == texts.FIRST_SONG
    tab.undo()                                                      # each song's title is an edit of its own
    assert [t.current['title'] for t in by(tab, 'a3', 'x')] == ['New', 'x']


def test_alt_down_moves_songs_only_while_reordering(qtbot, tab):
    tab.window().activateWindow()
    qtbot.waitUntil(tab.isActiveWindow, timeout=5000)
    tab.view.setFocus()
    tab.view.select_nodes(by(tab, 'a1'))
    qtbot.keyClick(tab.view, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert [t.path.stem for t in tab.model.tracks][:3] == ['a1', 'a2', 'a3']
    tab.reorder_button.click()
    tab.view.setFocus()
    tab.view.select_nodes(by(tab, 'a1'))                            # (a plain arrow key until now: it chose a2)
    qtbot.keyClick(tab.view, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert [t.path.stem for t in tab.model.tracks][:3] == ['a2', 'a1', 'a3'] and chosen(tab) == ['a1']
    qtbot.keyClick(tab.view, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
    assert [t.path.stem for t in tab.model.tracks][:3] == ['a1', 'a2', 'a3']
