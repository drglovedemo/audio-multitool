"""The Player's equalizer maths (tools/player/eq.py): exact band gains, no clicks, no clipping, chunk size
never changes the sound, any sample rate, mono and stereo, fast enough to run live."""
from __future__ import annotations

import time

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from tools.player import eq

RATES = (44100, 48000)


def sine(freq, seconds, rate, channels=2, amp=0.25):
    t = np.arange(int(seconds * rate)) / rate
    wave = amp * np.sin(2 * np.pi * freq * t)
    return np.repeat(wave[:, None], channels, axis=1).astype(np.float32)


def noise(seconds, rate, channels=2, amp=0.1, seed=0):
    return (np.random.default_rng(seed).standard_normal((int(seconds * rate), channels)) * amp).astype(np.float32)


def gain_db(out, inp, skip):
    """Level of ``out`` compared with ``inp`` in dB, ignoring the first ``skip`` frames (filters settling)."""
    rms = lambda a: np.sqrt(np.mean(np.asarray(a[skip:], dtype=np.float64) ** 2))
    return 20 * np.log10(rms(out) / rms(inp))


def one_band(index, gain):
    gains = [0.0] * len(eq.BANDS)
    gains[index] = gain
    return gains


def far_from(freq):
    """A frequency four octaves away, still in the audible range."""
    return freq * 16 if freq * 16 < 20000 else freq / 16


# --- flat ---

@pytest.mark.parametrize('rate', RATES)
@pytest.mark.parametrize('channels', (1, 2))
def test_flat_in_is_flat_out(rate, channels):
    x = noise(1.0, rate, channels)
    x = x[:, 0] if channels == 1 else x
    y = eq.Equalizer(rate, channels).process(x)
    assert y.dtype == np.float32 and y.shape == x.shape
    np.testing.assert_array_equal(y, x)


def test_a_band_at_zero_costs_nothing():
    e = eq.Equalizer(48000)
    e.process(noise(0.5, 48000))
    assert e.bands_in_use() == []
    e.set_gain(1, 6)
    e.process(noise(0.5, 48000))
    assert e.bands_in_use() == [1]
    e.set_gain(1, 0)
    e.process(noise(0.5, 48000))          # the change, then its filter memory dies away
    e.process(noise(0.5, 48000, seed=1))
    assert e.bands_in_use() == []


# --- each band does what its slider says ---

@pytest.mark.parametrize('rate', RATES)
@pytest.mark.parametrize('gain', (12.0, 6.0, -6.0, -12.0))
@pytest.mark.parametrize('index', range(len(eq.BANDS)))
def test_band_changes_its_frequency_by_its_setting(rate, gain, index):
    """A sine at the band's frequency changes by the setting (±0.2 dB) and one four octaves away does not.
    A boost also lowers everything by the automatic preamp (here: minus the boost), so it is measured
    against that."""
    freq, gains = eq.BANDS[index], one_band(index, gain)
    preamp = -max(gain, 0.0)
    assert eq.Equalizer(rate, 2, gains).preamp == pytest.approx(preamp, abs=0.05)
    x = sine(freq, 2.0, rate)
    assert gain_db(eq.Equalizer(rate, 2, gains).process(x), x, rate) == pytest.approx(gain + preamp, abs=0.2)
    x = sine(far_from(freq), 2.0, rate)
    assert gain_db(eq.Equalizer(rate, 2, gains).process(x), x, rate) == pytest.approx(preamp, abs=0.2)


@pytest.mark.parametrize('rate', RATES)
def test_mono_and_stereo_give_the_same_sound(rate):
    gains = eq.PRESETS['Loudness']
    x = noise(1.0, rate, 1)[:, 0]
    mono = eq.Equalizer(rate, 1, gains).process(x)
    stereo = eq.Equalizer(rate, 2, gains).process(np.stack([x, x], axis=1))
    assert mono.shape == x.shape
    np.testing.assert_allclose(stereo[:, 0], mono, atol=1e-7)
    np.testing.assert_allclose(stereo[:, 1], mono, atol=1e-7)


def test_left_and_right_are_kept_apart():
    """Each channel has its own filter memory: sound only on the left leaves the right silent."""
    x = noise(0.5, 48000)
    x[:, 1] = 0
    y = eq.Equalizer(48000, 2, eq.PRESETS['Bass boost']).process(x)
    assert np.all(y[:, 1] == 0) and np.abs(y[:, 0]).max() > 0


# --- chunk size never changes the sound ---

@pytest.mark.parametrize('rate', RATES)
@pytest.mark.parametrize('channels', (1, 2))
def test_chunked_is_the_same_as_whole(rate, channels):
    """Many odd-sized chunks give the same result as one call, also across a slider change."""
    x = noise(1.0, rate, channels, amp=0.2)
    x = x[:, 0] if channels == 1 else x
    change_at = rate // 3
    whole = eq.Equalizer(rate, channels, eq.PRESETS['Vocal'])
    a = whole.process(x[:change_at])
    whole.set_gains(eq.PRESETS['Bass boost'])
    expected = np.concatenate([a, whole.process(x[change_at:])])

    def in_chunks(e, part, sizes):
        out, pos, i = [], 0, 0
        while pos < len(part):
            out.append(e.process(part[pos:pos + sizes[i % len(sizes)]]))
            pos, i = pos + sizes[i % len(sizes)], i + 1
        return out

    chunked = eq.Equalizer(rate, channels, eq.PRESETS['Vocal'])
    parts = in_chunks(chunked, x[:change_at], (37, 1, 400, 129))
    chunked.set_gains(eq.PRESETS['Bass boost'])
    parts += in_chunks(chunked, x[change_at:], (101, 7, 2048, 3))
    np.testing.assert_allclose(np.concatenate(parts), expected, atol=1e-6)


def test_an_empty_chunk_is_fine():
    assert eq.Equalizer(48000).process(np.zeros((0, 2), np.float32)).shape == (0, 2)


# --- no click when a slider moves ---

HIGH_PASS = butter(8, 5000, 'highpass', fs=48000, output='sos')


def click_db(ramp_seconds, index, before, after, rate=48000):
    """Plays a sine at the band's frequency, moves the band's slider at the wave's peak (the worst moment),
    and returns how loud the burst of high sound around that moment is, in dB compared with the sine.
    A click is a burst of high sound; a smooth change makes almost none (the sine itself is far below
    the 5 kHz high-pass)."""
    freq, amp = eq.BANDS[index], 0.25
    x = sine(freq, 1.0, rate, amp=amp)
    e = eq.Equalizer(rate, 2, one_band(index, before), ramp_seconds=ramp_seconds)
    e.process(x[:rate // 4])                                   # let the filter settle first
    at = rate // 2 + round(rate / (4 * freq))
    a = e.process(x[rate // 4:at])
    e.set_gains(one_band(index, after))
    y = np.concatenate([a, e.process(x[at:])])[:, 0].astype(np.float64)
    burst = np.abs(sosfiltfilt(HIGH_PASS, y))
    moment = at - rate // 4
    return 20 * np.log10(burst[moment - 200:moment + 4000].max() / amp)


@pytest.mark.parametrize('index', (0, 1, 3, 5))          # 31, 62, 250 Hz and 1 kHz
@pytest.mark.parametrize('before, after', ((0, 12), (0, -12), (12, -12), (-12, 12)))
def test_moving_a_slider_does_not_click(index, before, after):
    """Measured on a Mac: 51-86 dB below the sound when the change is spread out; the same change made
    at once gives a burst from 52 dB below to 3 dB above it. The limit leaves room for other computers."""
    assert click_db(eq.RAMP_SECONDS, index, before, after) < -45


def test_the_click_measure_does_hear_a_click():
    """Proof that the measure above works: the same change applied at once does click."""
    assert click_db(0, 1, 12, -12) > -10
    assert click_db(0, 5, 0, 12) > -20


def test_a_change_reaches_its_new_value():
    e = eq.Equalizer(48000)
    e.process(noise(0.1, 48000))
    e.set_gain(5, -6)
    assert e.gains[5] == -6
    x = sine(1000, 1.0, 48000)
    assert gain_db(e.process(x), x, 24000) == pytest.approx(-6, abs=0.2)


def test_a_new_change_during_a_change_carries_on_smoothly():
    """Dragging a slider sends many changes, each before the last one finished: still no jump."""
    rate, index = 48000, 1
    x = sine(eq.BANDS[index], 1.0, rate)
    e, parts = eq.Equalizer(rate), []
    for step, pos in enumerate(range(0, rate, 256)):
        if step < 60:
            e.set_gain(index, -12 + step * 0.4)
        parts.append(e.process(x[pos:pos + 256]))
    y = np.concatenate(parts)[:, 0].astype(np.float64)
    assert 20 * np.log10(np.abs(sosfiltfilt(HIGH_PASS, y)).max() / 0.25) < -45


def test_gains_are_kept_within_the_range():
    e = eq.Equalizer(48000, 2, [20, -30, 0, 0, 0, 0, 0, 0, 0, 0])
    assert e.gains[:2] == (12.0, -12.0)
    with pytest.raises(ValueError):
        e.set_gains([1, 2, 3])


# --- no clipping ---

@pytest.mark.parametrize('rate', RATES)
@pytest.mark.parametrize('freq', (31, 45, 62, 90, 125, 700, 1000, 3000, 8000, 16000))
def test_every_band_at_plus_12_keeps_a_full_scale_sine_under_0_dbfs(rate, freq):
    x = sine(freq, 1.0, rate, amp=1.0)
    y = eq.Equalizer(rate, 2, [12] * 10).process(x)
    assert np.abs(y).max() < 1.0


def test_preamp_matches_the_highest_point_of_the_curve():
    """With every band at +12 the bands overlap and the curve goes higher than 12 dB: the preamp covers
    all of it, so even before the limiter nothing goes over full scale."""
    rate, gains = 48000, [12] * 10
    curve = eq.response_db(gains, rate, np.geomspace(20, 20000, 2000))
    pre = eq.preamp_db(gains, rate)
    assert pre < -12
    assert curve.max() + pre <= 0.05
    assert eq.preamp_db(eq.PRESETS['Bass cut'], rate) == 0


def test_bass_boost_on_a_loud_song_does_not_clip():
    """+12 dB at 62 Hz on loud music that already touches full scale (like a loud MP3)."""
    rate = 48000
    t = np.arange(rate * 2) / rate
    loud = 0.6 * np.sin(2 * np.pi * 62 * t) + 0.5 * np.sin(2 * np.pi * 1500 * t)
    loud = np.repeat((loud / np.abs(loud).max() * 1.05)[:, None], 2, axis=1).astype(np.float32)
    y = eq.Equalizer(rate, 2, one_band(1, 12)).process(loud)
    assert np.abs(y).max() < 1.0


def test_limiter_works_with_a_flat_eq_and_leaves_normal_sound_alone():
    x = sine(440, 0.5, 48000, amp=1.2)                       # decodes above full scale
    y = eq.Equalizer(48000).process(x)
    assert np.abs(y).max() <= eq.CEILING < 1.0
    quiet = np.abs(x) <= eq.KNEE
    np.testing.assert_array_equal(y[quiet], x[quiet])
    assert np.all(np.sign(y) == np.sign(x))                  # bent, never folded over


def test_limiter_is_smooth():
    """The bend joins the straight part without a corner, and louder never comes out quieter."""
    ramp = np.linspace(0, 3, 30001)
    out = eq.soft_limit(ramp.copy())
    assert np.all(np.diff(out) >= 0)
    slope = np.diff(out) / np.diff(ramp)
    assert np.abs(np.diff(slope)).max() < 1e-2


# --- sample rates ---

@pytest.mark.parametrize('rate, off', ((22050, [9]), (32000, [9]), (16000, [8, 9]), (44100, []), (96000, [])))
def test_bands_above_half_the_sample_rate_are_switched_off(rate, off):
    assert [i for i, ok in enumerate(eq.usable(rate)) if not ok] == off
    e = eq.Equalizer(rate, 2, [6] * 10)
    assert e.gains == (6.0,) * 10                            # the setting is kept, just not computed
    e.process(noise(0.1, rate))
    assert not set(off) & set(e.bands_in_use())
    assert np.all(np.isfinite(e.process(noise(0.2, rate))))


def test_coefficients_depend_on_the_sample_rate():
    """The same band set at 44.1 and 48 kHz hits its frequency exactly at both (covered above); the filter
    numbers themselves differ."""
    assert not np.allclose(eq.peaking([1000], [6], 44100), eq.peaking([1000], [6], 48000))


# --- presets ---

def test_presets_are_valid():
    assert list(eq.PRESETS) == ['Flat', 'Bass boost', 'Bass cut', 'Vocal', 'Treble boost', 'Loudness']
    for name, gains in eq.PRESETS.items():
        assert len(gains) == len(eq.BANDS), name
        assert all(-eq.MAX_GAIN <= g <= eq.MAX_GAIN for g in gains), name
    assert set(eq.PRESETS['Flat']) == {0}


# --- fast enough to run live ---

def test_one_second_of_sound_takes_a_small_fraction_of_a_second():
    """Measured on a Mac: about 1 ms for one second of 48 kHz stereo with every band on. The limit is
    generous so a slow test computer does not fail it."""
    rate = 48000
    e = eq.Equalizer(rate, 2, [6, -3, 4, 2, -5, 1, 3, -2, 6, 4])
    x = noise(1.0, rate)
    e.process(x)
    began = time.perf_counter()
    for k in range(5):
        e.set_gains([k - 2] * 10)                             # includes the cost of spreading out a change
        e.process(x)
    assert (time.perf_counter() - began) / 5 < 0.1


# --- idle: when the Player may skip the equalizer (EQ off) ---

@pytest.mark.parametrize('rate', RATES)
def test_idle_is_true_only_when_nothing_is_changing_and_no_band_is_computed(rate):
    e = eq.Equalizer(rate, 2)
    assert e.idle                                              # flat from the start
    e.set_gains(one_band(4, -9))
    assert not e.idle                                          # a change is being spread out
    e.process(noise(0.2, rate))
    assert not e.idle                                          # the change is over but the band is working
    e.set_gains([0.0] * 10)
    assert not e.idle                                          # the way back to flat is a change too
    for _ in range(40):                                        # then the band leaves once its memory is quiet
        e.process(noise(0.25, rate))
        if e.idle:
            break
    assert e.idle and e.bands_in_use() == []                   # settled: the sound now only meets the limiter


def test_the_presets_still_come_from_the_plain_data_module():
    from tools.player import eq_presets
    assert eq.BANDS is eq_presets.BANDS and eq.PRESETS is eq_presets.PRESETS and eq.MAX_GAIN == 12.0
    assert eq_presets.preset_for(eq.PRESETS['Vocal']) == 'Vocal'
    assert eq_presets.preset_for([0] * 9 + [1]) == 'Custom'
