"""The small trained network in ``live/voice.py``: that it is still the one that was measured, and that it behaves on sound it never learned from. How right it is
on real songs cannot be tested here: the songs it learned from and was measured on are not part of the project."""
from __future__ import annotations

import base64
import hashlib
from dataclasses import replace

import numpy as np
import pytest

from tools.analyzer import dsp
from tools.analyzer.live import chain, choose, voice
from tools.analyzer.tests.conftest import drums
from tools.analyzer.tests.test_choose import result, sketch
from tools.analyzer.tests.test_voice import loop, sung

RATE = dsp.RATE
WEIGHTS = 'e9368a5938236e28d61cbe7371c8a9b3bfc063bac0d2367816c2b65d00c71719'
SHOWN = 'SPREADS SURE LEAN STEP_S FRAMES SIZE BANDS FINE LOW HIGH LOUD FLOOR NOTHING SILENT AROUND APART ALIKE BLOCK'.split()     # what else its answers hang on


def noise(count: int, seed: int = 1) -> np.ndarray:
    """-1..1, the same on every computer and with every numpy (whole numbers only)."""
    x = np.arange(count, dtype=np.uint64) + np.uint64(seed * 1_000_003)
    for factor in (0xff51afd7ed558ccd, 0xc4ceb9fe1a85ec53):
        x = (x ^ (x >> np.uint64(33))) * np.uint64(factor)
    return ((x >> np.uint64(40)).astype(np.float64) / 2 ** 23 - 1).astype(np.float32)


def both(sound) -> np.ndarray:
    return np.repeat(np.asarray(sound, np.float32)[:, None], 2, axis=1)


def times(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def lead(seconds: float) -> np.ndarray:
    """One bright melody instrument with a vibrato, in the middle."""
    time = times(seconds)
    return both(sum(0.15 / k * np.sin(k * (2 * np.pi * 440 * time + 4 * np.sin(2 * np.pi * 5.5 * time))) for k in range(1, 9)) * np.abs(np.sin(np.pi * time * 1.3)))


def plucks(seconds: float) -> np.ndarray:
    """A guitar that is picked: a new note every quarter of a second, sharp and then fading, its high parts first."""
    time, scale = times(seconds), np.array([196.0, 246.9, 293.7, 392.0, 329.6, 246.9])
    near = time % 0.25
    pitch = scale[(time // 0.25).astype(int) % len(scale)]
    return both(sum(0.2 / k * np.sin(2 * np.pi * pitch * k * near) * np.exp(-near * (4 + 3 * k)) for k in range(1, 9)))


def pads(seconds: float) -> np.ndarray:
    """A wide synthesizer that holds its chords for four seconds."""
    time, chords = times(seconds), np.array([(220, 261.6, 329.6), (174.6, 220, 261.6), (196, 246.9, 293.7)])
    notes = chords[(time // 4).astype(int) % 3]
    return np.stack([sum(0.06 / k * np.sin(2 * np.pi * np.cumsum(notes[:, n] * k * apart) / RATE) for n in range(3) for k in range(1, 6)) for apart in (0.998, 1.002)],
                    axis=1).astype(np.float32)


def swells(seconds: float) -> np.ndarray:
    """Like strings of an orchestra: many players a little apart, louder and softer over six seconds."""
    time = times(seconds)
    sides = [sum(0.02 / k * np.sin(2 * np.pi * note * k * (1 + 0.002 * player) * time + player * k) for note in (146.8, 220, 293.7, 440) for player in range(-2, 3)
                 for k in range(1, 7)) for player_side in (0, 1)]
    return (np.stack(sides, axis=1) * (0.1 + np.sin(np.pi * time / 6) ** 2)[:, None]).astype(np.float32)


def bursts(seconds: float) -> np.ndarray:
    """Noise that comes as often as syllables do, each time in another colour, without a tone in it: a whisper, or a shaker."""
    time = times(seconds)
    sound = noise(len(time)) * np.abs(np.sin(np.pi * time / 0.2)) ** 2
    return both(0.3 * np.where((time // 0.2).astype(int) % 2, sound, np.convolve(sound, np.ones(6) / 3, mode='same')))


def pinned_sound() -> np.ndarray:
    """16 s: a beat of noise and a bass; from 5 to 11 s the melody over it."""
    time = times(16)
    beat = 0.3 * noise(len(time)) * np.exp(-(time % 0.4) * 30) + 0.2 * np.sin(2 * np.pi * 55 * time)
    sound = both(beat)
    sound[:, 1] += 0.03 * noise(len(time), 2)
    sound[5 * RATE:11 * RATE] += lead(6)
    return sound


# ----- it is the same one -----

def test_the_numbers_are_the_measured_ones():
    """Changed on purpose? Then measure it again on real songs, raise ``chain.VERSION``, and write down here and in the docs what was measured."""
    digest, count = hashlib.sha256(), 0
    for shape, scale, text in voice.NUMBERS:
        numbers = base64.b64decode(text)
        assert len(numbers) == np.prod(shape)
        digest.update(repr((shape, scale)).encode() + numbers)
        count += len(numbers)
    digest.update(repr([getattr(voice, name) for name in SHOWN]).encode())
    assert count == 3137 and digest.hexdigest() == WEIGHTS


def test_the_network_says_what_it_said():
    """The network alone, with made-up input: every number of it takes part."""
    seen = noise(60 * 102).reshape(60, 102) * 1.5
    assert voice._network(seen)[::6] == pytest.approx(np.array((1.938, 0.205, 3.710, 1.778, 1.542, 0.835, 0.374, 2.189, 2.748, 3.063)), abs=0.01)


def test_a_sound_gets_the_answers_it_got():
    """All of it, from the sound on: also what the network is shown may not change unnoticed. (One answer a second, each the mean of ten.)"""
    assert voice.read(pinned_sound()).reshape(-1, 10).mean(axis=1) == pytest.approx(np.array((0.108, 0.073, 0.065, 0.056, 0.102, 0.913, 0.941, 0.946, 0.957, 0.953, 0.905, 0.090, 0.060, 0.070, 0.067, 0.120)), abs=0.015)


# ----- other music than it learned from: sane, not right -----

def sane(found: np.ndarray, seconds: float) -> np.ndarray:
    assert len(found) == int(seconds / voice.STEP_S + 1e-6) and found.dtype == np.float32
    assert np.isfinite(found).all() and (not len(found) or 0 <= found.min() and found.max() <= 1)
    return found


@pytest.mark.parametrize('sound', (
    pytest.param(both(0.3 * np.sin(2 * np.pi * 440 * times(20))), id='one tone'),
    pytest.param(both(sum(0.1 / k * np.sin(2 * np.pi * f * k * times(20)) for f in (220, 277.2, 329.6) for k in (1, 2, 3, 4))), id='a chord that is held'),
    pytest.param(np.stack([noise(20 * RATE), noise(20 * RATE, 2)], axis=1) * 0.3, id='noise'),
    pytest.param(both(noise(20 * RATE) * 0.3), id='noise in the middle'),
    pytest.param(both(drums(120, 20, 'rock', 1)[:20 * RATE]), id='drums alone'),
    pytest.param(both(drums(124, 20, 'house', 1)[:20 * RATE]), id='four on the floor'),
    pytest.param(plucks(20), id='a picked guitar')))
def test_what_no_voice_is_in_is_not_taken_for_one(sound):
    """Hardly anywhere as sure as ``chain.VOICE``, from where on somebody is taken to sing: a tenth of a second here and there (four on the floor: one, 0.78)."""
    found = sane(voice.read(sound), 20)
    assert (found >= chain.VOICE).mean() <= 0.01 and found.mean() < 0.4


@pytest.mark.parametrize('sound', (pytest.param(lead, id='a melody in the middle'), pytest.param(swells, id='strings that swell'), pytest.param(bursts, id='noise as fast as syllables')))
def test_what_fools_it(sound):
    """Known limits, written down so that nobody relies on it there: such parts are kept apart as if they were voices. Fails when it got better: then move the sound
    to the test above, and say so in the docs."""
    assert sane(voice.read(sound(20)), 20).mean() > 0.5


BEDS = {'loop': lambda: loop(40), 'house': lambda: both(drums(124, 40, 'house', 1)[:40 * RATE]), 'rock': lambda: both(drums(120, 40, 'rock', 1)[:40 * RATE]),
        'pads': lambda: pads(40), 'plucks': lambda: plucks(40)}


def test_its_answers_are_still_likelihoods():
    """A made-up voice, as loud as what plays, comes and goes every 5 s over five kinds of music. No proof of how right it is on songs (that was measured once, with songs
    that are not here), but where the meaning of its numbers drifts, it shows: ``chain`` and ``choose`` take them for likelihoods.

        answer      moments     of them with a voice
        0 … 0.2         804          0%
        0.2 … 0.8        89          15%
        0.8 … 1         867          100%
    """
    step = np.arange(400)
    there, clear = (step // 50) % 2 == 1, (step % 50 >= 3) & (step % 50 <= 46)          # (not the moments where it comes or goes)
    answers = []
    for bed in BEDS.values():
        sound, line = bed(), sung(40)
        line *= np.sqrt(np.mean(sound ** 2) / np.mean(line ** 2)) * np.repeat(there, int(RATE * voice.STEP_S))[:, None]
        answers.append(sane(voice.read(sound + line), 40)[clear])
    found, truth = np.concatenate(answers), np.tile(there[clear], len(BEDS))
    assert truth[found > 0.8].mean() > 0.95 and truth[found < 0.2].mean() < 0.05
    assert ((found > 0.8) | (found < 0.2)).mean() > 0.85                         # it does make up its mind


def test_silence_mono_and_one_side_only():
    assert not sane(voice.read(np.zeros((20 * RATE, 2), np.float32)), 20).any()
    line = sung(20)
    assert sane(voice.read(line[:, 0]), 20).mean() > 0.5
    left = line.copy()
    left[:, 1] = 0
    sane(voice.read(left), 20)


@pytest.mark.parametrize('seconds', (0, 0.01, 0.1, 0.35, 3.1, 3.3))
def test_very_short(seconds):
    sane(voice.read(sung(1 + seconds)[:int(seconds * RATE)]), seconds)


def test_very_long(monkeypatch):
    """Longer than what is compared at once, with a rest that is too short to repeat: it is cut into even pieces, and the voice stays where it is."""
    monkeypatch.setattr(voice, 'BLOCK', 300)
    sound = loop(90.5)
    sound[40 * RATE:60 * RATE] += sung(20)
    found = sane(voice.read(sound), 90.5)
    assert voice.share(found, 42, 58) > 0.7 and voice.share(found, 0, 38) < 0.25 and voice.share(found, 62, 90) < 0.25


@pytest.mark.parametrize('said', ('nobody', 'always', 'nonsense'))
def test_a_wrong_answer_only_costs_points(said):
    """Whatever it says, there is a transition, at a bar where a phrase begins and with its usual lengths: a wrong answer makes a worse choice, nothing else."""
    one, other = sketch(sung=((0, 40),)), sketch(sung=((8, 64),))
    answer = {'nobody': np.zeros_like, 'always': np.ones_like, 'nonsense': lambda line: (noise(len(line)) + 1) / 2}[said]
    wrong = choose.tries(*(replace(song, voice=answer(song.voice)) for song in (one, other)), result(), result())
    right = choose.tries(one, other, result(), result())
    assert {each.kind for each in wrong} == {each.kind for each in right}
    best = choose.best(wrong)
    assert np.isfinite(best.points) and best.leave % 4 == 0 and best.leave >= 0.6 * 64 - 1 and best.enter <= 0.3 * 64 + 1
