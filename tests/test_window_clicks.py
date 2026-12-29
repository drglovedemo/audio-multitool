"""Clicks that got lost, and the title bar of the windows that open from the app (v.8.19.0)."""
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QInputDialog, QLabel, QMenu, QMessageBox, QPushButton, QVBoxLayout,
                               QWidget)

from app import dialogbar, titlebar
from core import style, widgets

pytestmark = pytest.mark.gui
LEFT, NONE = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
PRESS, RELEASE = QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease
windows_only = pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='Windows draws its own window buttons')


@pytest.fixture
def two(qtbot, monkeypatch):
    """A window with two buttons 40 px apart: (window, first, second, what was clicked)."""
    monkeypatch.setattr(widgets, '_guard', None)
    window = QWidget()
    window.resize(400, 120)
    row = QHBoxLayout(window)
    row.setSpacing(40)
    clicks, made = [], []
    for name in ('one', 'two'):
        item = QPushButton(name)
        item.clicked.connect(lambda _=False, n=name: clicks.append(n))
        row.addWidget(item)
        made.append(item)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    widgets._key_guard()
    return window, *made, clicks


def mouse(window, kind, where):
    at = QPointF(where)
    everywhere = QPointF(window.mapToGlobal(where))
    QGuiApplication.sendEvent(window.windowHandle(), QMouseEvent(kind, at, at, everywhere, LEFT, LEFT if kind == PRESS else NONE,
                                                                 Qt.KeyboardModifier.NoModifier))


def beside(button, right=0, down=0):
    corner = button.mapTo(button.window(), button.rect().bottomRight())
    corner.setX(corner.x() + right)
    corner.setY(button.mapTo(button.window(), button.rect().center()).y() + down)
    return corner


def test_a_quick_click_that_lets_go_beside_the_button_counts_once(qtbot, two):
    window, one, _two, clicks = two
    mouse(window, PRESS, beside(one, right=-3))
    mouse(window, RELEASE, beside(one, right=6))
    qtbot.wait(20)
    assert clicks == ['one'] and not one.isDown()
    mouse(window, PRESS, beside(one, right=-3))
    mouse(window, RELEASE, beside(one, right=-4))
    qtbot.wait(20)
    assert clicks == ['one', 'one']


def test_moving_away_far_or_slowly_still_takes_a_click_back(qtbot, two, monkeypatch):
    window, one, _two, clicks = two
    mouse(window, PRESS, beside(one, right=-3))
    mouse(window, RELEASE, beside(one, right=30))
    monkeypatch.setattr(widgets._KeyGuard, 'QUICK', 0.0)
    mouse(window, PRESS, beside(one, right=-3))
    mouse(window, RELEASE, beside(one, right=6))
    qtbot.wait(20)
    assert clicks == []


def test_a_menu_button_opens_on_the_press_and_the_next_press_only_closes_it(qtbot):
    holder = QWidget()
    qtbot.addWidget(holder)
    button, menu, shown = QPushButton('More', holder), QMenu(holder), []
    menu.addAction('Something')
    widgets.opens_menu(button, lambda: (shown.append(1), menu.popup(holder.mapToGlobal(button.rect().bottomLeft()))))
    holder.show()
    qtbot.waitExposed(holder)
    qtbot.mousePress(button, LEFT)
    assert menu.isVisible() and shown == [1] and not button.isDown()
    menu.hide()
    button.pressed.emit()                       # Qt hands the press that closed the menu on to the button
    assert shown == [1] and not menu.isVisible()
    qtbot.wait(130)
    qtbot.mousePress(button, LEFT)
    assert shown == [1, 1] and menu.isVisible()
    menu.hide()


@pytest.mark.parametrize('x, y, edge', [
    (200, 0, 'top'), (200, 4, 'top'), (200, 5, ''), (3, 2, 'topleft'), (398, 2, 'topright'), (0, 100, ''), (399, 100, ''),
    (200, 299, ''), (-3, 100, 'left'), (403, 100, 'right'), (200, 303, 'bottom'), (-3, 5, 'topleft'), (403, 296, 'bottomright'),
    (3, 303, 'bottomleft')])
def test_only_the_frame_and_a_thin_line_at_the_top_resize_a_window(x, y, edge):
    assert titlebar._edge(x, y, 400, 300, top=5, corner=16) == edge


# ---------- the windows that open from the app ----------

@pytest.fixture
def app_style(qapp, monkeypatch):
    monkeypatch.setattr(style, 'dress_dialog', dialogbar.dress)
    before = qapp.style().name()
    qapp.setStyle(style.AppStyle())
    yield
    qapp.setStyle(before)


def bar_of(dialog):
    return next((child for child in dialog.children() if isinstance(child, dialogbar.DialogBar)), None)


@windows_only
def test_a_window_gets_its_title_and_close_button_and_keeps_its_room(qtbot, app_style):
    dialog = QDialog()
    dialog.setWindowTitle('Rename files')
    dialog.resize(400, 300)
    inside = QLabel('Words')
    QVBoxLayout(dialog).addWidget(inside)
    qtbot.addWidget(dialog)
    dialog.show()
    bar = bar_of(dialog)
    assert bar.isVisible() and bar.title.text() == 'Rename files' and list(bar.buttons) == ['close']
    assert (dialog.width(), dialog.height()) == (400, 300 + titlebar.HEIGHT)
    assert bar.geometry().getRect() == (0, 0, 400, titlebar.HEIGHT) and inside.y() >= titlebar.HEIGHT
    assert not bar.buttons['close'].autoDefault()
    dialog.setWindowTitle('Another')
    assert bar.title.text() == 'Another'
    bar.buttons['close'].click()
    assert not dialog.isVisible()
    dialog.show()                               # again: still one strip, the same size
    assert len([c for c in dialog.children() if isinstance(c, dialogbar.DialogBar)]) == 1
    assert dialog.height() == 300 + titlebar.HEIGHT


@windows_only
def test_questions_and_names_to_type_have_it_too_and_closing_says_no(qtbot, app_style):
    box = QMessageBox(QMessageBox.Icon.Question, 'Clear the list?', 'All songs go out of the list.')
    box.addButton('Clear', QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton(QMessageBox.StandardButton.Cancel)
    qtbot.addWidget(box)
    box.open()
    bar = bar_of(box)
    assert bar.title.text() == 'Clear the list?'
    assert all(b.mapTo(box, b.rect().topLeft()).y() > titlebar.HEIGHT for b in box.buttons())
    bar.buttons['close'].click()
    assert not box.isVisible() and box.clickedButton() is cancel
    name = QInputDialog()
    name.setWindowTitle('Save as preset')
    qtbot.addWidget(name)
    name.open()
    assert bar_of(name).title.text() == 'Save as preset'
    name.close()


@windows_only
def test_the_setup_says_its_title_itself(qtbot, app_style):
    dialog = QDialog()
    dialog.setProperty('own_heading', True)
    dialog.setWindowTitle('Language')
    qtbot.addWidget(dialog)
    dialog.show()
    assert not bar_of(dialog).title.isVisible() and bar_of(dialog).buttons['close'].isVisible()
    assert QApplication.activeModalWidget() is None
