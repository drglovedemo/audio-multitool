"""The DJ set on the BPM & Key page (setview.py): made from the page's songs, changed by mouse and keyboard, played."""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from core import motion, skins, theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.settings import BUTTON_LAYOUT
from core.toolkit import Context
from tools.analyzer import logic, setlist, setorder, setrows, texts, ui

pytestmark = pytest.mark.gui


def found(path, bpm=120.0, code='8A', sure=True, key_sure=True):
    return logic.Result(Path(path), bpm=bpm, camelot=code, key='A minor' if code else '', beat_strength=0.9 if sure else 0.1,
                        key_score=0.9, key_margin=0.9 if key_sure else 0.01, key_alternative='C major')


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


def middle(view, name, column=setrows.SONG) -> QPoint:
    row = view.table.row_of(next(one.id for one in view.set.everything() if one.name == name))
    rect = view.table.visualItemRect(row)
    return QPoint(view.table.columnViewportPosition(column) + view.table.columnWidth(column) // 2, rect.center().y())


# ----- from the list to the set and back -----

def test_without_songs_there_is_nothing_to_make(tab):
    assert not tab.set_button.isEnabled() and texts.SET_NEEDS in tab.set_button.toolTip()


def test_a_set_of_every_song_with_a_result(view, tab):
    assert tab.pages.currentWidget() is view and view.isVisible() and not tab.table.isVisible()
    assert shown(view) == 'a b c d e'
    assert view.status.text() == texts.SET_MADE.format(count=5)
    assert texts.SET_GOOD.format(count=4) in view.summary.text() and view.hint.text() == texts.HINT_READY
    view.back_button.click()
    assert tab.pages.currentWidget() is tab.list_page and tab.table.isVisible()
    assert tab.set_button.text() == texts.OPEN_SET
    tab.set_button.click()
    assert tab.pages.currentWidget() is view and names(view) == 'a b c d e'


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


def test_a_new_set_and_undo_brings_the_old_one_back(qtbot, view, tab):
    view.new_button.click()
    assert tab.pages.currentWidget() is tab.list_page and tab.status.text() == texts.SET_PICK
    for song in tab.table.songs()[:2]:
        song.setSelected(True)
    tab.set_button.click()
    ready(qtbot, view)
    assert len(view.set) == 2
    view.undo_button.click()
    assert names(view) == 'a b c d e' and view.status.text() == texts.SET_UNDONE.format(what=texts.SET_UNDO_WHAT['new'])


def test_more_songs_from_the_list(qtbot, view, tab, fill):
    view.back_button.click()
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
    index = view.table.indexFromItem(view.table.row_of(slow.id), setrows.BPM)
    choices = view.table.choices(index, view.table.visualRect(index))
    assert [bpm for bpm, _ in choices] == [61, 122]
    QTest.mouseClick(view.table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, choices[1][1].center())
    assert view.set.get(slow.id).result.bpm == 122
    assert next(entry for entry in tab.entries.values() if entry.path.stem == 'slow').result.bpm == 61      # only in the set
    other = next(one for one in view.set.songs if one.name == 'other')
    view.count_as(other.id, 122)                                                # the one shown was right
    assert view.hint.text() == texts.HINT_ORDER
    view.order_button.click()
    ready(qtbot, view)
    assert view.hint.text() not in (texts.HINT_ORDER, texts.HINT_BPM.format(count=1))


def test_what_to_do_next(qtbot, view, fill):
    first = view.set.songs[0]
    view.set.swap(first.id, setlist.song('x', found('x', 170, '8B'), title='x'))
    view.refresh()
    assert view.hint.text() == texts.HINT_HARD.format(count=1)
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
    tab.open_set()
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
    assert not view.panel.isVisible() and view.table.isVisible()


def test_in_a_narrow_window_the_panel_takes_the_lists_place(qtbot, view, tab):
    tab.resize(700, 600)
    pick(view, 'b')
    view.swap()
    assert view.panel.isVisible() and not view.table.isVisible()
    tab.resize(1100, 700)
    qtbot.waitUntil(view.table.isVisible)
    assert view.panel.width() < view.table.width()
    view.close_swap()
    assert view.table.isVisible()


# ----- playing -----

def test_the_set_plays_in_its_order(view, tab):
    got = []
    tab.ctx.bus.play_set.connect(got.append)
    view.move([view.set.songs[4].id], 0)
    view.play_button.click()
    assert [Path(path).stem for path in got[0]] == list('eabcd')
    for click in (QTest.mouseClick, QTest.mouseDClick):                         # as a mouse does it: a click, then the double one
        click(view.table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, middle(view, 'c'))
    assert [Path(path).stem for path in got[1]] == list('cd')
    pick(view, 'b')
    QTest.keyClick(view.table, Qt.Key.Key_Return)
    assert [Path(path).stem for path in got[2]] == list('bcd')


def test_a_file_that_is_gone_is_said_and_marked(view, tab):
    view.set.songs[1].path.rename(view.set.songs[1].path.with_name('moved.wav'))
    got = []
    tab.ctx.bus.play_set.connect(got.append)
    view.play_button.click()
    assert [Path(path).stem for path in got[0]] == list('acde')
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
    assert view.play_button.isVisible() and view.back_button.isVisible() and view.table.isVisible()


@pytest.mark.parametrize('skin', ['silver', 'tracker', 'playlist'])            # (two with wide letters)
@pytest.mark.parametrize('width', [750, 1100, 1700])
def test_no_song_loses_its_name(qtbot, view, tab, width, skin, looks):
    looks(skin)
    for wide in (1200, width):                      # (the first one is with the new letters)
        tab.resize(wide, 700)
        QApplication.processEvents()
    QApplication.processEvents()
    table = view.table
    qtbot.waitUntil(lambda: sum(table.columnWidth(column) for column in range(6)) <= table.viewport().width() + 1, timeout=2000)
    assert table.columnWidth(setrows.SONG) >= 120


def test_the_changes_stand_between_the_rows(view):
    table = view.table
    first, second = (table.visualItemRect(table.topLevelItem(n)) for n in (0, 1))
    left = table.columnViewportPosition(setrows.CHANGE) + 20
    assert table.change_at(QPoint(left, first.bottom())) == table.change_at(QPoint(left, second.top())) == 0
    assert table.change_at(QPoint(left, first.top() + 2)) is None and table.change_at(QPoint(left, second.bottom())) == 1
    assert table.topLevelItem(0).text(setrows.CHANGE) == setrows.change_words(view.set.changes()[0])        # for a screen reader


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
    assert names(again.set_view) == 'e a b c d' and again.set_button.text() == texts.OPEN_SET
    again.set_view.set.songs[1].path.unlink()
    again.show()
    again.set_button.click()
    qtbot.waitUntil(lambda: again.set_view.set.songs[1].missing, timeout=10000)


def test_saving_the_set_and_opening_it_again(qtbot, view, tab, monkeypatch, tmp_path):
    from tools.analyzer import setsave
    monkeypatch.setattr(setsave, 'edit_copy', lambda *a, **k: None)             # (the songs here are no real sound; test_setsave.py has some)
    view.save_as('Friday', setsave.plan(view.set.songs).items, 'name')
    ready(qtbot, view)
    assert view.last_saved.name == 'Friday' and view.folder_button.isVisibleTo(view), view.status.text()
    assert sorted(path.name for path in view.last_saved.iterdir())[0] == '01 - 1A - 120 - a.wav'
    view.move([view.set.songs[4].id], 0)
    view.saved_button.menu.aboutToShow.emit()
    [line] = view.saved_button.menu.actions()
    assert line.text() == texts.SAVED_LINE.format(name='Friday', count=5)
    line.trigger()
    ready(qtbot, view)
    assert names(view) == 'a b c d e' and view.status.text() == texts.SAVED_OPENED.format(name='Friday')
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
    monkeypatch.setattr(transition, 'make', lambda one, other, **_k: transition.Clip(f'{one.name}>{other.name}'.encode(), 44100, 60, True))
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
    sign = QPoint(view.table.columnViewportPosition(setrows.CHANGE) + 20, view.table._change_cell(3).center().y())
    QTest.mouseClick(view.table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, sign)     # the sign between two songs
    qtbot.waitUntil(lambda: view.clip.playing, timeout=10000)
    assert heard[-1] == 'd>e'
    view.back_button.click()
    assert not view.clip.playing                                                # the page is left: silence
    tab.open_set()
    pick(view, 'e')
    assert not view.listen_button.isEnabled()                                   # nothing comes after the last one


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
