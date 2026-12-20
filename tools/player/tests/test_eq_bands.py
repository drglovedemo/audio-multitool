"""V5.0: typed band frequencies, presets on other bands, a free frequency for a new band, and the remembered bands
(including settings from before V5.0, which had only ten gains). Plain data: no sound, no window."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from core import settings
from tools.player import eq_presets as presets, logic

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize('text, hz', [('62', 62), ('62 Hz', 62), ('62hz', 62), ('1.5k', 1500), ('1500', 1500),
                                      ('1.5 kHz', 1500), ('1,5k', 1500), (' 16k ', 16000), ('20', 20),
                                      ('20 kHz', 20000), ('99.6', 100), ('.5k', 500)])
def test_typed_frequencies_are_understood(text, hz):
    assert presets.parse_frequency(text) == hz


@pytest.mark.parametrize('text, says', [('abc', '“abc” is not a frequency'), ('', 'Type a frequency'),
                                        ('19', '19 Hz is outside'), ('25k', '25 kHz is outside'),
                                        ('-5', 'not a frequency'), ('1..2k', 'not a frequency'),
                                        ('0', 'outside'), ('5 MHz', 'not a frequency')])
def test_wrong_frequencies_get_a_plain_sentence(text, says):
    with pytest.raises(ValueError) as problem:
        presets.parse_frequency(text)
    assert says in str(problem.value) and 'such as 62, 1.5k or 1500' in str(problem.value)


def test_frequency_texts():
    assert [presets.frequency_short(f) for f in (31, 999, 1000, 1500, 12500, 1250, 1234, 20000)] == \
        ['31', '999', '1k', '1.5k', '12.5k', '1.25k', '1234', '20k']
    assert [presets.frequency_name(f) for f in (62, 1000, 1500, 1234)] == ['62 Hz', '1 kHz', '1.5 kHz', '1234 Hz']


def test_presets_on_the_standard_bands_are_exactly_as_before():
    for name, gains in presets.PRESETS.items():
        assert presets.preset_gains(name) == list(gains)
        assert presets.preset_for(gains) == name
    assert presets.preset_for([0] * 9 + [1]) == presets.CUSTOM


def test_presets_on_other_bands_follow_the_curve_on_a_log_scale():
    freqs = [20, 44, 88, 1500, 11000, 20000]
    gains = presets.preset_gains('Bass boost', freqs)
    assert gains == [6, 5, 5, 0, 0, 0]                  # held below 31 Hz; 44 Hz ≈ halfway 31–62 (6→5): 5.5 → 5
    assert presets.preset_gains('Treble boost', [12000]) == [6]      # 58% of the way (log) from 8k (5) to 16k (6)
    assert presets.preset_gains('Treble boost', [10000]) == [5]      # 32% of the way
    assert presets.preset_for(presets.preset_gains('Vocal', freqs), freqs) == 'Vocal'
    assert presets.interpolate([100, 400], [0, 12], [200]) == [pytest.approx(6.0)]


def test_a_new_band_gets_a_free_frequency_in_the_widest_gap():
    assert presets.free_frequency([100, 1000, 10000]) == 3200            # √(1000·10000), two figures
    assert presets.free_frequency([20, 20000]) == 630
    taken = list(presets.BANDS)
    for _ in range(10):                                  # up to twenty: always free, always in range
        new = presets.free_frequency(taken)
        assert new not in taken and presets.MIN_FREQ <= new <= presets.MAX_FREQ
        taken.append(new)


def test_bands_too_high_for_a_sample_rate():
    assert presets.usable_on(44100, [16000, 19000, 20000]) == [True, True, False]
    assert presets.usable_on(48000, [20000]) == [True]


def test_the_plain_data_module_loads_no_numpy_or_scipy():
    code = ('import sys\nimport tools.player.eq_presets, tools.player.eq_ui\n'
            'print("LOADED", [m for m in ("numpy", "scipy") if m in sys.modules])\n')
    done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, timeout=120,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert 'LOADED []' in done.stdout, done.stdout + done.stderr


# ----- remembered bands -----

def test_old_settings_with_ten_gains_become_the_standard_bands(isolated_settings):
    settings.current().update_section('player', eq_gains=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10], eq_on=False)
    assert logic.eq_options() == {'on': False, 'gains': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
                                  'freqs': list(presets.BANDS), 'limiter': True}


def test_custom_bands_and_the_limiter_are_remembered(isolated_settings):
    logic.save_eq(True, [3, -2, 0, 12], [40, 900, 2500, 19000], False)
    assert logic.eq_options() == {'on': True, 'gains': [3, -2, 0, 12], 'freqs': [40, 900, 2500, 19000],
                                  'limiter': False}
    saved = settings.current().section('player', {})
    assert saved['eq_bands'] == [[40, 3], [900, -2], [2500, 0], [19000, 12]]


def test_the_standard_bands_also_keep_the_old_setting_up_to_date(isolated_settings):
    logic.save_eq(True, [1] * 10, presets.BANDS, True)
    assert settings.current().section('player', {})['eq_gains'] == [1] * 10       # an older app version still reads it


def test_saved_bands_are_sorted_and_tidied(isolated_settings):
    settings.current().update_section('player', eq_bands=[[1000.4, 2.6], [50, -20], [400, 30]])
    assert logic.eq_options()['freqs'] == [50, 400, 1000] and logic.eq_options()['gains'] == [-12, 12, 3]


@pytest.mark.parametrize('bands', [
    'loud', [[100, 0], [200, 0]], [[100, 0]] * 21, [[100, 0], [100, 1], [300, 0]], [[10, 0], [200, 0], [300, 0]],
    [[100, 0], [200, 0], [30000, 0]], [[100, 0], [200, None], [300, 0]], [[100, 0], [200, True], [300, 0]],
    [[100, 0, 1], [200, 0], [300, 0]], [[float('nan'), 0], [200, 0], [300, 0]], [100, 200, 300]])
def test_damaged_bands_fall_back_to_the_ten_gains_or_flat(isolated_settings, bands):
    settings.current().update_section('player', eq_bands=bands, eq_gains=[2] * 10, eq_limiter='maybe')
    options = logic.eq_options()
    assert options['freqs'] == list(presets.BANDS) and options['gains'] == [2] * 10 and options['limiter'] is True
    settings.current().update_section('player', eq_gains='broken')
    assert logic.eq_options()['gains'] == [0] * 10
