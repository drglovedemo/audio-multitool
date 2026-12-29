"""Library & Tags' button layouts (core/buttonlayout.py, v.8.16.0) and its rows that say it shorter in a narrow window."""
import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication, QMenu

from core import fonts, theme
from core.bus import Bus
from core.jobs import JobManager
from core.narrow import OneLine
from core.safety import current_guard
from core.settings import BUTTON_LAYOUT, BUTTON_LAYOUTS
from core.toolkit import Context
from tools.library import logic, texts, ui

pytestmark = pytest.mark.gui
WIDE = (1800, 1000)         # room for every layout, whatever the letters


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, tmp_path):      # every test runs in English and in Spanish
    """The page with four songs, two of them with an unsaved edit. In the app's own letters: with the hidden
    platform's much wider ones this page does not fit in the smallest window, whatever the layout."""
    fonts.load()
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(*WIDE)
    widget.show()
    qtbot.waitExposed(widget)
    values = {key: '' for key in logic.FIELD_KEYS} | {'title': 'Halo'}
    songs = [logic.Track(path=tmp_path / f'{n}.mp3', format='MP3', kind='id3', can_explicit=True, original=dict(values),
                         current=dict(values)) for n in range(4)]
    widget.model.add(songs)
    with widget.editing(songs[:2], 'x'):
        for song in songs[:2]:
            song.current['title'] = 'New'
    widget.refresh()
    settle(widget)
    return widget


def settle(tab):
    for _ in range(3):
        QApplication.processEvents()    # the layout's own "lay out again" waits for its turn
    tab.grab()


def test_the_scroll_bar_and_the_buttons_words_never_take_turns_for_ever(tab, monkeypatch):
    """Up to v.8.13.4: at widths where the words fitted only without the page's scroll bar, the bar took the words away, the
    page then fitted, the bar went, the words came back, and so on. (The Player had the same: v.8.15.0.)"""
    fits = []

    def fit(self, real=OneLine.fit):
        fits.append(self)
        if len(fits) < 300:                     # the old fault ends as a failed test, not as a crash
            real(self)
    monkeypatch.setattr(OneLine, 'fit', fit)
    content = tab.scroll.widget()
    for row in (tab.toolbar, tab.editor_head):
        tab.resize(*WIDE)
        settle(tab)
        words = row.sizeHint().width() + 2 * ui.PAGE_MARGIN
        for width in range(words - 6, words + 26, 4):
            for spare in range(-30, 40, 10):
                tab.resize(width, 900)
                settle(tab)
                strip = tab.height() - tab.scroll.height()
                fits.clear()
                tab.resize(width, content.minimumSizeHint().height() + strip + spare)
                settle(tab)
                assert len(fits) < 100, (width, spare)


def choose(tab, layout):
    tab.ctx.settings.update_section(BUTTON_LAYOUT, library=layout)         # what Settings does
    settle(tab)


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def lines(menu) -> dict:
    return {action.text(): action for action in menu.actions() if not action.isSeparator()}


def more(tab) -> dict:
    """The "…" menu as it opens now: words -> action."""
    tab.buttons.more.menu.aboutToShow.emit()
    return lines(tab.buttons.more.menu)


def everything(tab) -> list:
    return [*tab.buttons.groups.all(), *tab.buttons.groups.aside]


def reached(tab) -> set:
    """Every button that is on the page, or a line of the "…" menu that is itself on the page."""
    menu = more(tab) if tab.buttons.more.isVisible() else {}
    return {b for b in everything(tab)
            if (b.isVisible() and tab.rect().contains(place(b, tab))) or b.text().replace('&', '&&') in menu}


@pytest.mark.parametrize('busy', [False, True])
@pytest.mark.parametrize('size', [(760, 560), (1100, 700), WIDE])
@pytest.mark.parametrize('layout', BUTTON_LAYOUTS['library'])
def test_nothing_is_lost_in_any_layout(tab, layout, size, busy):
    tab.resize(*size)
    tab.set_busy(busy)
    settle(tab)
    classic = reached(tab)
    assert classic == {b for b in everything(tab) if busy or b is not tab.cancel_button}
    choose(tab, layout)
    assert reached(tab) == classic
    assert tab.save_all_button.isVisible() and tab.save_all_button.text()
    seen = [place(b, tab) for b in [*everything(tab), tab.buttons.more] if b.isVisible()]
    assert all(not a.intersects(b) for n, a in enumerate(seen) for b in seen[n + 1:])       # none over another
    tab.set_busy(False)


def test_no_top_bar_here(tab):
    """About twenty buttons do not fit in one bar: an old or hand-made setting that asks for it means Classic."""
    choose(tab, 'top')
    assert tab.buttons.shown == 'classic'


def test_where_the_buttons_stand(tab):
    listed = lambda: place(tab.view, tab)
    choose(tab, 'side')
    column = [place(b, tab) for b in tab.buttons.groups.all() if b.isVisible()]
    assert all(rect.left() > listed().right() for rect in column)
    assert len({(rect.left(), rect.width()) for rect in column}) == 1                       # one tidy column
    assert column[-1] == place(tab.save_all_button, tab) and column == sorted(column, key=lambda rect: rect.top())
    assert place(tab.keep_folders_box, tab).right() < column[0].left()                      # beside the status, as before
    choose(tab, 'minimal')
    assert [b for b in everything(tab) if b.isVisible()] == [tab.add_files_button, tab.save_all_button]
    assert tab.undo_button.isVisible() and tab.names_button.isVisible()                     # the editor keeps its own tools


def test_classic_comes_back_exactly(tab):
    def places():
        settle(tab)
        return [(b.isVisible(), place(b, tab), b.text(), b.toolTip(), b.accessibleName()) for b in everything(tab)]
    for width in (1800, 900):               # with every word, and with some buttons as icons
        choose(tab, 'classic')
        tab.resize(width, 1000)
        before = places()
        for layout in ('side', 'minimal', 'classic'):
            choose(tab, layout)
        assert places() == before


def test_classic_still_says_it_shorter_in_a_narrow_window(tab):
    tab.resize(*WIDE)
    settle(tab)
    assert tab.sort_button.text() == texts.SORT_BY_ALBUM and tab.save_all_button.text() == texts.SAVE_ALL
    tab.resize(660, 700)                    # (narrow also for the smaller letters a skin's test leaves behind)
    settle(tab)
    assert tab.sort_button.text() == '' and tab.sort_button.toolTip().startswith(texts.SORT_BY_ALBUM)
    assert tab.save_all_button.text() == texts.SAVE_ALL_SHORT and tab.save_all_button.toolTip().startswith(texts.SAVE_ALL)
    choose(tab, 'minimal')
    assert tab.save_all_button.text() == texts.SAVE_ALL and texts.SORT_BY_ALBUM in more(tab)        # there is room again


def test_buttons_with_a_menu_are_submenus_in_minimal(tab, monkeypatch):
    choose(tab, 'minimal')
    exported = []
    monkeypatch.setattr(tab, 'export', exported.append)
    export = lines(more(tab)[texts.EXPORT_FOR].menu())
    assert list(export) == ['Apple Music', 'Spotify']
    export['Spotify'].trigger()
    assert exported == [logic.SPOTIFY]
    hidden = {column for column in range(len(ui.COLUMNS)) if tab.view.isColumnHidden(column)}
    columns = lines(more(tab)[texts.COLUMNS_BUTTON].menu())
    assert list(columns) == list(lines(tab.columns.menu()))
    first = next(action for action in columns.values() if action.isCheckable() and action.isChecked())
    first.trigger()
    assert len({c for c in range(len(ui.COLUMNS)) if tab.view.isColumnHidden(c)} - hidden) == 1     # the list follows
    assert list(lines(more(tab)[texts.EXPORT_FOR].menu())) == ['Apple Music', 'Spotify']            # still there next time
    assert len(tab.export_button.menu.actions()) == 2


def test_lines_with_a_mark(tab):
    """Reorder and "Keep folders in Tagged" are on or off: their lines show it, and change it."""
    choose(tab, 'minimal')
    for words, widget in ((texts.REORDER, tab.reorder_button), (texts.KEEP_FOLDERS, tab.keep_folders_box)):
        line, was = more(tab)[words], widget.isChecked()
        assert line.isCheckable() and line.isChecked() == was
        line.trigger()
        assert widget.isChecked() != was and more(tab)[words].isChecked() != was
    assert tab.view.reorder and tab.ctx.settings.section('library')['keep_folders'] == tab.keep_folders_box.isChecked()


def test_a_line_is_off_when_its_button_is(tab):
    choose(tab, 'minimal')
    assert not more(tab)[texts.SAVE_SELECTED].isEnabled()                   # nothing selected
    tab.view.select_nodes(tab.model.tracks[:1])
    assert more(tab)[texts.SAVE_SELECTED].isEnabled()
    tab.set_busy(True)
    menu = more(tab)
    assert not menu[texts.CLEAR].isEnabled() and not menu[texts.EXPORT_FOR].isEnabled()
    tab.set_busy(False)


def test_the_right_click_menu(tab, monkeypatch):
    opened = []

    class Menu(QMenu):
        def exec(self, *_):                 # (patching QMenu.exec itself does not reach the page: see tests/test_sendto.py)
            opened.append(list(lines(self)))
    monkeypatch.setattr(ui, 'QMenu', Menu)
    song = tab.view.visualRect(tab.model.index_of(tab.model.tracks[0])).center()
    empty = QPoint(5, tab.view.viewport().height() - 5)
    assert tab.view.indexAt(song).isValid() and not tab.view.indexAt(empty).isValid()
    tab.context_menu(empty)
    assert not opened                                               # nothing under the mouse: no menu, as before
    tab.context_menu(song)
    choose(tab, 'minimal')
    tab.context_menu(song)
    tab.context_menu(empty)
    classic, on_song, on_empty = opened
    assert on_song[:len(classic)] == classic and len(on_song) == len(set(on_song)) and texts.EXPORT_FOR in on_song
    assert on_empty[0] == texts.ADD_FOLDER and texts.PLAY in on_empty


@pytest.mark.parametrize('width', [900, 1200, 1800])
def test_the_side_column_leaves_the_editor_its_room(tab, width):
    """The page fits itself to what the column leaves, not to the window; nothing scrolls sideways."""
    tab.resize(width, 1000)
    choose(tab, 'side')
    assert tab.buttons.shown == ('side' if tab.buttons.column.isVisible() else 'classic')
    assert tab._narrow == (tab.scroll.width() < ui.NARROW_PAGE)
    assert tab.scroll.widget().width() <= tab.scroll.viewport().width()
    choose(tab, 'classic')
    assert tab._narrow == (width < ui.NARROW_PAGE)


def test_the_tab_key_goes_through_the_page_in_reading_order(tab):
    order, widget = [], tab.nextInFocusChain()
    while widget is not tab:
        order.append(widget)
        widget = widget.nextInFocusChain()
    at = [order.index(w) for w in (tab.add_files_button, tab.clear_button, tab.sort_button, tab.columns_button, tab.view,
                                   tab.undo_button, tab.boxes['title'], tab.play_button, tab.save_all_button,
                                   tab.keep_folders_box)]
    assert at == sorted(at)


def test_a_skin_with_wider_letters_keeps_every_button(qtbot, tab):
    try:
        for layout in BUTTON_LAYOUTS['library']:
            theme.apply('light', skin='silver')
            choose(tab, layout)
            before = reached(tab)
            theme.apply('dark', skin='tracker')
            qtbot.wait(20)
            assert reached(tab) == before, layout
    finally:
        theme.apply('light', skin='silver')
        theme.plain()       # the other tests run without the app's style sheet (left on, Qt crashes in a later one)
