"""The time above a playback bar (core/timetip.py)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from core import motion, skins, timetip
from tests.test_access import contrast
from tools.player.compact import SeekSlider


@pytest.fixture
def bar(qtbot):
    window = QWidget()
    qtbot.addWidget(window)
    column = QVBoxLayout(window)
    column.addSpacing(60)
    slider = SeekSlider()
    column.addWidget(slider)
    column.addStretch()
    window.resize(600, 200)
    window.show()
    slider.setRange(0, 100_000)
    QApplication.processEvents()
    yield slider                                                                # (the window lives as long as this)


def move(bar, x, y=5.0, kind=QEvent.Type.MouseMove):
    place = QPointF(x, y)
    QApplication.sendEvent(bar, QMouseEvent(kind, place, QPointF(bar.mapToGlobal(place)), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))


def test_it_moves_sideways_only_and_exactly(bar):
    places = []
    for x, y in ((200, 1), (201, 20), (202, 4), (350, 0), (203.5, 11)):
        move(bar, x, y)
        strip = bar.tip.strip
        assert strip.isVisible() and strip.strength == 1
        assert strip.label().center().x() == pytest.approx(x, abs=0.51)          # right at the mouse, at once
        places.append((strip.geometry().getRect(), strip.label().top()))
    assert len(set(places)) == 1                                                # whatever the mouse does up and down
    assert strip.geometry().bottom() < bar.mapTo(bar.window(), bar.rect().topLeft()).y()       # above the bar, not on it
    assert strip.words == '0:34' or strip.words == '0:35'


def test_it_stops_at_the_ends(bar):
    for x in (0, 2, bar.width() - 1, bar.width() + 50):
        move(bar, x)
        label = bar.tip.strip.label()
        assert label.left() >= 0 and label.right() <= bar.width() + 0.51


def test_it_goes_with_the_mouse_and_with_the_bar(bar, monkeypatch):
    move(bar, 100)
    QApplication.sendEvent(bar, QEvent(QEvent.Type.Leave))
    assert not bar.tip.strip.isVisible()
    move(bar, 100)
    bar.setRange(0, 50_000)                                                     # another song under a resting mouse
    assert bar.tip.strip.words == bar.tip.text(100.0) and bar.tip.strip.isVisible()
    bar.hide()
    assert not bar.tip.strip.isVisible()
    bar.show()
    bar.setRange(0, 0)
    move(bar, 100)
    assert not bar.tip.strip.isVisible()                                        # no song, no time
    bar.setRange(0, 50_000)
    monkeypatch.setenv(motion.ENV, 'on')
    move(bar, 100)
    fade = motion.running(bar.tip, 'tip')
    fade.setCurrentTime(50)
    assert 0 < bar.tip.strip.strength < 1
    fade.setCurrentTime(fade.duration())
    assert bar.tip.strip.strength == 1


def test_another_window_takes_it_along(bar, qtbot):
    move(bar, 100)
    other = QWidget()
    qtbot.addWidget(other)
    bar.setParent(other)
    bar.move(0, 50)
    bar.show()
    other.show()
    move(bar, 50)
    assert bar.tip.strip.parentWidget() is other and bar.tip.strip.y() == 50 - timetip.GAP - timetip.HEIGHT


@pytest.mark.parametrize('mode', ['light', 'dark'])
@pytest.mark.parametrize('name', skins.NAMES)
def test_the_time_can_be_read_in_every_skin(name, mode, monkeypatch):
    """In the light looks of Tracker and Two-ink it had the colour of its own label."""
    palette = skins.get(name).palette(mode)
    monkeypatch.setattr(timetip.theme, 'PALETTE', palette)
    words = timetip.words_on(QColor(palette['text'])).name()
    assert contrast(words, palette['text']) >= 4.5
    if contrast(palette['on_primary'], palette['text']) >= 4.5:
        assert words == QColor(palette['on_primary']).name()        # where it could be read it looks as before
