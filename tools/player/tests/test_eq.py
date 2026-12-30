"""The Player's equalizer maths (tools/player/eq.py): exact band gains, no clicks, no clipping, chunk size
never changes the sound, any sample rate, mono and stereo, fast enough to run live."""
from __future__ import annotations

import time

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from tools.player import eq, limiter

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


def through(e, x):
    """The whole sound, with the last ms the limiter keeps back."""
    out = e.process(x)
    return np.concatenate([out, e.flush().reshape(-1, *out.shape[1:])])


def one_band(index, gain):
    gains = [0.0] * len(eq.BANDS)
    gains[index] = gain
    return gains


NUDGE = one_band(9, 0.1)        # hardly a change, but a boost: the limiter works (since v.8.10.0 not with a flat EQ)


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
    """A sine at the band's frequency changes by the setting (±0.2 dB) and one four octaves away does not: with room to
    spare (volume 10 % here) a boost is heard in full, and the rest of the song keeps its level (v.8.24.0)."""
    freq, gains = eq.BANDS[index], one_band(index, gain)
    for limited in (True, False):
        e = eq.Equalizer(rate, 2, gains, volume=0.1, limiter=limited)
        assert e.preamp == pytest.approx(0, abs=0.15)
    x = sine(freq, 2.0, rate)
    assert gain_db(through(eq.Equalizer(rate, 2, gains, volume=0.1), x), x, rate) == pytest.approx(gain - 20, abs=0.2)
    x = sine(far_from(freq), 2.0, rate)
    assert gain_db(through(eq.Equalizer(rate, 2, gains, volume=0.1), x), x, rate) == pytest.approx(-20, abs=0.2)


@pytest.mark.parametrize('rate', RATES)
def test_mono_and_stereo_give_the_same_sound(rate):
    gains = eq.PRESETS['Loudness']
    x = noise(1.0, rate, 1)[:, 0]
    mono = through(eq.Equalizer(rate, 1, gains), x)
    stereo = through(eq.Equalizer(rate, 2, gains), np.stack([x, x], axis=1))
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
    y = through(eq.Equalizer(rate, 2, [12] * 10), x)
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
    y = through(eq.Equalizer(rate, 2, one_band(1, 12)), loud)
    assert np.abs(y).max() < 1.0


def test_limiter_works_while_a_band_boosts_and_leaves_normal_sound_alone():
    x = sine(440, 0.5, 48000, amp=1.2)                       # decodes above full scale
    y = through(eq.Equalizer(48000, 2, NUDGE), x)
    assert y.shape == x.shape and np.abs(y).max() <= limiter.CEILING + 1e-6 < 1.0
    x = sine(440, 0.5, 48000, amp=0.9)                       # a normal song: the limiter does not touch it
    plain = through(eq.Equalizer(48000, 2, NUDGE, limiter=False), x)
    whole = 10 ** (0.1 / 20)                                 # without the limiter the 0.1 dB is taken off the song
    np.testing.assert_allclose(through(eq.Equalizer(48000, 2, NUDGE), x), plain * whole, atol=1e-3)


def test_a_flat_eq_leaves_even_the_loudest_sound_bit_for_bit():
    """v.8.10.0: the limiter bent every peak above -1 dBFS although nothing was boosted."""
    x = noise(1.0, 48000, amp=0.5)
    assert np.abs(x).max() > 1.2
    e = eq.Equalizer(48000)
    np.testing.assert_array_equal(e.process(x), x)
    assert e.limiter and e.passes_through
    e.set_gains(one_band(4, 6))                              # a boost: protected
    assert not e.passes_through
    e.process(x)
    assert np.abs(e.process(x)).max() <= limiter.CEILING + 1e-6
    e.set_gains([0.0] * 10)                                  # and back: untouched again once the filter is quiet
    for _ in range(100):
        e.process(np.zeros((4800, 2)))
        if e.passes_through:
            break
    np.testing.assert_array_equal(e.process(x), x)


def test_only_cuts_need_no_limiter_and_are_not_mistaken_for_flat():
    e = eq.Equalizer(48000, 2, one_band(4, -6))
    assert e.preamp == 0 and not e.passes_through and not e.idle
    x = noise(0.5, 48000)
    np.testing.assert_array_equal(e.process(x), eq.Equalizer(48000, 2, one_band(4, -6), limiter=False).process(x))


# --- volume and boost share the room (v.8.24.0) ---

def test_volume_and_cut_together_never_leave_the_room_and_always_rise():
    """At any volume the peak of the curve ends at full scale at most (plus what the limiter may take), and turning the
    volume up never makes the song quieter; the slider's top half still does something."""
    volumes = np.linspace(0.01, 1, 200)
    for boost in (0.5, 3, 4, 7, 12, 18.4):
        for limited in (True, False):
            whole = np.array([20 * np.log10(v) + eq.level_db(boost, v, limited) for v in volumes])
            assert whole.max() <= -boost + (eq.SQUEEZE if limited else 0) + 1e-9 or whole.max() <= 0 and boost <= eq.SQUEEZE
            assert np.all(np.diff(whole) > 0), (boost, limited)
    assert eq.level_db(12, 0.08) > -0.05                     # quiet listening: nothing is taken off
    assert eq.level_db(0, 1.0) == 0 and eq.level_db(12, 0.0) == 0


def test_a_bass_boost_at_a_low_volume_makes_the_bass_louder_and_leaves_the_rest():
    """What was wrong before v.8.24.0: three bass sliders at +12 left the bass where it was and cut the rest by 17 dB."""
    gains = [12, 12, 12] + [0] * 7
    for freq, change in ((62, 17), (3000, 0)):
        x = sine(freq, 1.0, 48000, amp=0.9)
        plain = through(eq.Equalizer(48000, 2, volume=0.1), x)
        assert gain_db(through(eq.Equalizer(48000, 2, gains, volume=0.1), x), plain, 12000) == pytest.approx(change, abs=0.5)


def test_at_full_volume_a_boost_costs_less_than_it_did():
    assert eq.Equalizer(48000, 2, one_band(1, 12)).preamp == pytest.approx(-9, abs=0.1)                     # was -12
    assert eq.Equalizer(48000, 2, one_band(1, 12), limiter=False).preamp == pytest.approx(-12, abs=0.1)
    assert eq.Equalizer(48000, 2, one_band(1, 2)).preamp == 0                          # small boosts cost nothing


def test_flat_at_any_volume_is_the_sound_times_the_volume():
    x = noise(0.5, 48000, amp=0.5)
    np.testing.assert_array_equal(eq.Equalizer(48000, volume=0.25).process(x), x * np.float32(0.25))
    assert not eq.Equalizer(48000, volume=0.0).process(x).any()


@pytest.mark.parametrize('before, after', ((0.1, 1.0), (1.0, 0.1), (0.5, 0.0), (0.0, 0.5)))
@pytest.mark.parametrize('gain', (0, 12))
def test_changing_the_volume_does_not_click(before, after, gain):
    make = lambda: eq.Equalizer(48000, 2, one_band(3, gain), volume=before)
    assert change_db(make, lambda e: e.set_volume(after), 250) < -45
    e = make()
    e.process(noise(0.1, 48000))
    e.set_volume(after)
    e.process(noise(0.1, 48000))
    assert e.volume == after and e._level == pytest.approx(after * 10 ** (e.preamp / 20))


def test_loud_music_never_passes_full_scale_whatever_is_moved():
    """Volume, bands and limiter all changing while loud music plays, in chunks as the Player sends them."""
    rng = np.random.default_rng(5)
    e = eq.Equalizer(48000, 2, one_band(1, 12), volume=0.5)
    loudest = 0.0
    for k in range(400):
        if k % 7 == 0:
            e.set_volume(rng.uniform(0, 1))
        if k % 11 == 0:
            e.set_gains(rng.integers(1, 13, 10))
        loudest = max(loudest, float(np.abs(e.process(np.clip(noise(0.01, 48000, amp=0.6, seed=k), -1, 1))).max(initial=0)))
    assert 0.5 < loudest <= limiter.CEILING + 1e-6


# --- damaged files and silence ---

@pytest.mark.parametrize('bad', (np.nan, np.inf, -np.inf))
def test_a_sample_that_is_no_number_does_not_silence_the_rest_of_the_song(bad):
    x = noise(0.5, 48000)
    damaged = x.copy()
    damaged[5000, 0] = bad
    clean = x.copy()
    clean[5000, 0] = 0.0
    e, reference = (eq.Equalizer(48000, 2, one_band(4, 6)) for _ in range(2))
    y = np.concatenate([e.process(damaged[i:i + 480]) for i in range(0, len(x), 480)])
    assert np.isfinite(y).all()
    np.testing.assert_array_equal(y, np.concatenate([reference.process(clean[i:i + 480])
                                                     for i in range(0, len(x), 480)]))


def test_long_silence_leaves_the_filters_empty():
    """Their memory faded towards numbers so small that the processor needs 8x longer for them."""
    e = eq.Equalizer(48000, 2, [6.0] * len(eq.BANDS))
    e.process(noise(0.2, 48000))
    smallest = []
    for _ in range(400):
        e.process(np.zeros((4800, 2), dtype=np.float32))
        left = np.abs(e._memory[e._memory != 0])
        smallest.append(left.min() if left.size else 1.0)
    assert min(smallest) >= eq.TINY and not e._memory.any()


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
    began = time.thread_time()
    for k in range(5):
        e.set_gains([k - 2] * 10)                             # includes the cost of spreading out a change
        e.process(x)
    assert (time.thread_time() - began) / 5 < 0.1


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


# --- V5.0: 3 to 20 bands at typed frequencies, and a limiter that can be switched off ---

STANDARD = list(eq.BANDS)


def with_band(freq, gain, base=STANDARD):
    """The bands plus one at ``freq`` (sorted) and gains with only that band set."""
    freqs = sorted(set(base) | {freq})
    return freqs, [gain if f == freq else 0 for f in freqs]


def change_db(make, change, freq, amp=0.25, rate=48000):
    """Like ``click_db``, for any change: plays a sine at ``freq``, makes the change at the wave's peak and returns
    how loud the burst of high sound around that moment is, in dB compared with the sine."""
    x = sine(freq, 1.0, rate, amp=amp)
    e = make()
    e.process(x[:rate // 4])
    at = rate // 2 + round(rate / (4 * freq))
    a = e.process(x[rate // 4:at])
    change(e)
    y = np.concatenate([a, e.process(x[at:])])[:, 0].astype(np.float64)
    burst = np.abs(sosfiltfilt(HIGH_PASS, y))
    moment = at - rate // 4
    return 20 * np.log10(burst[moment - 200:moment + 4000].max() / amp)


@pytest.mark.parametrize('freq', (45, 1500, 7000))
@pytest.mark.parametrize('gain', (12, -12))
def test_a_band_at_a_typed_frequency_moves_it_by_its_setting(freq, gain):
    """Compared with a sine four octaves away, so the automatic preamp (which lowers both alike) does not count."""
    freqs, gains = with_band(freq, gain)
    here, far = sine(freq, 1.0, 48000), sine(far_from(freq), 1.0, 48000)
    moved = gain_db(eq.Equalizer(48000, 2, gains, freqs=freqs).process(here), here, 12000)
    other = gain_db(eq.Equalizer(48000, 2, gains, freqs=freqs).process(far), far, 12000)
    assert moved - other == pytest.approx(gain, abs=0.3)


@pytest.mark.parametrize('count', (3, 20))
def test_three_to_twenty_bands_work_and_flat_stays_bit_exact(count):
    freqs = [int(f) for f in np.geomspace(25, 18000, count).round()]
    x = noise(0.5, 48000)
    e = eq.Equalizer(48000, 2, [0] * count, freqs=freqs)
    np.testing.assert_array_equal(e.process(x), x)
    e.set_gains([6 if i % 2 else -6 for i in range(count)])
    y = e.process(noise(0.5, 48000, seed=1))
    assert np.all(np.isfinite(y)) and e.freqs == tuple(float(f) for f in freqs) and len(e.gains) == count


def test_twenty_bands_all_at_plus_12_keep_a_full_scale_sine_under_0_dbfs():
    freqs = [int(f) for f in np.geomspace(25, 18000, 20).round()]
    for freq in (60, 900, 5000):
        x = sine(freq, 0.5, 48000, amp=1.0)
        assert np.abs(eq.Equalizer(48000, 2, [12] * 20, freqs=freqs).process(x)).max() < 1.0
    curve = eq.response_db([12] * 20, 48000, np.geomspace(20, 20000, 3000), freqs)
    assert curve.max() + eq.preamp_db([12] * 20, 48000, freqs) <= 0.05      # the preamp follows the typed bands


@pytest.mark.parametrize('kind', ('add', 'remove', 'retune', 'retune_low'))
def test_adding_removing_and_retuning_a_band_while_playing_does_not_click(kind):
    """Measured on a Mac: 62-93 dB below the sound (the slider changes above measure 51-86)."""
    cases = {
        'add': (lambda: eq.Equalizer(48000), lambda e: e.set_bands(*with_band(1500, 12)), 1500),
        'remove': (lambda: eq.Equalizer(48000, 2, with_band(1500, 12)[1], freqs=with_band(1500, 12)[0]),
                   lambda e: e.set_bands(STANDARD, [0] * 10), 1500),
        'retune': (lambda: eq.Equalizer(48000, 2, one_band(5, 12)),
                   lambda e: e.set_bands([1500 if f == 1000 else f for f in STANDARD], one_band(5, 12)), 1000),
        'retune_low': (lambda: eq.Equalizer(48000, 2, one_band(1, -12)),
                       lambda e: e.set_bands([70 if f == 62 else f for f in STANDARD], one_band(1, -12)), 62),
    }
    make, change, freq = cases[kind]
    assert change_db(make, change, freq) < -45


def test_the_band_click_measure_does_hear_a_band_added_at_once():
    assert change_db(lambda: eq.Equalizer(48000, ramp_seconds=0), lambda e: e.set_bands(*with_band(1500, 12)),
                     1500) > -20


def test_a_removed_band_leaves_once_quiet_and_a_retuned_one_keeps_its_place_in_the_list():
    freqs, gains = with_band(1500, 9)
    e = eq.Equalizer(48000, 2, gains, freqs=freqs)
    e.process(noise(0.2, 48000))
    e.set_bands(STANDARD, [0] * 10)
    assert e.freqs == tuple(float(f) for f in STANDARD) and e.gains == (0.0,) * 10
    for _ in range(40):
        e.process(noise(0.25, 48000))
        if e.idle:
            break
    assert e.idle and len(e._freqs) == 10                     # the 1.5 kHz slot is gone once its sound died away
    e.set_bands([31, 62, 125, 250, 500, 1200, 2000, 4000, 8000, 16000], one_band(5, 4))
    assert e.gains[5] == 4.0 and e.freqs[5] == 1200.0


def test_the_band_list_must_match_its_gains_and_be_all_different():
    e = eq.Equalizer(48000)
    with pytest.raises(ValueError):
        e.set_bands([100, 100, 200], [0, 0, 0])
    with pytest.raises(ValueError):
        e.set_bands([100, 200, 300], [0, 0])


def test_with_the_limiter_off_samples_above_full_scale_pass_unchanged():
    x = sine(440, 0.5, 48000, amp=1.3)
    e = eq.Equalizer(48000, limiter=False)
    np.testing.assert_array_equal(e.process(x), x)            # flat, no limiter: an exact copy, peaks above 1.0
    assert np.abs(x).max() > 1.0
    on = through(eq.Equalizer(48000, 2, NUDGE), x)
    assert np.abs(on).max() <= limiter.CEILING + 1e-6                     # on, with a boost: kept under
    boosted = eq.Equalizer(48000, 2, one_band(4, 6), limiter=False)
    assert boosted.preamp < 0                                  # the automatic preamp still works with it off


def limiter_click_db(ramp_seconds, freq, amp, start_on):
    """Switches the limiter at a loud sine's peak; returns (burst at that moment, the loudest steady high sound before
    or after it) in dB compared with the sine. A smooth switch makes no more high sound than the limiter itself does."""
    rate = 48000
    x = sine(freq, 1.0, rate, amp=amp)
    e = eq.Equalizer(rate, 2, NUDGE, limiter=start_on, ramp_seconds=ramp_seconds)
    e.process(x[:12000])
    at = 24000 + round(rate / (4 * freq))
    a = e.process(x[12000:at])
    e.set_limiter(not start_on)
    y = np.concatenate([a, e.process(x[at:])])[:, 0].astype(np.float64)
    burst = np.abs(sosfiltfilt(HIGH_PASS, y))
    moment = at - 12000
    steady = max(burst[2000:moment - 3000].max(), burst[moment + 6000:-2000].max())
    return 20 * np.log10(burst[moment - 300:moment + 4000].max() / amp), 20 * np.log10(steady / amp)


@pytest.mark.parametrize('freq, amp', ((200, 1.2), (440, 1.05), (1000, 1.2)))
@pytest.mark.parametrize('start_on', (True, False))
def test_switching_the_limiter_while_loud_sound_plays_does_not_click(freq, amp, start_on):
    """The limiter eases in and out by itself (``limiter.py``)."""
    burst, _ = limiter_click_db(eq.RAMP_SECONDS, freq, amp, start_on)
    assert burst < -45


def test_the_limiter_blend_does_not_depend_on_the_chunk_size():
    x = sine(300, 0.3, 48000, amp=1.2)
    whole, parts = eq.Equalizer(48000, 2, NUDGE), eq.Equalizer(48000, 2, NUDGE)
    whole.process(x[:4800])
    parts.process(x[:4800])
    whole.set_limiter(False)
    parts.set_limiter(False)
    a = through(whole, x[4800:])
    b = np.concatenate([parts.process(x[i:i + 333]) for i in range(4800, len(x), 333)] + [parts.flush()])
    np.testing.assert_allclose(a, b, atol=1e-6)
    assert not whole.limiter


def test_twenty_bands_cost_a_small_fraction_of_the_time():
    """Measured on a Mac: about 3.4 ms per second of 48 kHz stereo with 20 bands on while the gains keep changing
    (10 bands: about 2.7 ms). The limit is generous so a slow test computer does not fail it."""
    rate, freqs = 48000, [int(f) for f in np.geomspace(25, 18000, 20).round()]
    e = eq.Equalizer(rate, 2, [6 if i % 2 else -4 for i in range(20)], freqs=freqs)
    x = noise(1.0, rate)
    e.process(x)
    began = time.thread_time()
    for k in range(5):
        e.set_gains([(k + i) % 7 - 3 for i in range(20)])
        e.process(x)
    assert (time.thread_time() - began) / 5 < 0.1               # its own work, not the waiting for its turn


def test_passes_through_needs_the_limiter_fully_out():
    e = eq.Equalizer(48000, 2, NUDGE)
    e.process(noise(0.1, 48000))
    e.set_gains([0.0] * 10)
    assert not e.passes_through                                # the band and the limiter are being blended out
    for _ in range(40):
        e.process(noise(0.25, 48000))
        if e.idle:
            break
    assert e.passes_through and e.held == 0


# ----- V8.6.1: scipy only when a band is in use -----
def test_a_flat_equalizer_does_not_load_scipy():
    """Importing scipy.signal takes 1.0-1.4 s on Windows; a flat EQ (the limiter only) needs numpy alone."""
    import subprocess
    import sys
    code = ('import sys, numpy as np\nfrom tools.player import eq\n'
            'e = eq.Equalizer(48000, 2)\ne.process(np.full((4800, 2), 1.2))\n'
            'assert "scipy.signal" not in sys.modules and not eq.filters_ready()\n'
            'e.set_gain(4, 6.0)\ne.process(np.zeros((4800, 2)))\n'
            'assert "scipy.signal" in sys.modules and eq.filters_ready()\nprint("ok")')
    from pathlib import Path
    root = Path(eq.__file__).resolve().parents[2]
    result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=120, cwd=root,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert result.stdout.strip() == 'ok', result.stderr


def test_removed_bands_still_leave_a_flat_equalizer():
    """The flat shortcut in _drop_settled must not keep the slots of bands no longer asked for."""
    e = eq.Equalizer(48000, 2)
    e.set_bands(eq.BANDS[:4], [0.0] * 4)
    e.process(np.zeros((4800, 2)))
    assert e.freqs == tuple(float(f) for f in eq.BANDS[:4]) and len(e._freqs) == 4 and e.idle


@pytest.mark.parametrize('gain', (0, 12))
def test_one_damaged_sample_does_not_hush_the_song(gain):
    """A damaged file can hold a sample a billion times too loud: the limiter would turn the song down for seconds."""
    x = sine(440, 1.0, 48000, amp=0.5)
    damaged = x.copy()
    damaged[4800] = 1e30
    clean = through(eq.Equalizer(48000, 2, one_band(1, gain)), x)
    out = through(eq.Equalizer(48000, 2, one_band(1, gain)), damaged)
    assert np.isfinite(out).all() and abs(gain_db(out, clean, 36000)) < 1
