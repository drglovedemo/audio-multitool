"""One page goes over straight into the next (``motion.blend``, v.8.13.1): at no moment is there an empty page between them,
which was a black flash in the dark skins. The same for the Player's big view, and for fullscreen."""
from __future__ import annotations

import gc
import weakref

import pytest
from PySide6.QtCore import QPoint, QPointF, QPointF, Qt
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

from core import fonts, motion, theme

pytestmark = pytest.mark.gui
STEPS = (0, 0.05, 0.2, 0.5, 0.8)


@pytest.fixture
def window(qtbot, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setenv(motion.ENV, 'on')
    fonts.load()
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1100, 720)
    win.show()
    qtbot.waitExposed(win)
    yield win
    theme.plain()


def moving(window):
    return motion.running(window.stack, 'page')


def arrive(window):
    animation = moving(window)
    if animation is not None:
        animation.setCurrentTime(animation.duration())


def seen(window) -> bytes:
    """The page and its title as they look now: every fourth pixel, its colours."""
    top = window.page_title.mapTo(window, QPoint(0, 0))
    end = window.stack.mapTo(window, window.stack.rect().bottomRight())
    image = window.grab().toImage().copy(top.x(), top.y(), end.x() - top.x(), end.y() - top.y())
    small = image.convertToFormat(QImage.Format.Format_RGB888).scaled(
        image.width() // 4, image.height() // 4, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    line = small.width() * 3
    return b''.join(bytes(small.constScanLine(y))[:line] for y in range(small.height()))


def on_the_way(window):
    animation = moving(window)
    for part in STEPS:
        animation.setCurrentTime(round(animation.duration() * part))
        yield seen(window)


def outside(picture: bytes, *ends: bytes) -> float:
    """The part of the colours that are darker or lighter than in all of ``ends``: what an empty moment consists of."""
    return sum(not min(of) - 3 <= now <= max(of) + 3 for now, *of in zip(picture, *ends)) / len(picture)


def pages(window) -> list[str]:
    return [*window.tool_widgets, 'settings']


@pytest.mark.parametrize('skin, mode', [('silver', 'light'), ('silver', 'dark'), ('mono', 'dark'), ('twoink', 'light')])
def test_no_moment_is_emptier_than_both_pages(window, skin, mode):
    theme.apply(mode, skin=skin)
    names = pages(window)
    pairs = [*zip([names[-1], *names], names), (names[-1], names[1]), (names[1], names[3])]
    window.show_tool(names[-1])
    arrive(window)
    for old, new in pairs:
        before = seen(window)
        window.show_tool(new)
        frames = list(on_the_way(window))
        arrive(window)
        after = seen(window)
        assert outside(after, before) > 0.001, f'{old} and {new} look the same: nothing is tested'
        assert outside(frames[0], before) == 0, f'{old} to {new} does not begin with the old page'
        for part, frame in zip(STEPS, frames):
            assert outside(frame, before, after) <= 0.001, f'{old} to {new} at {part}'


def test_quick_switching_goes_on_from_what_is_seen(window):
    theme.apply('dark')
    window.settings_page.check_programs = lambda: None  # its answer came in between now and then, and changed the page
    looks = {}                                          # (twice: Settings loads the letters of every skin)
    for name in pages(window) * 2:
        window.show_tool(name)
        arrive(window)
        QApplication.processEvents()
        looks[name] = seen(window)
    for name in ('converter', 'player', 'library', 'settings', 'downloader'):
        half = seen(window)
        window.show_tool(name)
        assert moving(window) is not None and window.stack.currentWidget().isVisible()
        frames = list(on_the_way(window))[:4]           # the next one comes before this one has arrived
        assert outside(frames[0], half) == 0
        off = [round(outside(frame, half, looks[name]), 4) for frame in frames]
        assert max(off) <= 0.001, f'to {name}: {off}'
    arrive(window)
    assert outside(seen(window), looks['downloader']) == 0


def test_a_page_seen_for_the_first_time_has_its_places_when_it_arrives(window):
    QApplication.processEvents()
    for name in list(window.tool_widgets)[1:]:          # (Settings goes on by itself: it looks for the programs)
        window.show_tool(name)
        arrive(window)
        now = seen(window)
        QTest.qWait(30)
        assert outside(seen(window), now) <= 0.001, f'{name} jumps after it has arrived'


def test_the_marker_starts_with_the_page(window):
    window.show_tool('analyzer')
    assert moving(window) is not None and motion.running(window.tabs.marker, 'slide') is not None


def test_with_animations_off_the_page_is_there_at_once(window, monkeypatch):
    window.show_tool('analyzer')                        # (a page that does not change by itself, as Settings does)
    arrive(window)
    QApplication.processEvents()
    whole = seen(window)
    window.show_tool('converter')
    monkeypatch.setenv(motion.ENV, 'off')               # in the middle of one: that ends too
    window.show_tool('analyzer')
    assert moving(window) is None and not motion._blends
    assert window.page_title.text() == window.tabs.tabText(window.tabs.currentIndex())
    assert outside(seen(window), whole) <= 0.001


def test_a_page_can_be_used_during_the_switch(window, qtbot):
    window.show_tool('converter')
    arrive(window)
    window.settings_page.overview.go_to(window.settings_page.animations)
    window.show_tool('settings')
    switch = window.settings_page.animations
    place = switch.mapTo(window, switch.rect().center())
    hit = window.childAt(place)
    assert hit is switch or switch.isAncestorOf(hit)      # the pictures let the mouse through
    pressed = []
    switch.pressed.connect(lambda: pressed.append(moving(window)))
    QTest.mousePress(hit, Qt.MouseButton.LeftButton)
    assert pressed == [None]                              # and what is pressed is seen at once
    qtbot.keyClick(hit, Qt.Key.Key_Escape)
    window.show_tool('converter')
    qtbot.keyPress(window.tool_widgets['converter'], Qt.Key.Key_Control)
    assert moving(window) is not None                     # Ctrl alone may be the beginning of the next page's key
    qtbot.keyRelease(window.tool_widgets['converter'], Qt.Key.Key_Control)
    qtbot.keyClick(window.tool_widgets['converter'], Qt.Key.Key_A)
    assert moving(window) is None


def test_scrolling_the_new_page_is_seen_at_once(window):
    window.settings_page.overview.open('look')
    window.show_tool('settings')
    area = max(window.settings_page.findChildren(QScrollArea), key=lambda view: view.verticalScrollBar().maximum())
    bar, port = area.verticalScrollBar(), area.viewport()
    assert bar.maximum() > 0 and moving(window) is not None
    middle = QPointF(port.rect().center())
    QApplication.sendEvent(port, QWheelEvent(middle, QPointF(port.mapToGlobal(middle.toPoint())), QPoint(), QPoint(0, -240),
                                             Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                                             Qt.ScrollPhase.NoScrollPhase, False))
    assert bar.value() > 0 and moving(window) is None


def test_another_window_size_ends_it(window):
    window.show_tool('settings')
    window.resize(1000, 650)
    QApplication.processEvents()
    assert moving(window) is None and not motion._blends


def test_no_pictures_are_kept(window, qtbot, monkeypatch):
    """Each is as large as the window: neither quick changes nor closing half-way may leave one behind."""
    made, begin = weakref.WeakSet(), motion._Pictures.__init__

    def init(sheet, *args):
        begin(sheet, *args)
        made.add(sheet)
    monkeypatch.setattr(motion._Pictures, '__init__', init)
    for wait in (0, 0, 20, 60, 0, 200):
        for name in ('converter', 'settings', 'player'):
            window.show_tool(name)
            assert len(motion._blends) == 1
            QTest.qWait(wait)
    window.show_tool('library')
    assert made
    window.close()
    qtbot.waitUntil(lambda: not gc.collect() and not len(made) and not motion._blends, timeout=5000)


def test_the_players_two_views_go_over_into_each_other(window):
    theme.apply('dark')
    window.show_tool('player')
    arrive(window)
    tab = window.tool_widgets['player']
    for big in (True, False):
        before = seen(window)
        tab.set_big_view(big)
        animation = motion.running(tab, 'page')
        flight, frames = tab.flight, []
        for part in STEPS:
            animation.setCurrentTime(round(animation.duration() * part))
            frames.append((seen(window), flight.place()))
        animation.setCurrentTime(animation.duration())
        after = seen(window)
        origin, top = window.page_title.mapTo(window, QPoint(0, 0)), tab.mapTo(window, QPoint(0, 0))
        line = (window.stack.mapTo(window, window.stack.rect().bottomRight()).x() - origin.x()) // 4 * 3

        def without_cover(picture, *places):            # the cover travels over the rest: only the rest is looked at
            picture = bytearray(picture)
            for place in places:
                spot = place.translated(QPointF(top - origin)).adjusted(-6, -6, 6, 6)
                left, wide = max(0, int(spot.left() / 4)) * 3, int(spot.width() / 4 + 2) * 3
                for y in range(max(0, int(spot.top() / 4)), min(len(picture) // line, int(spot.bottom() / 4) + 2)):
                    picture[y * line + left:y * line + left + wide] = bytes(wide)
            return bytes(picture)
        for frame, now in frames:
            places = flight.start, flight.end, now
            assert outside(*(without_cover(each, *places) for each in (frame, before, after))) <= 0.001


def test_fullscreen_never_begins_with_an_empty_window(window):
    window.title_bar.toggle_fullscreen()
    assert all(part.graphicsEffect() is None for part in window.findChildren(QWidget))
    window.title_bar.toggle_fullscreen()
    assert all(part.graphicsEffect() is None for part in window.findChildren(QWidget))
