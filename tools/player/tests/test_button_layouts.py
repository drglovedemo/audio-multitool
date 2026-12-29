"""The Player's button layouts (tools/player/layouts.py, v.8.17.0): Classic, Top bar, Bottom bar, Side column and Minimal.
In every one all of Classic's buttons can be reached, the play buttons stand in the middle and nothing takes turns for ever."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication

from core import theme
from core.narrow import OneLine
from core.settings import BUTTON_LAYOUT, BUTTON_LAYOUTS
from tools.player import coversize, layouts, logic, texts
from tools.player.tests.test_cover_size import settle, slide
from tools.player.tests.test_ui import fill, make_tab     # noqa: F401 (a fixture)

pytestmark = pytest.mark.gui
ALL = BUTTON_LAYOUTS['player']
PLACES = 'left', 'centre', 'right'
WIDE = 1900, 1100           # room for every layout, whatever the letters


@pytest.fixture
def tab(qtbot, make_tab):                           # noqa: F811
    page = make_tab()
    page.resize(*WIDE)
    page.show()
    fill(page, 'a.mp3', 'b.mp3')
    page._show_now_playing(page.queue.tracks[0])
    settle()
    return page


def choose(tab, layout, place=None):
    tab.ctx.settings.update_section(BUTTON_LAYOUT, player=layout)           # what Settings does
    if place is not None:
        tab.ctx.settings.update_section('player', cover_place=place)
    settle()


def place_of(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def buttons(tab) -> dict:
    panel = tab.eq_panel
    return {**{name: getattr(tab, name) for name in (
        'add_files_button', 'add_folder_button', 'remove_button', 'clear_button', 'more_button', 'edit_button', 'view_button',
        'mini_button', 'shuffle_button', 'previous_button', 'play_button', 'next_button', 'repeat_button', 'mute_button',
        'volume_slider', 'seek_slider', 'output_button', 'cover', 'title_label', 'table', 'finder')},
        'eq_switch': panel.eq_switch, 'preset_box': panel.preset_box, 'preset_more': panel.preset_more,
        'toggle_button': panel.toggle_button}


IN_THE_MENU = {'add_folder_button', 'remove_button', 'clear_button', 'edit_button', 'view_button', 'mini_button', 'output_button',
               'eq_switch', 'preset_box', 'preset_more', 'toggle_button'}         # Minimal's


def seen(tab) -> dict:
    return {name: place_of(w, tab) for name, w in buttons(tab).items() if w.isVisible()}


@pytest.mark.parametrize('size', [(960, 640), (1200, 760), WIDE])
@pytest.mark.parametrize('place', PLACES)
@pytest.mark.parametrize('layout', ALL)
def test_everything_is_there_once_and_whole(tab, layout, place, size):
    tab.resize(*size)
    choose(tab, layout, place)
    at = seen(tab)
    if tab.layouts.shown == 'minimal':
        assert set(buttons(tab)) - set(at) == IN_THE_MENU
    else:
        assert set(at) == set(buttons(tab))
    page = tab.rect()
    if tab.scroll.verticalScrollBar().maximum() == 0:
        assert all(page.contains(rect) for rect in at.values()), {n: r for n, r in at.items() if not page.contains(r)}
    assert tab.scroll.horizontalScrollBar().maximum() == 0
    names = [n for n in at if n != 'title_label']
    assert not [(a, b) for n, a in enumerate(names) for b in names[n + 1:] if at[a].intersects(at[b])]
    if tab.layouts.shown != 'side':
        assert abs(at['play_button'].center().x() - at['table'].center().x()) <= 2         # the play buttons: in the middle


def test_where_things_stand(tab):
    at = lambda: seen(tab)
    choose(tab, 'classic', 'centre')
    was = at()
    assert was['cover'].width() == logic.COVER_SIZE and was['eq_switch'].top() > was['seek_slider'].bottom()
    choose(tab, 'top')
    now = at()
    assert now['eq_switch'].bottom() < now['cover'].top() and now['cover'].width() == logic.COVER_LEAST
    assert now['table'].height() > was['table'].height() + 60                               # the list gets the room
    assert now['output_button'].center().y() == pytest.approx(now['mute_button'].center().y(), abs=2)
    choose(tab, 'bottom')
    now = at()
    assert now['cover'].bottom() < now['table'].top() < now['table'].bottom() < now['seek_slider'].top()
    assert now['title_label'].bottom() < now['play_button'].top()                           # right above the play buttons
    assert now['eq_switch'].top() > now['table'].bottom() and now['preset_box'].right() < now['shuffle_button'].left()
    choose(tab, 'bottom', 'left')
    now = at()
    assert now['cover'].top() > now['table'].bottom() and now['cover'].right() < now['title_label'].left() + 17
    assert now['eq_switch'].bottom() < now['table'].top()
    choose(tab, 'minimal', 'centre')
    now = at()
    assert now['cover'].right() < now['title_label'].left() + 17 < now['add_files_button'].left()       # there is no middle


@pytest.mark.parametrize('layout', ['top', 'bottom'])
def test_the_equalizers_row_is_never_parted(tab, layout):
    """In one line with the buttons, or in a line of its own under them, at every width the page can have."""
    choose(tab, layout, 'left')
    own_line = set()
    for width in range(700, 1500, 20):
        tab.resize(width, 800)
        settle()
        at = seen(tab)
        assert len({at[name].center().y() // 4 for name in ('eq_switch', 'preset_box')}) == 1, width
        own_line.add(at['eq_switch'].top() > at['add_files_button'].bottom())
        assert abs(at['edit_button'].center().y() - at['add_files_button'].center().y()) <= 2, width
    assert own_line == {True, False}


@pytest.mark.parametrize('place', PLACES)
def test_the_side_column_stands_where_the_cover_does(tab, place):
    choose(tab, 'side', place)
    at = seen(tab)
    listed = {'table', 'finder', 'add_files_button', 'add_folder_button', 'remove_button', 'clear_button', 'more_button'}
    column = [rect for name, rect in at.items() if name not in listed]
    if place == 'right':
        assert all(rect.left() > at['table'].right() for rect in column)
    else:
        assert all(rect.right() < at['table'].left() for rect in column)
    assert at['cover'].bottom() < at['title_label'].top() < at['play_button'].top() < at['seek_slider'].top()
    assert abs(at['cover'].center().x() - at['play_button'].center().x()) <= 2


def test_the_side_column_needs_room(tab):
    choose(tab, 'side')
    assert tab.layouts.shown == 'side'
    for size in ((900, 1000), (1700, 420)):             # too narrow; too low
        tab.resize(*size)
        settle()
        assert tab.layouts.shown == 'classic' and not tab.layouts.column.isVisible()
        tab.resize(*WIDE)
        settle()
        assert tab.layouts.shown == 'side'
    assert tab.ctx.settings.section(BUTTON_LAYOUT)['player'] == 'side'


def test_classic_comes_back_exactly(tab):
    def all_of_it():
        settle()
        return seen(tab), [(b.toolTip(), b.accessibleName(), getattr(b, 'text', str)()) for b in buttons(tab).values()]
    for size in ((1000, 700), WIDE):
        tab.resize(*size)
        settle()
        before = all_of_it()
        chain = tab.layouts._focus_chain()
        for layout in (*ALL[1:], 'classic'):
            choose(tab, layout)
        assert all_of_it() == before and tab.layouts._focus_chain() == chain


@pytest.mark.parametrize('layout', ALL)
def test_the_sliders_open_and_close_in_every_layout(tab, layout):
    choose(tab, layout)
    if layout == 'minimal':
        tab.layouts.show_equalizer(True)
        settle()
        assert tab.eq_panel.eq_switch.isVisible() and tab.output_button.isVisible()
    before = seen(tab)
    tab.eq_panel.toggle_button.click()
    settle()
    panel = tab.eq_panel
    assert panel.bands_widget.isVisible() and panel.bands_widget.height() >= panel.bands_widget.sizeHint().height()
    assert all(tab.rect().contains(place_of(s, tab)) for s in panel.sliders)
    tab.eq_panel.toggle_button.click()
    settle()
    assert not panel.bands_widget.isVisible() and seen(tab) == before
    if layout == 'minimal':
        tab.eq_panel.toggle_button.click()
        tab.layouts.show_equalizer(False)               # closes the sliders with it
        settle()
        assert not panel.isVisible() and not panel.sliders_shown


@pytest.mark.parametrize('layout', ALL)
def test_the_big_view_looks_the_same_in_every_layout(tab, layout):
    tab.set_big_view(True)
    settle()
    big = seen(tab), place_of(tab.big_panel, tab)
    tab.set_big_view(False)
    choose(tab, layout)
    before = seen(tab)
    tab.set_big_view(True)
    settle()
    assert (seen(tab), place_of(tab.big_panel, tab)) == big and tab.view_button.isVisible()
    tab.set_big_view(False)
    settle()
    assert tab.layouts.shown == layout and seen(tab) == before


def test_minimals_menu_has_the_rest(tab):
    choose(tab, 'minimal')
    tab._fill_more_menu()
    lines = {action.text(): action for action in tab.more_menu.actions()}
    for button in (tab.add_folder_button, tab.remove_button, tab.clear_button, tab.edit_button, tab.view_button, tab.mini_button):
        assert lines[button.text()].isEnabled() == button.isEnabled()
    assert texts.SAVE_LIST in lines and any(tab.output_button.text() in line for line in lines)
    assert not lines[texts.EQ_NAME].isChecked()
    lines[texts.EQ_NAME].trigger()
    settle()
    assert tab.eq_panel.eq_switch.isVisible()
    lines[tab.clear_button.text()].trigger()
    assert len(tab.queue) == 0
    choose(tab, 'classic')
    tab._fill_more_menu()
    assert texts.EQ_NAME not in {action.text() for action in tab.more_menu.actions()}


def test_dragging_the_cover_in_the_layouts(qtbot, tab):
    choose(tab, 'side', 'left')
    slide(tab, 100)                                     # not far enough
    assert tab.cover_size.place == 'left'
    slide(tab, 1500)
    assert tab.cover_size.place == 'right' and logic.options()['cover_place'] == 'right'
    choose(tab, 'bottom', 'centre')
    slide(tab, -900)                                    # into the bar at the bottom, when it is let go
    assert tab.cover_size.place == 'left' and tab.cover.y() == 0 and tab.cover.isVisible()
    slide(tab, 900)
    assert tab.cover_size.place == 'centre' and place_of(tab.cover, tab).bottom() < place_of(tab.table, tab).top()


def test_the_top_bar_and_the_side_column_remember_their_own_size(tab):
    for layout, side, saved in (('classic', 180, 'cover_size'), ('top', 120, 'cover_size_top'), ('side', 260, 'cover_size_side')):
        choose(tab, layout, 'centre')
        tab.cover_size.choose(side)
        tab.cover_size.save()
        assert logic.options()[saved] == side
    for layout, side in (('classic', 180), ('top', 120), ('side', 260), ('bottom', 180)):
        choose(tab, layout)
        assert tab.cover.width() == side, layout


@pytest.mark.parametrize('layout', ALL)
def test_the_tab_key_follows_the_page(tab, layout):
    choose(tab, layout, 'centre')
    chain = [w for w in tab.layouts._focus_chain() if w.isVisible()]
    order = {'classic': (tab.add_files_button, tab.play_button, tab.table),
             'top': (tab.add_files_button, tab.eq_panel.preset_box, tab.play_button, tab.table),
             'bottom': (tab.add_files_button, tab.table, tab.eq_panel.preset_box, tab.play_button),
             'side': (tab.play_button, tab.eq_panel.preset_box, tab.add_files_button, tab.table),
             'minimal': (tab.add_files_button, tab.play_button, tab.table)}[layout]
    at = [chain.index(w) for w in order]
    assert at == sorted(at)


@pytest.mark.parametrize('place', PLACES)
@pytest.mark.parametrize('layout', ALL)
def test_nothing_takes_turns_for_ever(tab, monkeypatch, layout, place):
    """What fits must not depend on what is shown (see test_cover_size: the cover once flashed between two sizes)."""
    choose(tab, layout, place)
    calls = []
    for kind, name in ((OneLine, 'fit'), (coversize.CoverSize, '_show'), (layouts.PlayerLayout, 'put')):
        def counted(self, *args, real=getattr(kind, name)):
            calls.append(kind)
            if len(calls) < 400:                        # a fault ends as a failed test, not as a crash
                real(self, *args)
        monkeypatch.setattr(kind, name, counted)
    for width in (1900, 1300, 1120, 1040, 960, 900):
        for height in range(1100, 440, -60):
            tab.resize(width, height)
            settle()
            calls.clear()
            for _ in range(3):
                QApplication.processEvents()
            assert not calls, (width, height, calls[:6])


@pytest.mark.parametrize('layout', ALL)
def test_a_skin_with_wider_letters_keeps_everything(qtbot, tab, layout):
    try:
        theme.apply('light', skin='silver')
        choose(tab, layout)
        before = set(seen(tab))
        theme.apply('dark', skin='tracker')
        qtbot.wait(20)
        settle()
        assert tab.layouts.shown == layout and set(seen(tab)) == before
        assert all(tab.rect().contains(rect) for rect in seen(tab).values())
    finally:
        theme.apply('light', skin='silver')
        theme.plain()       # the other tests run without the app's style sheet (left on, Qt crashes in a later one)


@pytest.mark.parametrize('bad', ['sideways', None, 5])
def test_an_unknown_layout_means_classic(tab, bad):
    choose(tab, bad)
    assert tab.layouts.shown == 'classic'


@pytest.mark.parametrize('layout', ['classic', 'top', 'bottom', 'side', 'minimal'])
def test_no_part_of_the_page_is_without_a_parent(make_tab, qapp, layout):    # noqa: F811
    """Python would delete such a part at any moment, also while Qt goes through all widgets: a crash (docs/lessons.md)."""
    known = qapp.allWidgets()                   # (kept: a freed one's id could come again)
    before = set(map(id, known))
    tab = make_tab()
    tab.layouts.shown = layout
    tab.layouts.put(tab.cover_size.place or 'centre')
    loose = [w for w in qapp.allWidgets() if id(w) not in before and w.parentWidget() is None and w is not tab]
    assert not loose
