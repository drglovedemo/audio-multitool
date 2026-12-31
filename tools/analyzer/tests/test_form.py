"""How a whole song is built (live/form.py), on made-up songs whose bars, phrases and parts are known."""
from __future__ import annotations

import functools
import json
from dataclasses import replace

import numpy as np
import pytest

from tools.analyzer import dsp
from tools.analyzer.live import form
from tools.analyzer.tests import patterns

ALL, CALM, TRAP = 'kshm', 'm', patterns.Style((0, 7, 10), (8,), patterns.SIXTEENTHS, bass=(0, 10), seed=5)
BOOM_BAP = patterns.Style((0, 7, 10), (4, 12), seed=3)
LOUD = {'k': 1.0, 's': 0.5, 'h': 0.2, 'm': 0.15}
WITHIN = 0.015                      # s: so exact the bar lines have to be
PARTS = ((8, 'mh'), (16, ALL), (8, CALM), (16, ALL), (8, CALM))


@functools.lru_cache(maxsize=4)
def _layers(style: str, bpm: float, bars: int) -> dict:
    """Kick with bass, snare, hi-hat and music, each by itself."""
    song = {'trap': TRAP, 'boom bap': BOOM_BAP}.get(style) or patterns.random_style(*style.split(':')[:1], int(style.split(':')[1]))
    silent = replace(song, kick=(), bass=(), snare_level=0.0, hat_level=0.0, music=0.0, noise=0.0)
    alone = {'k': {'kick': song.kick, 'bass': song.bass}, 's': {'snare_level': 1.0}, 'h': {'hat_level': 1.0}, 'm': {'music': 1.0}}
    return {name: patterns.song(replace(silent, **one), bpm, bars * 240 / bpm) for name, one in alone.items()}


def made(parts=PARTS, bpm=140.0, *, style='trap', before=0.0, pickup=0) -> tuple[np.ndarray, float]:
    """(a song of these parts (bars, what plays), where its first bar begins). ``before``: s of a voice in front of it; ``pickup``: beats of music."""
    layers, bar = _layers(style, bpm, sum(bars for bars, _ in parts)), 240 / bpm
    out, at = np.zeros(len(layers['k']), np.float32), 0
    for bars, playing in parts:
        piece = slice(int(at * bar * dsp.RATE), int((at + bars) * bar * dsp.RATE))
        for name in playing:
            out[piece] += LOUD[name] * layers[name][piece]
        at += bars
    voice = 0.1 * np.sin(2 * np.pi * 300 * np.arange(int(before * dsp.RATE)) / dsp.RATE)
    front = np.concatenate([voice, LOUD['m'] * layers['m'][:int(pickup * bar / 4 * dsp.RATE)]])
    noise = np.random.default_rng(1).normal(0, 0.002, len(front) + len(out))
    return (np.concatenate([front, out]) + noise).astype(np.float32), len(front) / dsp.RATE


def off(found: form.Form, one: float, bpm: float) -> float:
    """s: how far the worst bar line is from a real one."""
    bar = 240 / bpm
    return float(np.abs((found.at(np.arange(found.bars)) - one + bar / 2) % bar - bar / 2).max())


def phrase_off(found: form.Form, one: float, begins: int) -> int:
    """Bars from the phrase that was found to the real one."""
    return round((found.at(found.phrase) - one) / found.bar - begins) % 8


def test_a_whole_song():
    song, one = made()
    found = form.read(song, 140.0)
    assert found.grid_sure and found.one_sure and found.phrase_sure and off(found, one, 140.0) < WITHIN
    assert phrase_off(found, one, 0) == 0
    skipped = round((found.first - one) / found.bar)                    # a first bar line a hair before 0 s is left out
    assert [(kind, start + skipped * (start > 0), stop + skipped) for start, stop, kind in found.parts] == [
        ('intro', 0, 8), ('full', 8, 24), ('calm', 24, 32), ('full', 32, 48), ('outro', 48, 56)]
    assert {bar + skipped for bar, _ in found.marks[:4]} == {8, 24, 32, 48}
    assert all(first >= second for (_, first), (_, second) in zip(found.marks, found.marks[1:]))
    assert found.drums[26 - skipped] < 0.2 < 0.7 < found.drums[12 - skipped]
    assert found.levels.shape == (found.bars, 5) and found.levels[26 - skipped, 0] < -15


@pytest.mark.parametrize('bpm, style', [(62.35, 'boom bap'), (93.41, 'boom bap'), (128.0, 'trap'), (151.27, 'trap'), (179.6, 'trap')])
def test_the_bar_lines_hold_at_any_speed(bpm, style):
    song, one = made(((4, 'mh'), (12, ALL), (4, CALM), (10, ALL)), bpm, style=style)
    found = form.read(song, round(bpm))                                 # BPM & Key may be a little off
    assert found.grid_sure and off(found, one, bpm) < WITHIN


@pytest.mark.parametrize('given', [140.0 * 2 / 3, 140.0 * 5 / 4])
def test_a_wrong_bpm_is_put_right(given):
    song, one = made()
    found = form.read(song, given)
    assert found.bpm == pytest.approx(140.0, abs=0.01) and off(found, one, 140.0) < WITHIN


def test_half_the_speed_stays_half():
    assert form.read(made()[0], 70.0).bpm == pytest.approx(70.0, abs=0.01)


@pytest.mark.parametrize('before, pickup, intro', [(0.37, 0, 4), (1.9, 1, 3), (0.0, 3, 5)])
def test_a_voice_a_pickup_and_an_odd_intro_before_the_first_phrase(before, pickup, intro):
    song, one = made(((intro, 'mh'), (16, ALL), (8, CALM), (16, ALL), (8, 'mh')), before=before, pickup=pickup)
    found = form.read(song, 140.0)
    assert found.grid_sure and off(found, one, 140.0) < WITHIN
    assert phrase_off(found, one, intro) == 0


def test_a_song_that_gets_faster_is_not_sure():
    song, _ = made()
    middle = len(song) // 2
    faster = np.interp(np.arange(0, len(song) - middle - 1, 1.01), np.arange(len(song) - middle), song[middle:])
    found = form.read(np.concatenate([song[:middle], faster.astype(np.float32)]), 140.0)
    assert not found.grid_sure and not found.one_sure and not found.phrase_sure


def test_a_song_with_a_beat_cut_out_is_not_sure():
    song, _ = made()
    beat = 60 / 140
    found = form.read(np.concatenate([song[:int(80 * beat * dsp.RATE)], song[int(81 * beat * dsp.RATE):]]), 140.0)
    assert not found.grid_sure


def test_two_beats_cut_out_leave_only_the_beats_sure():
    song, one = made()
    beat = 60 / 140
    found = form.read(np.concatenate([song[:int(80 * beat * dsp.RATE)], song[int(82 * beat * dsp.RATE):]]), 140.0)
    assert found.grid_sure and not found.one_sure and not found.phrase_sure
    assert min(off(found, one, 140.0), off(found, one + 2 * beat, 140.0)) < WITHIN      # right before it or after it


def test_a_loop_has_no_sure_phrase():
    assert not form.read(made(((40, ALL),), before=0.8)[0], 140.0).phrase_sure


def test_nothing_to_read():
    song, _ = made()
    assert form.read(song, None) is None
    assert form.read(song[:10 * dsp.RATE], 140.0) is None
    assert form.read(np.zeros(60 * dsp.RATE, np.float32), 140.0) is None
    noise = np.random.default_rng(1).normal(0, 0.1, 60 * dsp.RATE)
    assert not form.read(noise, 140.0).grid_sure


def test_it_can_be_stored():
    found = form.read(made()[0], 140.0)
    text = json.dumps(found.to_dict())
    again = form.Form.from_dict(json.loads(text))
    assert len(text) < 5000
    assert again.to_dict() == found.to_dict() and again.at(20) == found.at(20)
    assert (again.grid_sure, again.one_sure, again.phrase_sure) == (True, True, True)
    assert again.full.dtype == bool and again.parts == found.parts and again.marks == found.marks


def test_sure_ones_are_right():
    """Dice-rolled drums and parts. (Of 200 others 185 were sure of the grid and 142 of the phrase; 98 and 99 % of these were right.)"""
    kinds, sure = ('hip-hop', 'rock', 'house and techno', 'drum & bass'), 0
    for number in range(6):
        rng = np.random.default_rng(number)
        style = f'{kinds[number % 4]}:{number + 60}'
        bpm = float(patterns.random_style(kinds[number % 4], number + 60).bpms[0])
        intro = int(rng.integers(2, 9))
        parts = [(intro, 'm'), *((8, ('kshm', 'shm', 'm', 'ksm')[rng.integers(4)]) for _ in range(4))]
        song, one = made(tuple(parts), bpm, style=style, before=float(rng.uniform(0, 1)), pickup=int(rng.integers(0, 4)))
        found = form.read(song, bpm)
        if found.grid_sure:
            sure += 1
            assert off(found, one, bpm) < 0.03, style                   # (swung and uneven playing: the beat itself is not that exact)
        assert not found.phrase_sure or phrase_off(found, one, intro) == 0, style
    assert sure >= 4
