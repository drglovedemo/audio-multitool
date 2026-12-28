"""F11 as a movement (app/fullscreen.py), on the platform without a screen: what is seen is put together here from the window,
its opacity and the sheet over it. The window is in its new place at once, no moment is empty, and nothing is left afterwards.

(The file's name puts it after test_layout.py: it loads the letters of every skin, which stay for the tests that follow.)"""
from __future__ import annotations

import gc
import weakref

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import fullscreen
from core import fonts, motion, skins, theme

pytestmark = pytest.mark.gui
windows_only = pytest.mark.skipif(not fullscreen.system.IS_WINDOWS, reason='F11 and its movement are for Windows')
STEPS = (0, 0.02, 0.1, 0.25, 0.5, 0.8, 0.999)
DESKTOP = '#3060a0'


@pytest.fixture
def window(qtbot, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setenv(motion.ENV, 'on')
    fonts.load()
    win = MainWindow()
    qtbot.addWidget(win)
    win.setMinimumSize(600, 500)        # (the screen here is 800×800)
    win.setGeometry(20, 30, 700, 620)
    win.show()
    qtbot.waitExposed(win)
    win.seen = 1.0                      # (this platform does not keep a window's opacity)
    monkeypatch.setattr(win, 'setWindowOpacity', lambda opacity: setattr(win, 'seen', opacity), raising=False)
    yield win
    win.title_bar.flight.end()
    theme.apply('light', skin=skins.DEFAULT)       # (the skin would stay for the tests that follow)
    theme.plain()


def flight(window):
    return window.title_bar.flight


def movement(window):
    return motion.running(flight(window).sheet, 'fullscreen')


def arrive(window, qtbot):
    qtbot.waitUntil(lambda: flight(window).sheet is None, timeout=5000)
    QTest.qWait(10)


def screen(window) -> np.ndarray:
    """What somebody sees now."""
    whole = window.screen().geometry()
    image = QImage(whole.size(), QImage.Format.Format_RGB32)
    image.fill(QColor(DESKTOP))
    painter = QPainter(image)
    if window.seen > 0.01:
        painter.setOpacity(window.seen)
        painter.drawPixmap(fullscreen.on_screen(window).topLeft(), window.grab())
        painter.setOpacity(1)
    sheet = flight(window).sheet
    if sheet is not None:
        painter.drawPixmap(sheet.pos(), sheet.grab())
    painter.end()
    return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.width(), 4)[:, :, :3].astype(int).copy()


def ink(picture, place) -> float:
    """How much there is to see inside the window's edges: 0 is an empty window."""
    x, y, w, h = (max(0, round(v)) for v in place.getRect())
    ground = QColor(theme.PALETTE['background'])
    return float(np.abs(picture[y:y + h, x:x + w] - (ground.blue(), ground.green(), ground.red())).mean())


def check_switch(window, qtbot, words: str):
    before, start = screen(window), fullscreen.on_screen(window)
    least = ink(before, start)
    window.title_bar.toggle_fullscreen()
    animation, frames = movement(window), []
    animation.pause()
    QTest.qWait(80)                     # (here the new size comes a moment later, as the last few pixels do in Windows)
    for part in STEPS:
        animation.setCurrentTime(round(animation.duration() * part))
        flight(window)._step(animation.currentValue())
        frames.append((part, screen(window), flight(window).place()))
    animation.resume()
    arrive(window, qtbot)
    after = screen(window)
    least = min(least, ink(after, fullscreen.on_screen(window)))
    assert least > 1
    assert np.abs(frames[0][1] - before).max() <= 2, f'{words}: a jump at the start'
    assert (np.abs(frames[-1][1] - after).max(axis=2) > 8).mean() < 0.01, f'{words}: a jump at the end'
    for part, frame, place in frames:
        assert ink(frame, place) > 0.6 * least, f'{words}: empty at {part}'


@windows_only
@pytest.mark.parametrize('page', ['library', 'player big'])
@pytest.mark.parametrize('maximized', [False, True])
@pytest.mark.parametrize('skin, mode', [('silver', 'light'), ('mono', 'dark')])
def test_no_moment_is_empty_and_the_window_comes_back(window, qtbot, skin, mode, maximized, page):
    theme.apply(mode, skin=skin)
    if maximized:
        window.showMaximized()
    window.show_tool(page.split()[0])
    window.tool_widgets['player'].set_big_view('big' in page)
    qtbot.waitUntil(lambda: window._programs_missing is not None, timeout=8000)     # (its message changes the status bar)
    QTest.qWait(350)
    was = window.geometry()
    check_switch(window, qtbot, 'in')
    assert window.isFullScreen() and not window.title_bar.isVisible()
    check_switch(window, qtbot, 'out')
    assert not window.isFullScreen() and window.isMaximized() == maximized and window.geometry() == was
    assert window.seen == 1.0 and window.updatesEnabled()


@windows_only
def test_f11_again_goes_on_from_what_is_seen(window, qtbot):
    was = window.geometry()
    window.title_bar.toggle_fullscreen()
    animation = movement(window)
    animation.setCurrentTime(animation.duration() // 5)
    seen, place = screen(window), flight(window).place()
    window.title_bar.toggle_fullscreen()
    movement(window).setCurrentTime(0)
    assert flight(window).start == place and np.abs(screen(window) - seen).max() <= 3
    for _ in range(6):
        window.title_bar.toggle_fullscreen()
        QTest.qWait(7)
    arrive(window, qtbot)
    assert window.geometry() == was and not window.isFullScreen() and window.seen == 1.0 and window.updatesEnabled()


@windows_only
@pytest.mark.parametrize('how', ['click', 'key', 'wheel'])
def test_using_the_window_ends_the_movement_at_once(window, how):
    window.title_bar.toggle_fullscreen()
    page = window.stack.currentWidget()
    QTest.keyClick(page, Qt.Key.Key_Control)
    assert movement(window) is not None and window.seen < 0.01
    if how == 'click':
        QTest.mousePress(page, Qt.MouseButton.LeftButton)
    elif how == 'key':
        QTest.keyClick(page, Qt.Key.Key_A)
    else:
        QApplication.sendEvent(page, QWheelEvent(QPointF(9, 9), QPointF(9, 9), QPoint(), QPoint(0, -120), Qt.MouseButton.NoButton,
                                                 Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    assert movement(window) is None and window.seen == 1.0 and window.updatesEnabled() and window.isFullScreen()


def test_the_sheet_takes_no_clicks_and_no_focus(qtbot):
    sheet = fullscreen.Sheet(lambda painter: None)
    qtbot.addWidget(sheet)
    for flag in (Qt.WindowType.WindowTransparentForInput, Qt.WindowType.WindowDoesNotAcceptFocus, Qt.WindowType.Tool):
        assert sheet.windowFlags() & flag


@pytest.mark.parametrize('why', ['off', 'mac'])
def test_without_animation_and_on_a_mac_it_is_the_bare_change(window, monkeypatch, why):
    if why == 'off':
        monkeypatch.setenv(motion.ENV, 'off')
    else:
        monkeypatch.setattr(fullscreen.system, 'IS_WINDOWS', False)
    flight(window).go(window.showFullScreen)
    assert window.isFullScreen() and flight(window).sheet is None and window.seen == 1.0


@windows_only
def test_the_window_is_seen_even_when_the_movement_gets_stuck(window, qtbot, monkeypatch):
    flight(window).guard.setInterval(50)
    monkeypatch.setattr(motion, 'tween', lambda *_args, **_named: None)
    window.title_bar.toggle_fullscreen()
    arrive(window, qtbot)
    assert window.seen == 1.0 and window.updatesEnabled()


@windows_only
def test_no_pictures_are_kept(window, qtbot, monkeypatch):
    made, begin = weakref.WeakSet(), fullscreen.Sheet.__init__

    def init(sheet, *args):
        begin(sheet, *args)
        made.add(sheet)
    monkeypatch.setattr(fullscreen.Sheet, '__init__', init)
    for _ in range(6):
        window.title_bar.toggle_fullscreen()
        arrive(window, qtbot)
        assert flight(window).before is None and flight(window).after is None
    window.title_bar.toggle_fullscreen()
    window.close()                                      # half-way
    assert flight(window).sheet is None
    qtbot.waitUntil(lambda: not gc.collect() and not len(made), timeout=5000)


# ----- the sidebar (v.8.13.2: the open page's button has no outline of its own) -----

@pytest.mark.parametrize('mode', ['light', 'dark'])
@pytest.mark.parametrize('skin', skins.NAMES)
def test_the_tab_keys_ring_shows_on_the_open_page(window, qtbot, skin, mode):
    theme.apply(mode, skin=skin)
    window.show_tool('converter')
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    QTest.qWait(260)
    button = window.tabs.buttons[window.tabs.currentIndex()]

    def edge():
        image = window.grab().toImage()
        corner = button.mapTo(window, QPoint(0, 0))
        return [image.pixelColor(corner.x() + x, corner.y() + 1).getRgb()[:3] for x in range(30, button.width() - 30)]
    window.setFocus()
    resting = edge()
    button.setFocus(Qt.FocusReason.TabFocusReason)
    ring = edge()
    least = min(max(abs(a - b) for a, b in zip(*pair)) for pair in zip(resting, ring))
    assert button.hasFocus() and least > 40, f'{least}: {resting[0]} {ring[0]}'
