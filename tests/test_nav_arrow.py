"""The small arrow on the Player's button in the sidebar: one even hover fade in every skin, and it turns with its menu."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from app.window import MainWindow
from core import motion, skins, style, theme


@pytest.fixture
def window(qtbot, qapp, isolated_settings):
    old_style, old_sheet = qapp.style().name(), qapp.styleSheet()
    qapp.setStyle(style.AppStyle())
    win = MainWindow()
    qtbot.addWidget(win)
    win.build_all()
    win.show()
    qtbot.waitExposed(win)
    yield win
    theme.plain()
    qapp.setStyleSheet(old_sheet)
    qapp.setStyle(old_style)


@pytest.fixture
def arrow(window):
    return next(iter(window.tabs.menu_buttons.values()))


def brightness(window, arrow) -> float:
    """Of the arrow's ground, beside the drawing, as it is on the screen."""
    at = arrow.mapTo(window, QPoint(arrow.width() // 2, 2))
    colour = QColor(window.grab(QRect(at, at)).toImage().pixel(0, 0))
    return 0.299 * colour.red() + 0.587 * colour.green() + 0.114 * colour.blue()


def step(arrow, over: bool, **look):
    """The arrow as it looks at one moment of the fade: ``hin`` or ``hout`` 1 or 2, or neither."""
    arrow.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, over)
    for name in ('hin', 'hout'):
        arrow.setProperty(name, look.get(name))
    arrow.style().unpolish(arrow)
    arrow.style().polish(arrow)


@pytest.mark.parametrize('mode', ['light', 'dark'])
@pytest.mark.parametrize('skin', skins.NAMES)
def test_the_ground_under_the_arrow_only_goes_one_way(window, arrow, skin, mode):
    theme.apply(mode, skin=skin)
    for page in ('player', 'library'):
        window.show_tool(page)
        QApplication.processEvents()
        seen = []
        for over, look in ((False, {}), (True, {'hin': '1'}), (True, {'hin': '2'}), (True, {}),
                           (False, {'hout': '2'}), (False, {'hout': '1'}), (False, {})):
            step(arrow, over, **look)
            seen.append(brightness(window, arrow))
        coming, going = seen[:4], seen[3:]
        way = 1 if coming[-1] >= coming[0] else -1
        for values, sign in ((coming, way), (going, -way)):
            assert all((after - before) * sign >= -1 for before, after in zip(values, values[1:])), (page, seen)
        assert seen[0] == seen[-1]


def test_a_see_through_colour_stays_see_through_while_it_fades():
    assert theme._blend(None, '#5a808080', 0.5) == 'rgba(128, 128, 128, 45)'
    assert theme._blend(None, '#808080', 0.5) == 'rgba(128, 128, 128, 128)'


def contrast(one: QColor, other: QColor) -> float:
    def light(colour):
        parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (colour.redF(), colour.greenF(), colour.blueF())]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2] + 0.05
    a, b = light(one), light(other)
    return max(a, b) / min(a, b)


@pytest.mark.parametrize('mode', ['light', 'dark'])
@pytest.mark.parametrize('skin', skins.NAMES)
def test_the_arrow_can_be_seen_under_the_mouse(skin, mode):
    colours = skins.get(skin).palette(mode)
    spot = QColor(colours['nav_spot'])
    for arrow, ground in (('nav_arrow', 'nav_active'), ('nav_quiet', 'nav_hover')):
        behind = theme.mix(colours[ground], spot.name(), spot.alphaF())
        assert contrast(QColor(colours[arrow]), QColor(behind)) >= 3, (arrow, behind)


def open_menu(qtbot, arrow) -> QMenu:
    qtbot.mousePress(arrow, Qt.MouseButton.LeftButton)
    menu = QApplication.activePopupWidget()
    assert isinstance(menu, QMenu)
    return menu


def test_the_arrow_points_right_and_down_while_its_menu_is_open(qtbot, arrow):
    assert not arrow.is_open() and arrow.angle() == 0
    menu = open_menu(qtbot, arrow)
    assert arrow.is_open() and arrow.angle() == 90
    QTest.keyClick(menu, Qt.Key.Key_Escape)
    assert not menu.isVisible() and not arrow.is_open() and arrow.angle() == 0
    qtbot.wait(120)                                         # (a press right after closing only closes: opens_menu)
    menu = open_menu(qtbot, arrow)
    assert arrow.angle() == 90
    menu.close()                                            # as a click beside it, or a second click on the arrow, does
    assert arrow.angle() == 0


def test_choosing_from_the_menu_turns_the_arrow_back(qtbot, window, arrow, tmp_path):
    from tools.player import logic
    logic.remember_folders([tmp_path])
    menu = open_menu(qtbot, arrow)
    qtbot.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(menu.actions()[1]).center())
    assert arrow.angle() == 0


def test_the_arrow_turns_and_goes_on_from_half_way(qtbot, arrow, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    menu = open_menu(qtbot, arrow)
    turning = motion.running(arrow, 'chevron')
    assert turning is not None and turning.duration() == motion.NORMAL and arrow.angle() < 90
    turning.setCurrentTime(60)
    part = arrow.angle()
    assert 0 < part < 90
    menu.close()
    back = motion.running(arrow, 'chevron')
    assert back is not turning and back.startValue() == part and back.endValue() == 0
    qtbot.waitUntil(lambda: arrow.angle() == 0)


def test_the_arrow_keeps_its_colours_on_the_open_page_and_on_the_others(window, arrow, monkeypatch):
    from core import widgets
    drawn = []
    monkeypatch.setattr(widgets, 'chevron_icon', lambda angle, colour, size=14, real=widgets.chevron_icon:
                        drawn.append(colour) or real(angle, colour, size))
    theme.apply('dark', skin='mono')
    window.show_tool('library')
    window.show_tool('player')
    assert drawn[-1] == theme.PALETTE['nav_arrow']
    window.show_tool('library')
    assert drawn[-1] == theme.PALETTE['nav_quiet'] != theme.PALETTE['nav_arrow']


def test_nothing_turns_with_only_icons(window, arrow):
    window.tabs.set_narrow(True)
    window.tabs.show_menu(next(iter(window.tabs.menu_buttons)))
    assert not arrow.isVisible() and motion.running(arrow, 'chevron') is None
    QApplication.activePopupWidget().close()
    assert not arrow.is_open()
    window.tabs.set_narrow(False)
