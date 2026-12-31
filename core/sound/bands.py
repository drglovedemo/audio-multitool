"""The equalizer's standard bands and ready-made settings: plain data, read at start-up (no numpy, no scipy)."""
from __future__ import annotations

BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)   # Hz: the standard ten
MAX_GAIN = 12.0                 # dB, up and down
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
