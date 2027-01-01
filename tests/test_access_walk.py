"""Walks through every control of every page, and of the DJ sets page with everything open, as a screen reader finds them: a new control
without a name, a bar or picture that takes the keyboard without saying what it is, or a mouse-only part nobody thought about fails here.
In Spanish, so that a name left in English fails too. Nothing is shown or read aloud."""
from __future__ import annotations

import re
import sys

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSlider, QAbstractSpinBox, QComboBox, QFileDialog, QHeaderView, QLineEdit,
                               QPlainTextEdit, QScrollBar, QStackedWidget, QTabBar, QTextEdit, QWidget)

from app.window import MainWindow
from core import language

pytestmark = pytest.mark.gui
CONTROLS = (QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox, QLineEdit, QAbstractItemView, QPlainTextEdit, QTextEdit, QTabBar)
SAYS_NOTHING = (QAccessible.Role.Client, QAccessible.Role.NoRole, QAccessible.Role.Border, QAccessible.Role.Graphic)

# Parts that are worked with the mouse alone, and how the same is done with the keyboard
MOUSE_ONLY = {
    'EnergyLine': 'goes to a song: the list does', 'FindBox': 'a click beside its text box goes into it', 'FoldRow': 'its own arrow button',
    'SectionRow': 'its own button', 'RightClickRow': 'its own arrow button', 'StatusText': 'the Activity button beside it',
    'MessagePopup': 'goes by itself', 'MiniPlayer': 'moves the window', 'Grip': 'the cover has a usual size; only its size is meant',
    'TitleBar': 'moves the window', 'DialogBar': 'moves the window', 'Blocker': 'holds back clicks while a tour runs', 'CoverView': 'the Big view button',
    'LinesLabel': 'words', 'CoverPreview': 'the cover’s own buttons',
}


def ours(widget, name: str) -> bool:
    """Is this method written in this project?"""
    owner = next((kind for kind in type(widget).__mro__ if name in kind.__dict__), None)
    return owner is not None and owner.__module__.split('.')[0] in ('app', 'core', 'tools')


def inner(widget) -> bool:
    """A part Qt makes for itself: its box speaks for it."""
    return (isinstance(widget, (QScrollBar, QHeaderView)) or widget.objectName().startswith('qt_') or widget.focusProxy() is not None
            or isinstance(widget, QAbstractItemView) and widget.window().inherits('QComboBoxPrivateContainer')
            or isinstance(widget.parent(), QTabBar))


def put_away(widget, top) -> bool:
    """Not on its page right now: many parts get their words when they are shown. (A page that is not the open one still counts.)"""
    while widget is not None and widget is not top:
        if widget.isHidden() and not isinstance(widget.parentWidget(), QStackedWidget):
            return True
        widget = widget.parentWidget()
    return False


def faults(top: QWidget) -> list[str]:
    found = []
    for widget in (top, *top.findChildren(QWidget)):
        if inner(widget) or put_away(widget, top):
            continue
        what = f'{type(widget).__name__} in {type(widget.parent()).__name__}'
        reader = QAccessible.queryAccessibleInterface(widget)
        name, role = reader.text(QAccessible.Text.Name), reader.role()
        tab = bool(widget.focusPolicy() & Qt.FocusPolicy.TabFocus)
        if (isinstance(widget, CONTROLS) or tab) and not name.strip():
            found.append(f'{what}: no name ({widget.toolTip()[:40]!r})')
        if tab and role in SAYS_NOTHING and not widget.inherits('QAbstractScrollArea') and not widget.inherits('QTabWidget'):
            found.append(f'{what}: takes the keyboard, but is only “{role.name}” to a screen reader')
        if ours(widget, 'mousePressEvent') and not tab and not isinstance(widget, CONTROLS) and type(widget).__name__ not in MOUSE_ONLY:
            found.append(f'{what}: only for the mouse')
    return sorted(set(found))


def take_out_tools() -> dict:
    """What a tool says about itself (its tool.py) is read once, in the language of that moment: forget it, so that it is read again."""
    names = [name for name in sys.modules if re.fullmatch(r'tools\.\w+\.tool', name)]
    for name in names:
        package = sys.modules[name.rpartition('.')[0]]
        if hasattr(package, 'tool'):            # (a package remembers its module as well)
            del package.tool
    return {name: sys.modules.pop(name) for name in names}


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    before = take_out_tools()
    language.use(language.SPANISH)
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    yield win
    language.use(language.ENGLISH)
    take_out_tools()                            # the Spanish ones: also when nobody had read them before this test
    for name, module in before.items():
        sys.modules[name] = module
        sys.modules[name.rpartition('.')[0]].tool = module


def a_set(window, tmp_path):
    """A DJ set with everything about it open: the better songs, the card, the player."""
    from tools.analyzer import logic, setlist
    from tools.analyzer.live import deck, plan
    view = window.tool_widgets['analyzer'].set_view
    songs = []
    for number, (bpm, code, sure) in enumerate(((120, '8A', 0.9), (150, '2B', 0.9), (122, '8A', 0.1), (123, '9A', 0.9))):
        path = tmp_path / f'{number}.mp3'
        path.write_bytes(b'x')
        songs.append(setlist.song(path, logic.Result(path, bpm=float(bpm), key='A minor', camelot=code, beat_strength=sure, key_score=0.9, key_margin=0.9,
                                                     energy=number + 2.0), title=f'n{number}', artist='x', seconds=200))
    spare = tmp_path / 'spare.mp3'
    view.others = lambda: [setlist.song(spare, logic.Result(spare, bpm=121.0, key='A minor', camelot='8A', beat_strength=0.9, key_score=0.9, key_margin=0.9), title='n9')]
    works = dict.fromkeys(plan.ON_BEAT, '')
    view.player.study = lambda _one, _other, how, answer: answer(plan.Look(works, 32, 0.5, plan.BLEND, 'bass'), plan.Mix(how.kind or plan.BLEND, 100.0, 0.0, 16.0, beats=32))
    view.player.plan_again = lambda: None
    view.set.start(songs, list(range(len(songs))))
    view.refresh()
    window.show_tool('analyzer')
    view.table.go_to([view.set.songs[2].id])
    assert view.song.speed is not None
    yield view
    view.player.songs, view.player.current, view.player.state = view.set.songs, view.set.songs[0].id, deck.PAUSED
    view.player._last_song, view.player._last_number = view.set.songs[0], 0
    view.player.changed.emit()
    view.transition.show(1)
    yield view
    view.table.go_to([view.set.songs[1].id])
    view.swap()
    assert view.panel.buttons
    yield view
    view.player.state = deck.STOPPED


def test_every_control_has_a_name_and_says_what_it_is(window, tmp_path):
    from tools.analyzer import savewindow
    found = faults(window)
    for view in a_set(window, tmp_path):
        found += faults(view)
    save = savewindow.SaveWindow(view, view.set.songs, 1, tmp_path)
    found += faults(save)
    save.deleteLater()
    assert not found, '\n'.join(sorted(set(found)))


def test_names_are_in_the_language_in_use(window):
    """No name or description is one of the English texts that has a Spanish one."""
    def words(value):
        return {value} if isinstance(value, str) else {one for each in value.values() for one in words(each)} if isinstance(value, dict) else \
            {one for each in value for one in words(each)} if isinstance(value, (tuple, list)) else set()
    english, spanish = set(), set()
    for name in language.registered():
        there = language.translation(name)
        for key, value in language.english(name).items():
            english |= words(value)
            spanish |= words(getattr(there, key, ''))
    wrong = {text for widget in window.findChildren(QWidget) for text in (widget.accessibleName(), widget.accessibleDescription())
             if text and text in english - spanish}
    assert len(english - spanish) > 500 and not wrong, wrong


def test_the_pages_are_choices_of_one_row(window):
    roles = {QAccessible.queryAccessibleInterface(one).role() for one in window.tabs.buttons}
    assert roles == {QAccessible.Role.RadioButton}


def test_a_search_in_settings_that_finds_nothing_is_said(window, monkeypatch):
    from app import settings_overview, texts
    said = []
    monkeypatch.setattr(settings_overview, 'tell_reader', lambda _widget, words, **_more: said.append(words))
    window.show_tool('settings') if 'settings' in window.tool_widgets else window.tabs.setCurrentIndex(window.tabs.count() - 1)
    box = window.settings_page.overview.box
    box.setText('a')
    assert not said
    box.setText('zzzq')
    box.setText('zzzqq')                                                        # still nothing: said once
    assert said == [texts.FIND_SETTING_NONE.format(text='zzzq')]
