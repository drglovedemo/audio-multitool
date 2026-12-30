"""Folders that open to show their songs: which folder a song came from, the shared list, and the
sidebar's list of recent folders."""
import shutil

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QPushButton

from app.window import MainWindow
from conftest import two_look_alikes
from core import folders, media, settings, theme
from core.foldertree import SORT_ROLE, FolderTree, GroupItem
from tools.library import logic as library
from tools.player import logic as player_logic


def touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'x')
    return path.resolve()


# --- which folder a song came from ------------------------------------------------------------------

@pytest.mark.parametrize('collect', [media.collect, library.collect])
def test_songs_found_in_an_added_folder_belong_to_it(tmp_path, collect):
    a1, a2 = touch(tmp_path / 'A' / '1.mp3'), touch(tmp_path / 'A' / 'sub' / '2.mp3')
    b1 = touch(tmp_path / 'B' / '1.mp3')
    loose, other_loose = touch(tmp_path / 'one.mp3'), touch(tmp_path / 'two.mp3')
    folder_of = {}
    files = collect([loose, tmp_path / 'A', other_loose, tmp_path / 'B'], folder_of=folder_of)[0]
    blocks = folders.group_by_folder(folder_of, files)
    assert blocks == [(None, [loose]), ((tmp_path / 'A').resolve(), [a1, a2]), (None, [other_loose]),
                      ((tmp_path / 'B').resolve(), [b1])]


@pytest.mark.parametrize('collect', [media.collect, library.collect])
def test_files_added_one_by_one_have_no_folder_even_when_their_folder_is_added(tmp_path, collect):
    inner = touch(tmp_path / 'Outer' / 'Inner' / 'x.mp3')
    other = touch(tmp_path / 'Outer' / 'Inner' / 'y.mp3')
    inner_folder = tmp_path / 'Outer' / 'Inner'
    folder_of = {}
    files = collect([inner, inner_folder, inner_folder.parent], folder_of=folder_of)[0]
    assert folders.group_by_folder(folder_of, files) == [(None, [inner]), (inner_folder.resolve(), [other])]


def test_names_that_only_look_alike_are_two_songs(tmp_path):
    two_look_alikes(tmp_path, b'x')
    assert len(media.collect([tmp_path])[0]) == 2
    assert len(media.collect([tmp_path, tmp_path / 'Masse.mp3', tmp_path])[0]) == 2       # still each one only once
    if (tmp_path / 'MASSE.mp3').exists():                       # Windows, most Macs: the same file in other capitals
        assert len(media.collect([tmp_path / 'MASSE.mp3', tmp_path / 'Masse.mp3'])[0]) == 1


def test_folder_title_and_counts(tmp_path):
    assert folders.folder_title(tmp_path / 'Album') == 'Album'
    assert folders.folder_title(tmp_path.anchor) == tmp_path.anchor
    assert folders.songs_text(1) == '1 song' and folders.songs_text(12) == '12 songs'


def test_folder_rows_count_songs_in_spanish(tree, tmp_path):
    from core import language
    language.use('es-MX')
    try:
        group = tree.add_group(tmp_path / 'Album')
        tree.add_song(['a', ''], object(), group)
        assert group.text(0).endswith('1 canción')
        tree.add_song(['b', ''], object(), group)
        assert group.text(0).endswith('2 canciones')
    finally:
        language.use('en')


# --- the shared list --------------------------------------------------------------------------------

@pytest.fixture
def tree(qtbot):
    widget = FolderTree(['Name', 'Value'], 'Test list')
    qtbot.addWidget(widget)
    return widget


def names(tree):
    return [song.text(0) for song in tree.songs()]


def test_a_folder_row_holds_its_songs_closed_and_choosing_it_chooses_them_all(tree, tmp_path):
    group = tree.group_for(tmp_path / 'Album')
    one, two, alone = object(), object(), object()
    tree.add_song(['a', ''], one, group)
    tree.add_song(['b', ''], two, group)
    tree.add_song(['c', ''], alone)
    assert group.text(0) == 'Album  ·  2 songs' and not group.isExpanded()
    assert tree.group_for(tmp_path / 'Album') is group                 # the same folder again: the same row
    assert names(tree) == ['a', 'b', 'c'] and tree.topLevelItemCount() == 2
    tree.setCurrentItem(group)
    assert tree.selected_payloads() == [one, two]
    tree.setCurrentItem(tree.song_for(alone))
    assert tree.selected_payloads() == [alone]


def test_removing_the_last_song_of_a_folder_removes_the_folder_row(tree, tmp_path):
    group = tree.group_for(tmp_path / 'Album')
    one, two = object(), object()
    tree.add_song(['a', ''], one, group)
    tree.add_song(['b', ''], two, group)
    tree.remove_payloads([one])
    assert group.text(0) == 'Album  ·  1 song' and tree.song_for(one) is None
    tree.remove_payloads([two])
    assert tree.topLevelItemCount() == 0
    assert tree.group_for(tmp_path / 'Album') is not group              # a fresh row, not the removed one
    tree.clear_all()
    assert tree.topLevelItemCount() == 0 and tree.songs() == []


def _shape(tree):
    """Every row as (text, children), in the order shown."""
    def rows(parent):
        return [(parent.child(i).text(0), rows(parent.child(i))) for i in range(parent.childCount())]
    return rows(tree.invisibleRootItem())


def _fill_nested(tree, tmp_path, start, count, existing=None):
    """Songs under Album/CD1 and Album/CD2 (nested folder rows), then one loose song."""
    album = existing or tree.add_group(tmp_path / 'Album')
    disc = tree.add_group(tmp_path / 'Album' / f'CD{start}', album)
    payloads = [object() for _ in range(count)]
    for number, payload in enumerate(payloads):
        tree.add_song([f'song {start}.{number}', ''], payload, disc)
    tree.add_song([f'loose {start}', ''], object())
    return album, payloads


def test_rows_added_together_are_the_rows_added_one_by_one(qtbot, tmp_path):
    """v.8.6.1: inside ``adding()`` rows go in together at the end and folder titles are written once."""
    one, together = FolderTree(['Name', 'Value'], 'One by one'), FolderTree(['Name', 'Value'], 'Together')
    qtbot.addWidget(one)
    qtbot.addWidget(together)
    inserts = []
    together.model().rowsInserted.connect(lambda *_: inserts.append(1))
    album_one, _ = _fill_nested(one, tmp_path, 1, 3)
    with together.adding():
        album_together, payloads = _fill_nested(together, tmp_path, 1, 3)
        assert together.song_for(payloads[0]) is not None       # known at once, before the rows go in
    assert len(inserts) == 1                                     # one insert for the whole batch
    _fill_nested(one, tmp_path, 2, 2, album_one)                 # more songs join the folder row already shown
    with together.adding():
        _fill_nested(together, tmp_path, 2, 2, album_together)
    assert _shape(together) == _shape(one)
    assert album_together.text(0) == 'Album  ·  5 songs' and album_together.child(1).text(0) == 'CD2  ·  2 songs'
    assert [song.text(0) for song in together.songs()] == [song.text(0) for song in one.songs()]


@pytest.mark.parametrize('order', [Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder])
def test_sorting_keeps_folders_on_top_and_sorts_the_songs_inside(tree, tmp_path, order):
    first, second = tree.group_for(tmp_path / 'Zed'), tree.group_for(tmp_path / 'Abe')
    for text, number, parent in (('m', 2, None), ('z', 9, None), ('b', 5, first), ('a', 7, first), ('q', 1, second)):
        song = tree.add_song([text, ''], object(), parent)
        song.setData(1, SORT_ROLE, number)
    tree.sortByColumn(1, order)
    top = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    assert [isinstance(item, GroupItem) for item in top] == [True, True, False, False]   # folders first, same order
    assert [item.folder.name for item in top[:2]] == ['Zed', 'Abe']
    inside = [song.text(0) for song in first.songs()]
    loose = [item.text(0) for item in top[2:]]
    assert (inside, loose) == (['b', 'a'], ['m', 'z']) if order == Qt.SortOrder.AscendingOrder else \
        (inside, loose) == (['a', 'b'], ['z', 'm'])


# --- the sidebar's recent folders -------------------------------------------------------------------

@pytest.fixture
def window(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    win = MainWindow()
    win.setStyleSheet(theme.QSS)
    qtbot.addWidget(win)
    return win


@pytest.mark.parametrize('tool', ['library', 'converter', 'analyzer', 'player'])
def test_add_folder_button_and_disclosure_arrow(qtbot, window, monkeypatch, tmp_path, fixture_dir, tool):
    album = tmp_path / 'Album'
    album.mkdir()
    shutil.copy(fixture_dir / 'tone.mp3', album / 'tone.mp3')
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', lambda *args: str(album))
    window.show_tool(tool)
    window.show()
    page = window.tool_widgets[tool]
    view = page.view if tool == 'library' else page.table
    add = next(button for button in page.findChildren(QPushButton) if button.text() == 'Add folder…')
    qtbot.mouseClick(add, Qt.MouseButton.LeftButton)
    model = view.model()
    qtbot.waitUntil(lambda: model.rowCount() == 1, timeout=30000)
    if tool == 'player':
        assert player_logic.recent_folders() == [album.resolve()]
    else:
        qtbot.waitUntil(lambda: not page.busy(), timeout=30000)
    folder = model.index(0, 0)
    song = model.index(0, 0, folder)
    assert folder.data().startswith('Album') and song.isValid()
    assert not view.isExpanded(folder) and view.visualRect(song).isEmpty()
    rect = view.visualRect(folder)
    arrow = QPoint(rect.left() - view.indentation() // 2, rect.center().y())
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=arrow)
    assert view.isExpanded(folder) and not view.visualRect(song).isEmpty()
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=arrow)
    assert not view.isExpanded(folder) and view.visualRect(song).isEmpty()


def test_only_the_player_has_a_recent_folders_arrow(window):
    player = window.tabs.stack.indexOf(window.tool_widgets['player'])
    assert list(window.tabs.menu_buttons) == [player]
    arrow = window.tabs.menu_buttons[player]
    assert arrow.toolTip() == 'Recently opened folders' and arrow.accessibleName() == 'Player: recently opened folders'


def test_the_menu_says_so_when_there_are_no_recent_folders(window):
    player = window.tabs.stack.indexOf(window.tool_widgets['player'])
    assert window.tabs.menu_entries(player) == [('No folders added yet', 'Folders you add in the Player show up here.', None)]


def test_picking_a_recent_folder_opens_the_player_and_adds_it(qtbot, window, tmp_path, fixture_dir):
    album = tmp_path / 'Rhythm & Blues'
    album.mkdir()
    shutil.copy(fixture_dir / 'tone.mp3', album / 'tone.mp3')
    player_logic.remember_folders([album])
    player = window.tool_widgets['player']
    index = window.tabs.stack.indexOf(player)
    window.tabs.setCurrentIndex(0)
    window.show()
    entries = window.tabs.menu_entries(index)
    assert [(text, tip) for text, tip, _ in entries] == [('Rhythm & Blues', str(album))]

    qtbot.mouseClick(window.tabs.menu_buttons[index], Qt.MouseButton.LeftButton)
    menu = QApplication.activePopupWidget()
    assert isinstance(menu, QMenu) and window.tabs.currentIndex() == 0
    [heading, action] = menu.actions()
    assert heading.text() == 'Recently opened folders' and not heading.isEnabled()      # v.8.30.0
    assert action.text() == 'Rhythm && Blues' and action.toolTip() == str(album)
    qtbot.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(action).center())
    assert window.tabs.currentWidget() is player                              # the Player page opened
    qtbot.waitUntil(lambda: len(player.table.songs()) == 1, timeout=30000)
    assert player.table.groups()[0].folder == album.resolve()
    assert not player.table.groups()[0].isExpanded()


def test_five_recent_folders_are_remembered_in_order_between_launches(isolated_settings, tmp_path):
    opened = [tmp_path / f'Album {n}' for n in range(6)]
    player_logic.remember_folders(opened)
    player_logic.remember_folders([opened[2]])
    settings.reset()
    assert player_logic.recent_folders() == [opened[2], opened[5], opened[4], opened[3], opened[1]]


def test_a_missing_recent_folder_is_taken_off_the_list(window, tmp_path):
    missing = tmp_path / 'Moved album'
    player_logic.remember_folders([missing])
    player = window.tool_widgets['player']
    player.open_recent_folder(missing)
    assert player_logic.recent_folders() == []
    assert 'Moved album' in player.status.text()


def test_a_menu_that_fails_shows_nothing_and_writes_to_the_log(window):
    class Broken:
        def sidebar_menu(self):
            raise RuntimeError('boom')
    lines = []
    window.sink.line.connect(lines.append)
    assert window._sidebar_menu_of(Broken())() == []
    assert any('boom' in line for line in lines)
    assert window._sidebar_menu_of(object()) is None


def test_player_import_keeps_nested_albums_and_removes_only_selected_branch(qtbot, window, tmp_path, fixture_dir):
    root = tmp_path / 'Music'
    names = ['Artist A/Album/song.mp3', 'Artist B/Album/song.mp3', 'loose.mp3']
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(fixture_dir / 'tone.mp3', path)
    player = window.tool_widgets['player']
    player.load([root])
    qtbot.waitUntil(lambda: len(player.queue.tracks) == 3, timeout=30000)
    group = player.table.groups()[0]
    assert group.text(0) == 'Music  ·  3 songs'
    artist = group.child(0)
    album = artist.child(0)
    assert artist.folder == root / 'Artist A' and album.folder == artist.folder / 'Album'
    assert group.child(1).child(0).folder == root / 'Artist B' / 'Album'
    assert group.child(2).payload.path == root / 'loose.mp3'
    for row in (group, artist, album):
        row.setExpanded(True)
    player._refill()
    group = player.table.groups()[0]
    artist = group.child(0)
    assert group.isExpanded() and artist.isExpanded() and artist.child(0).isExpanded()
    player.table.setCurrentItem(artist)
    player.remove_selected()
    assert [track.path for track in player.queue.tracks] == [root / name for name in names[1:]]
    assert player.table.groups()[0].text(0) == 'Music  ·  2 songs'


def test_a_listed_file_is_found_by_its_place_not_by_letters_that_look_alike(tmp_path):
    two_look_alikes(tmp_path, b'x')
    listed = media.Places([(tmp_path / 'Masse.mp3', 'first')])
    assert listed.get(tmp_path / 'Masse.mp3') == 'first' and tmp_path / 'Masse.mp3' in listed
    assert listed.get(tmp_path / 'Maße.mp3') is None and tmp_path / 'Maße.mp3' not in listed
    listed.add(tmp_path / 'Maße.mp3', 'second')
    assert (listed.get(tmp_path / 'Maße.mp3'), listed.get(tmp_path / 'Masse.mp3')) == ('second', 'first')
    if (tmp_path / 'MASSE.mp3').exists():               # a drive that does not tell capitals apart
        assert listed.get(tmp_path / 'MASSE.mp3') == 'first'
    assert media.Places([(tmp_path / 'gone.mp3', 1)]).get(tmp_path / 'gone.mp3') == 1
