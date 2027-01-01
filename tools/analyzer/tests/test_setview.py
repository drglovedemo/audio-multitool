"""DJ sets, the smaller page under BPM & Key (setview.py): made from the page's songs, changed by mouse and keyboard, played."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from conftest import remove_when_free
from core import motion, skins, theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.settings import BUTTON_LAYOUT
from core.toolkit import Context
from tools.analyzer import logic, setlist, setorder, setrows, setstore, texts, ui

pytestmark = pytest.mark.gui


def found(path, bpm=120.0, code='8A', sure=True, key_sure=True):
    return logic.Result(Path(path), bpm=bpm, camelot=code, key='A minor' if code else '', beat_strength=0.9 if sure else 0.1,
                        key_votes=0.5, key_score=0.9, key_margin=0.9 if key_sure else 0.01, key_alternative='C major')


ANALYZE = ui.AnalyzerTab.analyze


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', lambda self, ids: None)       # rows only; the results are made up
    widget = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1100, 700)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


@pytest.fixture
def fill(qtbot, tab, tmp_path):
    """fill(a=(120, '1A'), …): songs of these names on the page, with these results (None: not analyzed)."""
    def do(**songs):
        for name in songs:
            (tmp_path / f'{name}.wav').write_bytes(b'RIFF')
        before = len(tab.entries)
        tab.load([tmp_path / f'{name}.wav' for name in songs])
        qtbot.waitUntil(lambda: not tab.busy() and len(tab.entries) == before + len(songs), timeout=20000)
        for entry in tab.entries.values():
            values = songs.get(entry.path.stem)
            if values is not None:
                entry.result = found(entry.path, *values)
        tab._refresh_rows()
        tab._set_enabled()
        return tab
    return do


@pytest.fixture
def view(qtbot, fill):
    """A set of five, a-e, each a good step after the one before."""
    tab = fill(c=(122, '3A'), a=(120, '1A'), e=(124, '5A'), b=(121, '2A'), d=(123, '4A'))
    tab.set_button.click()
    ready(qtbot, tab.set_view)
    assert names(tab.set_view) == 'a b c d e'
    return tab.set_view


def ready(qtbot, view):
    qtbot.waitUntil(lambda: not view.busy, timeout=20000)


def names(view):
    return ' '.join(one.name for one in view.set.songs)


def shown(view):
    """The names in the list's rows, as painted: '|' for the row before those not placed."""
    rows = [view.table.topLevelItem(n).data(0, setrows.SONG_ROLE) for n in range(view.table.topLevelItemCount())]
    return ' '.join('|' if one is None else one.name for one in rows)


def pick(view, *wanted):
    view.table.setFocus()
    view.table.go_to([one.id for name in wanted for one in view.set.everything() if one.name == name])


def middle(view, name) -> QPoint:
    row = view.table.row_of(next(one.id for one in view.set.everything() if one.name == name))
    return view.table.card(row).center()


# ----- from the list to the set and back -----

def test_without_songs_there_is_nothing_to_make(tab):
    assert not tab.set_button.isEnabled() and texts.SET_NEEDS in tab.set_button.toolTip()


def test_a_set_of_every_song_with_a_result(view, tab):
    assert tab.pages.currentWidget() is view and view.isVisible() and not tab.table.isVisible()
    assert shown(view) == 'a b c d e'
    assert view.status.text() == texts.SET_MADE.format(count=5)
    assert texts.SET_GOOD.format(count=4) in view.summary.text() and view.hint.text() == texts.HINT_READY
    shown_now = []
    tab.under_shown.connect(shown_now.append)                                   # what the sidebar hears
    tab.show_under('')
    assert tab.pages.currentWidget() is tab.list_page and tab.table.isVisible()
    assert tab.set_button.text() == texts.MAKE_SET_COUNT.format(count=5)        # one name, also with a set there
    tab.show_under(ui.SETS)
    assert tab.pages.currentWidget() is view and names(view) == 'a b c d e' and shown_now == ['', ui.SETS]


def test_with_a_set_there_the_button_asks_new_or_add(qtbot, view, tab, fill, monkeypatch):
    menus = []
    monkeypatch.setattr(ui, 'drop_menu', lambda menu, *_a, **_k: menus.append({each.text(): each for each in menu.actions()}))
    tab.show_under('')
    fill(x=(122.5, '3A'))
    tab.set_button.click()
    assert list(menus[0]) == [texts.SET_MENU_ADD, texts.SET_MENU_NEW] and len(view.set) == 5
    menus[0][texts.SET_MENU_ADD].trigger()
    ready(qtbot, view)
    assert names(view) in ('a b x c d e', 'a b c x d e') and tab.shown_under() == ui.SETS       # and there it is
    tab.show_under('')
    tab.table.songs()[0].setSelected(True)
    tab.table.songs()[1].setSelected(True)
    tab.set_button.click()
    menus[1][texts.SET_MENU_NEW].trigger()
    ready(qtbot, view)
    assert len(view.set) == 2


def test_the_page_before_there_is_a_set(tab):
    view = tab.set_view
    tab.show_under(ui.SETS)
    assert view.empty.isVisible() and not view.work.isVisible() and not view.empty_undo.isVisible()
    view.set.start([setlist.song('a', found('a')), setlist.song('b', found('b'))])
    view.refresh()
    assert view.work.isVisible() and not view.empty.isVisible()
    view.set.clear()
    view.refresh()
    assert view.empty.isVisible() and view.empty_undo.isVisible()                # what was there comes back
    view.empty_undo.click()
    assert view.work.isVisible() and names(view) == 'a b'


def test_songs_straight_from_the_computer(qtbot, view, tab, tmp_path, monkeypatch):
    """Files chosen on this page are analyzed in the list and then go into the set; nobody has to go there."""
    folder = tmp_path / 'New'
    folder.mkdir()
    (folder / 'x.wav').write_bytes(b'RIFF')

    def analyze(self, ids, **_more):
        for entry in tab.entries.values():
            entry.result = entry.result or found(entry.path, 122.5, '3A')
        self._analyzed((1, 0), 1)
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', analyze)
    monkeypatch.setattr(tab, '_choose_folder', lambda: [str(folder)])
    view.files_wanted.emit(True)
    qtbot.waitUntil(lambda: len(view.set) == 6 and not view.busy, timeout=20000)
    assert tab.shown_under() == ui.SETS and 'x' in names(view).split()
    monkeypatch.setattr(tab, '_choose_folder', lambda: [])                       # the window was closed
    view.files_wanted.emit(True)
    assert tab._for_set is None and len(view.set) == 6
    monkeypatch.setattr(tab, '_choose_folder', lambda: [str(folder)])            # the same ones again
    view.files_wanted.emit(True)
    qtbot.waitUntil(lambda: view.status.text() == texts.SET_NOTHING_NEW, timeout=20000)
    assert len(view.set) == 6


def test_a_new_set_finds_its_order_once_every_song_was_listened_to(qtbot, view, monkeypatch):
    """v.9.1.0: it is there at once; then the songs glide to where they mix best, unless somebody has touched it."""
    import threading

    from tools.analyzer.live import chain
    songs, go = [setlist.song(f'{name}.mp3', found(f'{name}.mp3', 120, '8A')) for name in 'abcd'], threading.Event()
    wanted = {('d', 'b'), ('b', 'a'), ('a', 'c')}

    class Planner:
        heard = False

        def knows(self, _songs):
            return self.heard

        def learn(self, _songs, **_more):
            go.wait(10)
            self.heard = True

        def points(self, songs, *_more, **_even_more):
            return {(a, b): 1.0 if (one.name, other.name) in wanted else 20.0 for a, one in enumerate(songs) for b, other in enumerate(songs) if a != b} \
                if self.heard else {}
    planner = Planner()
    monkeypatch.setattr(chain, 'planner', lambda: planner)
    monkeypatch.setattr(view, 'shape', lambda: 'smooth')
    view.make([*songs, setlist.song('silent.mp3', found('silent.mp3', None, '8A'))])
    qtbot.waitUntil(lambda: len(view.set) == 4 and not view.busy, timeout=10000)
    first, steps = names(view), len(view.set._undos)
    go.set()
    qtbot.waitUntil(lambda: names(view) == 'd b a c', timeout=10000)
    assert view.status.text() == texts.SET_SETTLED + texts.SET_MADE_ASIDE.format(count=1)      # (v.9.1.1: the second message took that away)
    assert len(view.set._undos) == steps and first != 'd b a c'     # one step of Undo: the new set
    # somebody moved a song meanwhile: it stays where it was put
    planner.heard = False
    go.clear()
    view.make(songs)
    qtbot.waitUntil(lambda: view._settling and not view.busy, timeout=10000)
    view.move([view.set.songs[0].id], 3)
    mine = names(view)
    go.set()
    qtbot.waitUntil(lambda: planner.heard, timeout=10000)
    qtbot.wait(100)
    assert names(view) == mine


def test_what_was_heard_for_another_set_does_not_order_this_one(qtbot, view, monkeypatch):
    """Two sets made one after the other: the first one's songs are still being listened to when the second one is there."""
    import threading

    from tools.analyzer.live import chain
    first, second = threading.Event(), threading.Event()

    class Planner:
        done = 0

        def knows(self, _songs):
            return False

        def learn(self, songs, **_more):
            (first if len(songs) == 4 else second).wait(10)
            self.done += 1

        def points(self, songs, *_more, **_even_more):
            return {(a, b): 1.0 if b == a - 1 else 20.0 for a in range(len(songs)) for b in range(len(songs)) if a != b} if first.is_set() else {}
    planner = Planner()
    monkeypatch.setattr(chain, 'planner', lambda: planner)
    monkeypatch.setattr(view, 'shape', lambda: 'smooth')

    def made(names_):
        return [setlist.song(f'{name}.mp3', found(f'{name}.mp3', 120, '8A')) for name in names_]
    view.make(made('abcd'))
    qtbot.waitUntil(lambda: len(view.set) == 4 and not view.busy, timeout=10000)
    view.make(made('xy'))
    qtbot.waitUntil(lambda: len(view.set) == 2 and not view.busy, timeout=10000)
    now = names(view)
    first.set()                                                                 # the four are known: nothing for these two
    qtbot.waitUntil(lambda: planner.done == 1, timeout=10000)
    qtbot.wait(200)
    assert names(view) == now and len(view.set) == 2 and view._settling
    second.set()
    qtbot.waitUntil(lambda: view._settling is None, timeout=10000)
    assert sorted(names(view).split()) == ['x', 'y']


def test_how_much_of_each_song_is_played(qtbot, view):
    assert view.parts_box.value() == 'dj' and not view.player.whole
    view.parts_box.buttons['whole'].click()
    assert view.set.whole and view.player.whole and view.store.keep(view.set.songs, view.set.aside, view.set.name, True) in (True, False)
    view.undo()
    assert not view.set.whole and view.parts_box.value() == 'dj' and not view.player.whole


def test_sets_from_before_are_played_whole(tmp_path):
    import json
    path = tmp_path / 'dj-sets.json'
    store = setstore.Store(path)
    store.keep([setlist.song('a.mp3', found('a.mp3', 120, '8A'))], [])
    store.save()
    assert not setstore.Store(path).whole
    data = json.loads(path.read_text('utf-8'))
    del data['whole']
    data['saved'] = [{'name': 'Old', 'folder': 'x', 'when': '2026-12-30T10:00', 'songs': data['songs']}]
    path.write_text(json.dumps(data), 'utf-8')
    old = setstore.Store(path)
    assert old.whole and old.was_whole('x')


def test_songs_of_a_folder_show_up_while_they_are_listened_to(qtbot, tab, tmp_path, monkeypatch):
    """v.9.0.1: the page is there at once; each song joins the list when its turn comes, and then they glide into order."""
    import threading

    from tools.analyzer import memory
    folder, go = tmp_path / 'New', threading.Event()
    folder.mkdir()
    for name in 'abcd':
        (folder / f'{name}.wav').write_bytes(b'RIFF')
    speeds = {'a': (126, '3A'), 'b': (120, '8A'), 'c': (123, '2A'), 'd': (121, '1A')}

    def analyze_many(paths, *, on_start, on_result, **_more):
        for number, path in enumerate(paths[:3]):
            on_start(number)
        on_result(1, found(paths[1], *speeds[paths[1].stem]))
        go.wait(10)
        on_start(3)
        for number in (0, 2, 3):
            on_result(number, found(paths[number], *speeds[paths[number].stem]))
        return len(paths), 0
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', ANALYZE)                     # (the fixture took it away)
    monkeypatch.setattr(memory, 'analyze_many', analyze_many)
    monkeypatch.setattr(tab, '_choose_folder', lambda: [str(folder)])
    tab.show_under(ui.SETS)
    view = tab.set_view
    view.files_wanted.emit(True)
    assert view.front.currentWidget() is view.work and view.busy                # at once, still without a song
    qtbot.waitUntil(lambda: [one.name for one in view.coming] == ['a', 'b', 'c'] and view.coming[1].found.bpm == 120, timeout=10000)
    assert view.table.topLevelItemCount() == 3 and not view.set.everything() and view.table.isEnabled()
    assert view.status.text() == texts.SET_LISTENING.format(done=1, total=3)
    ids = {one.name: one.id for one in view.coming}
    view.play()                                                                 # not yet
    assert not view.player.active
    go.set()
    qtbot.waitUntil(lambda: len(view.set) == 4 and not view.busy, timeout=10000)
    assert not view.coming and view.table.topLevelItemCount() == 4 and names(view) != 'a b c d'
    assert all(view.set.get(ids[name]).name == name for name in 'abc')          # the same rows, so they glide
    # and into a set that is there already
    (folder / 'e.wav').write_bytes(b'RIFF')
    monkeypatch.setattr(memory, 'analyze_many', lambda paths, *, on_start, on_result, **_m: (on_start(0), on_result(0, found(paths[0], 122, '2A')), (1, 0))[2])
    view.files_wanted.emit(True)
    qtbot.waitUntil(lambda: len(view.set) == 5 and not view.busy, timeout=10000)
    assert not view.coming


def test_a_folder_that_is_not_read_to_the_end(qtbot, tab, tmp_path, monkeypatch):
    monkeypatch.setattr(tab, '_choose_folder', lambda: [str(tmp_path / 'nothing here')])
    tab.show_under(ui.SETS)
    view = tab.set_view
    view.files_wanted.emit(True)
    qtbot.waitUntil(lambda: not view.busy and view.front.currentWidget() is view.empty, timeout=10000)
    assert not view.coming and view.new_button.isEnabled()


@pytest.mark.parametrize('skin', ['mono', 'tracker'])
def test_the_song_that_plays_is_filled_and_the_clicked_one_has_an_outline(qtbot, view, looks, skin):
    looks(skin)
    table = view.table

    def look(name):
        QApplication.processEvents()
        card = table.card(table.row_of(next(one.id for one in view.set.songs if one.name == name)))
        image = table.viewport().grab().toImage()
        return [image.pixelColor(x, y).name() for x, y in ((card.left() + 5, card.top() + 11), (card.center().x(), card.top() + 1))]
    fill, plain, edge = theme.PALETTE['primary'], theme.PALETTE['list_ground'], theme.PALETTE['mark']
    pick(view, 'b')
    view._show_playing(str(view.set.songs[2].path))
    assert look('b') == [plain, edge] and look('c') == [fill, fill] and look('d')[0] == plain and look('d')[1] not in (fill, edge)
    pick(view, 'c')                                                             # both: the outline is seen inside
    assert look('c')[0] == fill and look('b') == look('a')


def test_only_the_selected_songs(qtbot, fill):
    tab = fill(a=(120, '1A'), b=(121, '2A'), c=(122, '3A'))
    for song in tab.table.songs()[:2]:
        song.setSelected(True)
    assert '2' in tab.set_button.text()
    tab.set_button.click()
    ready(qtbot, tab.set_view)
    assert names(tab.set_view) == 'a b'


def test_songs_that_cannot_be_placed_stay_in_sight_with_the_reason(qtbot, fill):
    tab = fill(a=(120, '1A'), b=(121, '2A'), silent=(None, '8A'), noise=(100, ''), later=None)
    tab.set_button.click()
    view = tab.set_view
    ready(qtbot, view)
    assert names(view) == 'a b' and sorted(shown(view).split('| ')[1].split()) == ['later', 'noise', 'silent']
    reasons = {one.name: setrows.why_aside(one) for one in view.set.aside}
    assert reasons == {'silent': texts.ASIDE_WHY['bpm'], 'noise': texts.ASIDE_WHY['key'], 'later': texts.ASIDE_WHY['not_done']}
    assert view.aside.isVisible() and texts.ASIDE_TITLE.format(count=3) in view.aside.text()
    assert view.status.text().endswith(texts.SET_MADE_ASIDE.format(count=3))
    pick(view, 'silent')
    QTest.keyClick(view.table, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)        # into the set, by keyboard
    assert names(view) == 'a b silent' and texts.SET_UNKNOWN.format(count=1) in view.summary.text()


def test_the_first_set_is_offered_after_an_analysis_until_one_was_made(qtbot, fill):
    tab = fill(a=(120, '1A'), b=(121, '2A'))
    tab._analyzed((2, 0), 2)
    assert tab.status.text().endswith(texts.SET_INVITE)
    tab.set_button.click()
    ready(qtbot, tab.set_view)
    tab._analyzed((2, 0), 2)
    assert not tab.status.text().endswith(texts.SET_INVITE)


def test_a_new_set_starts_here_and_undo_brings_the_old_one_back(qtbot, view, tab):
    """v.8.43.0: it opened the list of songs, and nothing said why."""
    view.rename('Friday')
    view.new_button.click()
    assert tab.pages.currentWidget() is view and view.empty.isVisible() and view.set.name == '' and not view.set.everything()
    assert view.empty.title.text() == texts.EMPTY_TITLE_AGAIN and view.first.isVisible()
    tab.show_under('')
    for song in tab.table.songs()[:2]:
        song.setSelected(True)
    tab.set_button.click()                                                      # (no question: there is no set to add to)
    ready(qtbot, view)
    assert len(view.set) == 2 and view.set.name == ''
    view.undo_button.click()
    view.empty_undo.click()
    assert names(view) == 'a b c d e' and view.set.name == 'Friday' and view.status.text() == texts.SET_UNDONE.format(what=texts.SET_UNDO_WHAT['new'])


def test_clear_list_takes_every_song_out_and_keeps_the_set(qtbot, view, tab):
    view.rename('Friday')
    view.clear_button.click()
    assert view.empty.isVisible() and view.set.name == 'Friday' and tab.shown_under() == ui.SETS and not view.clear_button.isEnabled()
    view.empty_undo.click()
    assert names(view) == 'a b c d e' and view.status.text() == texts.SET_UNDONE.format(what=texts.SET_UNDO_WHAT['clear'])
    view.clear_button.click()
    view.make([setlist.song(one.path, one.found) for one in view.set._undos[-1][1][:2]])
    ready(qtbot, view)
    assert names(view) == 'a b' and view.set.name == 'Friday'                   # filled again, it is still that set


def test_the_name_of_a_set(qtbot, view, tab, monkeypatch):
    heard = []
    tab.under_shown.connect(heard.append)
    assert tab.under_title() == ''
    dialog = view.ask_name()
    dialog.setTextValue('  Friday night  ')
    dialog.accept()
    assert tab.under_title() == 'Friday night' and heard == [ui.SETS]
    view.move([view.set.songs[0].id], 3)
    assert heard == [ui.SETS]                                                   # only when the name changes
    view.undo()
    view.undo()
    assert view.set.name == '' == tab.under_title()
    view.rename('A very long name for a very long night')
    assert len(tab.under_title()) <= ui.LONGEST_NAME and tab.under_title().endswith('…')
    tab.show_under('')
    assert tab.under_title() == ''
    view._leave()
    again = ui.AnalyzerTab(tab.ctx)
    qtbot.addWidget(again)
    assert again.set_view.set.name == 'A very long name for a very long night'


def test_the_menu_behind_the_name(view, tab):
    from PySide6.QtWidgets import QMenu

    def lines():
        menu = QMenu(view)
        tab.heading_menu(menu)
        return {line.text(): line.isEnabled() for line in menu.actions() if line.text()}
    assert lines() == {texts.SET_RENAME: True, texts.SET_NEW: True, texts.SET_CLEAR: True, texts.SAVE_SET: True, texts.SET_TO_PLAYER: True, texts.SAVED_NONE: False}
    view.new_set()
    assert lines() == {texts.SET_RENAME: True, texts.SET_NEW: False, texts.SET_CLEAR: False, texts.SAVE_SET: False, texts.SET_TO_PLAYER: False, texts.SAVED_NONE: False}


def test_a_set_from_an_older_version_gets_the_better_results(qtbot, view, tab, monkeypatch):
    """Its songs kept what v.8.41 had heard: "unsure" stood there for good (v.8.43.0)."""
    from tools.analyzer import memory
    old = {one.id: {'found': setlist.replace(one.found, bpm=140.0, bpm_alternative=70.0, key_votes=0.0)} for one in view.set.songs[:2]}
    view.set.know(old)
    view.count_as(view.set.songs[1].id, 70)                                     # chosen by hand: that stays
    view._restored, asked = True, []

    def analyze_many(paths, *, on_known, on_result, **_more):
        asked.extend(path.stem for path in paths)
        on_result(0, setlist.replace(found(paths[0], 141.0, '1A'), bpm_alternative=70.5, octave_sure=True))
        on_known({1: setlist.replace(found(paths[1], 140.0, '2A'), bpm_alternative=70.0, octave_sure=True)})
        return 1, 1
    monkeypatch.setattr(memory, 'analyze_many', analyze_many)
    assert view.set.songs[0].unsure_bpm
    view.opened()
    qtbot.waitUntil(lambda: not view.set.songs[0].unsure_bpm, timeout=10000)
    assert asked == ['a', 'b'] and view.set.songs[0].result.bpm == 141 and view.set.songs[1].result.bpm == 70
    assert view.hint.text() == texts.HINT_ORDER                                 # other speeds: the order may be better now
    asked.clear()
    view._restored = True
    view.opened()
    qtbot.wait(200)
    assert asked == []                                                          # once


def test_more_songs_from_the_list(qtbot, view, tab, fill):
    tab.show_under('')
    fill(x=(122.5, '3A'))
    tab.table.clearSelection()
    next(song for song in tab.table.songs() if song.payload.path.stem == 'x').setSelected(True)
    tab.add_to_set()
    ready(qtbot, view)
    assert names(view) in ('a b x c d e', 'a b c x d e')
    tab.add_to_set()
    assert tab.status.text() == texts.SET_HAS_THEM and len(view.set) == 6


def test_dropped_songs_show_the_list_where_they_are_analyzed(view, tab, fill):
    fill(x=(122.5, '3A'))
    assert tab.pages.currentWidget() is tab.list_page and len(view.set) == 5


# ----- changing it -----

def drag(view, name, to: QPoint):
    port, begin = view.table.viewport(), middle(view, name)
    QTest.mousePress(port, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, begin)
    for at in (begin + QPoint(0, 12), begin + QPoint(0, 24), to):
        QApplication.sendEvent(port, QMouseEvent(QEvent.Type.MouseMove, QPointF(at), QPointF(port.mapToGlobal(at)), Qt.MouseButton.NoButton,
                                                 Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    assert view.table.drag.dragging and view.table.drag.mark.isVisible()
    QTest.mouseRelease(port, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, to)


def test_dragging(view):
    drag(view, 'a', middle(view, 'c') + QPoint(0, 8))
    assert names(view) == shown(view) == 'b c a d e'
    drag(view, 'e', middle(view, 'b') - QPoint(0, 8))
    assert names(view) == 'e b c a d'
    assert view.table.selected_ids() == [view.set.songs[0].id]
    drag(view, 'b', QPoint(20, view.table.viewport().height() - 3))             # under the last song: the end
    assert names(view) == 'e c a d b'
    QTest.keyClick(view, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert names(view) == 'e b c a d'


def test_escape_stops_a_drag(view):
    port, begin = view.table.viewport(), middle(view, 'a')
    QTest.mousePress(port, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, begin)
    view.table.drag._moved(begin + QPoint(0, 60))
    assert view.table.drag.dragging
    QTest.keyClick(view.table, Qt.Key.Key_Escape)
    QTest.mouseRelease(port, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, begin + QPoint(0, 60))
    assert names(view) == 'a b c d e' and not view.table.drag.mark.isVisible()


def test_a_song_not_placed_is_dragged_into_the_set(qtbot, fill):
    tab = fill(a=(120, '1A'), b=(121, '2A'), silent=(None, '8A'))
    tab.set_button.click()
    view = tab.set_view
    ready(qtbot, view)
    drag(view, 'silent', middle(view, 'b') - QPoint(0, 8))
    assert names(view) == 'a silent b' and not view.aside.isVisible()


def test_by_keyboard(view):
    pick(view, 'b')
    for _ in range(2):
        QTest.keyClick(view.table, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
    assert names(view) == 'a c d b e'
    QTest.keyClick(view.table, Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier)
    assert view.set.songs[3].pinned and view.pin_button.text() == texts.SET_UNPIN
    QTest.keyClick(view.table, Qt.Key.Key_Delete)
    QTest.keyClick(view.table, Qt.Key.Key_Delete)                               # the next one is selected already
    assert names(view) == 'a c d'
    for _ in range(5):
        QTest.keyClick(view, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert names(view) == 'a b c d e' and not any(one.pinned for one in view.set.songs)


def test_order_again_leaves_pinned_songs(qtbot, view):
    view.move([view.set.songs[4].id], 0)
    pick(view, 'e')
    view.pin_button.click()
    view.move([view.set.songs[1].id], 5)
    view.order_button.click()
    ready(qtbot, view)
    assert view.set.songs[0].name == 'e' and view.status.text() == texts.SET_ORDERED
    view.order_button.click()
    ready(qtbot, view)
    assert view.status.text() == texts.SET_ORDERED_SAME


def test_an_unsure_bpm_is_pointed_out_and_chosen_in_its_row(qtbot, fill):
    tab = fill(a=(120, '1A'), b=(121, '2A'), slow=(61, '3A', False), other=(122, '4A', False))
    tab.set_button.click()
    view = tab.set_view
    ready(qtbot, view)
    assert view.hint.text() == texts.HINT_BPM.format(count=2) and view.hint_button.isVisible()
    view.show_next_unsure()
    first = view.table.current_id()
    view.show_next_unsure()
    assert {first, view.table.current_id()} == {one.id for one in view.set.to_decide()}
    slow = next(one for one in view.set.songs if one.name == 'slow')
    choices = view.table.choices(view.table.row_of(slow.id))
    assert [bpm for bpm, _ in choices] == [61, 122]
    QTest.mouseClick(view.table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, choices[1][1].center())
    assert view.set.get(slow.id).result.bpm == 122
    assert next(entry for entry in tab.entries.values() if entry.path.stem == 'slow').result.bpm == 61      # only in the set
    other = next(one for one in view.set.songs if one.name == 'other')
    view.count_as(other.id, 122)                                                # the one shown was right
    assert view.hint.text() == texts.HINT_ORDER and view.hint_button.text() == texts.SET_ORDER
    view.hint_button.click()                                                    # the line's own button does it
    ready(qtbot, view)
    assert view.hint.text() not in (texts.HINT_ORDER, texts.HINT_BPM.format(count=1))


def test_what_to_do_next(qtbot, view, fill):
    first = view.set.songs[0]
    view.set.swap(first.id, setlist.song('x', found('x', 170, '8B'), title='x'))
    view.refresh()
    assert view.hint.text() == texts.HINT_HARD.format(count=1)
    view.hint_button.click()
    assert view.table.current_id() == view.set.songs[1].id and view.swap_button.property('role') == 'primary'
    view.set.start([setlist.song(f's{n}', found(f's{n}', 74 + 13 * n, code)) for n, code in enumerate(('1A', '6B', '10A', '3B'))])
    view.refresh()
    assert view.hint.text().startswith(texts.HINT_CLASH.split('{')[0])
    view.set.start([setlist.song('k', found('k', key_sure=False)), setlist.song('l', found('l'))])
    view.refresh()
    assert view.hint.text() == texts.HINT_KEY.format(count=1)
    view.set.start([first])
    view.refresh()
    assert view.hint.text() == texts.SET_ONE and view.play_button.isEnabled() and not view.order_button.isEnabled()
    view.set.clear()
    view.refresh()
    assert not view.hint.isVisible() and not view.play_button.isEnabled()


# ----- Swap -----

def test_swapping_for_a_better_song(qtbot, view):
    view.set.swap(view.set.songs[1].id, view.set.songs[4])
    view.refresh()
    assert names(view) == 'a e c d b'
    pick(view, 'e')
    view.swap_button.click()
    assert view.panel.isVisible() and view.panel.title.text() == texts.SWAP_TITLE.format(number=2)
    assert view.panel.buttons[0].accessibleName() == texts.SWAP_DO_NAME.format(name='b')
    view.panel.buttons[0].click()
    assert names(view) == 'a b c d e' and not view.panel.isVisible()
    assert view.status.text() == texts.SET_SWAPPED.format(name='b', number=2)


def test_songs_that_are_not_in_the_set_are_offered_too(qtbot, view, tab, fill):
    fill(x=(121, '2A'))
    view.set.swap(view.set.songs[1].id, setlist.song('z', found('z', 90, '9B'), title='z'))
    tab.show_under(ui.SETS)
    view.refresh()
    pick(view, 'z')
    view.swap()
    wanted = [key for key in view.panel.buttons if key.accessibleName() == texts.SWAP_DO_NAME.format(name='x')]
    wanted[0].click()
    assert names(view) == 'a x c d e'


def test_the_panel_follows_the_song_and_closes(view):
    pick(view, 'b')
    QTest.keyClick(view.table, Qt.Key.Key_E, Qt.KeyboardModifier.ControlModifier)
    assert view.panel.isVisible() and not view.panel.buttons                    # nothing fits better than what is perfect
    pick(view, 'c')
    assert view.panel.title.text() == texts.SWAP_TITLE.format(number=3)
    QTest.keyClick(view.panel.close_button, Qt.Key.Key_Escape)
    assert not view.panel.isVisible() and view.song.isVisible() and view.table.isVisible()


def test_in_a_narrow_window_the_songs_and_their_panel_stand_side_by_side(view, tab):
    tab.resize(700, 600)
    pick(view, 'b')
    assert view.table.isVisible() and view.song.isVisible() and view.table.viewport().width() >= 250
    view.swap()
    assert view.panel.isVisible() and view.table.isVisible() and not view.song.isVisible()
    assert view.panel.width() == view.song.width()                              # nothing jumps


# ----- the panel for a song, and the energy -----

def test_the_panel_shows_only_what_fits_what_is_selected(qtbot, fill):
    tab = fill(a=(120, '1A'), b=(121, '2A'), slow=(61, '3A', False), silent=(None, '8A'))
    tab.set_button.click()
    view = tab.set_view
    ready(qtbot, view)
    panel, keys = view.song, (view.swap_button, view.listen_button, view.pin_button, view.out_button)
    view.table.clearSelection()
    assert panel.words.text() == texts.PANEL_NONE and not any(key.isVisible() for key in keys)
    between, last = (one.name for one in view.set.songs[-2:])
    pick(view, last)
    assert panel.number.text() == texts.PANEL_NUMBER.format(number=3) and panel.name.words == last and all(key.isVisible() for key in keys)
    assert panel.lines.count() == 1 and not panel.speed_box.isVisible()         # nothing comes after the last song
    pick(view, between)
    assert panel.lines.count() == 2
    pick(view, 'a', 'b')
    assert panel.words.text() == texts.PANEL_SEVERAL.format(count=2) and [key.isVisible() for key in keys] == [False, False, True, True]
    pick(view, 'silent')
    assert panel.number.text() == texts.PANEL_ASIDE and [key.isVisible() for key in keys] == [False, False, False, True]
    pick(view, 'slow')
    assert panel.speed_box.isVisible() and list(panel.speed.buttons) == [61, 122]
    panel.speed.buttons[122].click()
    assert next(one for one in view.set.songs if one.name == 'slow').result.bpm == 122


def test_the_energy_is_a_line_and_a_click_goes_to_the_song(view, tab):
    line = view.line
    assert not line.isVisible()                                                 # no energies are known
    for one, energy in zip(view.set.songs, (2, 4, 6, 8, 10)):
        view.set.know({one.id: {'found': setlist.replace(one.found, energy=float(energy))}})
    view.refresh()
    assert line.isVisible()
    points = line.points()
    assert [number for number, _ in points] == [0, 1, 2, 3, 4] and [at.y() for _, at in points] == sorted((at.y() for _, at in points), reverse=True)
    QTest.mouseClick(line, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, points[3][1].toPoint())
    assert view.table.selected_ids() == [view.set.songs[3].id] == list(line.ids)
    tab.resize(1100, 480)                                                       # the songs need the room
    assert not line.isVisible()


# ----- playing -----

def test_the_set_plays_in_its_order(view, tab, monkeypatch):
    got = []
    monkeypatch.setattr(view.player, 'play', lambda songs, begin=0: got.append([one.path.stem for one in songs[begin:]]))
    view.move([view.set.songs[4].id], 0)
    view.play_button.click()
    assert got[0] == list('eabcd')
    for click in (QTest.mouseClick, QTest.mouseDClick):                         # as a mouse does it: a click, then the double one
        click(view.table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, middle(view, 'c'))
    assert got[1] == list('cd')
    pick(view, 'b')
    QTest.keyClick(view.table, Qt.Key.Key_Return)
    assert got[2] == list('bcd')


def test_a_file_that_is_gone_is_said_and_marked(view, tab, monkeypatch):
    view.set.songs[1].path.rename(view.set.songs[1].path.with_name('moved.wav'))
    got = []
    monkeypatch.setattr(view.player, '_go', lambda song, play=False: got.append(song))
    view.play_button.click()
    assert got == [view.set.songs[0]]
    view.player.current = view.set.songs[0].id
    assert view.player.following is view.set.songs[2]                           # and it is passed over
    view.player.current = None
    assert view.set.songs[1].missing and 'b.wav' in view.status.text()


# ----- how it looks -----

@pytest.fixture
def looks(qapp):
    """looks(skin): the app's own fonts and style, as on the screen."""
    from core import fonts
    from core.style import AppStyle
    style, font, sheet = qapp.style().name(), qapp.font(), qapp.styleSheet()

    def put_on(skin):
        fonts.load()
        qapp.setStyle(AppStyle())
        theme.apply('light', skin=skin)
    yield put_on
    theme.plain()
    qapp.setStyle(style)
    qapp.setFont(font)
    qapp.setStyleSheet(sheet)


@pytest.mark.parametrize('layout', ['classic', 'top', 'side', 'minimal'])
def test_every_button_layout(view, tab, layout):
    tab.ctx.settings.update_section(BUTTON_LAYOUT, analyzer=layout)
    tab.resize(1400, 900)
    QApplication.processEvents()
    assert view.buttons.shown == layout
    assert (view.play_button.isVisible() or layout == 'minimal') and view.add_button.isVisible() and view.table.isVisible()


@pytest.mark.parametrize('skin', ['silver', 'tracker', 'playlist'])            # (two with wide letters)
@pytest.mark.parametrize('width', [750, 1100, 1700])
def test_no_song_loses_its_name(qtbot, view, tab, width, skin, looks):
    looks(skin)
    for wide in (1200, width):                      # (the first one is with the new letters)
        tab.resize(wide, 700)
        QApplication.processEvents()
    QApplication.processEvents()
    table = view.table
    place = table.bpm_place(table.topLevelItem(0))
    assert place.left() - setrows.WORDS_AT >= 120 and table.card(table.topLevelItem(0)).right() <= table.viewport().width()


def test_the_changes_stand_between_the_cards(view):
    table = view.table
    first, second = (table.card(table.topLevelItem(n)) for n in (0, 1))
    link = table.link(0)
    assert first.bottom() < link.top() and link.bottom() < second.top()         # a card, the way into the next one, the next card
    assert table.change_at(link.center()) == 0 and table.change_at(table.link(3).center()) == 3
    assert table.change_at(first.center()) is None and table.change_at(second.center()) is None
    words = table.topLevelItem(0).text(0)                                       # for a screen reader
    assert words.startswith('1. a') and '120 BPM' in words and setrows.change_words(view.set.changes()[0]) in words


@pytest.mark.parametrize('skin', skins.NAMES)
@pytest.mark.parametrize('mode', ['light', 'dark'])
def test_the_words_can_be_read_in_every_skin(skin, mode):
    colours = skins.get(skin).palette(mode)

    def light(name):
        parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in QColor(colours[name]).getRgbF()[:3]]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2] + 0.05
    for words, ground in (('ok', 'list_ground'), ('warning', 'list_ground'), ('danger', 'list_ground'), ('list_dim', 'list_ground'),
                          ('danger', 'danger_tint'), ('text', 'danger_tint'), ('on_primary', 'primary'), ('text', 'field'),
                          ('muted', 'panel'), ('ok', 'panel'), ('warning', 'panel'), ('danger', 'panel')):
        a, b = light(words), light(ground)
        assert max(a, b) / min(a, b) >= 4.5, (words, ground, round(max(a, b) / min(a, b), 2))


def test_no_movement_without_animations(view, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'off')
    pick(view, 'b')
    view.swap()
    view.close_swap()
    assert not motion._blends


def test_a_long_set_is_shown_quickly(qtbot, view):
    import time
    songs = [setlist.song(f's{n}', found(f's{n}', 90 + n % 50, f'{n % 12 + 1}A'), title=f'Song {n}') for n in range(300)]
    view.set.start(songs, list(range(300)))
    began = time.process_time()
    view.refresh()
    QApplication.processEvents()
    assert time.process_time() - began < 1.5 and view.table.topLevelItemCount() == 300


# ----- saving, opening again, shapes and listening (v.8.27.0) -----

def test_the_set_is_there_after_a_restart(qtbot, view, tab, isolated_settings):
    view.move([view.set.songs[4].id], 0)
    view._leave()
    again = ui.AnalyzerTab(tab.ctx)
    qtbot.addWidget(again)
    assert names(again.set_view) == 'e a b c d' and again.set_view.front.currentWidget() is again.set_view.work
    remove_when_free(again.set_view.set.songs[1].path)      # (the page before may still be listening to it)
    again.show()
    again.show_under(ui.SETS)
    qtbot.waitUntil(lambda: again.set_view.set.songs[1].missing, timeout=10000)


def test_saving_the_set_and_opening_it_again(qtbot, view, tab, monkeypatch, tmp_path):
    from tools.analyzer import setsave
    monkeypatch.setattr(setsave, 'edit_copy', lambda *a, **k: None)             # (the songs here are no real sound; test_setsave.py has some)
    view.save_as('Friday', setsave.plan(view.set.songs).items, 'name')
    ready(qtbot, view)
    assert view.last_saved.name == 'Friday' and view.folder_button.isVisibleTo(view), view.status.text()
    assert view.set.name == 'Friday'                                            # and it is called that from now on
    assert sorted(path.name for path in view.last_saved.iterdir())[0] == '01 - 1A - 120 - a.wav'
    view.move([view.set.songs[4].id], 0)
    view.saved_button.menu.aboutToShow.emit()
    [line] = view.saved_button.menu.actions()
    assert line.text() == texts.SAVED_LINE.format(name='Friday', count=5)
    line.trigger()
    ready(qtbot, view)
    assert names(view) == 'a b c d e' and view.status.text() == texts.SAVED_OPENED.format(name='Friday')
    view.new_set()
    assert not view.folder_button.isVisibleTo(view)
    view.undo()
    assert view.set.name == 'Friday' and view.folder_button.isVisibleTo(view)
    view.undo()
    assert names(view) == 'e a b c d'


def test_the_save_window(qtbot, view, tmp_path):
    from tools.analyzer.savewindow import SaveWindow
    window = SaveWindow(view, view.set.songs, 1, tmp_path)
    qtbot.addWidget(window)
    assert window.save_button.isEnabled() and not window.mp3.isVisibleTo(window)
    assert texts.SAVESET_ASIDE.format(count=1) in window.problems.text()
    window.name_box.setText('  ')
    assert not window.save_button.isEnabled()


def test_the_save_window_makes_one_mix_too(qtbot, view, tmp_path, monkeypatch):
    from tools.analyzer import mixfile
    from tools.analyzer.savewindow import MIX, SaveWindow
    window = SaveWindow(view, view.set.songs, 0, tmp_path)
    qtbot.addWidget(window)
    window.show()
    assert not window.as_mix and window.style_box.isVisible() and not window.kind_box.isVisible()
    high = window.height()
    window.what_box.set_value(MIX)
    assert window.as_mix and window.kind_box.isVisible() and not window.style_box.isVisible() and window.save_button.text() == texts.MIXFILE_DO
    assert window.about.text() == texts.MIXFILE_WHAT and abs(window.height() - high) < 30
    assert window.kind == 'AAC / M4A' and window.size_box.isVisible() and not window.small
    window.size_box.set_value('small')
    assert window.small
    window.kind_box.setCurrentIndex(window.kind_box.findData('FLAC'))
    assert not window.small and not window.size_box.isVisible()
    window.accept()
    again = SaveWindow(view, view.set.songs, 0, tmp_path)
    qtbot.addWidget(again)
    assert again.as_mix and again.kind == 'FLAC'
    asked = []
    folder = tmp_path / 'made'
    monkeypatch.setattr(mixfile, 'make', lambda songs, hows, name, kind, guard, **more: asked.append((len(songs), len(hows), name, kind)) or mixfile.MixFile(folder, folder / 'x', (0.0,), 1.0))
    view.save_mix('Friday', again.songs_there, again.kind, again.small)
    assert not view.busy                                                        # the page stays free
    qtbot.waitUntil(lambda: view.last_saved == folder, timeout=10000)
    assert asked == [(5, 4, 'Friday', 'FLAC')] and view.folder_button.isVisibleTo(view) and 'made' in view.status.text()

    def broken(*_a, **_k):
        from core.errors import MultitoolError
        raise MultitoolError('no such song')
    monkeypatch.setattr(mixfile, 'make', broken)
    view.save_mix('Friday', again.songs_there, 'MP3')
    qtbot.waitUntil(lambda: 'no such song' in view.status.text(), timeout=10000)


def test_choosing_a_shape_orders_the_set_again(qtbot, view, tab):
    for one, energy in zip(view.set.songs, (9, 2, 5, 3, 7)):
        view.set.know({one.id: {'found': setlist.replace(one.found, energy=float(energy), camelot='8A', bpm=120.0)}})
    view.refresh()
    view.shape_box.setCurrentIndex(view.shape_box.findData(setorder.RISING))
    ready(qtbot, view)
    assert [one.energy for one in view.set.songs] == [2, 3, 5, 7, 9] and logic.options()['set_shape'] == setorder.RISING


@pytest.fixture
def heard(view, monkeypatch):
    """The clips that would be played; nothing is heard in tests."""
    from tools.analyzer import setview, transition
    played = []
    monkeypatch.setattr(setview, 'good_rate', lambda: 44100)
    monkeypatch.setattr(transition, 'make', lambda one, other, how='', **_k: transition.Clip(f'{one.name}>{other.name}'.encode(), 44100, 60, True))
    monkeypatch.setattr(view.clip, '_open', lambda samples, rate: played.append(samples.decode()) or (Silent(), Silent()))
    return played


class Silent:
    def stop(self): pass
    def deleteLater(self): pass


def test_listening_to_one_change(qtbot, view, tab, heard):
    paused = []
    tab.ctx.bus.hush.connect(lambda: paused.append(1))
    pick(view, 'b')
    view.listen_button.click()
    qtbot.waitUntil(lambda: view.clip.playing, timeout=10000)
    assert heard == ['b>c'] and paused == [1] and view.table.heard == 1 and view.listen_button.toolTip()
    view.listen_button.click()
    assert not view.clip.playing and view.table.heard is None
    sign = QPoint(setrows.WORDS_AT + 5, view.table.link(3).center().y())
    QTest.mouseClick(view.table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, sign)     # the sign between two songs
    qtbot.waitUntil(lambda: view.clip.playing, timeout=10000)
    assert heard[-1] == 'd>e'
    tab.show_under('')
    assert not view.clip.playing                                                # the page is left: silence
    tab.show_under(ui.SETS)
    pick(view, 'e')
    assert not view.listen_button.isEnabled()                                   # nothing comes after the last one


def test_the_first_change_is_played_while_another_one_plays(qtbot, view, heard):
    view.listen(2)
    qtbot.waitUntil(lambda: view.clip.playing, timeout=10000)
    view.listen(0)
    qtbot.waitUntil(lambda: heard == ['c>d', 'a>b'], timeout=10000)
    view.listen(0)
    assert not view.clip.playing


def test_what_is_put_right_in_the_list_counts_in_the_set(view, tab):
    entry = next(each for each in tab.entries.values() if each.path.stem == 'b')
    tab.put_right(entry, bpm=60.5)
    tab.put_right(entry, key='C major')
    song = view.set.songs[1]
    assert (song.name, song.result.bpm, song.result.camelot) == ('b', 60.5, '8B') and not song.unsure_bpm and not song.unsure_key
    view.count_as(view.set.songs[2].id, 244)                                    # a speed chosen in this set …
    other = next(each for each in tab.entries.values() if each.path.stem == 'c')
    other.result = found(other.path, 122.1, '3A')                               # … stays when the song is analyzed again
    tab._tell_set([other.id])
    assert view.set.songs[2].result.bpm == pytest.approx(244.2)


def test_the_song_in_the_player_is_marked(view, tab):
    playing = tab.ctx.bus.say_playing
    rows = [view.table.topLevelItem(n) for n in range(5)]

    def marked():
        return [n for n, row in enumerate(rows) if row.text(0).startswith(texts.SET_PLAYING)]
    assert marked() == [] and view.line.playing is None
    playing(str(view.set.songs[1].path), True)
    assert marked() == [1] and view.line.playing == view.set.songs[1].id
    playing(str(view.set.songs[1].path), False)                                 # paused: it is still the one
    playing(str(view.set.songs[2].path).upper() if os.name == 'nt' else str(view.set.songs[2].path), True)
    assert marked() == [2]
    playing(str(view.set.songs[2].path), True)
    view.move([view.set.songs[2].id], 0)                                        # the mark goes with the song
    rows = [view.table.topLevelItem(n) for n in range(5)]
    assert marked() == [0]
    playing('C:/other/song.mp3', True)
    assert marked() == [] and view.line.playing is None
    playing('', False)


def test_the_list_goes_along_with_the_music_but_not_away_from_somebody(view, tab):
    songs = [setlist.song(f's{n}', found(f's{n}', 120, '8A'), title=f'Song {n}') for n in range(60)]
    view.set.start(songs, list(range(60)))
    view.refresh()
    table = view.table

    def seen(number):
        return table.viewport().rect().contains(table.card(table.topLevelItem(number)).center())
    table.set_playing('s20')
    assert seen(20)
    table.set_playing('s40')
    assert seen(40)
    table.verticalScrollBar().setValue(0)                                       # somebody looks at the beginning
    table.set_playing('s41')
    assert seen(0) and not seen(41)


def test_one_change_is_said_in_the_singular(fill, qtbot):
    """v.8.42.0: "1 posibles, 1 difíciles"."""
    tab = fill(a=(120, '1A'), b=(121, '3A'), c=(122, '9B'))
    tab.set_button.click()
    ready(qtbot, tab.set_view)
    words = tab.set_view.summary.text()
    assert texts.SET_POSSIBLE.format(count=1) in words and texts.SET_HARD.format(count=1) in words
    if texts.SET_HARD.format(count=2) == '2 difíciles':
        assert '1 posible,' in words and '1 difícil' in words and 'difíciles' not in words


def test_the_button_for_a_set_has_one_name_in_every_width(fill, qtbot):
    """v.8.42.0: "DJ set (9)" beside messages about "Make a DJ set…"."""
    tab = fill(a=(120, '1A'), b=(121, '2A'))
    for width in range(1700, 700, -50):
        tab.resize(width, 700)
        QApplication.processEvents()
        assert tab.set_button.text() == texts.MAKE_SET_COUNT.format(count=2), width
