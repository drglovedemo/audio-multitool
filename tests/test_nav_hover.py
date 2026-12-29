"""The sidebar's hover look must clear even when Windows drops the "mouse left" message during a fast page switch."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication, QStackedWidget, QVBoxLayout, QWidget

from app.window import Navigator
from core import motion

pytestmark = pytest.mark.gui


def test_a_missed_leave_does_not_leave_the_old_entry_highlighted(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    host = QWidget()
    qtbot.addWidget(host)
    top, bottom, stack = QVBoxLayout(host), QVBoxLayout(), QStackedWidget()
    nav = Navigator(stack, top, bottom)
    for name in ('One', 'Two', 'Three'):
        nav.addTab(QWidget(), name)
    host.show()
    old = nav.buttons[2]
    # the mouse "entered" the old entry, then the leave message was lost while the user clicked another entry
    old.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)
    QApplication.sendEvent(old, QEvent(QEvent.Type.Enter))
    nav.buttons[1].click()
    QApplication.processEvents()
    assert not old.underMouse()
    assert motion.running(old, 'hover') is None or old.property('hout') in ('1', '2')
    motion.stop(old, 'hover')
    QApplication.processEvents()
    assert old.property('hin') is None


def test_a_page_opens_on_the_press_even_when_the_release_comes_beside_the_button(qtbot):
    """v.8.14.0: a quick click with the mouse already moving on was lost."""
    from PySide6.QtCore import QPoint
    host = QWidget()
    qtbot.addWidget(host)
    top, bottom, stack = QVBoxLayout(host), QVBoxLayout(), QStackedWidget()
    nav = Navigator(stack, top, bottom)
    for name in ('One', 'Two', 'Three'):
        nav.addTab(QWidget(), name)
    host.show()
    opened = []
    nav.changed.connect(opened.append)
    qtbot.mousePress(nav.buttons[2], Qt.MouseButton.LeftButton)
    assert nav.currentIndex() == 2 and opened == [2]
    qtbot.mouseRelease(nav.buttons[2], Qt.MouseButton.LeftButton, pos=QPoint(5, -60))
    assert nav.currentIndex() == 2 and nav.buttons[2].isChecked() and not nav.buttons[0].isChecked()
    qtbot.mouseClick(nav.buttons[1], Qt.MouseButton.LeftButton)
    assert nav.currentIndex() == 1 and opened == [2, 1]             # once per click
