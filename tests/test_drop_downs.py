"""Drop-downs and menus open out of their own button and never cover it; the mouse wheel changes nothing (v.8.30.0)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QComboBox, QFileDialog, QMenu, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from core import style, theme
from core.stepper import Stepper
from core.widgets import drop_menu

pytestmark = pytest.mark.gui


@pytest.fixture
def look(qtbot, qapp):
    """The app's own style and style sheet, as people have them."""
    old_style, old_sheet = qapp.style().name(), qapp.styleSheet()
    qapp.setStyle(style.AppStyle())
    theme.apply('light', skin='silver')
    yield
    theme.plain()
    qapp.setStyleSheet(old_sheet)
    qapp.setStyle(old_style)


@pytest.fixture
def window(qtbot, look, isolated_settings, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.build_all()
    win.settings_page.check_programs = lambda: None
    win.resize(1100, 760)
    win.show()
    qtbot.waitExposed(win)
    return win


def turn(widget, steps=-1):
    """As Qt does for a real wheel: a widget that does not want it hands it on to what it stands in."""
    while widget is not None:
        middle = QPointF(widget.rect().center())
        event = QWheelEvent(middle, QPointF(widget.mapToGlobal(middle.toPoint())), QPoint(), QPoint(0, 120 * steps),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(widget, event)
        if event.isAccepted() or widget.isWindow():
            return
        widget = widget.parentWidget()


def on_screen(widget) -> QRect:
    return QRect(widget.mapToGlobal(QPoint(0, 0)), widget.size())


def open_list(qtbot, box) -> QRect:
    QTest.mouseClick(box, Qt.MouseButton.LeftButton, pos=box.rect().center())
    qtbot.waitUntil(lambda: box.view().isVisible())
    place = box.view().window().geometry()
    box.hidePopup()
    return place


@pytest.fixture
def page(qtbot, look):
    """A drop-down in the middle, one at the bottom right corner of the screen, and a number box, on a page that scrolls."""
    inside, boxes = QWidget(), []
    column = QVBoxLayout(inside)
    for _number in range(2):
        box = QComboBox()
        box.addItems(['One', 'Two', 'Three is longer', 'Four'])
        box.setFixedWidth(90)
        box.setCurrentIndex(2)
        boxes.append(box)
    number = Stepper()
    number.setRange(0, 9)
    number.setValue(5)
    for widget in (*boxes, number):
        column.addWidget(widget)
    column.addSpacing(3000)
    area = QScrollArea()
    qtbot.addWidget(area)
    area.setWidget(inside)
    area.resize(600, 400)
    area.move(60, 60)
    area.show()
    qtbot.waitExposed(area)
    return area, boxes, number


def test_a_list_opens_right_under_its_box_and_shows_long_names_whole(qtbot, page):
    _area, (box, _), _number = page
    place, own = open_list(qtbot, box), on_screen(box)
    assert place.top() == own.bottom() + 1 + style.DROP_GAP and place.left() == own.left()
    words = box.fontMetrics().horizontalAdvance(box.itemText(2))
    assert words < place.width() < words + 80 and own.width() == 90     # as wide as "Three is longer"
    assert not place.intersects(own)


def test_a_list_without_room_below_opens_over_its_box(qtbot, page):
    area, (box, _), _number = page
    screen = area.screen().availableGeometry()
    area.move(60, screen.bottom() - 60)
    QApplication.processEvents()
    place, own = open_list(qtbot, box), on_screen(box)
    assert place.bottom() == own.top() - 1 - style.DROP_GAP and not place.intersects(own)


def test_a_wide_list_at_the_windows_right_edge_ends_with_its_box(qtbot, page):
    area, (box, _), _number = page
    area.resize(130, 400)
    QApplication.processEvents()
    place, own = open_list(qtbot, box), on_screen(box)
    assert place.right() == own.right()


def test_the_wheel_scrolls_the_page_and_changes_no_box(page):
    area, (box, _), number = page
    bar = area.verticalScrollBar()
    turn(box)
    assert box.currentIndex() == 2 and bar.value() > 0           # what is behind the box scrolls
    bar.setValue(0)
    turn(number.box)
    assert number.value() == 5 and bar.value() > 0
    box.setFocus()
    turn(box)
    assert box.currentIndex() == 2                              # not even right after it was used
    number.box.setFocus()
    turn(number.box, 1)
    assert number.value() == 6                                  # a number somebody is working on: as before


def test_every_drop_down_in_the_app_keeps_still_and_opens_out_of_its_box(qtbot, window):
    boxes = window.findChildren(QComboBox)
    assert len(boxes) >= 20
    for box in boxes:
        box.ensurePolished()
        if box.count() < 2:
            continue
        box.setCurrentIndex(0)
        turn(box)
        assert box.currentIndex() == 0, box.accessibleName()
        assert box.style().styleHint(box.style().StyleHint.SH_ComboBox_Popup, None, box) == 0, box.accessibleName()
    for box in window.findChildren(QAbstractSpinBox):
        assert box.focusPolicy() != Qt.FocusPolicy.WheelFocus


def test_a_menu_never_covers_the_button_it_comes_out_of(qtbot, look):
    button = QPushButton('More')
    qtbot.addWidget(button)
    screen = button.screen().availableGeometry()
    for top, over in ((100, False), (screen.bottom() - 40, True)):
        button.move(100, top)
        button.show()
        qtbot.waitExposed(button)
        menu = QMenu(button)
        for name in 'abcdef':
            menu.addAction(name)
        drop_menu(menu, button)
        own, place = on_screen(button), menu.geometry()
        menu.close()
        assert not place.intersects(own) and (place.bottom() < own.top()) == over


def test_the_players_folder_menu_says_what_it_is(qtbot, window, tmp_path, monkeypatch):
    from tools.player import logic, texts
    folder = tmp_path / 'Album'
    folder.mkdir()
    monkeypatch.setattr(logic, 'recent_folders', lambda: [folder])
    index = next(iter(window.tabs.menu_buttons))
    window.tabs.show_menu(index)
    menu = QApplication.activePopupWidget()
    first, second = menu.actions()
    assert first.text() == texts.SIDEBAR_RECENT == 'Recently opened folders' and not first.isEnabled()
    assert first.defaultWidget().isVisible() and second.text() == 'Album' and second.isEnabled()
    menu.close()
