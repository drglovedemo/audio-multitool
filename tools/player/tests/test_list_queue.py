"""Dragging songs in the Player's list, "Next: …", the time left, and the list following the playing song (v.8.20.0)."""
from __future__ import annotations

import random

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtWidgets import QApplication

from tools.player import logic, texts, ui
from tools.player.logic import Queue

from .test_list_menu import names, queue_of
from .test_list_speed import OTHER, ROOT, Engine, loose, same_as_a_redraw, songs_in
from .test_ui import make_tab    # noqa: F401  (a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(make_tab, qtbot):    # noqa: F811
    """Root: a, b, c · Other: d, e · x (alone). Both folders open."""
    tab = make_tab()
    tab.audio = Engine([])
    tab._loaded((songs_in(ROOT, 'a.mp3', 'b.mp3', 'c.mp3') + songs_in(OTHER, 'd.mp3', 'e.mp3') + loose('x.mp3'), []))
    for group in tab._folder_rows:
        group.setExpanded(True)
    tab.resize(1000, 800)
    tab.show()
    qtbot.wait(10)
    return tab


def order(tab):    # noqa: F811
    return ''.join(track.title for track in tab.queue.tracks)


def rows(tab):    # noqa: F811
    """The rows as shown, each folder's songs in brackets."""
    def text(parent):
        return ''.join(f'[{text(item)}]' if isinstance(item, ui.GroupItem) else item.payload.title
                       for item in (parent.child(i) for i in range(parent.childCount())))
    return text(tab.table.invisibleRootItem())


def item(tab, title):    # noqa: F811
    return next(song for song in tab.table.songs() if song.payload.title == title)


def mouse(tab, kind, at, button=Qt.MouseButton.LeftButton, keys=Qt.KeyboardModifier.NoModifier):    # noqa: F811
    view = tab.table.viewport()
    down = Qt.MouseButton.NoButton if kind == QEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
    if kind == QEvent.Type.MouseMove:
        button = Qt.MouseButton.NoButton
    QApplication.sendEvent(view, QMouseEvent(kind, QPointF(at), QPointF(view.mapToGlobal(at)), button, down, keys))


def spot(tab, row, lower):    # noqa: F811
    rect = tab.table.visualItemRect(row)
    return QPoint(rect.left() + 40, rect.bottom() - 3 if lower else rect.top() + 3)


def drag(tab, row, to, lower=False, drop=True):    # noqa: F811
    """Drag a row to the upper or lower half of another row (or to a point)."""
    end = to if isinstance(to, QPoint) else spot(tab, to, lower)
    start = spot(tab, row, False)
    mouse(tab, QEvent.Type.MouseButtonPress, start)
    mouse(tab, QEvent.Type.MouseMove, start + QPoint(0, 2))
    mouse(tab, QEvent.Type.MouseMove, end)
    if drop:
        mouse(tab, QEvent.Type.MouseButtonRelease, end)


def under_the_list(tab):    # noqa: F811
    return QPoint(60, tab.table.viewport().height() - 40)


# --- dragging --------------------------------------------------------------------------------------

@pytest.mark.parametrize('what, to, lower, after', [
    ('a', 'c', True, '[bca][de]x'),             # within its folder it stays in it
    ('c', 'a', False, '[cab][de]x'),
    ('x', 'a', False, 'x[abc][de]'),            # at a folder's edge another song goes beside the whole folder
    ('x', 'c', True, '[abc]x[de]'),
    ('x', 'a', True, '[a]x[bc][de]'),           # in its middle it plays exactly there, on its own
    ('d', 'b', False, '[a]d[bc][e]x'),
    ('d', 'e', True, '[abc][ed]x'),
    ('b', 'x', True, '[ac][de]xb'),
])
def test_a_song_goes_where_the_line_is(tab, what, to, lower, after):    # noqa: F811
    drag(tab, item(tab, what), item(tab, to), lower)
    assert rows(tab) == after and order(tab) == after.translate({91: None, 93: None})
    assert [t.title for t in tab.selected_tracks()] == [what] and not tab.row_drag.dragging
    same_as_a_redraw(tab)
    tab.list_menu.undo()
    assert rows(tab) == '[abc][de]x' and tab.status.text() == texts.MOVED_BACK


def test_a_song_comes_home_to_its_folder(tab):    # noqa: F811
    drag(tab, item(tab, 'b'), under_the_list(tab))
    assert rows(tab) == '[ac][de]xb' and item(tab, 'b').payload.folder is None
    drag(tab, item(tab, 'b'), item(tab, 'c'), False)
    assert rows(tab) == '[abc][de]x' and item(tab, 'b').payload.folder == ROOT


def test_a_folder_moves_whole(tab):    # noqa: F811
    drag(tab, tab.table.topLevelItem(1), item(tab, 'a'), False)
    assert rows(tab) == '[de][abc]x'
    assert all(group.isExpanded() for group in tab._folder_rows)
    drag(tab, tab.table.topLevelItem(0), item(tab, 'b'), False)         # and between another folder's songs
    assert rows(tab) == '[a][de][bc]x'
    t = tab.table
    to = under_the_list(tab)
    def look():
        bar = t.verticalScrollBar()
        return [(r.text(0), t.visualItemRect(r).top(), t.visualItemRect(r).height()) for g in [t.topLevelItem(i) for i in range(t.topLevelItemCount())] for r in [g] + [g.child(k) for k in range(g.childCount())]], t.viewport().height(), t.height(), (bar.value(), bar.maximum()), tab.scroll.verticalScrollBar().maximum(), tab.titles.roomy, tab.size(), to, tab.eq_panel.height(), tab.status.text()
    before = look()
    drag(tab, t.topLevelItem(1), to, drop=False)
    middle = look(), tab.row_drag.place(to)
    mouse(tab, QEvent.Type.MouseButtonRelease, to)
    print('MEASURED', before, middle, look())
    assert rows(tab) == '[abc]x[de]'                                    # the two parts are one folder again


def test_a_folder_inside_a_folder_cannot_go_into_itself(make_tab, qtbot):    # noqa: F811
    tab = make_tab()
    tab.audio = Engine([])
    tab._loaded((songs_in(ROOT, 'one/a.mp3', 'one/b.mp3', 'two/c.mp3', 'd.mp3'), []))
    for group in tab._folder_rows:
        group.setExpanded(True)
    tab.resize(1000, 800)
    tab.show()
    qtbot.wait(10)
    assert rows(tab) == '[[ab][c]d]'
    one = item(tab, 'a').parent()
    drag(tab, one, item(tab, 'b'), False)
    assert rows(tab) == '[[ab][c]d]' and not tab.list_menu.undos and item(tab, 'a').payload.folder == ROOT
    drag(tab, one, item(tab, 'd'), True)
    assert rows(tab) == '[[c]d[ab]]' and order(tab) == 'cdab'
    drag(tab, item(tab, 'a'), item(tab, 'c').parent(), False)           # to the top edge of its uncle: on its own
    assert order(tab) == 'acdb'


def test_several_songs_go_together(tab):    # noqa: F811
    tab.list_menu.select([item(tab, 'a').payload, item(tab, 'd').payload])
    drag(tab, item(tab, 'd'), under_the_list(tab))
    assert order(tab) == 'bcexad' and [t.title for t in tab.selected_tracks()] == ['a', 'd']


@pytest.mark.parametrize('how', ['escape', 'beside', 'same place', 'too short'])
def test_nothing_changes(tab, how):    # noqa: F811
    before = tab.queue.tracks
    if how == 'beside':
        drag(tab, item(tab, 'a'), QPoint(tab.table.viewport().width() + 200, 60))
    elif how == 'same place':
        drag(tab, item(tab, 'b'), item(tab, 'b'), True)
    elif how == 'too short':
        mouse(tab, QEvent.Type.MouseButtonPress, spot(tab, item(tab, 'a'), False))
        mouse(tab, QEvent.Type.MouseMove, spot(tab, item(tab, 'a'), False) + QPoint(0, 3))
        assert not tab.row_drag.dragging
        mouse(tab, QEvent.Type.MouseButtonRelease, spot(tab, item(tab, 'a'), False))
    else:
        from PySide6.QtTest import QTest
        drag(tab, item(tab, 'a'), item(tab, 'x'), drop=False)
        assert tab.row_drag.dragging and tab.row_drag.mark.isVisible()
        QTest.keyClick(tab.table, Qt.Key.Key_Escape)
        assert not tab.row_drag.dragging and not tab.row_drag.mark.isVisible()
        mouse(tab, QEvent.Type.MouseButtonRelease, spot(tab, item(tab, 'x'), False))
    assert tab.queue.tracks == before and not tab.list_menu.undos and not tab.row_drag.mark.isVisible()


def test_no_dragging_while_searching(tab):    # noqa: F811
    tab.finder.box.setText('A')
    drag(tab, item(tab, 'c'), item(tab, 'a'), False)
    assert order(tab) == 'abcdex' and tab.status.text() == texts.DRAG_FINDING


def test_the_list_scrolls_under_a_drag_to_its_very_end(tab, qtbot):    # noqa: F811
    tab._loaded((loose(*(f'{n}.mp3' for n in range(80))), []))
    bar = tab.table.verticalScrollBar()
    bar.setValue(0)
    bottom = QPoint(60, tab.table.viewport().height() + 60)
    drag(tab, item(tab, 'a'), bottom, drop=False)
    qtbot.waitUntil(lambda: bar.value() == bar.maximum(), timeout=8000)
    mouse(tab, QEvent.Type.MouseButtonRelease, bottom)
    assert tab.queue.tracks[-1].title == 'a' and bar.value() > 0


def test_the_playing_song_goes_on_and_shuffle_is_told(tab):    # noqa: F811
    tab.play_track(item(tab, 'b').payload)
    playing = tab.queue.current
    drag(tab, item(tab, 'b'), item(tab, 'x'), True)
    assert tab.queue.current is playing and tab.list_head.next_label.full_text() == texts.NEXT_NONE
    tab.toggle_shuffle()
    then = tab.queue.upcoming()
    drag(tab, item(tab, 'a'), item(tab, 'x'), True)
    assert texts.MOVED_SHUFFLE in tab.status.text() and tab.queue.upcoming() is then


def test_undo_after_songs_were_added(tab):    # noqa: F811
    drag(tab, item(tab, 'x'), item(tab, 'a'), False)
    tab._loaded((loose('new.mp3'), []))
    assert tab.list_menu.undo_words() == texts.UNDO_MOVE
    tab.list_menu.undo()
    assert rows(tab) == '[abc][de]xnew'


# --- what is next, how long ------------------------------------------------------------------------

@pytest.mark.parametrize('seconds, words', [(0, '0 min'), (4, '1 min'), (89, '1 min'), (91, '2 min'), (3570, '1 h 0 min'),
                                            (4320, '1 h 12 min')])
def test_minutes(seconds, words):
    assert logic.minutes_text(seconds) == words


def test_time_still_to_come():
    queue = queue_of(5)
    for track in queue.tracks:
        track.length = 60.0
    assert queue.total_length() == 300 and queue.still_to_come() is None
    queue.select(1)
    assert queue.still_to_come() == 180
    queue.set_repeat('all')
    assert queue.still_to_come() is None
    queue.set_repeat('off')
    queue.set_shuffle(True)                     # the playing song is first of the shuffled round
    assert queue.still_to_come() == 240
    assert Queue(random.Random(1)).still_to_come() is None and names(queue.tracks) == list('01234')


def test_the_line_above_the_list(tab):    # noqa: F811
    for track in tab.queue.tracks:
        track.length = 120.0
    tab._refill()
    assert tab.list_head.next_label.full_text() == '' and tab.list_head.times.text() == '6 songs · 12 min'
    assert tab.table.topLevelItem(0).text(ui.LENGTH) == '6:00'
    tab.play_track(item(tab, 'c').payload)
    assert tab.list_head.next_label.full_text() == 'Next: d · A' and tab.list_head.times.text() == '6 songs · 12 min · 8 min left'
    tab._position_changed(61)
    assert tab.list_head.times.text().endswith('· 7 min left')
    tab.list_menu.select([item(tab, 'x').payload])
    tab.list_menu.play_next()
    assert tab.list_head.next_label.full_text() == 'Next: x · A'
    tab.cycle_repeat()
    assert tab.list_head.times.text() == '6 songs · 12 min'
    tab.cycle_repeat()
    assert tab.list_head.next_label.full_text() == texts.NEXT_AGAIN
    tab.cycle_repeat()
    tab.play_track(item(tab, 'e').payload)
    assert tab.list_head.next_label.full_text() == texts.NEXT_NONE
    tab.clear_list()
    assert tab.list_head.next_label.full_text() == '' and tab.list_head.times.text() == ''


def test_next_is_right_with_shuffle(tab):    # noqa: F811
    tab.play_track(item(tab, 'a').payload)
    tab.toggle_shuffle()
    assert tab.list_head.next_label.full_text() == f'Next: {tab.queue.upcoming().title} · A'


def test_the_times_give_way_in_a_narrow_window(tab, qtbot):    # noqa: F811
    tab.play_track(item(tab, 'a').payload)
    head = tab.list_head
    for width in (1000, 700, 560, 420):
        head.setFixedWidth(width)
        qtbot.wait(5)
        assert head.next_label.width() >= 100 and head.finder.width() >= 200
        assert not head.times.isVisible() or head.times.width() >= head.times.sizeHint().width()
    assert not head.times.isVisible()


def test_a_search_in_a_small_window_has_the_line_to_itself(tab, qtbot):    # noqa: F811
    tab.play_track(item(tab, 'a').payload)
    head = tab.list_head
    head.setFixedWidth(600)
    tab.finder.box.setText('x')                 # (the playing song is not found: the button to it would come)
    qtbot.wait(20)
    assert head.finder.width() == 600 and not any(w.isVisible() for w in (head.go_button, head.next_label, head.times))
    tab.finder.clear()
    qtbot.wait(20)
    assert head.finder.width() == 240 and head.next_label.isVisible()


# --- following the playing song --------------------------------------------------------------------

@pytest.fixture
def long_tab(tab, qtbot):    # noqa: F811
    tab.clear_list()
    tab._loaded((loose(*(f'{n}.mp3' for n in range(100))), []))
    qtbot.wait(10)
    return tab


def in_sight(tab):    # noqa: F811
    return tab.table.viewport().rect().contains(tab.table.visualItemRect(tab.table.song_for(tab.queue.current)).center())


def wheel(tab, down):    # noqa: F811
    view = tab.table.viewport()
    at = QPointF(view.rect().center())
    QApplication.sendEvent(view, QWheelEvent(at, view.mapToGlobal(at), QPoint(), QPoint(0, -120 * down),
                                             Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                                             Qt.ScrollPhase.NoScrollPhase, False))


def test_the_list_follows_until_you_scroll_away(long_tab, qtbot):
    tab = long_tab
    tab.play_row(0)
    tab.play_row(70)
    assert in_sight(tab)
    qtbot.wait(10)
    assert not tab.list_head.go_button.isVisible()
    wheel(tab, -15)                             # away from it: the list stays where the person looks
    qtbot.waitUntil(tab.list_head.go_button.isVisible)
    place = tab.table.verticalScrollBar().value()
    tab.next()
    qtbot.wait(10)
    assert tab.table.verticalScrollBar().value() == place and not in_sight(tab)
    tab.list_head.go_button.click()
    qtbot.wait(10)
    assert in_sight(tab) and not tab.list_head.go_button.isVisible()
    tab.play_row(3)
    assert in_sight(tab)                        # and it follows again


def test_the_list_catches_up_after_the_big_view(long_tab, qtbot):
    tab = long_tab
    tab.play_row(0)
    tab.set_big_view(True)
    tab.play_row(80)
    tab.set_big_view(False)
    qtbot.waitUntil(lambda: in_sight(tab))


def test_a_redraw_keeps_the_place(long_tab, qtbot):
    tab = long_tab
    tab.play_row(50)
    qtbot.wait(10)
    place = tab.table.verticalScrollBar().value()
    tab._refill()
    assert place > 0 and tab.table.verticalScrollBar().value() == place


def test_a_closed_folder_opens_only_with_the_button(tab, qtbot):    # noqa: F811
    folder = tab.table.topLevelItem(0)
    folder.setExpanded(False)
    tab.play_track(tab.queue.tracks[1])
    qtbot.wait(10)
    assert not folder.isExpanded() and tab.list_head.go_button.isVisible()
    tab.set_big_view(True)
    tab.finder.box.setText('x')
    tab.follower.go()
    qtbot.wait(10)
    assert folder.isExpanded() and in_sight(tab) and not tab.big_view and not tab.finder.finding
    assert not tab.list_head.go_button.isVisible()


# --- how the rows look, the buttons on them, the taller list (v.8.21.0) ------------------------------

def test_songs_behind_the_playing_one_are_past(tab):    # noqa: F811
    assert tab.table.past == frozenset() and tab.table.playing is None
    tab.play_track(item(tab, 'd').payload)
    assert tab.table.playing.title == 'd'
    assert tab.table.past == {id(item(tab, t).payload) for t in 'abc'}
    drag(tab, item(tab, 'a'), item(tab, 'x'), True)             # moved after it: it will play again
    assert id(item(tab, 'a').payload) not in tab.table.past
    tab.toggle_shuffle()                                        # a new round, with the playing song first
    assert tab.table.past == frozenset()
    tab.next()
    assert tab.table.past == {id(item(tab, 'd').payload)}
    tab.clear_list()
    assert tab.table.past == frozenset() and tab.table.playing is None


def colour_of(tab, row, column):    # noqa: F811
    from PySide6.QtGui import QPalette
    from PySide6.QtWidgets import QStyleOptionViewItem
    index = tab.table.indexFromItem(row, column)
    option = QStyleOptionViewItem()
    tab.table.itemDelegateForIndex(index).initStyleOption(option, index)
    return option.palette.color(QPalette.ColorRole.Text).name(), option.backgroundBrush.color().name()


def test_the_rows_show_it(tab):    # noqa: F811
    from core import theme
    from tools.player.rowlook import playing_ground
    item(tab, 'a').payload.problem = 'broken'
    tab.play_track(item(tab, 'c').payload)
    tab._mark_all()
    for column in range(4):
        assert colour_of(tab, item(tab, 'b'), column)[0] == theme.PALETTE['faint']
        assert colour_of(tab, item(tab, 'c'), column)[1] == playing_ground()
        assert colour_of(tab, item(tab, 'd'), column)[0] != theme.PALETTE['faint']
    assert colour_of(tab, item(tab, 'a'), 0)[0] == theme.ERROR.lower()      # what could not be played stays red


def test_the_words_can_be_read_on_the_tint_in_every_skin():
    from core import skins, theme
    from tests.test_dark_mode import ratio
    from tools.player.rowlook import TINT
    for name in skins.NAMES:
        for mode in ('light', 'dark'):
            palette = skins.get(name).palette(mode)
            ground = theme.mix(palette['panel'], palette['playing'], TINT)
            for role in ('playing', 'list_text'):
                assert ratio(palette[role], ground) >= 4.5, (name, mode, role)


def hover(tab, title):    # noqa: F811
    view, at = tab.table.viewport(), tab.table.visualItemRect(item(tab, title)).center()
    QApplication.sendEvent(view, QMouseEvent(QEvent.Type.MouseMove, QPointF(at), QPointF(view.mapToGlobal(at)),
                                             Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    return tab.row_buttons


def test_buttons_on_the_song_under_the_mouse(tab, qtbot):    # noqa: F811
    tab.play_track(item(tab, 'a').payload)
    buttons = hover(tab, 'e')
    assert buttons.isVisible() and buttons.song.title == 'e' and buttons.next_button.isVisible()
    row = tab.table.visualItemRect(item(tab, 'e'))
    assert row.top() <= buttons.y() and buttons.geometry().bottom() <= row.bottom()
    buttons.next_button.click()
    assert tab.queue.upcoming().title == 'e'
    buttons.remove_button.click()                               # a second click at once does nothing
    assert len(tab.queue) == 6
    qtbot.waitUntil(lambda: not buttons._rest.isActive())
    hover(tab, 'c').remove_button.click()
    assert 'c' not in order(tab) and len(tab.queue) == 5
    tab.list_menu.undo()
    assert len(tab.queue) == 6
    qtbot.waitUntil(lambda: not buttons._rest.isActive())
    assert not hover(tab, 'a').next_button.isVisible() and buttons.isVisible()      # the playing one can only go


def test_the_buttons_are_not_in_the_way(tab):    # noqa: F811
    view, folder = tab.table.viewport(), tab.table.topLevelItem(0)
    assert hover(tab, 'b').isVisible()
    tab.row_buttons.over(tab.table.visualItemRect(folder).center())
    assert not tab.row_buttons.isVisible()                      # a folder has none
    hover(tab, 'b')
    drag(tab, item(tab, 'b'), item(tab, 'x'), drop=False)
    assert not tab.row_buttons.isVisible()
    tab.row_drag.stop()
    hover(tab, 'b')
    QApplication.sendEvent(view, QEvent(QEvent.Type.Leave))
    assert not tab.row_buttons.isVisible()
    tab.table.setColumnWidth(0, 120)
    assert not hover(tab, 'b').isVisible()


def test_a_taller_list(tab, make_tab, qtbot):    # noqa: F811
    before, head = tab.table.height(), tab.list_head
    assert head.tall_button.isVisible() and tab.cover.isVisible()
    head.tall_button.click()
    qtbot.waitUntil(lambda: tab.table.height() > before + 100)
    assert not tab.cover.isVisible() and not tab.now_words.isVisible() and tab.play_button.isVisible()
    assert head.tall_button.accessibleName() == texts.SHOW_COVER and make_tab().tall_list
    tab.set_big_view(True)                                      # the big view shows its own cover all the same
    assert tab.big_cover.isVisible()
    tab.set_big_view(False)
    assert not tab.cover.isVisible()
    head.tall_button.click()
    qtbot.waitUntil(lambda: tab.table.height() == before)
    assert tab.cover.isVisible() and tab.now_words.isVisible()
