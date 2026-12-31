"""The guided tours (app/tour, core/tour.py): every step in every button layout and in both languages, the keys, nothing under the
tour can be used, how it ends, the restart in a new language, and the app without tours. What the tour of DJ sets leaves alone:
tools/analyzer/tests/test_tour.py."""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QMessageBox

from app import launch
from app import window as window_module
from app.tour import texts as tour_texts
from app.tour import tours as tours_module
from app.tour.veil import join, place_card
from core import fonts, language, programs, theme
from core.settings import BUTTON_LAYOUT, BUTTON_LAYOUTS, LAYOUT_CLASSIC, LAYOUT_MINIMAL, LAYOUT_SIDE, STATUS_BAR
from core.tour import Step

pytestmark = pytest.mark.gui
APP, DJ = 'app', 'analyzer'
LENGTH = {APP: 9, DJ: 16}
EVERY_LAYOUT = sorted({layout for page in BUTTON_LAYOUTS.values() for layout in page})


@pytest.fixture
def styled(qapp):
    """The letters as large as on a real screen (docs/lessons.md, section 16)."""
    fonts.load()                        # the app's own letters, also when this test runs alone
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), 1.0))
    yield qapp
    qapp.setStyleSheet(old)


@pytest.fixture
def open_window(qtbot, styled, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    monkeypatch.setattr(programs, 'missing', lambda *names: [])

    def make(size=(1280, 800)):
        window = window_module.MainWindow()
        qtbot.addWidget(window)
        window.resize(*size)
        window.show()
        qtbot.waitExposed(window)
        return window
    return make


@pytest.fixture
def window(open_window):
    return open_window()


def start(window, key):
    window.ctx.tours.start(key)
    settle(window)
    return window.ctx.tours.guide


def settle(window):
    for _ in range(3):
        QApplication.processEvents()
    if window.ctx.tours.guide is not None:
        window.ctx.tours.guide.look()


def on_window(widget, window) -> QRect:
    return QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())


def cut_off(card) -> list[str]:
    """Words of the card that have no room."""
    lines = [each.text() for each in card.findChildren(QLabel) if each.isVisible() and each.height() < (
        each.heightForWidth(each.width()) if each.wordWrap() else each.sizeHint().height())]
    lines += [each.text() for each in card.findChildren(QLabel) if each.isVisible() and not each.wordWrap()
              and each.width() < each.sizeHint().width()]
    return lines + [each.text() for each in card.buttons if each.isVisible() and each.width() < each.sizeHint().width()]


# ---------- every step ----------

@pytest.mark.parametrize('size', [(1280, 800), (960, 600)], ids=['usual', 'smallest'])
@pytest.mark.parametrize('layout', EVERY_LAYOUT)
def test_every_step_points_at_its_control_and_the_card_stands_beside_it(in_language, open_window, isolated_settings, layout, size):
    isolated_settings.set(BUTTON_LAYOUT, {page: layout if layout in known else LAYOUT_CLASSIC for page, known in BUTTON_LAYOUTS.items()})
    window = open_window(size)
    for key, length in LENGTH.items():
        guide, titles = start(window, key), []
        assert len(guide.tour.steps) == length
        for number in range(length):
            where = f'{key} {number + 1} ({guide.step.title}), {layout}, {size}'
            settle(window)
            assert guide.number == number and guide.shade.holes, where + ': nothing is lit'
            assert len(guide.spots()) == len([spot for spot in guide.step.spots() if spot]), where + ': a control cannot be seen'
            card = guide.card.geometry()
            assert guide.area.rect().contains(card), where
            assert not any(card.intersects(hole) for hole in guide.shade.holes), where + ': the card covers what it is about'
            assert cut_off(guide.card) == [], where
            assert '{' not in guide.step.title + guide.step.text
            in_menu = [spot.in_menu for spot in guide.spots() if spot.in_menu]
            assert guide.card.menu_note.isVisible() == bool(in_menu) and all(name in guide.card.menu_note.text() for name in in_menu)
            assert not in_menu or layout == LAYOUT_MINIMAL
            titles.append(guide.step.title)
            guide.next()
        assert not window.ctx.tours.running and len(set(titles)) == length


@pytest.mark.parametrize('key', LENGTH)
def test_back_shows_the_step_as_it_was(window, key):
    guide, seen = start(window, key), []
    for number in range(LENGTH[key]):
        settle(window)
        seen.append((guide.card.title.text(), guide.card.count.text(), [hole.getRect() for hole in guide.shade.holes]))
        if number + 1 < LENGTH[key]:
            guide.next()
    for before in reversed(seen[:-1]):
        guide.back()
        settle(window)
        assert (guide.card.title.text(), guide.card.count.text(), [hole.getRect() for hole in guide.shade.holes]) == before
    guide.back()
    assert guide.number == 0 and not guide.card.back.isEnabled()


@pytest.mark.parametrize('key', LENGTH)
def test_esc_and_close_end_it_at_every_step_and_the_window_is_as_before(window, key):
    window.show_tool('converter')
    for number in range(LENGTH[key]):
        guide = start(window, key)
        for _ in range(number):
            guide.next()
        if number % 2:
            guide.card.close_button.click()
        else:
            QTest.keyClick(QApplication.focusWidget() or guide.card.next, Qt.Key.Key_Escape)
        assert not window.ctx.tours.running, number
        assert window.tabs.currentWidget() is window.tool_widgets['converter'] and not window._drawer_open
        assert not guide.shade.isVisible() and not guide.blocker.isVisible()
        assert window.tool_widgets['analyzer'].pages.count() == 2       # the example is gone


# ---------- the keyboard, and what lies under the tour ----------

def test_the_keys(window):
    guide = start(window, APP)
    for key, number in ((Qt.Key.Key_Right, 1), (Qt.Key.Key_Return, 2), (Qt.Key.Key_Enter, 3), (Qt.Key.Key_Left, 2), (Qt.Key.Key_Space, 3)):
        assert guide.card.next.hasFocus()
        QTest.keyClick(guide.card.next, key)
        assert guide.number == number
    QTest.keyClick(guide.card.next, Qt.Key.Key_Tab)                  # round inside the card
    assert guide.card.back.hasFocus()
    QTest.keyClick(guide.card.back, Qt.Key.Key_Return)              # the button somebody went to with Tab is the one pressed
    assert guide.number == 2 and guide.card.next.hasFocus()
    QTest.keyClick(guide.card.next, Qt.Key.Key_Backtab)
    assert guide.card.close_button.hasFocus()
    QTest.keyClick(guide.card.close_button, Qt.Key.Key_Tab)
    assert guide.card.next.hasFocus()


def test_the_windows_shortcuts_wait_and_work_again_afterwards(qtbot, window):
    window.activateWindow()
    guide = start(window, APP)
    QTest.keyClick(guide.card.next, Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(guide.card.next, Qt.Key.Key_J, Qt.KeyboardModifier.ControlModifier)
    assert guide.number == 0 and window.tabs.currentIndex() == 0 and not window._drawer_open
    guide.card.close_button.click()
    qtbot.waitUntil(window.isActiveWindow)
    QTest.keyClick(window, Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)
    assert window.tabs.currentIndex() == 2


@pytest.mark.parametrize('key', LENGTH)
def test_nothing_under_the_tour_can_be_pressed(window, key):
    guide = start(window, key)
    for number in range(LENGTH[key]):
        settle(window)
        for hole in guide.shade.holes:                  # also what is lit is only to look at
            found = window.centralWidget().childAt(hole.center())
            assert found is guide.blocker or guide.card.isAncestorOf(found), number
        assert window.childAt(on_window(window.sidebar, window).center()) in (guide.blocker, guide.card) \
            or guide.card.isAncestorOf(window.childAt(on_window(window.sidebar, window).center()))
        guide.next()


def test_the_windows_own_buttons_stay_usable(window):
    guide = start(window, APP)
    for button in window.title_bar.buttons.values():
        assert window.childAt(on_window(button, window).center()) is button
    assert guide.card.y() > on_window(window.title_bar, window).bottom()


def test_a_screen_reader_gets_the_words(window, monkeypatch):
    said = []
    from app.tour import card
    monkeypatch.setattr(card, 'tell_reader', lambda widget, words, **_more: said.append(words))
    guide = start(window, DJ)
    step = guide.step
    assert said == [f'{step.title}. {step.text} {guide.tour.note} {tour_texts.COUNT.format(number=1, total=16)}']
    assert guide.card.accessibleName() == step.title and guide.card.accessibleDescription() == step.text
    assert guide.card.close_button.accessibleName()


# ---------- where a tour is, and where it ends ----------

def test_the_window_can_change_size_during_a_tour(window):
    guide = start(window, DJ)
    for _ in range(8):
        guide.next()
    for size in ((960, 600), (1500, 900)):
        window.resize(*size)
        settle(window)
        assert guide.shade.size() == guide.area.size() == guide.blocker.size()
        assert guide.shade.holes and not any(guide.card.geometry().intersects(hole) for hole in guide.shade.holes)
        assert guide.area.rect().contains(guide.card.geometry())


@pytest.mark.parametrize('was_open', [False, True])
def test_activity_and_the_page_are_put_back(window, was_open):
    window.show_tool('library')
    if was_open:
        window.toggle_drawer()
    guide = start(window, APP)
    for _ in range(6):
        guide.next()
    assert window._drawer_open and guide.step.title == tour_texts.ACTIVITY_TITLE
    guide.next()
    assert window._drawer_open == was_open and window.tabs.currentWidget() is window.settings_page
    guide.back()
    assert window._drawer_open
    guide.card.close_button.click()
    assert window._drawer_open == was_open and window.tabs.currentWidget() is window.tool_widgets['library']


def test_the_keyboard_goes_back_to_where_it_was(qtbot, window):
    window.show_tool('settings')
    page = window.settings_page
    page.overview.open('general') if hasattr(page.overview, 'open') else None
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    before = window.tool_widgets['converter'].table
    window.show_tool('converter')
    before.setFocus()
    start(window, APP).card.close_button.click()
    assert window.focusWidget() is before


def test_settings_stays_in_the_section_it_was_in(window):
    window.show_tool('settings')
    window.settings_page.tour_buttons[APP].click()          # from Settings → General itself
    assert window.ctx.tours.running
    seen = window.settings_page.overview.home
    calls = []
    window.settings_page.overview.home = lambda *a: calls.append(1) or seen(*a)
    for _ in range(7):
        window.ctx.tours.guide.next()
    assert window.tabs.currentWidget() is window.settings_page and calls == []


def test_a_page_opened_from_outside_ends_it_there(window):
    """A song opened in Explorer goes to the Player: that is what the person wants to see."""
    window.show_tool('library')
    guide = start(window, DJ)
    guide.next()
    window.show_tool('player')
    assert not window.ctx.tours.running and window.tabs.currentWidget() is window.tool_widgets['player']
    assert window.tool_widgets['analyzer'].pages.count() == 2


def test_closing_the_window_ends_it_first(window):
    window.show_tool('library')
    start(window, APP).next()
    window.hide()
    assert not window.ctx.tours.running and window._last_tool == 'library'      # what the next start opens


def test_only_one_runs(window):
    guide = start(window, APP)
    window.ctx.tours.start(DJ)
    assert window.ctx.tours.guide is guide
    window.ctx.tours.start('no such tour')
    assert window.ctx.tours.guide is guide


# ---------- the tour of DJ sets, offered by the app's ----------

def offered(window):
    guide = start(window, APP)
    while not guide.step.offer:
        guide.next()
    assert guide.card.offer.isVisible() and guide.card.offer.text() == dict(window.ctx.tours.names())[DJ]
    guide.card.offer.click()
    settle(window)
    return guide, window.ctx.tours.guide


def test_after_the_dj_tour_the_apps_goes_on(window):
    app, dj = offered(window)
    assert dj is not app and dj.number == 0 and not app.blocker.isVisible() and dj.blocker.isVisible()
    for _ in range(LENGTH[DJ]):
        dj.next()
    settle(window)
    assert window.ctx.tours.guide is app and app.blocker.isVisible() and app.step.title == tour_texts.ACTIVITY_TITLE
    assert app.card.next.hasFocus()
    for _ in range(3):
        app.next()
    assert not window.ctx.tours.running and window.tabs.currentIndex() == 0


def test_closing_the_dj_tour_closes_both(window):
    _app, dj = offered(window)
    dj.next()
    dj.card.close_button.click()
    assert not window.ctx.tours.running and window.tabs.currentIndex() == 0
    assert not [w for w in window.centralWidget().findChildren(type(dj.blocker)) if w.isVisible()]


# ---------- what is missing ----------

def test_a_control_that_is_not_there_is_not_pointed_at(window, tmp_path):
    """The Player's big view with a song in it has no Add buttons."""
    player = window.tool_widgets['player']
    player.add_row.setVisible(False)
    guide = start(window, APP)
    guide.next()
    settle(window)
    assert guide.shade.holes == [] and guide.card.isVisible()
    middle, place = guide.card.geometry().center(), guide.area.rect().center()
    assert abs(middle.x() - place.x()) < 4 and guide.area.rect().contains(guide.card.geometry())
    guide.next()
    assert guide.shade.holes


def test_a_step_that_fails_still_says_its_words(window):
    guide = start(window, APP)

    def broken():
        raise RuntimeError('no')
    guide.tour = type(guide.tour)([guide.step, Step('A title', 'Some words.', broken, broken)])
    lines = []
    guide.log = lines.append
    guide.next()
    settle(window)
    assert guide.card.title.text() == 'A title' and guide.shade.holes == [] and 1 <= len(lines) <= 3


def test_a_tool_that_did_not_load_is_left_out(open_window, monkeypatch):
    from tools.converter import ui
    monkeypatch.setattr(ui.ConverterTab, '__init__', lambda self, *a, **k: (_ for _ in ()).throw(RuntimeError('broken')))
    window = open_window()
    guide = start(window, APP)
    assert len(guide.tour.steps) == LENGTH[APP] - 1 and 'converter' not in {step.page for step in guide.tour.steps}


def test_without_ffmpeg_and_the_other_programs(open_window, monkeypatch):
    from core import errors, proc
    monkeypatch.setattr(programs, 'find', lambda name: None)
    monkeypatch.setattr(proc, 'exe', lambda name: (_ for _ in ()).throw(errors.MultitoolError(f'{name} is missing')))
    window = open_window()
    for key, length in LENGTH.items():
        guide = start(window, key)
        for _ in range(length):
            settle(window)
            assert guide.shade.holes, guide.step.title
            guide.next()
        assert not window.ctx.tours.running


def test_with_the_status_bar_off(open_window, isolated_settings):
    isolated_settings.set(STATUS_BAR, False)
    window = open_window()
    guide = start(window, APP)
    for _ in range(6):
        guide.next()
    settle(window)
    assert guide.step.title == tour_texts.ACTIVITY_TITLE and guide.shade.holes


def test_the_app_without_the_tour_folder(open_window, monkeypatch):
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, 'find_spec', lambda name, *a: None if name == 'app.tour' else real(name, *a))
    window = open_window()
    assert window.ctx.tours is None and window.settings_page.tours_row is None
    page = window.tool_widgets['analyzer']
    assert page.buttons.groups.help == page.set_view.buttons.groups.help == []
    setup = window.settings_page.open_setup(language_step=False)
    assert setup.tour_button is None
    window.start_with_tour(APP)                 # (a restart asked for by a copy that had them)


def test_only_the_window_knows_the_folder():
    """So it can be deleted: nothing else may import it."""
    root = Path(__file__).resolve().parent.parent
    users = [path.relative_to(root).as_posix() for part in ('app', 'core', 'tools') for path in (root / part).rglob('*.py')
             if 'tests' not in path.parts and path.parent.name != 'tour' and any(
                 word in path.read_text(encoding='utf-8') for word in ('app.tour', 'from .tour.', 'from . import tour'))]
    assert users == ['app/window.py']


# ---------- nothing starts by itself, and starting the app stays as fast ----------

def test_no_tour_code_is_loaded_by_starting_the_app(tmp_path):
    code = ('import sys; from PySide6.QtWidgets import QApplication; app = QApplication([]); from app.window import MainWindow; '
            'w = MainWindow(lazy=True); w.show(); w.build_all(); app.processEvents(); assert not w.ctx.tours.running; '
            'print("loaded", sorted(m for m in sys.modules if m.startswith("app.tour.") or m.endswith(".tour") or "tour_example" in m))')
    root = Path(__file__).resolve().parent.parent
    done = subprocess.run([sys.executable, '-c', code], cwd=root, capture_output=True, text=True, timeout=60, env=os.environ | {
        'AUDIO_MULTITOOL_CONFIG': str(tmp_path / 'c' / 'settings.json')}, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    line = next((line for line in done.stdout.splitlines() if line.startswith('loaded')), done.stderr[-1500:])
    assert line == "loaded ['app.tour', 'app.tour.texts', 'app.tour.tours', 'core.tour']"      # only what makes the buttons


# ---------- the buttons, setup, and a new language ----------

def test_the_buttons_that_start_them(window):
    page, general = window.tool_widgets['analyzer'], window.settings_page
    window.show_tool('analyzer')
    for button, key in ((page.buttons.groups.help[0], DJ), (page.set_view.buttons.groups.help[0], DJ), (general.tour_buttons[DJ], DJ),
                        (general.tour_buttons[APP], APP)):
        button.click()
        guide = window.ctx.tours.guide
        assert guide is not None and len(guide.tour.steps) == LENGTH[key]
        guide.card.close_button.click()


def last_step(window):
    setup = window.settings_page.open_setup(language_step=False)
    assert setup.tour_button.isVisible() and setup.done_button.isVisible()
    return setup


def test_setup_offers_it_beside_continue_and_continue_stays_the_main_button(window):
    setup = last_step(window)
    assert setup.done_button.property('role') == 'primary' and setup.done_button.isDefault()
    assert setup.tour_button.property('role') != 'primary' and not setup.tour_button.isDefault()
    setup.done_button.click()
    assert not setup.isVisible() and not window.ctx.tours.running       # only its own button starts it
    setup = last_step(window)
    setup.tour_button.click()
    assert not setup.isVisible() and window.ctx.tours.running and window.ctx.tours.guide.number == 0


@pytest.fixture
def restarts(monkeypatch):
    """What a restart would have started."""
    started = []
    monkeypatch.setattr(launch, 'start_new_copy', lambda *args: started.append(args))
    monkeypatch.setattr(window_module.MainWindow, '_quit_application', lambda self: started.append('quit'))
    return started


def test_after_a_new_language_setup_restarts_and_the_new_copy_begins_with_the_tour(window, restarts, monkeypatch):
    setup = window.settings_page.open_setup()
    setup.language_choice.set_value(language.SPANISH)
    setup.language_continue.click()
    setup.show_programs()
    asked = []
    monkeypatch.setattr(tours_module, 'ask', lambda *a, **k: asked.append(a) or True)
    setup.tour_button.click()
    assert restarts == [('--tour=app',), 'quit'] and asked == [] and not window.ctx.tours.running      # (the step says so itself)


def test_the_new_copy_speaks_the_new_language_and_starts(open_window, isolated_settings):
    isolated_settings.set(language.SETTING, language.SPANISH)
    language.use(language.SPANISH)
    window = open_window()
    window.start_with_tour(APP)
    settle(window)
    guide = window.ctx.tours.guide
    assert guide.card.title.text() == 'Cinco herramientas, una ventana' and guide.card.next.text() == 'Siguiente'


def test_a_refused_restart_leaves_everything_as_it_is(window, restarts, monkeypatch):
    language.use(language.SPANISH)
    monkeypatch.setattr(window.tool_widgets['library'], 'can_close', lambda: False)
    window.ctx.tours.start(APP, restart=True)
    assert restarts == [] and window.isVisible() and not window.ctx.tours.running


@pytest.mark.parametrize('yes', [True, False])
def test_elsewhere_a_restart_is_asked_first(window, restarts, monkeypatch, yes):
    """The lists that are open would be lost."""
    language.use(language.SPANISH)
    asked = []
    monkeypatch.setattr(tours_module, 'ask', lambda parent, title, text, **k: asked.append(text) or yes)
    window.ctx.tours.start(DJ)
    assert len(asked) == 1 and 'Español (México)' in asked[0] and not window.ctx.tours.running
    assert restarts == ([('--tour=analyzer',), 'quit'] if yes else [])


def test_a_missing_program_waits_until_the_tour_is_over(window, monkeypatch):
    offered = []
    monkeypatch.setattr(window, 'offer_setup_when_checked', lambda: offered.append(1))
    window.start_with_tour(APP)
    settle(window)
    assert window.ctx.tours.running and offered == []
    window.ctx.tours.guide.card.close_button.click()
    assert offered == [1]
    window.ctx.tours.start(APP)
    window.ctx.tours.guide.card.close_button.click()
    assert offered == [1]                       # only after that one
    window.start_with_tour('something else')
    assert offered == [1, 1] and not window.ctx.tours.running


def test_the_new_copy_is_told(monkeypatch):
    told = []
    monkeypatch.setattr(subprocess, 'Popen', lambda args, **more: told.append(args))
    launch.start_new_copy('--tour=app')
    assert told[0][-1] == '--tour=app' and told[0][0] == str(launch.program()[0])
    monkeypatch.setattr(launch, 'mac_bundle', lambda: Path('/Applications/Audio Multitool.app'))
    launch.start_new_copy('--tour=app')
    launch.start_new_copy()
    assert told[1][:2] == ['open', '-n'] and told[1][-2:] == ['--args', '--tour=app'] and '--args' not in told[2]


def test_the_command_line_reaches_the_window(monkeypatch):
    from app import handover, main, single
    given = {}
    monkeypatch.setattr(handover, 'send', lambda files, **more: given.update(files=files) and False)
    monkeypatch.setattr(single, 'claim', lambda *a, **k: (False, None))
    monkeypatch.setattr(single, 'Incoming', lambda *a, **k: None)
    monkeypatch.setattr(main, 'open_window', lambda app, incoming, files, **more: given.update(more) or 0)
    monkeypatch.setattr(main, 'wake_graphics', lambda: None)
    assert main.main(['run.pyw', '--tour=app']) == 0 and given['tour'] == 'app' and given['files'] == []
    assert main.main(['run.pyw']) == 0 and given['tour'] == ''


# ---------- the drawing's own rules ----------

def test_buttons_side_by_side_are_one_bright_field():
    row = [QRect(0, 0, 100, 40), QRect(94, 0, 100, 40)]
    assert join(row) == [QRect(0, 0, 194, 40)]
    apart = [QRect(0, 0, 100, 40), QRect(300, 0, 100, 40)]
    assert join(apart) == apart
    corner = [QRect(0, 0, 100, 40), QRect(90, 30, 40, 400)]
    assert join(corner) == corner                       # their field would light what is not meant
    assert join([QRect()]) == []


def test_the_card_finds_room_wherever_the_control_is():
    size, area = QSize(344, 150), QRect(12, 40, 936, 548)
    for hole in (QRect(20, 45, 200, 40), QRect(700, 45, 240, 40), QRect(20, 540, 200, 40), QRect(760, 540, 180, 40), QRect(20, 200, 900, 60),
                 QRect(500, 40, 440, 540)):
        card = QRect(place_card(size, area, [hole]), size)
        assert area.contains(card) and not card.intersects(hole), hole
    assert (QRect(place_card(size, area, []), size).center() - area.center()).manhattanLength() <= 2
    everything = QRect(place_card(size, area, [area]), size)
    assert area.contains(everything)                    # no room at all: still in the window


def test_the_side_column_is_not_given_up_for_the_tours_button(open_window, isolated_settings):
    """In a low window the button stands over the list instead; the column shows in every height it did before."""
    isolated_settings.set(BUTTON_LAYOUT, {'analyzer': LAYOUT_SIDE})
    window = open_window((1700, 900))       # wide enough in any letters: this is about the height
    page = window.tool_widgets['analyzer']
    window.show_tool('analyzer')
    for view in (page, page.set_view):
        page.pages.setCurrentWidget(view if view is not page else page.list_page)
        page.set_view.front.setCurrentWidget(page.set_view.work)       # as with a set
        layout, button = view.buttons, view.buttons.groups.help[0]
        seen = set()
        for height in range(900, 590, -10):
            window.resize(1700, height)
            settle(window)
            without = layout._has_room()
            assert (layout.shown == LAYOUT_SIDE) == without, height
            assert button.isVisible(), height
            seen.add((layout.shown, layout.column.isAncestorOf(button)))
        fits = button.sizeHint().width() <= layout._stack_width()       # (the DJ sets page's column is narrow: v.8.42.0)
        assert ((LAYOUT_SIDE, True) in seen) == fits and (fits or view is not page)
        for height in range(600, 900, 50):                      # and back up
            window.resize(1700, height)
            settle(window)
            assert button.isVisible()


def test_no_question_boxes_were_left_open(window):
    start(window, APP).card.close_button.click()
    assert not [w for w in QApplication.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible()]
