"""BPM & Key's button layouts (core/buttonlayout.py, v.8.16.0). What every page shares is tested with Convert
(tools/converter/tests/test_button_layouts.py); here: this page's own buttons, and its BPM range, which is a drop-down."""
import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMenu

from core import fonts, theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.settings import ALL_LAYOUTS, BUTTON_LAYOUT
from core.toolkit import Context
from tools.analyzer import logic, texts, ui

pytestmark = pytest.mark.gui
WIDE = (1800, 1000)         # room for every layout, whatever the letters


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch, tmp_path):      # every test runs in English and in Spanish
    """The page with four songs, two of them analyzed."""
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', lambda self, ids: None)       # rows only; results are made up
    widget = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(*WIDE)
    widget.show()
    qtbot.waitExposed(widget)
    paths = [tmp_path / name for name in ('a.wav', 'b.wav', 'c.wav', 'd.wav')]
    for path in paths:
        path.write_bytes(b'RIFF')
    widget.load(paths)
    qtbot.waitUntil(lambda: not widget.busy() and len(widget.entries) == 4, timeout=20000)
    for entry in list(widget.entries.values())[:2]:
        widget._show_result(entry.id, logic.Result(entry.path, bpm=128, beat_strength=0.9, key='A minor', camelot='8A',
                                                   key_score=0.9, key_margin=0.9))
    settle(widget)
    return widget


def settle(tab):
    QApplication.processEvents()        # the layout's own "lay out again" waits for its turn
    tab.grab()


def choose(tab, layout):
    tab.ctx.settings.update_section(BUTTON_LAYOUT, analyzer=layout)        # what Settings does
    settle(tab)


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def lines(menu) -> dict:
    return {action.text(): action for action in menu.actions() if not action.isSeparator()}


def more(tab) -> dict:
    """The "…" menu as it opens now: words -> action."""
    tab.buttons.more.menu.aboutToShow.emit()
    return lines(tab.buttons.more.menu)


def name(tab, widget) -> str:
    """A button's line in a menu."""
    box = tab.buttons.groups.choices.get(widget)
    return (box.accessibleName() if box else widget.text()).replace('&', '&&')


def reached(tab) -> set:
    """Every button that is on the page, or a line of the "…" menu that is itself on the page."""
    menu = more(tab) if tab.buttons.more.isVisible() else {}
    return {b for b in tab.buttons.groups.all()
            if (b.isVisible() and tab.rect().contains(place(b, tab))) or name(tab, b) in menu}


@pytest.mark.parametrize('busy', [False, True])
@pytest.mark.parametrize('size', [(700, 480), (1024, 700), WIDE])
@pytest.mark.parametrize('layout', ALL_LAYOUTS)
def test_nothing_is_lost_in_any_layout(tab, layout, size, busy):
    tab.resize(*size)
    tab._set_busy(busy)
    settle(tab)
    classic = reached(tab)
    assert classic == {b for b in tab.buttons.groups.all() if busy or b is not tab.cancel_button}
    choose(tab, layout)
    assert reached(tab) == classic
    assert tab.start_button.isVisible() and tab.start_button.text()
    seen = [place(b, tab) for b in [*tab.buttons.groups.all(), tab.buttons.more] if b.isVisible()]
    assert all(not a.intersects(b) for n, a in enumerate(seen) for b in seen[n + 1:])       # none over another
    tab._set_busy(False)


def test_where_the_buttons_stand(tab):
    listed = lambda: place(tab.table, tab)
    choose(tab, 'top')
    assert all(place(b, tab).bottom() < listed().top() for b in tab.buttons.groups.all() if b.isVisible())
    choose(tab, 'side')
    column = [place(b, tab) for b in tab.buttons.groups.all() if b.isVisible()]
    assert all(rect.left() > listed().right() for rect in column)
    assert len({(rect.left(), rect.width()) for rect in column}) == 1           # the BPM range too: one tidy column
    assert column[-1] == place(tab.start_button, tab) and column == sorted(column, key=lambda rect: rect.top())
    choose(tab, 'minimal')
    assert [b for b in tab.buttons.groups.all() if b.isVisible()] == [tab.add_files_button, tab.start_button]


def test_classic_comes_back_exactly(tab):
    def places():
        settle(tab)
        return [(b.isVisible(), place(b, tab), b.toolTip()) for b in tab.buttons.groups.all()]
    before = places()
    for layout in ('top', 'side', 'minimal', 'classic'):
        choose(tab, layout)
    assert places() == before


def test_minimal_has_the_bpm_range_as_a_submenu(tab):
    choose(tab, 'minimal')
    choices = lines(more(tab)[texts.RANGE_LABEL].menu())
    assert list(choices) == [tab.range_box.itemText(i) for i in range(tab.range_box.count())]
    assert [words for words, action in choices.items() if action.isChecked()] == [tab.range_box.currentText()]
    choices['60–120'].trigger()
    assert tab.range_box.currentData() == '60–120' and logic.options()['bpm_range'] == '60–120'     # as in the drop-down
    assert tab.table.songs()[0].text(ui.BPM) == '64'                            # and the list shows it at once
    again = lines(more(tab)[texts.RANGE_LABEL].menu())
    assert [words for words, action in again.items() if action.isChecked()] == ['60–120']


def test_a_line_is_off_when_its_button_is(tab):
    choose(tab, 'minimal')
    menu = more(tab)
    assert menu[texts.COPY_COUNT.format(count=2)].isEnabled() and menu[texts.SAVE_TAGS_COUNT.format(count=2)].isEnabled()
    tab._set_busy(True)
    menu = more(tab)
    assert menu[texts.COPY_COUNT.format(count=2)].isEnabled() and not menu[texts.CLEAR].isEnabled()
    tab._set_busy(False)
    tab.clear_list()
    menu = more(tab)
    assert not menu[texts.COPY].isEnabled() and not menu[texts.SAVE_PLAYLIST].isEnabled()


@pytest.mark.parametrize('own_letters', [False, True])
@pytest.mark.parametrize('layout', ['top', 'side'])
def test_choosing_songs_moves_nothing(tab, layout, own_letters):
    """The main button says "Analyze 2 selected songs": it may grow, but no list, column or other word may jump. In the app's own
    letters too: narrower, so other widths are the tight ones."""
    if own_letters:
        fonts.load()
        tab.setFont(QApplication.font())
    choose(tab, layout)
    for width in range(1800, 700, -50):
        tab.resize(width, 1000)
        tab.table.clearSelection()
        settle(tab)
        others = [b for b in tab.buttons.groups.results if b is not tab.tags_button]       # (its number follows the choice)

        def now():
            settle(tab)
            return tab.buttons.shown, tab.table.geometry(), [b.text() for b in others]
        before = now()
        tab.table.selectAll()
        assert tab.start_button.text() == texts.ANALYZE_SELECTED.format(count=4)
        assert now() == before, width


@pytest.fixture
def mac_letters():
    """Letters whose widths are not whole pixels, as on a Mac."""
    fonts.load()
    before = QApplication.font()
    font = QFont(before)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    QApplication.setFont(font)
    yield
    QApplication.setFont(before)


def test_the_main_button_is_reckoned_to_the_pixel(mac_letters, tab):
    """v.8.16.1: on a Mac the room kept for its longest words was a pixel off, and choosing songs changed other words."""
    choose(tab, 'top')
    main, row = tab.start_button, tab.buttons.top
    words = [texts.ANALYZE, *(texts.ANALYZE_COUNT.format(count=n) for n in range(1, 60)),
             *(texts.ANALYZE_SELECTED.format(count=n) for n in range(1, 60))]
    needs = set()
    for text in words:
        main.setText(text)
        needs.add(main.sizeHint().width() + tab.buttons._spare())
    assert len(needs) == 1

    main.setText(texts.ANALYZE)
    tab.resize(WIDE[0] * 2, WIDE[1])
    tab.table.clearSelection()
    settle(tab)
    tight = row.one_line_width() + tab.buttons._top_margins()       # the narrowest page with every word on one line
    for width in range(tight - 3, tight + 4):
        tab.resize(width, WIDE[1])
        tab.table.clearSelection()
        settle(tab)
        before = [b.text() for b in tab.buttons.groups.results]
        tab.table.selectAll()
        settle(tab)
        assert [b.text() for b in tab.buttons.groups.results] == before, width


def test_a_narrow_top_bar_says_it_shorter_before_icons_stand_alone(tab):
    """Play and Open folder become icons first; the others, whose icons say less, get shorter words and only then none."""
    choose(tab, 'top')
    # ("Make a DJ set" is never called anything else, v.8.42.0: the messages name it so)
    short = [texts.MAKE_SET_COUNT.format(count=2), texts.COPY_SHORT + ' (2)', texts.SAVE_SHORT + ' (2)', texts.SAVE_PLAYLIST_SHORT,
             texts.SAVE_TAGS_SHORT + ' (2)']
    full = [texts.MAKE_SET_COUNT.format(count=2), texts.COPY_COUNT.format(count=2), texts.SAVE_COUNT.format(count=2), texts.SAVE_PLAYLIST,
            texts.SAVE_TAGS_COUNT.format(count=2)]
    plain = tab.buttons.groups.plain
    others = [b for b in tab.buttons.groups.results if b not in plain]
    seen = []
    for width in range(3000, 600, -50):
        tab.resize(width, 800)
        settle(tab)
        words = [b.text() for b in others]
        assert words in (full, short, [''] * 5), width
        assert words == full or not any(b.text() for b in plain), width
        if words != full:
            assert all(word == whole or b.toolTip().split('\n')[0] == whole for b, word, whole in zip(others, words, full))   # never lost
        seen.append(words)
    assert full in seen and short in seen and [''] * 5 in seen


def test_the_side_column_needs_room(tab):
    choose(tab, 'side')
    assert tab.buttons.shown == 'side'
    tab.resize(700, 1000)
    settle(tab)
    assert tab.buttons.shown == 'classic' and tab.range_box.isVisible()
    tab.resize(*WIDE)
    settle(tab)
    assert tab.buttons.shown == 'side'


def test_the_right_click_menu(tab, monkeypatch):
    opened = []

    class Menu(QMenu):
        def exec(self, *_):                 # (patching QMenu.exec itself does not reach the page: see tests/test_sendto.py)
            opened.append(list(lines(self)))
    monkeypatch.setattr(ui, 'QMenu', Menu)
    song = tab.table.visualItemRect(tab.table.songs()[0]).center()
    empty = QPoint(5, tab.table.viewport().height() - 5)
    assert tab.table.itemAt(empty) is None
    tab._context_menu(empty)
    assert not opened                                               # nothing under the mouse: no menu, as before
    tab._context_menu(song)
    choose(tab, 'minimal')
    tab._context_menu(song)
    tab._context_menu(empty)
    classic, on_song, on_empty = opened
    assert on_song[:len(classic)] == classic and texts.RANGE_LABEL in on_song and on_song.count(texts.PLAY) == 1
    assert on_empty[0] == texts.ADD_FOLDER and texts.PLAY in on_empty


def test_the_tab_key_goes_through_the_page_in_reading_order(tab):
    order, widget = [], tab.nextInFocusChain()
    while widget is not tab:
        order.append(widget)
        widget = widget.nextInFocusChain()
    at = [order.index(w) for w in (tab.add_files_button, tab.clear_button, tab.range_box, tab.table, tab.play_button,
                                   tab.tags_button, tab.start_button)]
    assert at == sorted(at)


def test_a_skin_with_wider_letters_keeps_every_button(qtbot, tab):
    try:
        for layout in ALL_LAYOUTS:
            theme.apply('light', skin='silver')
            choose(tab, layout)
            before = reached(tab)
            theme.apply('dark', skin='tracker')
            qtbot.wait(20)
            assert reached(tab) == before, layout
    finally:
        theme.apply('light', skin='silver')
        theme.plain()       # the other tests run without the app's style sheet (left on, Qt crashes in a later one)
