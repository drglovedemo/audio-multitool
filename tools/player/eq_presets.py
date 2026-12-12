"""The equalizer's bands and presets: plain data and small helpers, no numpy and no scipy.

The Player page reads these when the window opens, so they must stay free of heavy imports
(start-up rule, ARCHITECTURE.md section 4). The maths that uses them is in ``eq.py``.

Since V5.0 the owner can have 3 to 20 bands at frequencies they type. ``BANDS`` stays the standard ten; the presets are
written for them and are followed at other frequencies by ``preset_gains`` (a straight line between the standard bands on a
log-frequency scale, the ends held flat).
"""
from __future__ import annotations

import math
import re

from . import texts

BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)   # Hz: the standard ten
MAX_GAIN = 12.0                 # dB, up and down
MIN_BANDS, MAX_BANDS = 3, 20
MIN_FREQ, MAX_FREQ = 20, 20000  # Hz, what can be typed
MAX_BAND_SHARE = 0.9            # bands above this share of half the sample rate are switched off (see eq.py)

# Gains per band, in BANDS order. Checked by ear on both computers in phase 5 and fixed.
PRESETS = {
    'Flat':         (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    'Bass boost':   (6, 5, 4, 2, 0, 0, 0, 0, 0, 0),
    'Bass cut':     (-6, -5, -4, -2, 0, 0, 0, 0, 0, 0),
    'Vocal':        (-2, -2, -1, 0, 2, 3, 3, 2, 0, -1),
    'Treble boost': (0, 0, 0, 0, 0, 0, 1, 3, 5, 6),
    'Loudness':     (5, 4, 2, 0, -1, 0, 0, 1, 3, 4),
}
CUSTOM = 'Custom'               # what the preset menu says when the sliders match no preset



def interpolate(freqs, gains, at) -> list[float]:
    """The curve through ``gains`` at ``freqs`` (a straight line between neighbours on a log-frequency scale, flat
    beyond the ends), read at the frequencies ``at``."""
    points = sorted(zip((float(f) for f in freqs), (float(g) for g in gains)))
    result = []
    for f in at:
        f = float(f)
        if f <= points[0][0]:
            result.append(points[0][1])
            continue
        if f >= points[-1][0]:
            result.append(points[-1][1])
            continue
        for (f0, g0), (f1, g1) in zip(points, points[1:]):
            if f0 <= f <= f1:
                share = math.log(f / f0) / math.log(f1 / f0)
                result.append(g0 + (g1 - g0) * share)
                break
    return result


def preset_gains(name: str, freqs=BANDS) -> list[int]:
    """A preset's gains at these band frequencies (whole dB). For the standard ten bands, exactly the preset."""
    preset = PRESETS[name]
    if tuple(freqs) == BANDS:
        return list(preset)
    return [int(round(g)) for g in interpolate(BANDS, preset, freqs)]


def preset_for(gains, freqs=BANDS) -> str:
    """The preset these gains are exactly (at these frequencies), or ``CUSTOM``."""
    values = [float(g) for g in gains]
    for name in PRESETS:
        if values == [float(g) for g in preset_gains(name, freqs)]:
            return name
    return CUSTOM


def parse_frequency(text: str) -> int:
    """A typed frequency in whole Hz: ``62``, ``62 Hz``, ``1.5k``, ``1500``, ``1.5 kHz`` (a comma works as the decimal
    point too). Raises ValueError with a sentence for the owner when it is not one, or not from 20 Hz to 20 kHz."""
    cleaned = str(text).strip().lower().replace(',', '.').replace(' ', '')
    match = re.fullmatch(r'(\d+(?:\.\d*)?|\.\d+)(khz|k|hz)?', cleaned)
    if not match:
        shown = str(text).strip()
        raise ValueError(texts.NOT_A_FREQUENCY.format(shown=shown, help=texts.FREQUENCY_HELP) if shown
                         else texts.FREQUENCY_HELP)
    value = float(match.group(1)) * (1000 if match.group(2) in ('k', 'khz') else 1)
    hz = int(round(value))
    if not MIN_FREQ <= hz <= MAX_FREQ:
        raise ValueError(texts.OUTSIDE_RANGE.format(name=frequency_name(hz) if hz > 0 else '0 Hz',
                                                    help=texts.FREQUENCY_HELP))
    return hz


def frequency_short(freq: int) -> str:
    """31, 62 … 500, 1k, 1.5k, 12.5k, 16k: the short form in a band's box (whole Hz when kHz would need 4 digits)."""
    freq = int(freq)
    if freq < 1000:
        return str(freq)
    if freq % 10:
        return str(freq)
    return f'{freq / 1000:g}k'


def frequency_name(freq: int) -> str:
    """62 Hz, 1 kHz, 1.5 kHz: for names, tooltips and messages."""
    freq = int(freq)
    if freq < 1000 or freq % 10:
        return f'{freq} Hz'
    return f'{freq / 1000:g} kHz'


def free_frequency(freqs) -> int:
    """A sensible frequency for a new band: the middle (on a log scale) of the widest gap between the bands or the ends of
    the range, rounded to two significant figures (1400, not 1414), never one already used."""
    used = sorted(int(f) for f in freqs)
    edges = [MIN_FREQ, *used, MAX_FREQ]
    gaps = sorted(((math.log(high / low), low, high) for low, high in zip(edges, edges[1:]) if high > low + 1),
                  reverse=True)
    for _width, low, high in gaps:
        middle = math.sqrt(low * high)
        rounded = int(round(middle, 1 - int(math.floor(math.log10(middle)))))
        for candidate in (rounded, int(round(middle))):
            if low < candidate < high and candidate not in used:
                return candidate
    raise ValueError('No free frequency is left.')


def usable_on(rate: int, freqs) -> list[bool]:
    """Which bands can be built at this sample rate (too close to half the sample rate cannot)."""
    return [float(f) <= MAX_BAND_SHARE * rate / 2.0 for f in freqs]
