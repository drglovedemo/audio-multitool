"""The bars beside the cover (v.8.35.0): the sound they show, where they stand and when they run."""
from __future__ import annotations

import time

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QObject, QPoint, QRect

from core import motion
from tools.player import logic
from core.sound.eq import Equalizer
from tools.player.eq_presets import PRESETS
from tools.player.soundtap import SoundTap, Spectrum
from tools.player.visualizer import GAP, _beside

from .test_output import make, run
from .test_ui import make_tab    # noqa: F401  (a fixture)

RATE = 48000


def tone(freq, seconds=0.5, rate=RATE, loud=0.3):
    wave = (loud * np.sin(2 * np.pi * freq * np.arange(int(seconds * rate)) / rate)).astype(np.float32)
    return np.stack([wave, wave], axis=1)


# ----- the sound -----
def test_the_tap_gives_what_is_heard_now_not_what_is_written_ahead():
    now = [0.0]
    tap = SoundTap(clock=lambda: now[0])
    assert tap.latest() is None
    ramp = np.arange(48000, dtype=np.float32)
    for start in range(0, 4800, 480):
        piece = ramp[start:start + 480]
        tap.push(np.stack([piece, piece], axis=1).tobytes())
    tap.heard(1920, RATE)                                   # 40 ms are still in the output
    sound, rate = tap.latest(100)
    assert rate == RATE and sound[-1] == 4800 - 1920 - 1 and sound[0] == 4800 - 1920 - 100
    now[0] = 0.01                                           # the sound thread said nothing for 10 ms: it went on meanwhile
    assert tap.latest(100)[0][-1] == 4800 - 1920 + 480 - 1
    now[0] = 5.0                                            # it hangs: never past what there is
    assert tap.latest(100)[0][-1] <= 4799


def test_the_tap_forgets_old_sound():
    tap = SoundTap()
    for _ in range(1000):
        tap.push(np.zeros((480, 2), dtype=np.float32).tobytes())
        tap.heard(0, RATE)
    assert len(tap._pieces) < 70


@pytest.mark.parametrize('rate', [44100, 48000, 96000])
@pytest.mark.parametrize('bars', [12, 41, 90])
def test_a_note_moves_its_own_bar(rate, bars):
    spectrum = Spectrum(bars, rate)
    tallest = [int(np.argmax(spectrum.levels(tone(f, rate=rate)[:2048, 0]))) for f in (60, 250, 1000, 6000)]
    assert tallest == sorted(tallest) and tallest[0] < bars * 0.12 and tallest[-1] > bars * 0.7
    assert spectrum.levels(np.zeros(2048, dtype=np.float32)).max() == 0


def test_more_bass_in_the_equalizer_makes_the_bass_bars_higher():
    music = tone(70, loud=0.1) + tone(3000, loud=0.05)
    spectrum = Spectrum(41, RATE)
    flat, boosted = (spectrum.levels(Equalizer(RATE, 2, PRESETS[name]).process(music)[-2048:, 0]) for name in ('Flat', 'Bass boost'))
    assert boosted[:8].max() > flat[:8].max() + 0.05


def test_the_volume_does_not_change_the_bars():
    spectrum, sound = Spectrum(41, RATE), tone(500, loud=0.1)[:2048, 0]
    assert np.allclose(spectrum.levels(sound), spectrum.levels(sound * 0.1, gain=10), atol=0.01)


def test_the_engine_fills_the_tap_only_while_there_is_one(fakes):
    feeder, _backend, clock, _events, _notes = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.3)
    assert feeder.tap is None
    feeder.tap = tap = SoundTap(clock=clock)
    run(feeder, clock, 0.3)
    assert tap.latest() is not None and tap._total > 0
    heard, _when, rate = tap._mark
    assert 0 < tap._total - heard <= 0.06 * rate            # no more ahead than the output holds


# ----- where -----
def test_the_room_beside_what_is_in_the_way():
    room = QRect(100, 0, 500, 140)
    assert _beside(room, QRect(700, 0, 50, 50), 1) == room
    assert _beside(room, QRect(200, 100, 200, 30), 1).bottom() < 100 and _beside(room, QRect(200, 100, 200, 30), 1).width() == 500
    assert _beside(room, QRect(100, 10, 120, 40), 1).left() > 220
    assert _beside(room, QRect(560, 10, 40, 40), 1).right() < 560


@pytest.fixture
def tab(qtbot, make_tab, monkeypatch):    # noqa: F811
    monkeypatch.setattr(motion, 'enabled', lambda: True)
    tab = make_tab()
    tab.resize(1100, 900)
    tab.show()
    qtbot.waitExposed(tab)
    tab._loaded(([logic.PlayerTrack(logic.Path(f'/m/{n}.mp3'), n, 'A', 'B', 60.0) for n in 'abc'], []))
    tab.queue.select(0)
    tab._show_now_playing(tab.queue.current)
    qtbot.wait(30)
    return tab


def shown(tab):
    return [not bars.isHidden() for bars in tab.visualizer.sides]


def clear_of_everything(tab):
    others = [QRect(w.mapTo(tab.visualizer.content, QPoint()), w.size()) for w in
              (tab.cover, tab.big_title, tab.big_artist, tab.play_button, tab.shuffle_button, tab.repeat_button, tab.seek_row, tab.volume_slider) if w.isVisible()
              and tab.visualizer.content.isAncestorOf(w)]
    return not any(bars.geometry().intersects(other) for bars in tab.visualizer.sides if not bars.isHidden() for other in others)


@pytest.mark.gui
@pytest.mark.parametrize('layout', ['classic', 'top', 'bottom', 'side', 'minimal'])
@pytest.mark.parametrize('place', ['left', 'centre', 'right'])
def test_in_every_layout_the_bars_cover_nothing(qtbot, tab, layout, place):
    tab.ctx.settings.update_section('button_layout', player=layout)
    logic.save_options(cover_place=place)
    qtbot.wait(60)
    tab.visualizer.arrange()
    assert clear_of_everything(tab)
    if layout == 'side':
        assert shown(tab) == [False, False]
    elif layout == 'classic':
        assert shown(tab) == {'left': [False, True], 'centre': [True, True], 'right': [True, False]}[place]
    if shown(tab) == [True, True]:
        assert tab.visualizer.sides[0].size() == tab.visualizer.sides[1].size()


@pytest.mark.gui
@pytest.mark.parametrize('layout', ['classic', 'top', 'bottom', 'side', 'minimal'])
@pytest.mark.parametrize('size', [(750, 540), (1100, 700), (1700, 1000)])
def test_the_big_view_shows_them_in_every_layout(qtbot, tab, layout, size):
    """The setup says so (``VISUALIZER_WHERE``); the first size is about the page in the smallest window."""
    tab.ctx.settings.update_section('button_layout', player=layout)
    tab.resize(*size)
    tab.set_big_view(True)
    qtbot.waitUntil(lambda: any(shown(tab)), timeout=3000)
    assert clear_of_everything(tab)


@pytest.mark.gui
def test_a_narrow_window_has_no_bars(qtbot, tab):
    tab.resize(420, 900)
    qtbot.wait(60)
    assert shown(tab) == [False, False]


class Watch(QObject):
    """At every picture of the page: how far the bars are from the cover."""

    def __init__(self, tab):
        super().__init__()
        self.tab, self.seen = tab, []

    def eventFilter(self, _part, event):     # noqa: N802
        if event.type() == QEvent.Type.Paint and all(shown(self.tab)):
            tab = self.tab
            cover = tab.big_cover if tab.big_view else tab.cover
            at = cover.square().toRect().translated(cover.mapTo(tab.visualizer.content, QPoint()))
            left, right = tab.visualizer.sides
            self.seen.append((at.left() - 1 - left.geometry().right(), right.geometry().left() - at.right() - 1, left.height() - at.height()))
        return False


@pytest.mark.gui
@pytest.mark.parametrize('big', [False, True])
def test_no_picture_has_the_bars_where_the_cover_was(qtbot, tab, big):
    tab.set_big_view(big)
    qtbot.waitUntil(lambda: tab.flight is None and all(shown(tab)), timeout=3000)
    qtbot.wait(30)
    watch = Watch(tab)
    for part in (tab.cover, tab.big_cover, *tab.visualizer.sides):
        part.installEventFilter(watch)
    for wide, high in ((1000, 700), (1200, 780), (1100, 640), (1300, 800)):
        tab.resize(wide, high)
        qtbot.wait(20)
    if not big:
        for side in (200, 120, 180):
            tab.cover_size.choose(side)
            qtbot.wait(20)
    assert len(watch.seen) > 8 and all(max(abs(a - GAP), abs(b - GAP), abs(high)) <= 1 for a, b, high in watch.seen), watch.seen


@pytest.mark.gui
def test_another_width_keeps_the_bars_as_high_as_they_are(qtbot, tab):
    bars = tab.visualizer
    bars._levels = np.full(bars._count(), 0.8)
    before = bars._count()
    tab.resize(1300, 900)
    assert bars._count() != before
    assert all(len(side.levels) >= side.count and min(side.levels) == pytest.approx(0.8) for side in bars.sides)


@pytest.mark.gui
def test_the_bars_travel_with_the_cover(qtbot, tab):
    small = tab.visualizer.places()
    tab.set_big_view(True)
    flight, page = tab.flight, motion.running(tab, 'page')
    large = flight.bars_to
    assert flight.bars_from == small and all(large) and small != large
    page.setCurrentTime(page.duration() // 3)
    assert all(a.height() < now.height() < b.height() for a, now, b in zip(small, flight.bars_at(), large))
    left, right = flight.bars_at()
    assert abs(flight.place().left() - left.right() - GAP) <= 2 and abs(right.left() - flight.place().right() - GAP) <= 2
    half = flight.bars_at()
    tab.set_big_view(False)                                     # turned round: from where they are
    assert tab.flight.bars_at() == half
    motion.running(tab, 'page').setCurrentTime(10000)
    assert tab.flight is None and tab.visualizer.places() == small


# ----- when -----
class Audio:
    volume = 0.5

    def __init__(self):
        self.tap = None

    def set_tap(self, tap):
        self.tap = tap

    def close(self):
        pass


@pytest.mark.gui
def test_it_runs_only_while_a_song_plays_and_can_be_seen(qtbot, tab, monkeypatch):
    bars, tab.audio = tab.visualizer, Audio()
    assert not bars.timer.isActive() and shown(tab) == [True, True]         # a still line
    bars.set_playing(True)
    assert bars.timer.isActive() and tab.audio.tap is bars.tap
    tab.hide()
    qtbot.wait(20)
    assert not bars.timer.isActive() and tab.audio.tap is None
    tab.show()
    qtbot.waitUntil(bars.timer.isActive, timeout=3000)
    for big in (True, False):                               # in the big view too, once its cover has arrived
        tab.set_big_view(big)
        assert bars.timer.isActive() and tab.flight is not None        # on the way with it (v.8.39.0)
        qtbot.waitUntil(lambda: tab.flight is None, timeout=3000)
        assert not any(side.away for side in bars.sides) and bars.timer.isActive()
        assert shown(tab) == [True, True] and tab.audio.tap is bars.tap and clear_of_everything(tab)
    logic.save_options(visualizer=False)
    assert not bars.timer.isActive() and shown(tab) == [False, False] and tab.audio.tap is None
    logic.save_options(visualizer=True)
    assert bars.timer.isActive()
    monkeypatch.setattr(motion, 'enabled', lambda: False)
    tab.ctx.settings.set(motion.SETTING, False)
    assert not bars.timer.isActive() and shown(tab) == [False, False]
    tab.audio = None


@pytest.mark.gui
def test_paused_the_bars_sink_to_a_line_and_everything_stops(qtbot, tab):
    bars, tab.audio = tab.visualizer, Audio()
    loud = tone(80) + tone(900) + tone(5000)
    bars.tap.push(loud.tobytes())
    bars.tap.heard(0, RATE)
    bars.set_playing(True)
    qtbot.waitUntil(lambda: bars._levels is not None and bars._levels.max() > 0.4, timeout=3000)
    before = bars._levels.max()
    bars.set_playing(False)
    assert bars.timer.isActive() and tab.audio.tap is None
    qtbot.waitUntil(lambda: bars._levels.max() < before, timeout=5000)
    assert bars._levels.max() > 0                           # on its way, not at once
    qtbot.waitUntil(lambda: not bars.timer.isActive(), timeout=5000)
    assert bars._levels.max() == 0
    tab.audio = None


@pytest.mark.gui
def test_a_busy_window_leaves_pictures_out(tab):
    bars, moved, now = tab.visualizer, [], [0.0]
    tab.audio, bars.clock = Audio(), lambda: now[0]
    bars._move = lambda: moved.append(now[0])
    bars.set_playing(True)
    bars.timer.stop()
    bars.playing, bars.seen = True, lambda: True
    for step in (0.033, 0.033, 0.2, 0.2, 0.033):            # late twice
        now[0] += step
        bars._tick()
    assert len(moved) == 4
    tab.audio = None


@pytest.mark.gui
def test_a_picture_is_cheap(tab):
    bars, tab.audio = tab.visualizer, Audio()
    bars.tap.push((tone(80) + tone(900)).tobytes())
    bars.tap.heard(0, RATE)
    bars.playing = True
    took = []
    for _ in range(60):
        began = time.perf_counter()
        bars._move()
        for side in bars.sides:
            side.grab()
        took.append(time.perf_counter() - began)
    print(f'visualizer: {sorted(took)[30] * 1000:.2f} ms a picture')
    assert sorted(took)[30] < 0.02
    bars.playing, tab.audio = False, None


def test_the_setting_is_on_unless_switched_off(isolated_settings):
    assert logic.options()['visualizer'] is True
    logic.save_options(visualizer=False)
    assert logic.options()['visualizer'] is False


# ----- its looks (v.8.37.0) -----
@pytest.mark.gui
def test_a_choice_shows_at_once_and_the_covers_colours_come_with_the_song(qtbot, tab):
    from PySide6.QtGui import QColor, QImage
    bars = tab.visualizer
    logic.save_options(visualizer_shape='wave', visualizer_colour='cover')
    assert all(side.look.shape == 'wave' and side.look.step == 30 for side in bars.sides)
    without = bars.paint
    cover = QImage(100, 100, QImage.Format.Format_RGB32)
    cover.fill(QColor('#2060ff'))
    tab._show_cover(tab.queue.current, cover)
    animation = motion.running(bars, 'colours')
    assert bars.paint != without or animation is not None               # it goes over, not at once
    qtbot.waitUntil(lambda: motion.running(bars, 'colours') is None, timeout=3000)
    red, _green, blue = bars.paint.stops[0]
    assert blue > 0.9 and red < 0.5 and all(side.paint == bars.paint for side in bars.sides)
    tab._show_cover(tab.queue.current, None)
    qtbot.waitUntil(lambda: bars.paint == without, timeout=3000)
