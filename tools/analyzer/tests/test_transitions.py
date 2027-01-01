"""The presets of a transition (v.9.0.0): what each does to the sound, how long it is, what is suggested; and its card in two sizes."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from core import motion
from tools.analyzer import dsp, logic, texts
from tools.analyzer.live import knobs, mixer, mixtiles, plan, recipes
from tools.analyzer.live.knobs import How
from tools.analyzer.tests import live_sounds as sounds
from tools.analyzer.tests.test_live import drain, pair, result
from tools.analyzer.tests.test_setview import fill, found, tab, view    # noqa: F401  (fixtures)

LONG_ONES = tuple(kind for kind in knobs.KINDS if kind in plan.ON_BEAT)


# ----- what a preset is -----

@pytest.mark.parametrize('beats', knobs.LENGTHS)
@pytest.mark.parametrize('kind', knobs.KINDS[1:])
def test_every_preset_begins_with_one_song_and_ends_with_the_other(kind, beats):
    seconds = beats / 2
    made = recipes.recipe(kind, beats, seconds)
    for part in (made.goes, made.comes):
        for points in (part.low, part.mid, part.high, part.level, part.filter):
            places = [x for x, _value in points]
            assert places == sorted(places) and 0 <= places[0] and places[-1] <= 1
    for pitch in np.linspace(0.02, 0.98, 12):
        assert recipes.heard_at(kind, False, pitch, -0.01, beats, seconds) == 1 == recipes.heard_at(kind, True, pitch, 1.01, beats, seconds)
        assert recipes.heard_at(kind, True, pitch, -0.01, beats, seconds) == 0 == recipes.heard_at(kind, False, pitch, 1.01, beats, seconds)
        if kind != knobs.ECHO:
            assert recipes.heard_at(kind, False, pitch, 0.999, beats, seconds) < 0.02


@pytest.mark.parametrize('kind', [*LONG_ONES, knobs.ECHO])
def test_the_two_basses_are_never_heard_together(kind):
    for beats in knobs.LENGTHS:
        for x in np.linspace(0, 1, 200):
            both = [recipes.heard_at(kind, comes, 0.1, x, beats, beats / 2) for comes in (False, True)]
            assert min(both) <= 0.5 + 1e-6 and sum(both) <= 1.001, (beats, x, both)


def tones(kind: str, beats: int = 16):
    """How loud (0 … 1) a low, a middle and a high tone of each song come out of the mixer, along the mix: {(song, tone): curve}."""
    mix = plan.Mix(kind, 10.0, 0.0, 8.0, on_beat=True, beats=beats)
    size, heard = round(mix.seconds * dsp.RATE), {}
    t = np.arange(size) / dsp.RATE
    for song in (0, 1):
        for name, hz in (('low', 55), ('mid', 700), ('high', 7000)):
            stream = mixer.MixStream(mixer.Song(1, sounds.Path('x')), 0.0, dsp.RATE, decoder=sounds.Ready)
            wave = np.stack([np.sin(2 * np.pi * hz * t)] * 2, axis=1).astype(np.float32) * 0.3
            quiet = np.zeros_like(wave)
            stream._deck = SimpleNamespace(speed=1.0, stretch=SimpleNamespace(tempo=None), recent=lambda: wave[:dsp.RATE])
            stream._begin(mix)
            stream._mixed = size
            sound = stream._lay_over(np.arange(size) / size, *((wave, quiet) if song == 0 else (quiet, wave)))[:, 0]
            blocks = sound[:size // 100 * 100].reshape(100, -1)
            heard[song, name] = np.sqrt((blocks ** 2).mean(axis=1)) / (0.3 / math.sqrt(2))
    return heard


def test_what_is_heard_is_what_the_picture_shows():
    pitches = {'low': math.log(55 / recipes.LOWEST) / math.log(recipes.HIGHEST / recipes.LOWEST), 'mid': math.log(700 / 35) / math.log(400), 'high': math.log(7000 / 35) / math.log(400)}
    for kind in LONG_ONES:
        heard = tones(kind)
        for (song, name), curve in heard.items():
            for at in (5, 20, 35, 65, 80, 95):
                shown = recipes.heard_at(kind, bool(song), pitches[name], (at + 0.5) / 100, 16, 8.0)
                if shown > 0.9:
                    assert curve[at] > 0.62, (kind, song, name, at, curve[at])
                if shown < 0.05:
                    assert curve[at] < 0.25, (kind, song, name, at, curve[at])
        assert (np.minimum(heard[0, 'low'], heard[1, 'low']) < 0.75).all() and (heard[0, 'low'][:3] > 0.6).all()
        assert heard[1, 'low'][-1] > 0.6 or kind == knobs.DROP          # (that comes all at once, at the very end)


def test_each_preset_does_what_it_says():
    swap, thin, opens, layers, drop = (tones(kind) for kind in (knobs.BLEND, knobs.FILTER, knobs.OPEN, knobs.LAYERS, knobs.DROP))
    assert swap[0, 'low'][40] > 0.9 and swap[0, 'low'][60] < 0.05 and swap[1, 'low'][60] > 0.9
    assert thin[0, 'low'][48] < 0.2 < 0.7 < thin[0, 'high'][48] and thin[0, 'mid'][75] < 0.35
    assert opens[1, 'low'][20] > 0.6 and opens[1, 'high'][20] < 0.1 and opens[1, 'high'][90] > 0.8 and opens[0, 'low'][20] < 0.05
    assert layers[1, 'high'][24] > 0.9 and layers[1, 'mid'][24] < 0.1 and layers[1, 'low'][60] < 0.05 and layers[0, 'low'][60] > 0.9
    assert drop[0, 'mid'][30] > 0.9 and all(drop[key][97] < 0.03 for key in drop), 'a beat of silence before the drop'


@pytest.mark.parametrize('kind', knobs.KINDS[1:])
def test_every_preset_in_the_stream(kind):
    """With two songs: nothing clicks, clips or gets stuck, and the next song goes on untouched."""
    a, b = pair(120.0, 124.0)
    mix = plan.make(a, b, result(120), result(124), kind)
    assert mix.kind == kind and mix.on_beat
    stream = mixer.MixStream(mixer.Song(1, a.path), mix.out_at - 1, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, b.path), mix)
    out = drain(stream, mix.seconds + 3)
    assert stream.now[0] == 2 and not stream.mixing and np.abs(out).max() <= 0.951
    usual = np.abs(np.diff(sounds.SONGS['one'], axis=0)).max() + np.abs(np.diff(sounds.SONGS['other'], axis=0)).max()
    assert np.abs(np.diff(out, axis=0)).max() < 1.3 * usual


def test_the_echo_repeats_the_last_beat_fainter_and_fainter():
    a, b = pair(120.0, 170.0)                                                   # speeds that cannot be matched
    sounds.SONGS['other'][:] = 0
    mix = plan.make(a, b, result(120), result(170, '3A'), knobs.ECHO, 8)
    assert mix.kind == knobs.ECHO and mix.beats == 8 and mix.tempo == 1 and mix.seconds == pytest.approx(8 * 60 / 85, rel=0.01)     # on every second beat of the next song
    stream = mixer.MixStream(mixer.Song(1, a.path), mix.out_at - 3, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, b.path), mix)
    out = drain(stream, 8)[:, 0]
    begin = int(3 * dsp.RATE)
    beat = int(60 / 85 * dsp.RATE)
    loud = [float(np.abs(out[begin + n * beat:begin + (n + 1) * beat]).max()) for n in range(8)]
    assert all(later < 0.8 * sooner for sooner, later in zip(loud, loud[1:])) and loud[0] > 0.02 and loud[7] < 0.1 * loud[0]


def echo_of(recent: np.ndarray, mix: plan.Mix) -> np.ndarray:
    """What the mixer repeats after this was heard."""
    stream = mixer.MixStream(mixer.Song(1, sounds.Path('x')), 0.0, dsp.RATE, decoder=sounds.Ready)
    stream._deck = SimpleNamespace(speed=1.0, stretch=SimpleNamespace(tempo=None), recent=lambda: recent)
    stream._begin(mix)
    return np.abs(stream._echo[:, 0])


def test_an_echo_repeats_a_beat_in_which_something_is_heard_and_is_silent_before_it_stops():
    noise = np.random.default_rng(1).normal(0, 0.2, (2 * dsp.RATE, 2)).astype(np.float32)
    noise[-dsp.RATE // 2:] *= 0.01                                              # the song holds its breath on its last beat
    for beats in (4, 8, 32):
        every = int(0.6 * dsp.RATE)
        made = echo_of(noise, plan.Mix(knobs.ECHO, 10.0, 0.0, beats * 0.6, on_beat=True, beats=beats, bar=2.0))
        loud = [float(np.sqrt(np.mean(made[n * every:(n + 1) * every] ** 2))) for n in range(beats)]
        assert len(made) == beats * every and loud[0] > 0.05 and loud[-1] < 0.1 * loud[0]
        assert all(later < sooner for sooner, later in zip(loud, loud[1:]))
        assert not made[dsp.RATE // 2 + 1:every].any()                          # a beat of this song, at the pace of the next one's


def test_an_echo_begins_before_the_beat_and_takes_nothing_from_the_end():
    a, b = pair(120.0, 122.0)
    near, cut = plan.make(a, b, result(120), result(122), knobs.ECHO), plan.make(a, b, result(120), result(122), knobs.CUT)
    assert near.tempo == pytest.approx(122 / 120, abs=0.002) or near.tempo == pytest.approx(120 / 122, abs=0.002)      # close enough to go along
    assert near.in_at == pytest.approx(max(0.0, b.begins - plan.CUT_EARLY_S), abs=0.01) and near.out_at == pytest.approx(cut.out_at, abs=0.02)
    a, b = pair(120.0, 130.0)
    far = plan.make(a, b, result(120), result(130), knobs.ECHO)
    assert far.tempo == 1 and far.seconds / far.beats == pytest.approx(60 / 130, rel=0.01)


def steady(name: str, hz: float, seconds: float = 40.0):
    """A song that is one tone: a click cannot hide in it."""
    wave = np.sin(2 * np.pi * hz * np.arange(int(seconds * dsp.RATE)) / dsp.RATE) * 0.4
    sounds.SONGS[name] = np.stack([wave, wave], axis=1).astype('<f4')
    return sounds.Path(name)


@pytest.mark.parametrize('kind', knobs.KINDS[1:-1])
def test_no_click_in_a_steady_tone_nor_with_next_in_the_middle(kind):
    mix = plan.Mix(kind, 10.013, 0.0, 8.0, on_beat=True, beats=16)
    for skip in (None, 1.3, 5.1):
        stream = mixer.MixStream(mixer.Song(1, steady('one', 220)), 9.0, dsp.RATE, decoder=sounds.Ready).start()
        stream.set_next(mixer.Song(2, steady('other', 330)), mix)
        made = [drain(stream, 1.0 + (skip or 0))]
        if skip:
            stream.skip()
        made.append(drain(stream, 12))
        step = np.abs(np.diff(np.concatenate(made)[:, 0]))
        assert step.max() < 0.09, (kind, skip, step.argmax() / dsp.RATE)       # (each tone's own steps: 0.025 and 0.038)
        assert stream.now[0] == 2
        if skip:                                                                # and the next song is there at once
            after = np.concatenate(made)[int((1.0 + skip + mixer.SKIP_S + 0.05) * dsp.RATE):][:dsp.RATE]
            assert np.abs(after).max() > 0.37


@pytest.mark.parametrize('early', (0.0, 0.25, 0.5, 0.75))
def test_the_drop_falls_on_a_beat_also_after_a_pickup(early):
    """A song with a word before its first beat."""
    one = sounds.hear(sounds.song('one', 120, bars=32, lead=0.3))
    path = sounds.song('other', 124, bars=32, lead=0.6 + early * 60 / 124, seed=2)
    start = int(0.6 * dsp.RATE)
    if early:
        sounds.SONGS['other'][start:start + int(0.05 * dsp.RATE)] = 0.2 * np.sin(np.arange(int(0.05 * dsp.RATE)) / 5)[:, None]
    mix = plan.make(one, sounds.hear(path), result(120), result(124), knobs.DROP)
    end = mix.in_at + mix.seconds * mix.tempo
    beats = (end - 0.6 - early * 60 / 124) / (60 / 124)
    assert abs(beats - round(beats)) < 0.08 and mix.on_beat


def test_a_drop_needs_bass_and_its_drum_is_whole():
    one, path = sounds.hear(sounds.song('one', 120, bars=32, lead=0.3)), sounds.song('other', 124, bars=32, lead=0.6, seed=2)
    other = sounds.hear(path)
    mix = plan.make(one, other, result(120), result(124), knobs.DROP)
    assert mix.kind == knobs.DROP
    stream = mixer.MixStream(mixer.Song(1, one.path, -200.0), mix.out_at - 0.5, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, path), mix)
    made = []
    while sum(map(len, made)) < (mix.seconds + 1) * dsp.RATE:
        made.append(np.frombuffer(stream.read(240 * 8), '<f4').reshape(-1, 2))
    sound, end = np.concatenate(made)[:, 0], 0.5 + mix.seconds
    def loud(begin, stop):
        return np.abs(sound[int((end + begin) * dsp.RATE):int((end + stop) * dsp.RATE)]).max()
    assert loud(-0.3, -0.06) < 1e-3 < loud(-0.03, -0.005)                       # silence, and the next song is there just before the beat
    thin = sounds.SONGS['other'][:, 0]                                          # the same song without anything low
    spectrum, hz = np.fft.rfft(thin), np.fft.rfftfreq(len(thin), 1 / dsp.RATE)
    sounds.SONGS['other'] = np.stack([np.fft.irfft(np.where(hz < 300, spectrum * 1e-4, spectrum), len(thin))] * 2, axis=1).astype('<f4')
    sounds.SONGS['other'][int(40 * dsp.RATE):] = np.stack([thin] * 2, axis=1)[int(40 * dsp.RATE):]         # (its bass comes late)
    other = sounds.hear(path)
    assert plan.look(one, other, result(120), result(124)).works[knobs.DROP] == plan.NO_BASS
    assert plan.make(one, other, result(120), result(124), knobs.DROP).kind != knobs.DROP


def test_mix_now_while_a_song_still_glides_to_its_own_speed():
    a, b = pair(120.0, 126.0)
    mix = plan.make(a, b, result(120), result(126), knobs.BLEND, 16, now=20.0, speed=1.08)
    stream = mixer.MixStream(mixer.Song(1, a.path), 19.0, dsp.RATE, decoder=sounds.Ready).start()
    stream._deck.stretch.tempo = lambda at: 1.02                                # by then it is slower than it was when the key was pressed
    stream.set_next(mixer.Song(2, b.path), mix)
    drain(stream, 12, until=lambda: stream.mixing)
    begin = stream._deck.at, stream._coming.at
    drain(stream, 6)
    assert stream.mixing
    beats = (stream._deck.at - begin[0]) * 2, (stream._coming.at - begin[1]) * 126 / 60
    assert beats[0] == pytest.approx(beats[1], abs=0.03)


# ----- its length -----

def test_the_app_chooses_the_length_and_a_person_can():
    a, b = pair(120.0, 124.0)
    songs = a, b, result(120), result(124)
    assert plan.make(*songs).beats == 32
    for beats in (4, 8, 16, 32):
        mix = plan.make(*songs, knobs.LAYERS, beats)
        assert mix.beats == beats and mix.seconds == pytest.approx(beats / 2, rel=0.01)
        assert mix.out_at + mix.seconds == pytest.approx(a.full_to, abs=2.2)
    assert plan.make(*songs, '', 16).beats == 16 and plan.make(*songs, '', 16).kind == plan.BLEND       # the preset is still the app's
    look = plan.look(*songs)
    assert look.most == 32 and plan.make(*songs, knobs.FILTER, 64).beats == 32          # of 63 s of the next song at most 40 %
    assert plan.make(*songs, knobs.CUT, 32).beats == 0
    loose = plan.make(*songs[:2], result(None, '', ''), result(124), knobs.FADE, 16)
    assert not loose.on_beat and loose.seconds == pytest.approx(16 * 60 / plan.SOME_BPM)


def test_what_cannot_work_is_not_offered():
    a, b = pair(120.0, 124.0)
    works = plan.look(a, b, result(120), result(124)).works
    assert set(works) == set(knobs.KINDS[1:]) and not any(works.values())
    far, _ = pair(150.0)
    look = plan.look(far, b, result(150), result(124))
    assert {kind for kind, why in look.works.items() if why == plan.TOO_FAR} == set(LONG_ONES) and (look.suggested, look.why) == (knobs.ECHO, 'speed')
    look = plan.look(a, b, result(None, '', ''), result(124))
    assert {kind for kind, why in look.works.items() if why == plan.NO_BEAT} == set(LONG_ONES) and look.suggested == knobs.ECHO
    assert plan.make(far, b, result(150), result(124), knobs.LAYERS).kind == knobs.FADE     # chosen before the BPM was put right


def test_what_is_suggested():
    a, b = pair(120.0, 124.0)

    def told(one=a, other=b, first=None, second=None):
        look = plan.look(one, other, first or result(120), second or result(124))
        assert look.works[look.suggested] == '' and look.why in texts.MIX_WHY
        songs = one, other, first or result(120), second or result(124)
        assert plan.make(*songs) == plan.make(*songs, look.suggested)            # v.9.0.1: Auto is the suggestion, with its length
        return look.suggested, look.why
    results = [SimpleNamespace(bpm=bpm, camelot='8A', key='A minor', energy=energy) for bpm, energy in ((120, 5.0), (124, 5.2), (124, 8.0), (124, 5.2))]
    results[3].camelot = '3A'
    assert told(first=results[0], second=results[1]) == (knobs.BLEND, 'bass')
    assert told(first=results[0], second=results[2]) == (knobs.DROP, 'energy')
    assert told(first=results[0], second=results[3]) == (knobs.ECHO, 'keys')
    soft = sounds.hear(sounds.song('soft', 124, bars=32, lead=0.6))
    sounds.SONGS['soft'][:int(9 * dsp.RATE)] *= 0.1                             # it starts softly
    soft = sounds.hear('soft')
    assert told(other=soft, first=results[0], second=results[1]) == (knobs.LAYERS, 'thin_start')


# ----- the card -----

@pytest.fixture
def page(qtbot, view, monkeypatch):    # noqa: F811
    """The page with made-up knowledge of every two songs."""
    view.window().resize(1300, 860)
    asked = []

    def study(one, other, how, answer):
        asked.append((one.path.stem, other.path.stem, how))
        works = dict.fromkeys(knobs.KINDS[1:], '')
        works[knobs.DROP] = plan.NO_BEAT
        mix = plan.Mix(how.kind or plan.FILTER, 100.0, 0.0, (how.beats or 32) / 2, on_beat=True, beats=how.beats or 32)
        answer(plan.Look(works, 32, 0.5, knobs.FILTER, 'quiet_end'), mix)
    monkeypatch.setattr(view.player, 'study', study)
    view.asked = asked
    return view


def click(widget, at):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)


def test_the_card_opens_from_the_list_and_choices_are_kept(qtbot, page):
    card, place = page.transition.card, page.transition
    assert not card.isVisibleTo(page)
    click(page.table.viewport(), page.table.how_place(1).center())
    assert card.isVisibleTo(page) and page.asked[-1] == ('b', 'c', How()) and 'c' in card.name.words
    assert card.words.text() == texts.MIX_AUTO.format(kind=texts.MIX_KINDS['filter'], why=texts.MIX_WHY['quiet_end'])
    click(card.tiles, card.tiles.place(knobs.KINDS.index(knobs.LAYERS)).center().toPoint())
    assert texts.MIX_SUGGESTED.format(kind=texts.MIX_KINDS['filter'], why=texts.MIX_WHY['quiet_end']) in card.words.text()
    assert page.set.how(*page.set.songs[1:3]) == How(knobs.LAYERS) and card.how.kind == knobs.LAYERS and page.asked[-1][2] == How(knobs.LAYERS)
    click(card.tiles, card.tiles.place(knobs.KINDS.index(knobs.DROP)).center().toPoint())       # does not work for these two
    assert card.how.kind == knobs.LAYERS
    length = card.length
    click(length, QPoint(round(length._x(8)), 25))
    qtbot.waitUntil(lambda: card.how.beats == 8, timeout=5000)
    assert page.set.how(*page.set.songs[1:3]) == How(knobs.LAYERS, 8) and length.words() == texts.MIX_BEATS.format(beats=8, time='0:04')
    click(length, QPoint(round(length._x(64)), 25))                             # there is no room for so much
    qtbot.waitUntil(lambda: card.how.beats == 32, timeout=5000)
    steps = len(page.set._undos)
    for press in (QTest.mouseClick, QTest.mouseDClick):                         # as a mouse does it
        press(length, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(length._x(16)), 25))
    assert len(page.set._undos) == steps + 1
    assert card.how == How(knobs.LAYERS, 0)
    card.auto_key.click()
    assert card.how == How() and not card.auto_key.isEnabled()
    page.undo()
    assert card.how == How(knobs.LAYERS, 0)
    click(page.table.viewport(), page.table.how_place(1).center())              # the same place again closes it
    assert not place.open and not card.isVisibleTo(page)


def test_from_small_to_wide_and_back(qtbot, page, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    card, place, table = page.transition.card, page.transition, page.table
    place.show(1)
    small = card.geometry()
    assert card.width() <= 432 and not table.gap_height and card.spread == 0
    card.size_key.click()
    qtbot.waitUntil(lambda: card.spread == 1 and not motion.running(place, 'morph'), timeout=5000)
    gap = table.gap_rect()
    assert logic.options()['mix_wide'] and table.gap_height > 200 and card.width() == gap.width() > small.width()
    corner = table.viewport().mapTo(page, gap.topLeft())
    assert card.pos() == corner and card.picture.isVisibleTo(card) and card.picture.height() > 60
    assert table.link(1).bottom() < gap.top() and table.card(table.topLevelItem(2)).top() >= gap.bottom()
    bar = table.verticalScrollBar()
    bar.setValue(bar.maximum())                                                 # it moves with the list …
    assert card.pos() == table.viewport().mapTo(page, table.gap_rect().topLeft())
    seen = QRect(card.pos() + card.mask().boundingRect().topLeft(), card.mask().boundingRect().size())
    assert table.viewport().rect().contains(QRect(table.viewport().mapFrom(page, seen.topLeft()), seen.size()))         # … and is cut off at its edges
    card.size_key.click()
    qtbot.waitUntil(lambda: card.spread == 0 and not motion.running(place, 'morph'), timeout=5000)
    assert card.geometry() == small and not table.gap_height and not logic.options()['mix_wide']


def test_the_way_between_the_sizes_is_smooth(qtbot, page, monkeypatch):
    """Every step of the change is between the two sizes, and no part jumps."""
    monkeypatch.setenv(motion.ENV, 'on')
    card, place = page.transition.card, page.transition
    place.show(1)
    seen = []
    real = card.set_spread
    card.set_spread = lambda *a: (real(*a), seen.append((card.spread, *card.tiles.place(8).getRect())))
    card.size_key.click()
    qtbot.waitUntil(lambda: card.spread == 1, timeout=5000)
    spreads = [one[0] for one in seen]
    assert spreads == sorted(spreads) and len(seen) >= 3
    first, last = mixtiles.tile(8, card.tiles.sizes[0], False), mixtiles.tile(8, card.tiles.sizes[1], True)
    for spread, x, y, _w, _h in seen:
        assert x == pytest.approx(first.x() + (last.x() - first.x()) * spread, abs=3) and y == pytest.approx(first.y() + (last.y() - first.y()) * spread, abs=3)


def test_without_animations_it_is_there_at_once(page, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'off')
    place = page.transition
    place.show(0)
    place.card.size_key.click()
    assert place.card.spread == 1 and page.table.gap_height
    place.close()
    assert not page.table.gap_height and place.card.isHidden()
    place.show(3)                                                               # wide from the start now
    assert place.card.spread == 1 and page.table.gap_number() == 3
    place.show(0)
    assert page.table.gap_number() == 0


def test_it_follows_a_change_of_the_set(page):
    place = page.transition
    place.show(1)
    page.move([page.set.songs[4].id], 2)                                        # another song follows b now
    assert place.card.other.path.stem == 'e' and page.asked[-1][:2] == ('b', 'e')
    page.set.take_out([page.set.songs[1].id])
    page.refresh()
    assert not place.open
    place.show(0)
    page.clear_list()
    assert not place.open


def test_keys_of_the_card(qtbot, page):
    card, place = page.transition.card, page.transition
    place.show(1)
    QTest.keyClick(card.tiles, Qt.Key.Key_Right)
    assert card.how.kind == knobs.BLEND
    for _ in range(4):
        QTest.keyClick(card.tiles, Qt.Key.Key_Right)                            # past Drop, which does not work here
    assert card.how.kind == knobs.ECHO
    QTest.keyClick(card.length, Qt.Key.Key_Left)
    assert card.how == How(knobs.ECHO, 16)
    QTest.keyClick(card, Qt.Key.Key_Escape)
    assert not place.open


def test_a_big_set_makes_room_quickly(qtbot, page):
    import time
    from tools.analyzer import setlist
    songs = [setlist.song(f's{n}', found(f's{n}', 120, '8A'), title=f'Song {n}') for n in range(300)]
    page.set.start(songs, list(range(300)))
    page.refresh()
    page.transition.wide = True
    began = time.process_time()
    for height in range(0, 300, 20):
        page.table.set_gap(page.set.songs[150].id, height)
    assert (time.process_time() - began) / 15 < 0.03                            # one picture of the animation


def test_undo_with_a_song_that_was_not_placed(qtbot, page, monkeypatch):
    from tools.analyzer import setlist
    page.set.know({page.set.songs[4].id: {}})
    lone = setlist.song('lone', logic.Result(sounds.Path('lone')), title='lone')
    page.set._become('add', page.set.songs, [lone])
    page.refresh()
    page.move([lone.id], 1)
    page.transition.wide = True
    page.transition.show(1)
    page.undo()
    qtbot.waitUntil(lambda: not page.transition.open and page.transition.card.isHidden(), timeout=5000)
    assert not page.table.gap_height


def test_the_keyboard_reaches_the_card_once_it_knows_the_songs(qtbot, page):
    place, waiting = page.transition, []
    study = page.player.study
    page.player.study = lambda *a: waiting.append(a)
    page.window().activateWindow()
    place.show(1)
    assert not place.card.tiles.isEnabled() and place.card.hasFocus()
    study(*waiting[0])
    assert place.card.tiles.hasFocus()


def test_only_a_few_big_pictures_are_kept(page):
    from PySide6.QtCore import QSize
    from tools.analyzer.live import mixpicture
    for width in range(400, 420):
        mixpicture.picture('blend', 32, 16.0, QSize(width, 60), 40, 3, '#888888', '#ffffff', 1.0)
    assert len(mixpicture._big) == mixpicture.KEPT_BIG and len(mixpicture._kept) <= mixpicture.KEPT


def test_anything_with_the_card_in_any_order(qtbot, page, tab, monkeypatch, capsys):    # noqa: F811
    """Also in the middle of its movements."""
    import random
    from tools.analyzer import ui
    monkeypatch.setenv(motion.ENV, 'on')
    dice, place, card, window = random.Random(11), page.transition, page.transition.card, page.window()

    def leave_and_return():
        tab.show_under('')
        qtbot.wait(5)
        tab.show_under(ui.SETS)
    def undo():
        if len(page.set._undos) > 1:                                            # (the first step is the set itself)
            page.undo()
    does = (lambda: place.show(dice.randrange(5)), lambda: place.show(dice.randrange(5)), lambda: card.size_key.click(), lambda: card.size_key.click(), place.close,
            lambda: window.resize(dice.randrange(900, 1700), dice.randrange(560, 1000)), undo, lambda: page.move([dice.choice(page.set.songs).id], dice.randrange(5)),
            lambda: page.table.verticalScrollBar().setValue(dice.randrange(400)), leave_and_return, page.order_again,
            lambda: card.how_chosen.emit(dice.choice(page.set.songs).id, How(dice.choice(knobs.KINDS), dice.choice((0, *knobs.LENGTHS)))),
            lambda: (page.table.go_to([dice.choice(page.set.songs).id]), page.take_out()) if len(page.set) > 3 else undo())
    for _ in range(160):
        dice.choice(does)()
        qtbot.wait(dice.choice((0, 0, 0, 10, 60, 200)))
    qtbot.waitUntil(lambda: not page.busy and not motion.running(place, 'gap') and not motion.running(place, 'morph'), timeout=10000)
    qtbot.wait(20)
    said = capsys.readouterr().err
    assert 'Traceback' not in said, said[-3000:]
    assert place.open == card.isVisibleTo(page)
    if place.open and place.wide:
        assert page.table.gap_height and card.pos() == page.table.viewport().mapTo(page, page.table.gap_rect().topLeft())
    else:
        assert not page.table.gap_height
    place.close()
    qtbot.waitUntil(lambda: card.isHidden() and not page.table.gap_height, timeout=5000)


def test_the_key_in_the_player_fades_under_the_mouse(qtbot, monkeypatch):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QEnterEvent
    from tools.analyzer.live.mixkey import MixKey
    monkeypatch.setenv(motion.ENV, 'on')
    key = MixKey()
    qtbot.addWidget(key)
    key.resize(260, 40)
    key.show_mix(How(knobs.FILTER, 32), plan.Mix(knobs.FILTER, 1.0, 0.0, 16.0, on_beat=True, beats=32))
    key.show()
    assert texts.MIX_KINDS['filter'] in key.accessibleName()
    seen, real = [], motion.tween
    monkeypatch.setattr(motion, 'tween', lambda owner, name, start, end, step, **more: real(owner, name, start, end, lambda value: (seen.append(value), step(value)), **more))
    key.enterEvent(QEnterEvent(*[QPointF(5, 5)] * 3))
    qtbot.waitUntil(lambda: key._hover == 1.0, timeout=3000)
    assert seen == sorted(seen) and any(0 < value < 1 for value in seen)
