"""The Player's look-ahead limiter (tools/player/limiter.py): nothing above the ceiling, nothing lost, clean bass, and the
same result however the sound is cut."""
from __future__ import annotations

import numpy as np
import pytest

from tools.player.limiter import CEILING, Limiter

RATE = 48000


def limit(sound, rate=RATE, sizes=(480,), **options):
    """All of it, in chunks of these sizes in turn."""
    one, out, pos, i = Limiter(rate, sound.shape[1], **options), [], 0, 0
    while pos < len(sound):
        out.append(one.process(sound[pos:pos + sizes[i % len(sizes)]]))
        pos, i = pos + sizes[i % len(sizes)], i + 1
    return np.concatenate(out + [one.flush()])


def tone(freq, seconds, amp):
    wave = amp * np.sin(2 * np.pi * freq * np.arange(int(seconds * RATE)) / RATE)
    return np.repeat(wave[:, None], 2, axis=1)


@pytest.mark.parametrize('rate', (8000, 44100, 48000, 96000))
def test_nothing_comes_out_above_the_ceiling_and_nothing_is_lost(rate):
    rng = np.random.default_rng(rate)
    for _ in range(12):
        frames = int(rng.integers(1, 30000))
        sound = rng.standard_normal((frames, 2)) * rng.uniform(0.1, 6) * (rng.random((frames, 1)) < rng.uniform(0.001, 1))
        out = limit(sound, rate)
        assert out.shape == sound.shape and np.abs(out).max(initial=0) <= CEILING + 1e-9
        np.testing.assert_allclose(limit(sound, rate, (1, 31, 32, 33, 700)), out, atol=1e-12)


def test_sound_under_the_ceiling_passes_untouched():
    sound = tone(440, 0.3, CEILING - 0.001)
    np.testing.assert_array_equal(limit(sound), sound)


@pytest.mark.parametrize('freq', (31, 62, 250, 1000))
def test_a_loud_tone_is_turned_down_not_bent(freq):
    """Clipping a sine 6 dB too loud distorts it by 23 %; here less than 0.3 %, deep bass included."""
    out = limit(tone(freq, 3, 2.0))[RATE:, 0]
    spectrum = np.abs(np.fft.rfft(out * np.blackman(len(out))))
    at = freq * 2
    own = np.sum(spectrum[at - 8:at + 9] ** 2)
    assert np.sqrt((np.sum(spectrum ** 2) - own) / own) < 0.003


def test_both_channels_are_turned_down_alike():
    sound = tone(440, 0.5, 2.0)
    sound[:, 1] *= 0.25
    out = limit(sound)
    np.testing.assert_allclose(out[:, 1], out[:, 0] * 0.25, atol=1e-12)


def test_after_a_single_peak_the_level_comes_back():
    sound = tone(440, 1.5, 0.5)
    sound[24000:24010] = 3.0
    out = limit(sound)
    assert np.abs(out[24000:24010]).max() <= CEILING + 1e-9
    np.testing.assert_array_equal(out[:23000], sound[:23000])
    np.testing.assert_allclose(out[-9600:], sound[-9600:], rtol=0.02)


def test_joining_loud_sound_that_already_plays_makes_no_step():
    sound = tone(200, 0.5, 1.5)
    out = limit(sound, fresh=False)
    assert np.abs(np.diff(out[:, 0])).max() <= np.abs(np.diff(sound[:, 0])).max() * 1.05
    assert np.abs(out[2400:]).max() <= CEILING + 1e-9


def test_a_sample_that_is_no_number_does_not_stop_the_rest():
    sound = tone(440, 0.5, 1.5)
    sound[5000, 0] = np.nan
    assert np.isfinite(limit(sound)[5001:]).all()
