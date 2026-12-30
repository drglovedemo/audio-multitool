"""What opens and closes in place does so smoothly (v.8.25.1): in every painted frame all parts of the page stand where they
belong, so nothing goes back on its way and nothing inside is squeezed; and folder rows with their arrow."""
import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from core import motion
from core.foldertree import FolderTree

pytestmark = pytest.mark.gui


@pytest.fixture
def moving(monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')


@pytest.fixture
def window(qtbot, moving):
    from app.window import MainWindow
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


class Film(QObject):
    """Where every part of ``page`` stands each time the window is painted."""

    def __init__(self, window, page):
        super().__init__(window)
        self.window, self.page, self.frames = window, page, []
        window.installEventFilter(self)

    def eventFilter(self, _obj, event):        # noqa: N802
        if event.type() == QEvent.Type.UpdateRequest:
            self.frames.append({part: (part.mapTo(self.window, QPoint(0, 0)).y(), part.height())
                                for part in self.page.findChildren(QWidget) if part.isVisible()})
        return False

    def check(self, inside):
        """Outside: one way only. Inside: the same place in it and the same height all the time."""
        assert len(self.frames) >= 3
        for part in set().union(*self.frames):
            seen = [frame[part] for frame in self.frames if part in frame]
            if part is not inside and inside.isAncestorOf(part):
                places = {(top - frame[inside][0], height) for frame in self.frames if part in frame and inside in frame
                          for top, height in [frame[part]]}
                assert len(places) <= 1, (part, places)
                continue
            for values in ([top for top, _height in seen], [height for _top, height in seen]):
                assert values in (sorted(values), sorted(values, reverse=True)), (part, values)


@pytest.mark.parametrize('what', ['created_row', 'tests_row', 'more', 'equalizer', 'activity'])
def test_nothing_jumps_while_it_opens_or_closes(qtbot, window, moving, what):
    if what in ('created_row', 'tests_row'):
        page = window.settings_page
        window.show_tool('settings')
        row = getattr(page, what)
        page.overview.go_to(row)
        page.overview.scroll.verticalScrollBar().setValue(0)
        motion.stop(page.overview.scroll, 'page')
        toggle, inside, held = row.toggle, row.body, (row, 'reveal')
    elif what == 'more':
        page = window.tool_widgets['downloader']
        window.show_tool('downloader')
        toggle, inside, held = page.toggle_more, page.more_fold, (page, 'reveal')
    elif what == 'equalizer':
        page = window.tool_widgets['player']
        window.show_tool('player')
        toggle, inside, held = page.eq_panel.toggle_sliders, page.eq_panel.bands_fold, (page.eq_panel, 'reveal')
    else:                                       # (the Player's cover may change its place at the end: test_cover_size.py)
        window.show_tool('downloader')
        page, toggle, inside, held = window, window.toggle_drawer, window.drawer, (window, 'drawer')
    qtbot.wait(300)
    for _way in range(2):
        film = Film(window, page)
        toggle()
        qtbot.waitUntil(lambda: motion.running(*held) is None, timeout=5000)
        qtbot.wait(20)
        window.removeEventFilter(film)
        film.check(inside)
    assert inside.isHidden()


def test_the_activity_handle_only_grows_and_shrinks(window, moving):
    """v.8.30.0: its last pixels went 4, 5, 4, seen only when a frame was painted just then."""
    from PySide6.QtWidgets import QSplitterHandle
    handle = next(one for one in window.findChildren(QSplitterHandle) if one.objectName() == 'qt_splithandle_Drawer')
    for _way in range(2):
        window.toggle_drawer()
        animation, heights = motion.running(window, 'drawer'), []
        animation.pause()
        for moment in range(animation.duration()):
            animation.setCurrentTime(moment)
            heights.append(handle.height())
        assert heights in (sorted(heights), sorted(heights, reverse=True)), heights
        animation.setCurrentTime(animation.duration())


# ----- folders in the lists -----

@pytest.fixture
def tree(qtbot):
    made = FolderTree(['Title', 'Artist'], 'Songs')
    qtbot.addWidget(made)
    for name in ('One', 'Two', 'Three'):
        group = made.add_group(name_path(name))
        for number in range(4):
            made.add_song([f'{name} {number}', ''], object(), group)
    made.resize(500, 600)
    made.show()
    qtbot.waitExposed(made)
    return made


def name_path(name):
    from pathlib import Path
    return Path('Music') / name


def press(tree, group):
    at = tree.arrow_slot(tree.indexFromItem(group)).center()
    QTest.mousePress(tree.viewport(), Qt.MouseButton.LeftButton, pos=at)
    QTest.mouseRelease(tree.viewport(), Qt.MouseButton.LeftButton, pos=at)


def test_a_folder_slides_open_and_closed_and_turns_round(qtbot, tree, moving):
    first, group, below = tree.groups()
    low = tree.visualItemRect(below).top()
    press(tree, group)
    slide, animation = tree._slide, motion.running(tree, 'fold')
    assert group.isExpanded() and slide is not None and slide.part == 0
    assert slide.bottom() == low and slide.shown() == 0                 # it begins exactly as it was
    animation.setCurrentTime(animation.duration() // 2)
    part = slide.part
    assert 0.5 < part < 1
    press(tree, group)                                                  # pressed again half-way
    assert not group.isExpanded() and tree._slide is slide and slide.part == part
    motion.running(tree, 'fold').setCurrentTime(motion.NORMAL)
    assert tree._slide is None and tree.visualItemRect(below).top() == low
    press(tree, group)
    slide = tree._slide
    motion.running(tree, 'fold').setCurrentTime(motion.NORMAL - 1)
    assert slide.bottom() + slide.shown() == pytest.approx(tree.visualItemRect(below).top(), abs=1)      # …and ends as it is
    assert not first.isExpanded()


def test_a_long_folder_that_brings_the_scroll_bar_slides_too(qtbot, tree, moving):
    """Owner's report (v.8.25.1): the list gets narrower for its scroll bar, and that ended the slide at its first picture."""
    group = tree.groups()[1]
    for number in range(170):
        tree.add_song([f'More {number}', ''], object(), group)
    qtbot.wait(20)
    assert not tree.verticalScrollBar().isVisible()
    press(tree, group)
    qtbot.waitUntil(tree.verticalScrollBar().isVisible)
    slide = tree._slide
    assert slide is not None and slide.isVisible() and slide.size() == tree.viewport().size()
    assert slide.open.pixmap.width() == round(slide.width() * slide.open.pixmap.devicePixelRatio())
    motion.running(tree, 'fold').setCurrentTime(motion.NORMAL // 2)
    assert slide.shown() > 100
    press(tree, group)                                                  # and back, while the bar goes away again
    qtbot.waitUntil(lambda: not tree.verticalScrollBar().isVisible())
    assert tree._slide is slide and slide.size() == tree.viewport().size()
    qtbot.waitUntil(lambda: tree._slide is None)
    assert not group.isExpanded()


def test_every_click_on_the_arrow_counts(qtbot, tree):
    """A quick second click arrives as a double click; a little beside the arrow is the arrow too; a small move with the
    button down selects nothing."""
    group, view = tree.groups()[1], tree.viewport()
    slot = tree.arrow_slot(tree.indexFromItem(group))
    kinds, left, none = QEvent.Type, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton

    def send(kind, at, button=left, down=left):
        QApplication.sendEvent(view, QMouseEvent(kind, QPointF(at), QPointF(view.mapToGlobal(at)), button, down,
                                                 Qt.KeyboardModifier.NoModifier))
    beside, away = QPoint(slot.right() + 6, slot.center().y()), QPoint(120, slot.bottom() + 40)
    for at in (slot.center(), beside, slot.topLeft()):
        for turn in range(6):                       # what the system sends for six quick clicks
            send(kinds.MouseButtonDblClick if turn % 2 else kinds.MouseButtonPress, at)
            assert group.isExpanded() == (turn % 2 == 0)
            send(kinds.MouseButtonRelease, at, down=none)
    send(kinds.MouseButtonPress, slot.center())
    send(kinds.MouseMove, away, none)
    send(kinds.MouseButtonRelease, away, down=none)
    assert group.isExpanded() and not tree.selectedItems()
    send(kinds.MouseButtonPress, QPoint(120, slot.center().y()))
    send(kinds.MouseButtonRelease, QPoint(120, slot.center().y()), down=none)
    assert group.isSelected() and group.isExpanded()                    # on its name, a click selects as ever


def test_keys_slide_too_but_what_the_app_opens_does_not(qtbot, tree, moving):
    group = tree.groups()[2]                                            # the last one: nothing below it
    group.setExpanded(True)
    assert tree._slide is None
    group.setExpanded(False)
    tree.setCurrentItem(group)
    QTest.keyClick(tree, Qt.Key.Key_Right)
    assert group.isExpanded() and tree._slide is not None
    assert tree._slide.open.end == tree.visualItemRect(group.child(3)).bottom() + 1
    QTest.keyClick(tree, Qt.Key.Key_Down)                               # anything else ends it at once
    assert tree._slide is None and tree.currentItem() is group.child(0)


def test_without_animation_a_folder_is_open_at_once(qtbot, tree):
    group = tree.groups()[0]
    press(tree, group)
    assert group.isExpanded() and tree._slide is None


def test_the_arrow_lights_up_under_the_mouse_and_turns(qtbot, tree):
    group = tree.groups()[1]
    index = tree.indexFromItem(group)
    slot = tree.arrow_slot(index)

    def move(at):
        QApplication.sendEvent(tree.viewport(), QMouseEvent(QEvent.Type.MouseMove, QPointF(at), QPointF(at), Qt.MouseButton.NoButton,
                                                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))

    def picture():
        return tree.viewport().grab(slot).toImage()
    away = QPoint(300, slot.center().y())
    move(away)
    quiet = picture()
    move(slot.center())
    assert tree.arrow_hover(index) == 1 and picture() != quiet
    move(away)
    assert tree.arrow_hover(index) == 0 and picture() == quiet
    group.setExpanded(True)
    assert picture() != quiet


def test_the_players_cover_holds_still_while_activity_slides(qtbot, window, moving):
    """v.8.37.0: it got smaller for two pictures and went to the left half-way; now it changes once, when Activity stands."""
    window.show_tool('player')
    qtbot.wait(300)
    player = window.tool_widgets['player']
    for _way in range(2):
        before = player.cover.width(), player.cover_size.place
        window.toggle_drawer()
        animation, seen = motion.running(window, 'drawer'), []
        animation.pause()                       # (its own clock would end it on a busy computer)
        for moment in range(0, animation.duration(), 20):
            animation.setCurrentTime(moment)
            QApplication.processEvents()
            seen.append((player.cover.width(), player.cover_size.place))
        assert set(seen) == {before}, (before, seen)
        animation.resume()
        animation.setCurrentTime(animation.duration())
        qtbot.waitUntil(lambda: motion.running(window, 'drawer') is None and not motion._blends, timeout=3000)
