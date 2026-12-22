"""Library & Tags with 2,000 songs (v.8.10.0): typing, sorting and ticking must not ask the list about every row over and
over. The work is counted, not timed, so a slow computer never fails these."""
from collections import Counter
from pathlib import Path

import pytest
from PySide6.QtCore import QItemSelection, QItemSelectionModel, Qt
from PySide6.QtWidgets import QMessageBox

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import export_ui, logic, ui

pytestmark = pytest.mark.gui
SONGS = 2000
FEW = 500                   # "a handful per screenful": far below one question per song


def song(number: int, folder: str = 'Big', **fields) -> logic.Track:
    values = {key: '' for key in logic.FIELD_KEYS}
    values.update(title=f'Song {number * 7919 % SONGS}', artist=f'Artist {number % 40}', album=f'Album {number // 12}',
                  track=f'{number % 12 + 1}/12', **fields)
    return logic.Track(path=Path(folder, f'{number:04}.mp3'), format='MP3', kind='id3', can_explicit=True,
                       original=dict(values), current=dict(values))


@pytest.fixture
def asked(monkeypatch):
    """How often Qt asked the list's model for a row, a parent or a count."""
    counter = Counter()
    for name in ('parent', 'index', 'rowCount'):
        def counted(self, *args, name=name, real=getattr(ui.TrackModel, name)):
            counter[name] += 1
            return real(self, *args)
        monkeypatch.setattr(ui.TrackModel, name, counted)
    return counter


@pytest.fixture
def tab(qtbot, asked, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(ui.LibraryTab, 'update_cover', lambda self, chosen: None)      # there are no files to read
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1300, 800)
    widget.model.add([song(n) for n in range(SONGS - 10)], Path('Big'))
    widget.model.add([song(n, 'Loose') for n in range(SONGS - 10, SONGS)])
    widget.view.expandAll()
    widget.view.doItemsLayout()                 # Qt lays the rows out now, not in the middle of a test
    return widget


def work(asked, action) -> int:
    asked.clear()
    action()
    return sum(asked.values())


def test_selecting_and_typing_with_everything_selected_asks_little(qtbot, tab, asked):
    assert work(asked, tab.view.selectAll) < FEW
    assert len(tab.selected()) == SONGS
    assert work(asked, lambda: qtbot.keyClicks(tab.boxes['artist'], 'a')) < FEW
    assert {t.current['artist'] for t in tab.model.tracks} == {'a'}
    assert work(asked, tab.selected) == 0                   # nothing moved: the answer is kept
    qtbot.keyClicks(tab.boxes['artist'], 'bc')
    assert work(asked, tab.undo) < FEW and tab.status.text() == f'Undone: Artist on {SONGS} songs.'
    assert not any(t.changed for t in tab.model.tracks)


def test_sorting_with_everything_selected_costs_what_it_costs_with_nothing_selected(tab, asked):
    title = next(c for c, (key, _n, _w) in enumerate(ui.COLUMNS) if key == 'title')
    descending, ascending = Qt.SortOrder.DescendingOrder, Qt.SortOrder.AscendingOrder
    plain = work(asked, lambda: tab.model.sort(title, descending))
    tab.view.selectAll()
    current = tab.model.groups()[0].tracks[700]
    tab.view.selectionModel().setCurrentIndex(tab.model.index_of(current),
                                              QItemSelectionModel.SelectionFlag.NoUpdate)
    assert work(asked, lambda: tab.model.sort(title, ascending)) < plain + FEW
    assert len(tab.selected()) == SONGS and tab.selected() == tab.model.tracks          # in the new order
    assert tab.model.track_at(tab.view.currentIndex()) is current

    some = tab.model.tracks[3:1500:7]
    tab.view.select_nodes(some)
    tab.sort_by_album()
    assert set(map(id, tab.selected())) == set(map(id, some))


def test_moving_one_song_changes_only_its_album(tab):
    first = tab.model.groups()[0].tracks[600]
    tab.view.select_nodes([first])
    tab.move_selected_by(1)
    assert sum(t.changed for t in tab.model.tracks) == 2 and tab.selected() == [first]


def test_ticking_every_song_in_the_export_window_updates_it_once(qtbot, tab, monkeypatch):
    monkeypatch.setattr(logic, 'export_facts_many', lambda tracks, **k: [logic.ExportFacts() for _ in tracks])
    dialog = export_ui.ExportDialog(tab, tab.ctx, logic.APPLE, tab.model.tracks)
    qtbot.addWidget(dialog)
    updates = []
    real = dialog._update
    monkeypatch.setattr(dialog, '_update', lambda: updates.append(1) or real())
    dialog._check_all(False)
    assert len(updates) == 1 and dialog.selected_tracks() == [] and not dialog.ok_button.isEnabled()
    dialog._check_all(True)
    assert len(updates) == 2 and len(dialog.selected_tracks()) == SONGS
    dialog.tracks.item(0).setCheckState(Qt.CheckState.Unchecked)        # one tick by hand still updates the window
    assert len(updates) == 3 and dialog.status.text() == f'{SONGS - 1} of {SONGS} selected'


def test_selected_follows_folders_mixed_selections_and_the_list(tab):
    model, group = tab.model, tab.model.groups()[0]
    loose = model.tracks[-10:]

    def select(*blocks):
        chosen = QItemSelection()
        for first, last in blocks:
            chosen.select(model.index_of(first), model.index_of(last, len(ui.COLUMNS) - 1))
        tab.view.selectionModel().select(chosen, QItemSelectionModel.SelectionFlag.ClearAndSelect)

    select((group, group), (loose[2], loose[2]))            # a folder row is all its songs
    assert tab.selected() == group.tracks + [loose[2]]
    select((group.tracks[5], group.tracks[7]), (loose[0], loose[1]), (group.tracks[1], group.tracks[1]))
    assert tab.selected() == [group.tracks[1], *group.tracks[5:8], loose[0], loose[1]]
    select((group, group), (group.tracks[3], group.tracks[3]))      # the folder and one of its songs: once
    assert tab.selected() == group.tracks
    added = song(5000)
    model.add([added], group.folder)                        # a song added to the selected folder counts at once
    assert added in tab.selected()
    model.remove([added])
    assert tab.selected() == []
