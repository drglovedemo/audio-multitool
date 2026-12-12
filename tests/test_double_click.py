"""A click that reaches the window twice (two presses ~2 ms apart) is let through once (v.8.4.0 fix)."""
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWindow

from core import widgets
from core.widgets import DoubleClickFilter

LEFT, RIGHT = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton


def test_the_echo_of_a_press_and_of_a_release_is_dropped():
    f = DoubleClickFilter()
    assert not f.is_echo(True, LEFT, 10.000)       # the real press
    assert f.is_echo(True, LEFT, 10.002)           # its echo, 2 ms later
    assert not f.is_echo(False, LEFT, 10.080)      # the real release
    assert f.is_echo(False, LEFT, 10.083)          # its echo


def test_normal_clicks_and_fast_double_clicks_are_never_dropped():
    f = DoubleClickFilter()
    for start in (1.0, 1.2, 1.4):                  # three quick clicks, each press then release
        assert not f.is_echo(True, LEFT, start)
        assert not f.is_echo(False, LEFT, start + 0.06)
    assert not f.is_echo(True, RIGHT, 2.0)         # another button is its own click
    assert not f.is_echo(False, RIGHT, 2.01)


def test_a_lost_release_never_blocks_the_next_click():
    f = DoubleClickFilter()
    assert not f.is_echo(True, LEFT, 5.0)          # the release never came (it happened outside the window)
    assert not f.is_echo(True, LEFT, 7.0)          # much later: a new click, not an echo
    assert not f.is_echo(False, LEFT, 7.1)
    assert not f.is_echo(False, LEFT, 9.0)         # a lone release long after: let through


def test_the_application_filter_swallows_the_second_press(qapp):
    guard = widgets._KeyGuard()
    window = QWindow()

    def mouse(kind):
        return QMouseEvent(kind, QPointF(5, 5), QPointF(5, 5), LEFT, LEFT, Qt.KeyboardModifier.NoModifier)

    press, release = QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease
    assert guard.eventFilter(window, mouse(press)) is False
    assert guard.eventFilter(window, mouse(press)) is True
    assert guard.eventFilter(window, mouse(release)) is False
    assert guard.eventFilter(window, mouse(release)) is True
