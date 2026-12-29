"""Download's button layouts (core/buttonlayout.py, v.8.17.0): Classic, Top bar, Side column and Minimal, chosen in
Settings. The links box and the format stay over the list in all of them, and all of Classic's buttons can be reached."""
import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication, QMenu

from core import theme
from core.bus import Bus
from core.jobs import JobManager
from core.settings import ALL_LAYOUTS, BUTTON_LAYOUT
from core.toolkit import Context
from tools.downloader import texts, ui

pytestmark = pytest.mark.gui
WIDE = (1800, 1000)         # room for every layout, whatever the letters


@pytest.fixture
def tab(in_language, qtbot, isolated_settings):         # every test runs in English and in Spanish
    from core.safety import current_guard
    widget = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(*WIDE)
    widget.show()
    settle(widget)
    return widget


def settle(tab):
    QApplication.processEvents()        # the layout's own "lay out again" waits for its turn
    tab.grab()


def choose(tab, layout):
    tab.ctx.settings.update_section(BUTTON_LAYOUT, downloader=layout)       # what Settings does
    settle(tab)


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def buttons_of(tab) -> list:
    return [*tab.buttons.groups.fixed, *tab.buttons.groups.all()]


def lines(tab) -> dict:
    """The "…" menu as it opens now: words -> action."""
    tab.buttons.more.menu.aboutToShow.emit()
    return {action.text(): action for action in tab.buttons.more.menu.actions() if not action.isSeparator()}


def reached(tab) -> set:
    """Every button that is on the page, or a line of the "…" menu that is itself on the page."""
    menu = lines(tab) if tab.buttons.more.isVisible() else {}
    return {b for b in buttons_of(tab) if (b.isVisible() and tab.rect().contains(place(b, tab)))
            or (hasattr(b, 'text') and b.text() and b.text().replace('&', '&&') in menu)}


def after_a_bad_day(tab):
    """Songs failed, were skipped and were cancelled: every button that only shows then."""
    from tools.downloader.logic import Result
    result = Result('https://example.com/a', skipped=2, errors=['x'])
    tab.results = {0: result, 1: result, 2: result}
    tab.failed_links, tab.skipped_links, tab.unfinished_links = {0}, {1}, {2}
    tab._update_force_button(False)


@pytest.mark.parametrize('state', ['quiet', 'busy', 'after a bad day'])
@pytest.mark.parametrize('size', [(700, 480), (1024, 700), WIDE])
@pytest.mark.parametrize('layout', ALL_LAYOUTS)
def test_nothing_is_lost_in_any_layout(tab, layout, size, state):
    tab.resize(*size)
    if state == 'after a bad day':
        after_a_bad_day(tab)
    tab._set_busy(state == 'busy')
    settle(tab)
    classic = reached(tab)
    assert (tab.cancel_button in classic) == (state == 'busy') and (tab.retry_button in classic) == (state == 'after a bad day')
    choose(tab, layout)
    assert reached(tab) == classic
    assert tab.start_button.isVisible() and tab.start_button.text()
    seen = [place(b, tab) for b in [*buttons_of(tab), tab.buttons.more] if b.isVisible()]
    assert all(not a.intersects(b) for n, a in enumerate(seen) for b in seen[n + 1:])       # none over another


def test_classic_comes_back_exactly(tab):
    def places():
        settle(tab)
        return [(b.isVisible(), place(b, tab), b.toolTip(), b.accessibleName(), getattr(b, 'text', str)())
                for b in buttons_of(tab)]
    before = places()
    for layout in ('top', 'side', 'minimal', 'classic'):
        tab.resize(760, 520) if layout == 'top' else tab.resize(*WIDE)
        choose(tab, layout)
    assert places() == before


def test_where_the_buttons_stand(tab):
    listed = lambda: place(tab.table, tab)
    groups = tab.buttons.groups
    shown = lambda buttons: [place(b, tab) for b in buttons if b.isVisible()]
    for layout in ALL_LAYOUTS:
        choose(tab, layout)
        assert all(place(tab.urls, tab).bottom() < rect.top() and rect.bottom() < listed().top()
                   for rect in shown(groups.fixed)), layout             # the format: always between the box and the list
    choose(tab, 'classic')
    assert place(tab.download, tab).bottom() < listed().top() and listed().bottom() < place(tab.folder_button, tab).top()
    choose(tab, 'top')
    assert all(rect.bottom() < listed().top() for rect in shown(groups.all()))
    choose(tab, 'side')
    column = shown(groups.all())
    assert all(rect.left() > listed().right() for rect in column) and len({rect.left() for rect in column}) == 1
    assert column[-1] == place(tab.download, tab)
    choose(tab, 'minimal')
    assert [b for b in groups.all() if b.isVisible()] == [tab.download]
    assert place(tab.buttons.more, tab).right() < place(tab.download, tab).left()


def test_a_narrow_top_bar_says_what_to_make_on_one_line_and_what_to_do_on_the_next(tab):
    choose(tab, 'top')
    groups, lines_seen = tab.buttons.groups, set()
    rows = lambda buttons: {round(place(b, tab).center().y() / 8) for b in buttons if b.isVisible()}     # (not equally high)
    for width in range(1700, 500, -50):
        tab.resize(width, 700)
        settle(tab)
        if tab.buttons.top.two_lines_width() > width - 2 * ui.PAGE_MARGIN:
            break                               # narrower than any window: now it wraps where it must
        words = lambda: [b.text() for b in groups.all() if hasattr(b, 'text')]
        before = rows(groups.fixed), rows(groups.all()), words()
        assert len(before[0]) == len(before[1]) == 1 and max(before[0]) <= min(before[1]), width
        lines_seen.add(len(before[0] | before[1]))
        tab._set_busy(True)                     # Cancel shows and Download says "Add": nothing else changes
        settle(tab)
        assert (rows(groups.fixed), rows(groups.all()), words()) == before, width
        tab._set_busy(False)
    assert lines_seen == {1, 2}


def test_a_line_of_the_menu_is_its_button(tab):
    choose(tab, 'minimal')
    menu = lines(tab)
    assert texts.CANCEL not in menu and texts.RETRY_FAILED not in menu          # hidden, as the buttons are
    assert menu[texts.OPEN_FOLDER].menu() is not None                           # it opens a menu: so does its line
    pressed = []
    tab.clear_button.clicked.connect(lambda: pressed.append('clear'))
    menu[texts.CLEAR_LIST].trigger()
    assert pressed == ['clear']
    after_a_bad_day(tab)
    assert texts.RETRY_FAILED_N.format(count=1) in lines(tab)
    tab._set_busy(True)
    assert not lines(tab)[texts.CLEAR_LIST].isEnabled()
    tab._set_busy(False)


def test_minimal_adds_its_lines_to_the_right_click_menu(tab, monkeypatch):
    opened = []

    class Menu(QMenu):
        def exec(self, *_):
            opened.append([action.text() for action in self.actions() if action.text()])
    monkeypatch.setattr(ui, 'QMenu', Menu)
    tab._context_menu(QPoint(5, 5))                                 # an empty list: no menu, as before
    assert not opened
    choose(tab, 'minimal')
    tab._context_menu(QPoint(5, 5))
    assert opened[0][0] == texts.OPEN_FOLDER and opened[0][-1] == texts.CLEAR_LIST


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
