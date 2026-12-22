"""v.8.10.0: the window opens where it was, as large as it was, on the page it showed (app/placement.py). Off-screen
windows only: Qt's stand-in screen is 800x800, so the places that need a real screen are tested on ``fit`` alone."""
import pytest
from PySide6.QtCore import QRect, Qt

from app import placement
from app.window import MINIMUM_SIZE, MainWindow, default_size
from core import motion, settings

MAIN = QRect(0, 0, 1920, 1032)
LEFT = QRect(-2560, 0, 2560, 1392)
SMALL = QRect(0, 0, 1280, 672)          # the main screen after its scaling was set to 150 %


@pytest.mark.parametrize('saved, screens, expected', [
    (QRect(300, 100, 1200, 800), [MAIN], QRect(300, 100, 1200, 800)),
    (QRect(-2000, 200, 1200, 800), [MAIN, LEFT], QRect(-2000, 200, 1200, 800)),     # on the second monitor
    (QRect(-2000, 200, 1200, 800), [MAIN], None),                                   # which is unplugged now
    (QRect(300, 5000, 1200, 800), [MAIN, LEFT], None),
    (QRect(300, -400, 1200, 800), [MAIN], None),                    # only its lower part shows: nothing to drag it by
    (QRect(1850, 100, 1200, 800), [MAIN], None),                    # 70 px of its title strip are not enough
    (QRect(1500, 700, 1200, 800), [MAIN], QRect(720, 232, 1200, 800)),              # hanging over two edges
    (QRect(-300, 100, 1200, 800), [MAIN, LEFT], QRect(0, 100, 1200, 800)),          # across two: the one with more
    (QRect(300, 100, 1800, 1000), [SMALL], QRect(0, 0, 1280, 672)),
    (QRect(100, 100, 1000, 640), [QRect(0, 0, 900, 500)], QRect(0, 0, *MINIMUM_SIZE)),      # never below the minimum
    (QRect(300, 100, 1200, 800), [], None),
])
def test_a_saved_place_is_used_only_where_a_screen_shows_it(saved, screens, expected):
    assert placement.fit(saved, screens, MINIMUM_SIZE) == expected


@pytest.mark.parametrize('saved', [None, 5, 'x', [], {}, {'x': 1, 'y': 2, 'width': 'wide', 'height': 3},
                                   {'x': 1, 'y': 2, 'width': 0, 'height': 3}, {'x': None, 'y': 2, 'width': 9, 'height': 3}])
def test_a_damaged_entry_opens_the_window_as_on_the_first_start(qtbot, saved):
    assert placement.read(saved) is None
    settings.current().set(placement.SETTING, saved)
    window = MainWindow(lazy=True)
    qtbot.addWidget(window)
    assert (window.width(), window.height()) == default_size() and not window.isMaximized()
    assert sorted(window.tool_widgets) == ['downloader']


def opened(qtbot, **saved) -> MainWindow:
    if saved:
        settings.current().set(placement.SETTING, {'x': 0, 'y': 0, 'width': 1000, 'height': 700, 'maximized': False,
                                                   'page': None, **saved})
    window = MainWindow(lazy=True)
    qtbot.addWidget(window)
    return window


@pytest.fixture
def one_screen(monkeypatch):
    monkeypatch.setattr(placement, 'screens', lambda: [MAIN])


def saved() -> dict:
    return settings.current().get(placement.SETTING)


@pytest.mark.gui
def test_size_place_and_page_come_back(qtbot, one_screen):
    window = opened(qtbot)
    window.show()
    window.setGeometry(20, 30, 1100, 650)
    window.show_tool('converter')
    window.show_tool('settings')                    # starting on Settings would start every program: the tool counts
    window.close()
    assert saved() == {'x': 20, 'y': 30, 'width': 1100, 'height': 650, 'maximized': False, 'page': 'converter'}
    again = opened(qtbot)
    assert again.size().toTuple() == (1100, 650)
    assert sorted(again.tool_widgets) == ['converter']                  # built first, as the page shown first is
    assert again.tabs.currentWidget() is again.tool_widgets['converter']
    songs = MainWindow(lazy=True, first='player')                       # opened with songs: still the Player
    qtbot.addWidget(songs)
    assert sorted(songs.tool_widgets) == ['player']


@pytest.mark.gui
def test_a_page_that_no_longer_exists_means_the_first_one(qtbot):
    window = opened(qtbot, page='karaoke')
    assert window.tabs.currentIndex() == 0 and sorted(window.tool_widgets) == ['downloader']


@pytest.mark.gui
def test_maximized_comes_back_with_the_size_behind_it(qtbot, one_screen):
    window = opened(qtbot, x=10, y=20, width=1010, height=620, maximized=True)
    window.show()
    assert window.isMaximized()
    window.close()
    assert saved()['maximized'] is True
    assert [saved()[key] for key in ('x', 'y', 'width', 'height')] == [10, 20, 1010, 620]
    again = opened(qtbot)
    again.show()
    again.showNormal()
    assert not again.isMaximized() and again.size().toTuple() == (1010, 620)


@pytest.mark.gui
@pytest.mark.parametrize('maximized', [False, True])
def test_fullscreen_is_not_saved(qtbot, one_screen, maximized):
    window = opened(qtbot, width=1010, height=620, maximized=maximized)
    window.show()
    window.title_bar.toggle_fullscreen()
    assert window.isFullScreen()
    window.close()
    assert saved()['maximized'] is maximized and (saved()['width'], saved()['height']) == (1010, 620)
    assert not opened(qtbot).isFullScreen()


@pytest.mark.gui
def test_a_window_nobody_moved_keeps_its_place_on_the_unplugged_monitor(qtbot, one_screen):
    window = opened(qtbot, x=-2000, y=200, width=1200, height=800)
    window.show()
    window.placement.settled()
    window.close()
    assert (saved()['x'], saved()['y'], saved()['width']) == (-2000, 200, 1200)
    window = opened(qtbot)
    window.show()
    window.placement.settled()
    window.setGeometry(40, 50, 1000, 610)           # moved on the screen that is there: that place counts
    window.close()
    assert (saved()['x'], saved()['y'], saved()['width']) == (40, 50, 1000)


@pytest.mark.gui
def test_hiding_in_the_tray_saves_and_minimizing_does_not(qtbot, monkeypatch):
    from PySide6.QtGui import QHideEvent
    from PySide6.QtWidgets import QApplication
    window = opened(qtbot)
    window.show()
    with monkeypatch.context() as system:
        system.setattr(QHideEvent, 'spontaneous', lambda self: True)
        QApplication.sendEvent(window, QHideEvent())
    assert saved() is None
    window.hide()
    assert saved()['width'] == window.width()


@pytest.mark.gui
def test_a_settings_file_that_cannot_be_written_does_not_stop_the_close(qtbot, monkeypatch):
    window = opened(qtbot)
    window.show()

    def locked(self):
        raise PermissionError(13, 'in use')
    monkeypatch.setattr(settings.Settings, 'save', locked)
    window.close()
    assert not window.isVisible()
    qtbot.waitUntil(lambda: 'place could not be saved' in window.log_view.toPlainText())
    assert not window.windowState() & Qt.WindowState.WindowMinimized


# ---------- the height of Activity ----------

def drag(window, height: int):
    """Move the line above Activity, as the mouse does."""
    window.split.handle(1).moveSplitter(sum(window.split.sizes()) - height)


@pytest.mark.gui
def test_activity_opens_as_tall_as_it_was_dragged(qtbot, one_screen, monkeypatch):
    monkeypatch.setattr(motion, 'enabled', lambda: False)
    window = opened(qtbot, height=780)
    window.show()
    window.toggle_drawer()
    assert window.split.sizes()[1] == window.drawer.HEIGHT
    window.close()
    assert 'activity' not in saved()                        # nobody dragged it
    window = opened(qtbot)
    window.show()
    window.toggle_drawer()
    drag(window, 180)
    window.toggle_drawer()
    window.close()
    assert saved()['activity'] == 180
    again = opened(qtbot)
    again.show()
    again.toggle_drawer()
    assert again.split.sizes()[1] == 180
    again.close()
    assert saved()['activity'] == 180                       # kept although it was not dragged this time


@pytest.mark.gui
@pytest.mark.parametrize('height, shown', [(5000, None), ('tall', 240), (-3, 240), (True, 240), (10, 120)])
def test_a_height_that_does_not_fit_leaves_room_for_the_page(qtbot, one_screen, monkeypatch, height, shown):
    monkeypatch.setattr(motion, 'enabled', lambda: False)
    window = opened(qtbot, height=780, activity=height)
    window.show()
    window.toggle_drawer()
    page, activity = window.split.sizes()
    assert page >= window.stack.currentWidget().minimumSizeHint().height() and activity >= window.drawer.MIN_HEIGHT
    assert shown is None or activity == shown
