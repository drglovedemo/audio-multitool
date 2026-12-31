"""Where somebody sings or raps (``live/voice.py``), with made-up sounds only: a loop, and a voice of vowels and syllables over it. How right it is on
real songs was measured apart; these say that the module works, and that it tells the plainest cases apart."""
import numpy as np
import pytest

from tools.analyzer import dsp
from tools.analyzer.live import voice

RATE = dsp.RATE
BEAT_S = 60 / 150


def loop(seconds: float) -> np.ndarray:
    """Kick, snare, hi-hats and a bass note, the same in every bar; hats and chord wide in the stereo picture."""
    rng = np.random.default_rng(1)
    count, bar = int(seconds * RATE), int(4 * BEAT_S * RATE)
    time = np.arange(bar) / RATE
    left = 0.15 * np.sin(2 * np.pi * 55 * time)
    right = left.copy()
    for beat in range(4):
        near = np.maximum(time - beat * BEAT_S, 0)
        on = time >= beat * BEAT_S
        hit = 0.6 * np.sin(2 * np.pi * 60 * near) * np.exp(-near * 18) if beat % 2 == 0 else 0.3 * rng.standard_normal(bar) * np.exp(-near * 25)
        left, right = left + on * hit, right + on * hit
        hats = 0.08 * rng.standard_normal((2, bar)) * np.exp(-(near % (BEAT_S / 2)) * 60) * on
        left, right = left + hats[0], right + hats[1]
    times = count // bar + 1
    return np.stack([np.tile(left, times)[:count], np.tile(right, times)[:count]], axis=1).astype(np.float32)


def sung(seconds: float) -> np.ndarray:
    """A harmonic voice in the middle: its pitch slides, its vowels change, and it speaks about five syllables a second."""
    rng = np.random.default_rng(2)
    time = np.arange(int(seconds * RATE)) / RATE
    marks = np.arange(0, seconds + 1, 0.2)
    pitch = np.interp(time, marks, rng.uniform(110, 190, len(marks)))
    vowels = np.array([(730, 1090, 2440), (270, 2290, 3010), (570, 840, 2410), (530, 1840, 2480)])[rng.integers(0, 4, len(marks))]
    formants = [np.interp(time, marks, vowels[:, number]) for number in range(3)]
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    sound = np.zeros(len(time))
    for number in range(1, 25):
        weight = sum(np.exp(-((number * pitch - formant) / 130) ** 2 / 2) * gain for formant, gain in zip(formants, (1, 0.6, 0.35)))
        sound += (weight + 0.05) * np.sin(number * phase)
    sound *= np.abs(np.sin(np.pi * time / 0.2)) ** 0.7
    return np.repeat((0.25 * sound / np.sqrt(np.mean(sound ** 2)))[:, None], 2, axis=1).astype(np.float32)


@pytest.fixture(scope='module')
def half_sung():
    """40 s of the loop, with a voice from 12 to 28 s."""
    sound = loop(40)
    sound[12 * RATE:28 * RATE] += sung(16)
    return voice.read(sound)


def test_one_answer_every_step_between_0_and_1(half_sung):
    assert len(half_sung) == 400 and half_sung.dtype == np.float32
    assert half_sung.min() >= 0 and half_sung.max() <= 1


def test_the_voice_is_found_where_it_is(half_sung):
    inside = voice.share(half_sung, 13, 27)
    outside = (voice.share(half_sung, 0, 11) + voice.share(half_sung, 29, 40)) / 2
    assert inside > 0.75
    assert outside < 0.25


def test_a_loop_alone_has_no_voice():
    assert voice.read(loop(30)).mean() < 0.25


def test_mono_works_as_one_row_and_as_one_column():
    sound = loop(12)[:, 0]
    row, column = voice.read(sound), voice.read(sound[:, None])
    assert len(row) == 120 and np.array_equal(row, column)


def test_silence_has_no_voice_and_a_silent_stretch_neither():
    assert not voice.read(np.zeros((5 * RATE, 2), np.float32)).any()
    sound = loop(20)
    sound[8 * RATE:12 * RATE] = 0
    assert not voice.read(sound)[82:118].any()


@pytest.mark.parametrize('seconds, steps', [(0, 0), (0.05, 0), (0.1, 1), (1, 10), (3.2, 32), (3.4, 34)])
def test_songs_too_short_to_repeat(seconds, steps):
    found = voice.read(loop(seconds) if seconds else np.zeros((0, 2), np.float32))
    assert len(found) == steps and np.isfinite(found).all()


def test_a_constant_offset_and_the_loudness_change_nothing():
    sound = loop(12)
    assert np.allclose(voice.read(sound), voice.read(sound * 0.1 + 0.05), atol=0.05)


def test_a_long_mix_is_compared_in_pieces(monkeypatch):
    monkeypatch.setattr(voice, 'BLOCK', 100)
    assert len(voice.read(loop(25))) == 250


def test_share_counts_what_is_outside_as_no_voice():
    line = np.ones(20, np.float32)
    assert voice.share(line, 0, 2) == 1.0
    assert voice.share(line, 1, 3) == 0.5
    assert voice.share(line, -1, 1) == 0.5
    assert voice.share(line, 5, 6) == 0.0


def test_gaps_are_the_pauses_long_enough_to_count():
    line = np.ones(50, np.float32)
    line[:5] = line[20:22] = line[30:34] = 0
    assert voice.gaps(line) == [pytest.approx((0, 0.5)), pytest.approx((3.0, 3.4))]
    assert voice.gaps(np.zeros(10)) == [pytest.approx((0, 1.0))]
    assert voice.gaps(np.zeros(0)) == []
