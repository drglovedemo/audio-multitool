"""Convert's button layouts (core/buttonlayout.py, v.8.16.0): Classic, Top bar, Side column and Minimal, chosen in
Settings. In every one all of Classic's buttons can be reached, and none does more or less than in Classic."""
import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox

from core import theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.settings import ALL_LAYOUTS, BUTTON_LAYOUT
from core.toolkit import Context
from tools.converter import texts, ui

pytestmark = pytest.mark.gui
WIDE = (1700, 1000)         # room for every layout, whatever the letters


def make(qtbot, settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    widget = ui.ConverterTab(Context(settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(*WIDE)
    widget.show()
    qtbot.waitUntil(lambda: widget.engine is not None and not widget.busy(), timeout=20000)
    return widget


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch):      # every test runs in English and in Spanish
    return make(qtbot, isolated_settings, monkeypatch)


def settle(tab):
    QApplication.processEvents()        # the layout's own "lay out again" waits for its turn
    tab.grab()


def choose(tab, layout):
    tab.ctx.settings.update_section(BUTTON_LAYOUT, converter=layout)       # what Settings does
    settle(tab)


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def lines(tab) -> dict:
    """The "…" menu as it opens now: words -> action."""
    tab.buttons.more.menu.aboutToShow.emit()
    return {action.text(): action for action in tab.buttons.more.menu.actions() if not action.isSeparator()}


def reached(tab) -> set:
    """Every button that is on the page, or a line of the "…" menu that is itself on the page."""
    menu = lines(tab) if tab.buttons.more.isVisible() else {}
    return {b for b in tab.buttons.groups.all()
            if (b.isVisible() and tab.rect().contains(place(b, tab))) or b.text().replace('&', '&&') in menu}


@pytest.mark.parametrize('busy', [False, True])
@pytest.mark.parametrize('size', [(700, 480), (1024, 700), WIDE])
@pytest.mark.parametrize('layout', ALL_LAYOUTS)
def test_nothing_is_lost_in_any_layout(tab, layout, size, busy):
    tab.resize(*size)
    tab._set_busy(busy)
    settle(tab)
    classic = reached(tab)
    assert (tab.cancel_button in classic) == busy and tab.recheck_button not in classic
    choose(tab, layout)
    assert reached(tab) == classic
    assert tab.start_button.isVisible() and tab.start_button.text()
    seen = [place(b, tab) for b in [*tab.buttons.groups.all(), tab.buttons.more] if b.isVisible()]
    assert all(not a.intersects(b) for n, a in enumerate(seen) for b in seen[n + 1:])       # none over another
    tab._set_busy(False)


def test_a_layout_is_used_at_once_and_remembered(qtbot, tab, isolated_settings, monkeypatch):
    for layout in (*ALL_LAYOUTS[1:], ALL_LAYOUTS[0]):
        choose(tab, layout)
        assert tab.buttons.shown == layout
    choose(tab, 'minimal')
    assert make(qtbot, isolated_settings, monkeypatch).buttons.shown == 'minimal'


@pytest.mark.parametrize('bad', ['sideways', None, 5])
def test_an_unknown_layout_means_classic(tab, bad):
    choose(tab, bad)
    assert tab.buttons.shown == 'classic'


def test_classic_comes_back_exactly(tab):
    def places():
        settle(tab)
        return [(b.isVisible(), place(b, tab), b.text(), b.toolTip(), b.accessibleName()) for b in tab.buttons.groups.all()]
    before = places()
    for layout in ('top', 'side', 'minimal', 'classic'):
        tab.resize(760, 520) if layout == 'top' else tab.resize(*WIDE)
        choose(tab, layout)
    assert places() == before


def test_where_the_buttons_stand(tab):
    listed = lambda: place(tab.table, tab)
    choose(tab, 'classic')
    assert place(tab.add_files_button, tab).bottom() < listed().top() < listed().bottom() < place(tab.start_button, tab).top()
    choose(tab, 'top')
    assert all(place(b, tab).bottom() < listed().top() for b in tab.buttons.groups.all() if b.isVisible())
    choose(tab, 'side')
    column = [place(b, tab) for b in tab.buttons.groups.all() if b.isVisible()]
    assert all(rect.left() > listed().right() for rect in column) and len({rect.left() for rect in column}) == 1
    assert column[-1] == place(tab.start_button, tab) and column == sorted(column, key=lambda rect: rect.top())
    choose(tab, 'minimal')
    assert [b for b in tab.buttons.groups.all() if b.isVisible()] == [tab.add_files_button, tab.start_button]
    tab._say(texts.CONVERTED_INTO.format(count=5, folder='Converted'))
    settle(tab)
    assert abs(place(tab.status, tab).center().y() - place(tab.start_button, tab).center().y()) <= 2     # one line
    assert place(tab.status, tab).height() <= tab.start_button.height()                                  # and no higher


def test_a_narrow_top_bar_has_two_tidy_lines(tab):
    """The main button never stands alone on the second line: everything on the right goes there together. Cancel changes
    neither the lines nor the words."""
    choose(tab, 'top')
    groups, lines_seen = tab.buttons.groups, set()
    left, right = [*groups.add, *groups.edit, *groups.results], [*groups.own, *groups.finish]

    def rows(buttons):
        return {place(b, tab).top() for b in buttons if b.isVisible()}
    for width in range(1600, 500, -50):
        tab.resize(width, 700)
        settle(tab)
        if tab.buttons.top.two_lines_width() > width - 2 * ui.PAGE_MARGIN:
            break                               # narrower than any window: now it wraps where it must
        before = rows(left), rows(right), [b.text() for b in left + right]
        assert len(before[0]) == len(before[1]) == 1 and max(before[0]) <= min(before[1]), width
        lines_seen.add(len(before[0] | before[1]))
        tab._set_busy(True)
        settle(tab)
        assert (rows(left), rows(right), [b.text() for b in left + right]) == before, width
        tab._set_busy(False)
    assert lines_seen == {1, 2}


def test_the_side_column_needs_room(tab):
    choose(tab, 'side')
    assert tab.buttons.shown == 'side'
    tab.resize(640, 1000)                   # too narrow
    settle(tab)
    assert tab.buttons.shown == 'classic' and not tab.buttons.column.isVisible()
    tab.resize(*WIDE)
    settle(tab)
    assert tab.buttons.shown == 'side'
    tab.resize(1700, 260)                   # too low
    assert tab.buttons.shown == 'classic'
    assert tab.ctx.settings.section(BUTTON_LAYOUT)['converter'] == 'side'       # still the choice


@pytest.mark.parametrize('layout', ['top', 'side'])
def test_cancel_moves_nothing_but_itself(tab, layout):
    choose(tab, layout)
    tab.resize(1024, 700) if layout == 'top' else None
    settle(tab)
    before = {b: b.text() for b in tab.buttons.groups.all()}
    shown = tab.buttons.shown
    tab._set_busy(True)
    assert tab.cancel_button.isVisible() and tab.buttons.shown == shown
    assert {b: b.text() for b in tab.buttons.groups.all()} == before
    tab._set_busy(False)


def test_a_line_of_the_menu_is_its_button(tab, monkeypatch):
    choose(tab, 'minimal')
    menu = lines(tab)
    assert not menu[texts.PLAY].isEnabled()                         # nothing converted yet: off, as the button is
    assert texts.RECHECK not in menu and texts.CANCEL not in menu   # hidden, as the buttons are
    assert menu[texts.CLEAR].isEnabled() and menu[texts.CLEAR].toolTip() == tab.clear_button.toolTip()
    pressed = []
    tab.clear_button.clicked.connect(lambda: pressed.append('clear'))
    menu[texts.CLEAR].trigger()
    assert pressed == ['clear']
    tab._set_busy(True)
    assert not lines(tab)[texts.CLEAR].isEnabled()
    tab._set_busy(False)


def test_the_check_button_shows_in_every_layout_when_ffmpeg_is_missing(tab):
    for layout in ALL_LAYOUTS:
        choose(tab, layout)
        tab.engine = None
        tab._set_enabled()
        assert tab.recheck_button.isVisible(), layout


def test_minimal_adds_its_lines_to_the_right_click_menu(tab, monkeypatch):
    opened = []

    class Menu(QMenu):
        def exec(self, *_):                 # (patching QMenu.exec itself does not reach the page: see tests/test_sendto.py)
            opened.append([action.text() for action in self.actions() if action.text()])
    monkeypatch.setattr(ui, 'QMenu', Menu)
    tab._context_menu(QPoint(5, 5))                                 # an empty list: no menu, as before
    assert not opened
    choose(tab, 'minimal')
    tab._context_menu(QPoint(5, 5))
    assert [texts.ADD_FOLDER, texts.CONVERT_BESIDE] == [opened[0][0], opened[0][-1]]


def test_new_words_reach_a_button_that_stands_as_an_icon(tab):
    tab.resize(600, 700)                    # (narrow also for the smaller letters a skin's test leaves behind)
    choose(tab, 'top')
    assert tab.send_button.text() == '' and tab.send_button.toolTip().startswith(texts.SEND_ALL)
    tab.buttons.say(tab.send_button, texts.SEND_SELECTED)
    tab.buttons.fit()
    assert tab.send_button.text() == '' and tab.send_button.toolTip().startswith(texts.SEND_SELECTED)
    choose(tab, 'classic')
    assert tab.send_button.text() == texts.SEND_SELECTED and tab.send_button.accessibleName() == ''


def test_the_tab_key_goes_through_the_page_in_reading_order(tab):
    order, widget = [], tab.nextInFocusChain()
    while widget is not tab:
        order.append(widget)
        widget = widget.nextInFocusChain()
    at = [order.index(w) for w in (tab.add_files_button, tab.add_folder_button, tab.remove_button, tab.capabilities_button,
                                   tab.table, tab.preset, tab.open_button, tab.send_button, tab.start_button)]
    assert at == sorted(at)


def test_ctrl_o_works_in_every_layout(qtbot, tab, monkeypatch):
    from PySide6.QtGui import QShortcut
    asked = []
    monkeypatch.setattr(ui.QFileDialog, 'getOpenFileNames', lambda *a, **k: asked.append(1) or ([], ''))
    for number, layout in enumerate(ALL_LAYOUTS, 1):
        choose(tab, layout)
        [shortcut] = [s for s in tab.findChildren(QShortcut) if s.key().toString() == 'Ctrl+O']
        assert shortcut.isEnabled() and shortcut.parent() is tab            # not on a button that may be put away
        shortcut.activated.emit()
        assert len(asked) == number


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
