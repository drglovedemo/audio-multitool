"""The mini player (V7.55): built only when first opened, opens and closes, stays on top and stays while the main
window is hidden or minimised, its controls drive the Player, it follows the Player (song, cover, Play/Pause,
position, volume), its keys, and its remembered place. A hidden window with a fake sound card; no real sound."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QBuffer, QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QMouseEvent, QWindow
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from core import motion
from tools.player import logic, mini, mini_texts, ui

from .test_ui import fill, make_tab, playing_title, wait_state    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, make_tab):                       # noqa: F811
    """The Player page inside a window of its own (as in the app), shown."""
    made = []

    def build(**options):
        tab = make_tab(**options)
        holder = QWidget()
        QVBoxLayout(holder).addWidget(tab)
        holder.resize(900, 700)
        holder.show()
        qtbot.waitExposed(holder)
        made.append((holder, tab))
        return holder, tab

    yield build
    for holder, tab in made:            # the page outlives its window: make_tab shuts it down afterwards
        tab.setParent(None)
        holder.close()
        holder.deleteLater()


def opened(qtbot, tab):
    tab.show_mini_player()
    qtbot.waitExposed(tab.mini)
    return tab.mini


def png(colour='#7a4b2e') -> bytes:
    image = QImage(40, 40, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, 'PNG')
    return bytes(buffer.data())


def test_it_is_built_only_when_first_opened_and_toggles(qtbot, window):
    _holder, tab = window()
    assert tab.mini is None                                  # nothing of it at start-up
    assert tab.mini_button.accessibleName() == mini_texts.OPEN
    tab.toggle_mini_player()
    qtbot.waitExposed(tab.mini)
    first = tab.mini
    assert first.isVisible() and first.isWindow() and first.parent() is None
    assert not first.previous_button.hasFocus()             # no keyboard ring before the keys are touched
    flags = first.windowFlags()
    assert flags & Qt.WindowType.WindowStaysOnTopHint and (flags & Qt.WindowType.Tool) == Qt.WindowType.Tool
    assert flags & Qt.WindowType.FramelessWindowHint                   # no title bar (V7.65)
    assert first.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)     # the rounded corners
    tab.toggle_mini_player()
    assert not first.isVisible()
    tab.toggle_mini_player()                                 # opened again: the same window, not a new one
    assert tab.mini is first and first.isVisible()


def test_it_stays_while_the_main_window_is_minimised_or_hidden(qtbot, window):
    holder, tab = window()
    mini_player = opened(qtbot, tab)
    holder.showMinimized()
    QTest.qWait(50)
    assert mini_player.isVisible()
    holder.hide()                                            # closed to the tray
    QTest.qWait(50)
    assert mini_player.isVisible()


def test_closing_the_app_closes_it(qtbot, window):
    _holder, tab = window()
    mini_player = opened(qtbot, tab)
    tab.shutdown()
    assert not mini_player.isVisible() and tab.mini is None


def test_its_controls_drive_the_player(qtbot, window):
    _holder, tab = window(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    for track in tab.queue.tracks:
        track.length = 30.0
    mini_player = opened(qtbot, tab)
    mini_player.play_button.click()                          # nothing chosen yet: the first song
    wait_state(qtbot, tab, 'playing')
    assert playing_title(tab) == 'a'
    mini_player.next_button.click()
    assert playing_title(tab) == 'b'
    mini_player.previous_button.click()                      # played under 3 s: the song before
    assert playing_title(tab) == 'a'
    wait_state(qtbot, tab, 'playing')
    mini_player.play_button.click()
    wait_state(qtbot, tab, 'paused')
    mini_player.seek_slider.sought.emit(20000)
    qtbot.waitUntil(lambda: tab.audio.position >= 20.0, timeout=5000)
    mini_player.volume_slider.setValue(30)
    assert tab.volume_slider.value() == 30
    qtbot.waitUntil(lambda: tab.backends[0].sink.volume == pytest.approx(0.30), timeout=3000)
    qtbot.waitUntil(lambda: logic.options()['volume'] == 30, timeout=3000)


def test_it_follows_the_player(qtbot, window):
    _holder, tab = window(seconds=30.0, speed=1.0)
    mini_player = opened(qtbot, tab)
    assert mini_player.title_label.full_text() == mini_texts.NOTHING
    assert not mini_player.play_button.isEnabled()
    fill(tab, 'a.mp3', 'b.mp3')
    tab.queue.tracks[1].length = 30.0
    assert mini_player.play_button.isEnabled()
    tab.play_row(1)                                          # played from the page
    wait_state(qtbot, tab, 'playing')
    assert mini_player.title_label.full_text() == 'b' and mini_player.artist_label.full_text() == 'Artist'
    assert mini_player.play_button.accessibleName() == mini_texts.PAUSE
    assert mini_player.total_label.text() == '0:30' and mini_player.seek_slider.maximum() == 30000
    assert mini_player.windowTitle() == mini_texts.WINDOW_TITLE         # the song is not repeated up there
    tab.seek(12.0)
    assert mini_player.seek_slider.value() == 12000 and mini_player.elapsed_label.text() == '0:12'
    tab.toggle_play()
    wait_state(qtbot, tab, 'paused')
    assert mini_player.play_button.accessibleName() == mini_texts.PLAY
    tab.volume_slider.setValue(55)                           # the page's slider moves the mini one
    assert mini_player.volume_slider.value() == 55
    assert not mini_player.cover.has_image()
    tab._show_cover(tab.queue.current, ui.decode_cover(png(), ui.COVER_LIMIT))   # the cover arrives from its thread
    assert mini_player.cover.has_image()
    tab.clear_list()
    assert mini_player.title_label.full_text() == mini_texts.NOTHING and not mini_player.cover.has_image()


def test_it_shows_the_song_already_playing_when_opened(qtbot, window):
    _holder, tab = window(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab._show_cover(tab.queue.current, ui.decode_cover(png(), ui.COVER_LIMIT))
    mini_player = opened(qtbot, tab)
    assert mini_player.title_label.full_text() == 'a' and mini_player.cover.has_image()
    assert mini_player.play_button.accessibleName() == mini_texts.PAUSE


def test_the_full_window_button_asks_for_the_window_and_closes(qtbot, window):
    _holder, tab = window()
    mini_player = opened(qtbot, tab)
    with qtbot.waitSignal(tab.full_window_wanted, timeout=1000):
        mini_player.full_button.click()
    assert not mini_player.isVisible()


def test_keys(qtbot, window):
    _holder, tab = window(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3')
    mini_player = opened(qtbot, tab)
    mini_player.activateWindow()
    qtbot.waitUntil(lambda: QGuiApplication.focusWindow() is mini_player.windowHandle(), timeout=3000)
    target = lambda: QGuiApplication.focusObject() or mini_player     # noqa: E731
    QTest.keyClick(target(), Qt.Key.Key_Space)
    wait_state(qtbot, tab, 'playing')
    QTest.keyClick(target(), Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier)
    assert playing_title(tab) == 'b'
    start = mini_player.volume_slider.value()
    QTest.keyClick(target(), Qt.Key.Key_Down)
    assert tab.volume_slider.value() == start - mini.VOLUME_STEP
    QTest.keyClick(target(), Qt.Key.Key_Escape)
    assert not mini_player.isVisible()


def test_its_own_close_button_closes_it(qtbot, window):
    _holder, tab = window()
    mini_player = opened(qtbot, tab)
    mini_player.close_button.click()
    assert not mini_player.isVisible()


def test_it_is_moved_by_dragging_an_empty_spot(qtbot, window, monkeypatch):
    _holder, tab = window()
    mini_player = opened(qtbot, tab)
    asked = []
    monkeypatch.setattr(QWindow, 'startSystemMove', lambda self: asked.append(1) or True)
    QTest.mousePress(mini_player, Qt.MouseButton.LeftButton, pos=QPoint(4, 60))    # the system moves it
    assert asked == [1]
    QTest.mouseRelease(mini_player, Qt.MouseButton.LeftButton, pos=QPoint(4, 60))
    monkeypatch.setattr(QWindow, 'startSystemMove', lambda self: False)           # no system move: by hand
    start = mini_player.pos()
    press = QPoint(4, 60)
    QTest.mousePress(mini_player, Qt.MouseButton.LeftButton, pos=press)
    moved = QMouseEvent(QEvent.Type.MouseMove, QPointF(press + QPoint(30, 20)),
                        QPointF(mini_player.mapToGlobal(press) + QPoint(30, 20)),
                        Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(mini_player, moved)
    QTest.mouseRelease(mini_player, Qt.MouseButton.LeftButton, pos=press + QPoint(30, 20))
    assert mini_player.pos() == start + QPoint(30, 20)


def test_its_place_is_remembered_and_never_off_the_screens(qtbot, window):
    _holder, tab = window()
    mini_player = opened(qtbot, tab)
    room = QGuiApplication.primaryScreen().availableGeometry()
    assert room.contains(mini_player.frameGeometry().topLeft())         # first time: near a corner of the screen
    place = room.topLeft() + QPoint(40, 50)
    mini_player.move(place)
    mini_player.close()
    assert logic.options()['mini_pos'] == [place.x(), place.y()]
    tab.show_mini_player()
    assert mini_player.pos() == place
    mini_player.close()
    logic.save_options(mini_pos=[room.right() + 5000, room.bottom() + 5000])   # a monitor that was unplugged
    tab.show_mini_player()
    assert room.contains(mini_player.pos())


def test_it_fades_in_while_it_rises_to_its_place(qtbot, window, monkeypatch):
    """v.8.14.1 (owner's wish): it used to pop up at once."""
    _holder, tab = window()
    monkeypatch.setenv(motion.ENV, 'on')
    place = QGuiApplication.primaryScreen().availableGeometry().topLeft() + QPoint(40, 50)
    logic.save_options(mini_pos=[place.x(), place.y()])
    tab.show_mini_player()
    mini_player = tab.mini
    assert mini_player.isVisible() and mini_player.windowOpacity() < 0.5
    assert mini_player.x() == place.x() and place.y() < mini_player.y() <= place.y() + 16
    mini_player.close()                                                 # on its way up: where it was going counts
    assert logic.options()['mini_pos'] == [place.x(), place.y()] and mini_player.windowOpacity() == 1.0
    tab.show_mini_player()
    qtbot.waitUntil(lambda: motion.running(mini_player, 'popup') is None, timeout=2000)
    assert mini_player.pos() == place and mini_player.windowOpacity() == 1.0
    mini_player.close()
    tab.show_mini_player()
    monkeypatch.setattr(QWindow, 'startSystemMove', lambda self: True)
    QTest.mousePress(mini_player, Qt.MouseButton.LeftButton, pos=QPoint(4, 60))        # a drag ends the movement
    assert motion.running(mini_player, 'popup') is None and mini_player.windowOpacity() == 1.0


def test_texts_and_names_for_screen_readers(qtbot, window):
    _holder, tab = window()
    mini_player = opened(qtbot, tab)
    names = {w.accessibleName() for w in mini_player.findChildren(QWidget)}
    for name in (mini_texts.PLAY, mini_texts.PREVIOUS, mini_texts.NEXT, mini_texts.VOLUME, mini_texts.POSITION,
                 mini_texts.FULL_WINDOW, mini_texts.COVER, mini_texts.CLOSE):
        assert name in names, name
    assert 'Ctrl' in mini_player.full_button.toolTip() or '⌘' in mini_player.full_button.toolTip()
    assert ui.MINI_KEYS == tab.MINI_KEYS
