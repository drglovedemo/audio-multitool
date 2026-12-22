"""The Library & Tags page's layout (redesign step 6): the shared toolbar, the tag tools on the editor's header line,
"Editing N songs · N not saved yet", edited cells tinted and "Unsaved" with a pencil (v.8.5.0), Save buttons dimmed until
there is something to save, one "Export for ▾" menu, the fields in two lined-up columns with the genre presets beside
Genre."""
import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QMessageBox

from core import theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from core.widgets import MenuButton
from tools.library import logic, texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch):      # every test runs in English and in Spanish
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1440, 900)           # the usual window: Spanish needs more room than English
    widget.show()
    qtbot.waitExposed(widget)
    return widget


@pytest.fixture
def loaded(qtbot, tab, sources):
    tab.load([sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.m4a'])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    return tab


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def select(tab, rows):
    model, selection = tab.view.model(), tab.view.selectionModel()
    selection.clearSelection()
    for row in rows:
        selection.select(model.index_of(model.tracks[row]),
                         selection.SelectionFlag.Select | selection.SelectionFlag.Rows)


def edit_title(tab, text):
    tab.boxes['title'].setText(text)
    tab.field_edited('title', text)


def test_the_toolbar_has_normal_adds_quiet_removes_and_the_page_tools_quiet_on_the_right(tab):
    for widget in (tab.add_files_button, tab.add_folder_button):
        assert widget.property('role') is None
    for widget in (tab.remove_button, tab.clear_button, tab.sort_button, tab.reorder_button, tab.columns_button):
        assert widget.property('role') == 'ghost'
    clear, sort, columns = (place(w, tab) for w in (tab.clear_button, tab.sort_button, tab.columns_button))
    assert sort.y() == clear.y() and sort.left() - clear.right() > 100        # a gap: the tools are a group of their own
    assert tab.width() - columns.right() < 60                                 # against the right edge


def test_the_tag_tools_sit_on_the_editors_header_line(loaded):
    tab = loaded
    heading = place(tab.editor_heading, tab)
    for widget in (tab.number_button, tab.revert_button, tab.clear_meta_button):
        assert widget.parent() is tab.editor and abs(place(widget, tab).center().y() - heading.center().y()) <= 2
    assert place(tab.number_button, tab).left() > place(tab.editor_hint, tab).right()
    assert tab.editor_heading.text() == texts.SELECT_SONGS
    select(tab, [0, 1])
    assert tab.editor_heading.text() == texts.EDITING.format(count=2)
    assert tab.editor_hint.text() == texts.CHANGES_KEPT
    edit_title(tab, 'New')
    assert tab.editor_hint.text() == texts.NOT_SAVED_YET.format(count=2)
    select(tab, [2])
    assert tab.editor_heading.text() == texts.EDITING.format(count=1)
    assert tab.editor_hint.text() == texts.NOT_SAVED_YET.format(count=2)


def test_save_buttons_wake_up_only_when_there_is_something_to_save(loaded):
    tab = loaded
    assert not tab.save_all_button.isEnabled() and not tab.save_selected_button.isEnabled()
    select(tab, [0])
    assert not tab.save_selected_button.isEnabled()
    edit_title(tab, 'Changed')
    assert tab.save_all_button.isEnabled() and tab.save_selected_button.isEnabled()
    select(tab, [1])                                       # this one has no edits: only Save all
    assert tab.save_all_button.isEnabled() and not tab.save_selected_button.isEnabled()
    select(tab, [0])
    tab.revert_selected()
    assert not tab.save_all_button.isEnabled() and not tab.save_selected_button.isEnabled()
    saves = place(tab.save_all_button, tab)
    assert tab.width() - saves.right() < 60 and tab.save_all_button.property('role') == 'primary'


def test_an_edited_cell_gets_the_warm_tint_and_the_row_says_unsaved(qtbot, loaded):
    """v.8.5.0 (style tile): only the edited cells are tinted, also while selected, and the Status column says
    "Unsaved" with a pencil (no accent edge any more)."""
    tab = loaded
    select(tab, [1])
    edit_title(tab, 'Edited')
    model = tab.model
    track, plain = model.tracks[1], model.tracks[0]
    title = ui.COLUMNS.index(next(c for c in ui.COLUMNS if c[0] == 'title'))
    artist = ui.COLUMNS.index(next(c for c in ui.COLUMNS if c[0] == 'artist'))
    background = Qt.ItemDataRole.BackgroundRole
    assert model.data(model.index_of(track, title), background) == QColor(theme.CHANGED)
    assert model.data(model.index_of(track, artist), background) is None          # not edited: not tinted
    assert model.data(model.index_of(plain, title), background) is None
    status = model.index_of(track, ui.STATUS_COLUMN)
    assert model.data(status) == texts.STATUS_UNSAVED and model.data(status, ui.STATUS_ROLE) == 'unsaved'
    assert model.data(model.index_of(plain, ui.STATUS_COLUMN), ui.STATUS_ROLE) is None
    assert isinstance(tab.view.itemDelegateForColumn(ui.STATUS_COLUMN), ui.StatusDelegate)
    qtbot.wait(20)
    image = tab.view.viewport().grab().toImage()          # selected, the edited cell keeps its tint
    ratio = image.width() / tab.view.viewport().width()
    cell = tab.view.visualRect(model.index_of(track, title))
    # the cell's top-left corner: tint only, clear of the words (a Mac draws larger text off screen)
    colour = QColor(image.pixel(round((cell.left() + 2) * ratio), round((cell.top() + 2) * ratio)))
    assert colour.name() == QColor(theme.CHANGED).name()


def test_one_export_for_menu_beside_play_and_send(loaded, monkeypatch):
    tab = loaded
    chosen = []
    monkeypatch.setattr(tab, 'export', chosen.append)
    assert isinstance(tab.export_button, MenuButton) and tab.export_button.text() == texts.EXPORT_FOR
    assert [a.text() for a in tab.export_button.menu.actions()] == ['Apple Music', 'Spotify']
    tab.apple_action.trigger()
    tab.spotify_action.trigger()
    assert chosen == [logic.APPLE, logic.SPOTIFY]
    play, send, export = (place(w, tab) for w in (tab.play_button, tab.send_button, tab.export_button))
    assert abs(play.center().y() - export.center().y()) <= 2 and play.center().y() == send.center().y()
    assert play.right() < send.left() < send.right() < export.left()
    assert not hasattr(tab, 'apple_button')                     # the two old buttons are gone
    tab.set_busy(True)
    assert not tab.export_button.isEnabled()
    tab.set_busy(False)


def test_the_fields_stand_in_two_columns_and_genre_presets_sit_beside_genre(loaded):
    tab = loaded
    names = [name for name, _field in tab.editor_cells]
    assert {place(n, tab).x() for n in names[0::2]} == {place(names[0], tab).x()}
    assert {place(n, tab).x() for n in names[1::2]} == {place(names[1], tab).x()}
    rows = {place(n, tab).y() for n in names}
    assert len(rows) == 5                                           # Title/Track … Album Artist/Explicit, BPM/Key
    track, disc, year = (place(tab.boxes[k], tab) for k in ('track', 'disc', 'date'))
    assert track.y() == disc.y() == year.y()                       # three short numbers share a cell
    genre, presets = place(tab.boxes['genre'], tab), place(tab.genre_presets, tab)
    assert abs(genre.center().y() - presets.center().y()) <= 2 and 0 <= presets.left() - genre.right() <= 8
    assert presets.width() < 60
    actions = tab.genre_presets.menu.actions()
    assert [a.text().replace('&&', '&') for a in actions] == list(logic.GENRES)      # Qt shows "&&" as "&"
    select(tab, [0])
    for number in (3, logic.GENRES.index('R&B/Soul')):
        actions[number].trigger()
        assert tab.model.tracks[0].current['genre'] == logic.GENRES[number]


def test_added_files_fade_in(qtbot, tab, sources, monkeypatch):
    """v.8.2.0: the rows of added files fade in (core.widgets.RowFadeIn), with the page's own row drawing kept."""
    from PySide6.QtCore import QObject
    from core import motion, widgets
    monkeypatch.setenv(motion.ENV, 'on')
    monkeypatch.setattr(widgets, 'ROW_FADE_QUIET', 0.0)
    [fade] = [child for child in tab.view.findChildren(QObject, 'RowFadeIn')]
    assert isinstance(tab.view.itemDelegate(), ui.ChangedRowDelegate)
    began = []
    tab.view.model().rowsInserted.connect(lambda *_: began.append(motion.running(fade, 'rows') is not None))
    tab.load([sources / 'tone.mp3', sources / 'tone.flac'])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    assert began and all(began)
    qtbot.waitUntil(lambda: fade._veil is None)                 # 200 ms later nothing is left


def test_a_remembered_sorting_also_sorts_the_songs_added_next_time(qtbot, loaded, sources):
    """The arrow must never stand over an unsorted list (CROSS-5)."""
    file = loaded.columns.keys.index('File')
    loaded.view.header().setSortIndicator(file, Qt.SortOrder.DescendingOrder)       # (what a click does)
    again = ui.LibraryTab(loaded.ctx)                       # the next start
    qtbot.addWidget(again)
    again.show()
    assert again.view.header().sortIndicatorSection() == file
    again.load([sources / 'tone.flac', sources / 'tone.m4a', sources / 'tone.mp3'])
    qtbot.waitUntil(lambda: not again.busy(), timeout=20000)
    assert [track.path.name for track in again.model.tracks] == ['tone.mp3', 'tone.m4a', 'tone.flac']
