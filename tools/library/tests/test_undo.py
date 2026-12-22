"""Undo and redo of unsaved edits in Library & Tags (v.8.10.0)."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core import tags
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui
from tools.library.history import History


def song(name: str, **fields) -> logic.Track:
    values = {key: '' for key in logic.FIELD_KEYS} | fields
    return logic.Track(path=Path('Music', name), format='MP3', kind='id3', can_explicit=True,
                       original=dict(values), current=dict(values))


# ---------- the history itself ----------

def edit(history, tracks, key, value, group=None):
    before = history.capture(tracks)
    for track in tracks:
        track.current[key] = value
    return history.record(key, before, group=group)


def test_steps_go_back_and_forward_and_a_new_edit_ends_redo():
    history, a, b = History(), song('a', genre='Rock'), song('b', genre='Pop')
    assert edit(history, [a, b], 'genre', 'Rock') == [b]            # only what really changed is kept
    edit(history, [a, b], 'artist', 'X')
    assert history.undo().count == 2 and (a.current['artist'], b.current['artist']) == ('', '')
    assert history.undo().tracks == [b] and b.current['genre'] == 'Pop' and history.undo() is None
    assert history.redo().what == 'genre' and b.current['genre'] == 'Rock'
    edit(history, [a], 'title', 'New')
    assert history.redo() is None and a.current['artist'] == ''


def test_typing_in_one_box_is_one_step_until_it_is_closed():
    history, a = History(), song('a', title='Old')
    for text in ('N', 'Ne', 'New'):
        edit(history, [a], 'title', text, group='title')
    assert len(history.done) == 1
    history.close()
    edit(history, [a], 'title', 'Newer', group='title')
    assert len(history.done) == 2
    history.undo()
    assert a.current['title'] == 'New'
    history.undo()
    assert a.current['title'] == 'Old'
    edit(history, [a], 'title', 'X', group='title')
    edit(history, [a], 'title', 'Old', group='title')               # typed back by hand: nothing to undo
    assert history.done == []


def test_an_edit_after_one_that_was_typed_back_never_joins_an_older_step():
    history, a, b = History(), song('a'), song('b')
    edit(history, [a], 'genre', 'Rock', group='genre')
    history.close()                                                 # another song is selected
    for text in ('x', '', 'y'):
        edit(history, [b], 'genre', text, group='genre')
    assert len(history.done) == 2
    history.undo()
    assert (a.current['genre'], b.current['genre']) == ('Rock', '')


def test_the_history_is_bounded_in_steps_and_in_pictures():
    history, a = History(steps=3, room=5000), song('a')
    for number in range(10):
        edit(history, [a], 'title', str(number))
    assert [s.changes[id(a)][1]['title'][1] for s in history.done] == ['7', '8', '9']
    for number in range(3):                                         # pictures of 3,000 bytes: only one fits
        before = history.capture([a])
        a.cover = bytes([number]) * 3000
        history.record('cover', before)
    assert len(history.done) == 1
    history.undo()
    assert a.cover == bytes([1]) * 3000


def test_saved_songs_leave_the_history():
    history, a, b = History(), song('a'), song('b')
    edit(history, [a], 'title', 'A')
    edit(history, [a, b], 'genre', 'Rock')
    history.forget([a])
    assert len(history.done) == 1 and history.undo().tracks == [b] and a.current['genre'] == 'Rock'


# ---------- the page ----------

@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1300, 800)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


@pytest.fixture
def three(tab):
    """Three songs in a folder, all selected; their titles, comments and numbers differ."""
    tracks = [song(f'{n}.mp3', title=f'Title {n}', artist='Same', album='Album', track=f'{n}/3', comment=f'c{n}')
              for n in (1, 2, 3)]
    tab.model.add(tracks, Path('Music'))
    tab.view.select_nodes(tracks)
    return tracks


def values(tracks, key):
    return [t.current[key] for t in tracks]


@pytest.mark.gui
def test_ctrl_z_in_a_box_undoes_the_typing_and_ctrl_y_brings_it_back(qtbot, tab, three):
    box = tab.boxes['title']
    box.setFocus()
    qtbot.keyClicks(box, 'Same title')
    assert values(three, 'title') == ['Same title'] * 3
    qtbot.keyClick(box, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert values(three, 'title') == ['Title 1', 'Title 2', 'Title 3'] and box.text() == ''
    assert box.placeholderText() == texts.MIXED_SHORT and not any(t.changed for t in three)
    assert tab.status.text() == 'Undone: Title on 3 songs.'
    qtbot.keyClick(box, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert values(three, 'title') == ['Same title'] * 3 and box.text() == 'Same title'
    assert tab.status.text() == 'Done again: Title on 3 songs.'


@pytest.mark.gui
def test_every_edit_can_be_undone_one_by_one(qtbot, tab, three, tmp_path, fixture_dir, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a, **k: (str(fixture_dir / 'red.jpg'), ''))
    for track in three:
        track.cover_count = 1

    def state():
        return [(dict(t.current), t.cover, t.clear_all) for t in tab.model.tracks], [t.path for t in tab.model.tracks]

    def reorder():
        tab.view.select_nodes([three[2]])
        tab.move_selected_by(-1)
        tab.view.select_nodes(three)

    def explicit():
        tab.explicit_box.setCurrentIndex(1)
        tab.explicit_chosen(1)

    steps = [state()]
    for action in (lambda: qtbot.keyClicks(tab.boxes['album'], 'x'), lambda: tab.genre_preset('Rock'), explicit,
                   tab.set_cover, tab.remove_cover, reorder, lambda: tab.clear_field('comment'), tab.number_tracks,
                   tab.revert_selected, tab.clear_metadata):
        action()
        if state() != steps[-1]:                    # (numbering 1, 2, 3 again changes nothing: not a step)
            steps.append(state())
    assert len(steps) >= 9 and not tab.redo_button.isEnabled()
    for wanted in reversed(steps[:-1]):
        tab.undo_button.click()
        assert state() == wanted
    assert not tab.undo_button.isEnabled() and not any(t.changed for t in three)
    tab.undo()
    assert tab.status.text() == texts.NOTHING_TO_UNDO
    for wanted in steps[1:]:
        tab.redo_button.click()
        assert state() == wanted


@pytest.mark.gui
def test_a_field_that_differs_can_be_removed_from_all_at_once(qtbot, tab, three):
    clear = tab.clear_actions['comment']
    assert not clear.isHidden() and tab.clear_actions['artist'].isHidden()       # only where the values differ
    tab.boxes['comment'].layout().activate()
    assert tab.boxes['comment'].width() - clear.geometry().right() < 12          # at the box's right end
    clear.click()
    assert values(three, 'comment') == ['', '', '']
    assert tab.status.text() == 'Comment will be removed from 3 songs when you save.'
    assert clear.isHidden() and not tab.keep_actions['comment'].isHidden()
    tab.keep_actions['comment'].click()
    assert values(three, 'comment') == ['c1', 'c2', 'c3'] and not clear.isHidden()

    menu = tab.boxes['track'].menu()                                # the small boxes have it in their right-click menu
    [action] = [a for a in menu.actions() if a.text() == 'Remove Track from 3 songs']
    action.trigger()
    assert values(three, 'track') == ['', '', '']
    [undo] = [a for a in tab.boxes['track'].menu().actions() if a.objectName() == 'edit-undo']
    undo.trigger()                                                  # the menu's Undo is the page's
    assert values(three, 'track') == ['1/3', '2/3', '3/3']


@pytest.mark.gui
def test_a_plain_date_reads_with_dashes_and_is_no_edit(tab, three):
    three[0].original['date'] = three[0].current['date'] = '20240531'
    tab.view.select_nodes(three[:1])
    column = [key for key, _name, _width in ui.COLUMNS].index('date')
    cell = tab.model.index_of(three[0], column)
    assert cell.data(Qt.ItemDataRole.ToolTipRole) == tab.boxes['date'].text() == '2024-05-31'
    assert cell.data() == '2024'                                    # the Year column has room for the year (VIS-6)
    tab.boxes['date'].editingFinished.emit()                        # looked at, not edited
    assert not three[0].changed


@pytest.mark.gui
def test_removing_covers_leaves_songs_without_one_alone(tab, three, fixture_dir):
    tab.remove_cover()
    assert not any(t.changed for t in three) and tab.status.text() == texts.NO_COVER_TO_REMOVE
    assert not tab.undo_button.isEnabled()
    logic.set_cover(three[:1], (fixture_dir / 'red.jpg').read_bytes())           # a new cover, not saved yet
    three[1].cover_count = 1
    tab.remove_cover()
    assert [t.cover for t in three] == [logic.KEEP, None, logic.KEEP] and [t.changed for t in three] == [False, True, False]
    assert tab.status.text() == texts.COVERS_REMOVED.format(count=2)


@pytest.mark.gui
@pytest.mark.parametrize('action', ['revert', 'edit', 'undo'])
def test_failed_goes_away_once_the_song_is_edited_or_reverted(qtbot, tab, three, action):
    qtbot.keyClicks(tab.boxes['date'], 'abcd')
    three[0].status = texts.STATUS_FAILED
    three[1].status = texts.STATUS_SAVED
    tab.refresh()
    assert tab.model.groups()[0].failed == 1
    {'revert': tab.revert_selected, 'edit': lambda: tab.genre_preset('Rock'), 'undo': tab.undo}[action]()
    assert three[0].status == '' and three[1].status == texts.STATUS_SAVED and tab.model.groups()[0].failed == 0


@pytest.mark.gui
def test_saving_empties_undo(qtbot, tab, sources):
    tab.load([sources / 'tone.mp3', sources / 'tone.flac'])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    tab.view.selectAll()
    tab.boxes['title'].selectAll()
    qtbot.keyClicks(tab.boxes['title'], 'New')
    first = tab.model.tracks[0]
    tab.save([first])
    assert tab.undo() is None and first.current['title'] == 'New'            # not while a save is running
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    tab.undo()
    assert tab.status.text() == 'Undone: Title on 1 song.' and first.current['title'] == 'New'
    assert tags.read_tags(first.path).fields['title'] == 'New' and not first.changed
