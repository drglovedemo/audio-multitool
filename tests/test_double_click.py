"""A click that reaches the window twice (two presses ~2 ms apart) is let through once (v.8.4.1 fix)."""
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


def _click_with_echoes(window, pos, qtbot):
    """One click as the affected computers deliver it: two presses 2 ms apart, then two releases."""
    from PySide6.QtGui import QGuiApplication

    def send(kind, at):
        buttons = LEFT if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton
        QGuiApplication.sendEvent(window, QMouseEvent(kind, at, at, at, LEFT, buttons, Qt.KeyboardModifier.NoModifier))
    press, release = QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease
    send(press, pos)
    qtbot.wait(2)
    send(press, pos + QPointF(-2, 2))
    qtbot.wait(40)
    send(release, pos + QPointF(-2, 2))
    qtbot.wait(2)
    send(release, pos)


def test_a_double_click_still_works_when_every_click_arrives_twice(qtbot, monkeypatch):
    from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem
    monkeypatch.setattr(widgets, '_guard', None)
    tree = QTreeWidget()
    for name in ('one', 'two'):
        QTreeWidgetItem(tree, [name])
    qtbot.addWidget(tree)
    tree.resize(300, 200)
    tree.show()
    qtbot.waitExposed(tree)
    widgets._key_guard()
    doubled, expanded = [], []
    tree.itemDoubleClicked.connect(lambda item, _c: doubled.append(item.text(0)))
    window = tree.window().windowHandle()
    where = tree.viewport().mapTo(tree.window(), tree.visualItemRect(tree.topLevelItem(1)).center())
    where = QPointF(where)
    _click_with_echoes(window, where, qtbot)
    assert doubled == []                         # one click is only a click
    qtbot.wait(120)
    _click_with_echoes(window, where, qtbot)
    assert doubled == ['two']                    # two clicks close together: one double-click, not two
    qtbot.wait(700)
    _click_with_echoes(window, where, qtbot)
    assert doubled == ['two']                    # a click much later starts over


def test_every_quick_click_on_a_button_counts_when_every_click_arrives_twice(qtbot, monkeypatch):
    """v.8.14.0: the second of two quick clicks became a double-click, whose release Qt never gave to the button."""
    from PySide6.QtWidgets import QPushButton
    monkeypatch.setattr(widgets, '_guard', None)
    button = QPushButton('Pause')
    qtbot.addWidget(button)
    button.resize(100, 40)
    button.show()
    qtbot.waitExposed(button)
    widgets._key_guard()
    clicks = []
    button.clicked.connect(lambda: clicks.append(1))
    for _ in range(6):
        _click_with_echoes(button.windowHandle(), QPointF(button.rect().center()), qtbot)
        qtbot.wait(60)
    assert len(clicks) == 6
