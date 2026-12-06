"""The equalizer's bands and presets: plain data, no numpy and no scipy.

The Player page reads these when the window opens, so they must stay free of heavy imports
(start-up rule, ARCHITECTURE.md section 4). The maths that uses them is in ``eq.py``.
"""
from __future__ import annotations

BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)   # Hz
MAX_GAIN = 12.0                 # dB, up and down

# Gains per band, in BANDS order. Starting values; the owner's listening check in phase 5 may change them.
PRESETS = {
    'Flat':         (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    'Bass boost':   (6, 5, 4, 2, 0, 0, 0, 0, 0, 0),
    'Bass cut':     (-6, -5, -4, -2, 0, 0, 0, 0, 0, 0),
    'Vocal':        (-2, -2, -1, 0, 2, 3, 3, 2, 0, -1),
    'Treble boost': (0, 0, 0, 0, 0, 0, 1, 3, 5, 6),
    'Loudness':     (5, 4, 2, 0, -1, 0, 0, 1, 3, 4),
}
CUSTOM = 'Custom'               # what the preset menu says when the sliders match no preset


def preset_for(gains) -> str:
    """The preset these gains are exactly, or ``CUSTOM``."""
    values = tuple(float(g) for g in gains)
    for name, preset in PRESETS.items():
        if values == tuple(float(g) for g in preset):
            return name
    return CUSTOM
