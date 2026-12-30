"""The narrow side menu (v.8.25.0): only icons, their names in the tooltips, kept for the next start."""
import pytest

from app import sidemenu, texts, titlebar
from app.window import SIDEBAR_WIDTH, MainWindow
from core import settings, theme

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, isolated_settings):
    made = MainWindow()
    qtbot.addWidget(made)
    made.resize(1100, 720)
    made.show()
    qtbot.waitExposed(made)
    return made


def icon_places(window):
    window.sidebar.layout().activate()
    return [(item.x() - (sidemenu.MARGIN_MAC - sidemenu.MARGIN if titlebar.IS_MAC and window.side_menu.narrow else 0), item.y())
            for item in window.tabs.buttons]


def test_the_button_leaves_the_icons_and_brings_the_names_back(window, isolated_settings):
    menu, tabs = window.side_menu, window.tabs
    names, tips, places = [b.text() for b in tabs.buttons], [b.toolTip() for b in tabs.buttons], icon_places(window)
    assert window.sidebar.width() == SIDEBAR_WIDTH and not menu.narrow
    menu.button.click()
    assert window.sidebar.width() == menu.width() < 100 and isolated_settings.get(settings.SIDE_MENU_NARROW) is True
    assert not any(b.text() for b in tabs.buttons)
    assert all(b.toolTip().split('\n')[0] == title == b.accessibleName() for b, title in zip(tabs.buttons, tabs.titles))
    assert not any(arrow.isVisible() for arrow in tabs.menu_buttons.values())
    assert icon_places(window) == places, 'the icons must not move'
    assert menu.button.toolTip().startswith(texts.SIDE_MENU_WIDER)
    tabs.setCurrentIndex(2)
    assert tabs.marker.geometry().width() <= 40 or not titlebar.IS_WINDOWS
    menu.button.click()
    assert [b.text() for b in tabs.buttons] == names and window.sidebar.width() == SIDEBAR_WIDTH
    assert [b.toolTip() for b in tabs.buttons] == tips and isolated_settings.get(settings.SIDE_MENU_NARROW) is False


def test_it_opens_as_it_was_left_and_stays_so_with_another_skin(qtbot, isolated_settings):
    isolated_settings.set(settings.SIDE_MENU_NARROW, True)
    window = MainWindow(lazy=True)
    qtbot.addWidget(window)
    window.show()
    window.build_all()                          # pages, their arrows and the Player's panel come later
    assert not any(b.text() for b in window.tabs.buttons)
    assert not any(arrow.isVisible() for arrow in window.tabs.menu_buttons.values())
    assert window.player_panel is None or window.player_panel.narrow
    try:
        theme.apply('light', skin='tracker')    # its wide letters make the usual menu wider
        assert window.sidebar.width() == window.side_menu.width()
    finally:
        theme.plain()


def test_the_players_panel_fits_in_it(window):
    panel = window.player_panel
    window.side_menu.toggle()
    panel.show()
    window.sidebar.layout().activate()
    assert panel.minimumSizeHint().width() <= window.side_menu.width() - 2 * sidemenu.MARGIN
    assert panel.play_button.isVisibleTo(panel) and panel.cover.isVisibleTo(panel)
    assert not panel.volume_slider.isVisibleTo(panel) and not panel.title_label.isVisibleTo(panel)
    window.side_menu.toggle()
    assert panel.volume_slider.isVisibleTo(panel) and panel.title_label.isVisibleTo(panel)
