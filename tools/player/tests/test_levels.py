"""The playing song's level marks in the Player's list (v.8.2.0): their movement (sampled at the start, half-way and the
top), the timer running only while playing and on screen with motion on, standing still when paused, and drawn
beside the title. A shown page with a fake sound card; no real sound."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from core import motion, theme
from tools.player import levels, ui

from .test_ui import fill, make_tab    # noqa: F401  (make_tab is a fixture)

pytestmark = pytest.mark.gui


def test_the_bars_rise_and_fall_between_3_and_11_px_each_ahead_of_the_last():
    assert levels.heights(0.0) == pytest.approx((3.0, 5.0, 9.0))          # the still look: a small staircase
    assert levels.heights(levels.PERIOD / 2)[0] == pytest.approx(7.0)      # half-way up
    assert levels.heights(levels.PERIOD)[0] == pytest.approx(11.0)         # the top…
    assert levels.heights(2 * levels.PERIOD)[0] == pytest.approx(3.0)      # …and back down, no overshoot
    samples = [levels.heights(n / 50) for n in range(200)]
    assert all(levels.LOW - 1e-9 <= h <= levels.HIGH + 1e-9 for bars in samples for h in bars)
    assert levels.heights(0.3)[0] == pytest.approx(levels.heights(0.0)[1])  # the next bar is 0.3 s ahead


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def playing(qtbot, make_tab, monkeypatch):    # noqa: F811
    monkeypatch.setenv(motion.ENV, 'on')
    tab = make_tab()
    tab.resize(900, 700)
    tab.show()
    qtbot.waitExposed(tab)
    fill(tab, 'a.mp3', 'b.mp3')
    tab.queue.select(1)
    tab._mark_all()
    tab.levels.clock = Clock()
    return tab


def marks(tab):
    """The amber pixels in the playing song's icon room, column by column (the bars' heights)."""
    rect = tab.table.visualRect(tab._playing_cell())
    image = tab.table.viewport().grab(rect.adjusted(0, 0, -(rect.width() - 40), 0)).toImage()
    amber = QColor(theme.PRIMARY)
    columns = []
    for x in range(image.width()):
        count = 0
        for y in range(image.height()):
            colour = QColor(image.pixel(x, y))
            count += max(abs(colour.red() - amber.red()), abs(colour.green() - amber.green()),
                         abs(colour.blue() - amber.blue())) < 60
        columns.append(count)
    return columns


def test_the_marks_move_while_playing_and_stand_still_when_paused(qtbot, playing):
    tab = playing
    songs = tab.table.songs()
    assert songs[1].data(ui.TITLE, levels.LEVEL_ROLE) and not songs[0].data(ui.TITLE, levels.LEVEL_ROLE)
    assert not songs[1].icon(ui.TITLE).isNull()                  # the room beside the title is kept
    assert isinstance(tab.table.itemDelegateForColumn(ui.TITLE), levels.LevelDelegate)
    still = marks(tab)
    assert sum(still) > 0                                        # drawn, standing still before playing
    tab._state_changed('playing')
    assert tab.levels.timer.isActive() and tab.levels.timer.interval() == levels.FRAME_MS
    tab.levels.clock.now += levels.PERIOD / 2                    # half a rise later
    tab.levels._tick()
    assert tab.levels.seconds == pytest.approx(levels.LONGEST_STEP)     # one long frame counts as a short one
    tab.levels.clock.now += 0.2
    tab.levels._tick()
    QApplication.processEvents()
    moved = marks(tab)
    assert moved != still and sum(moved) > 0
    tab._state_changed('paused')
    assert not tab.levels.timer.isActive()
    paused_at = tab.levels.seconds
    tab.levels.clock.now += 5
    tab.levels.refresh()
    QApplication.processEvents()
    assert tab.levels.seconds == paused_at and marks(tab) == moved           # where they were
    tab._state_changed('playing')                                # they carry on from there
    tab.levels.clock.now += 0.1
    tab.levels._tick()
    assert tab.levels.seconds == pytest.approx(paused_at + 0.1)


def test_the_timer_runs_only_while_the_list_shows_and_motion_is_on(qtbot, playing, monkeypatch):
    tab = playing
    tab._state_changed('playing')
    assert tab.levels.timer.isActive()
    tab.table.hide()                                             # the big view, or another page
    assert not tab.levels.timer.isActive()
    tab.table.show()
    assert tab.levels.timer.isActive()
    tab._state_changed('stopped')
    assert not tab.levels.timer.isActive()
    monkeypatch.setenv(motion.ENV, 'off')                        # Reduce Motion or the Animations setting
    tab._state_changed('playing')
    assert not tab.levels.timer.isActive() and sum(marks(tab)) > 0         # standing still, still shown
    monkeypatch.setenv(motion.ENV, 'on')
    tab.levels.refresh()
    assert tab.levels.timer.isActive()
    monkeypatch.setenv(motion.ENV, 'off')                        # switched off while playing: stops at the next frame
    tab.levels._tick()
    assert not tab.levels.timer.isActive()
