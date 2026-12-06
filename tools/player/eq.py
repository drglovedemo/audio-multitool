"""The Player's 10-band equalizer: the maths only (numpy and scipy; no files, no Qt).

How it works
    - Each band is a **peaking filter** from the "Audio EQ Cookbook" (Robert Bristow-Johnson): it
      raises or lowers the sound around its frequency by its gain in dB and leaves the rest alone.
      One octave wide (``Q``), so neighbouring bands blend smoothly. The bands run one after the
      other (a cascade) in one ``scipy.signal.sosfilt`` call.
    - A band at 0 dB is not computed at all (once its filter has gone quiet, see ``SETTLED``).
    - The filters' memory is kept between calls, so cutting the sound into chunks of any size gives
      the same result as processing it in one go.
    - A gain change is spread over ``RAMP_SECONDS`` in small steps (``STEP`` frames each), so moving
      a slider does not click. The steps are counted from the start of the change, not from the
      chunk, so the result still does not depend on the chunk size.
    - **No clipping:** an automatic preamp lowers everything by the highest point of the combined
      curve (with only cuts it stays at 0 dB), and a soft limiter bends any sample above ``KNEE``
      smoothly towards ``CEILING``, just under full scale. The limiter is always on, also with a
      flat EQ: loud MP3/M4A files already decode slightly above full scale (PLAYER_ROADMAP.md,
      phase 0 findings).
    - Bands too close to (or above) half the sample rate cannot be built and are switched off.

Use one ``Equalizer`` per stream, from one thread (the Player's sound thread). A new sample rate
needs a new ``Equalizer``.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.signal import sosfilt

BANDS = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)   # Hz
MAX_GAIN = 12.0                 # dB, up and down
Q = 1.41                        # one octave wide
RAMP_SECONDS = 0.05             # a slider change is spread over this long
STEP = 32                       # frames per step of a change (0.7 ms); 64 left a faint zipper at 1 kHz
SETTLED = 1e-10                 # a 0 dB band whose filter memory is below this is dropped
MAX_BAND_SHARE = 0.9            # bands above this share of half the sample rate are switched off
KNEE = 0.89                     # the limiter leaves samples up to this alone (-1 dBFS)…
CEILING = 0.99                  # … and never goes above this (just under full scale)

# Gains per band, in BANDS order. Starting values: they are tuned by ear in phase 5, then fixed.
PRESETS = {
    'Flat':         (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    'Bass boost':   (6, 5, 4, 2, 0, 0, 0, 0, 0, 0),
    'Bass cut':     (-6, -5, -4, -2, 0, 0, 0, 0, 0, 0),
    'Vocal':        (-2, -2, -1, 0, 2, 3, 3, 2, 0, -1),
    'Treble boost': (0, 0, 0, 0, 0, 0, 1, 3, 5, 6),
    'Loudness':     (5, 4, 2, 0, -1, 0, 0, 1, 3, 4),
}


def peaking(freqs, gains_db, rate: float) -> np.ndarray:
    """Cookbook peaking filters as second-order sections: one row ``[b0, b1, b2, 1, a1, a2]`` per
    frequency/gain pair."""
    freqs = np.asarray(freqs, dtype=np.float64)
    a = 10.0 ** (np.asarray(gains_db, dtype=np.float64) / 40.0)
    w0 = 2.0 * np.pi * freqs / rate
    alpha = np.sin(w0) / (2.0 * Q)
    cos = np.cos(w0)
    a0 = 1.0 + alpha / a
    sos = np.empty((freqs.size, 6))
    sos[:, 0] = (1.0 + alpha * a) / a0
    sos[:, 1] = -2.0 * cos / a0
    sos[:, 2] = (1.0 - alpha * a) / a0
    sos[:, 3] = 1.0
    sos[:, 4] = sos[:, 1]
    sos[:, 5] = (1.0 - alpha / a) / a0
    return sos


def usable(rate: float) -> np.ndarray:
    """Which bands can be built at this sample rate (True/False per band)."""
    return np.array(BANDS, dtype=np.float64) <= MAX_BAND_SHARE * rate / 2.0


def response_db(gains_db, rate: float, freqs) -> np.ndarray:
    """The combined curve (dB) of the bands at these gains, at the given frequencies. Without the
    preamp."""
    on = usable(rate) & (np.asarray(gains_db, dtype=np.float64) != 0)
    total = np.zeros(np.asarray(freqs).shape)
    if not on.any():
        return total
    sos = peaking(np.array(BANDS)[on], np.asarray(gains_db, dtype=np.float64)[on], rate)
    z = np.exp(-1j * 2.0 * np.pi * np.asarray(freqs, dtype=np.float64) / rate)   # z⁻¹
    for b0, b1, b2, _, a1, a2 in sos:
        h = (b0 + b1 * z + b2 * z * z) / (1.0 + a1 * z + a2 * z * z)
        total = total + 20.0 * np.log10(np.abs(h))
    return total


def preamp_db(gains_db, rate: float) -> float:
    """The automatic preamp: minus the highest point of the combined curve (0 when nothing is boosted)."""
    gains = np.asarray(gains_db, dtype=np.float64)
    if not (gains > 0).any():
        return 0.0
    top = min(20000.0, 0.99 * rate / 2.0)
    grid = np.concatenate([np.geomspace(20.0, top, 400), np.array(BANDS, dtype=np.float64)[usable(rate)]])
    return -max(0.0, float(response_db(gains, rate, grid).max()))


def soft_limit(samples: np.ndarray) -> np.ndarray:
    """Leaves samples up to ``KNEE`` alone and bends louder ones smoothly towards ``CEILING`` (in place)."""
    size = np.abs(samples)
    over = size > KNEE
    if over.any():
        room = CEILING - KNEE
        samples[over] = np.sign(samples[over]) * (KNEE + room * np.tanh((size[over] - KNEE) / room))
    return samples


class Equalizer:
    """Ten bands, with their filter memory, for one stream of sound at ``rate`` with ``channels`` channels."""

    def __init__(self, rate: int, channels: int = 2, gains=None, *, ramp_seconds: float = RAMP_SECONDS):
        self.rate, self.channels = int(rate), int(channels)
        self._usable = usable(self.rate)
        self._ramp_steps = math.ceil(ramp_seconds * self.rate / STEP)
        self._target = self._clamp(gains if gains is not None else PRESETS['Flat'])
        self._start = self._target.copy()                 # gains when the current change began
        self._preamp_target = preamp_db(self._target, self.rate)
        self._preamp_start = self._preamp_target
        self._ramp_pos = None                             # frames into the current change, or None
        self._memory = np.zeros((len(BANDS), 2, self.channels))   # each band's filter state
        self._in_use = np.zeros(len(BANDS), dtype=bool)   # bands in the cascade right now
        self._cache = None                                # (gains, in_use, sos) when not changing

    # --- settings ---

    @property
    def gains(self) -> tuple[float, ...]:
        """The gains asked for (dB per band), even while a change is still being spread out."""
        return tuple(float(g) for g in self._target)

    @property
    def preamp(self) -> float:
        """The preamp (dB) for the gains asked for."""
        return self._preamp_target

    def set_gains(self, gains):
        """New gains for all ten bands (dB, clamped to ±``MAX_GAIN``); heard gradually over ``RAMP_SECONDS``."""
        target = self._clamp(gains)
        if np.array_equal(target, self._target):
            return
        self._start = self._gains_now()
        self._preamp_start = self._preamp_now()
        self._target = target
        self._preamp_target = preamp_db(target, self.rate)
        self._ramp_pos = 0 if self._ramp_steps else None
        if self._ramp_pos is None:
            self._start, self._preamp_start = target.copy(), self._preamp_target

    def set_gain(self, band: int, gain_db: float):
        gains = self._target.copy()
        gains[band] = gain_db
        self.set_gains(gains)

    def bands_in_use(self) -> list[int]:
        """The bands being computed at the moment (index into ``BANDS``)."""
        return [int(i) for i in np.flatnonzero(self._in_use)]

    # --- processing ---

    def process(self, samples: np.ndarray) -> np.ndarray:
        """Equalize a chunk: ``(frames, channels)`` (or ``(frames,)`` for mono), float. Returns float32
        of the same shape. Call it with the chunks in playing order."""
        x = np.asarray(samples, dtype=np.float64)
        mono = x.ndim == 1
        if mono:
            x = x[:, None]
        if x.shape[1] != self.channels:
            raise ValueError(f'Expected {self.channels} channel(s), got {x.shape[1]}')
        out = np.empty_like(x)
        pos = 0
        while pos < len(x):
            if self._ramp_pos is None:
                size = len(x) - pos
            else:
                size = min(len(x) - pos, STEP - self._ramp_pos % STEP)
            out[pos:pos + size] = self._run_block(x[pos:pos + size])
            pos += size
        self._drop_settled()
        out = soft_limit(out).astype(np.float32)
        return out[:, 0] if mono else out

    def _run_block(self, block: np.ndarray) -> np.ndarray:
        """One piece during which the filters do not change (a whole chunk, or part of one step)."""
        gains = self._gains_now()
        sos = self._filters(gains)
        if sos is not None:
            index = np.flatnonzero(self._in_use)
            block, memory = sosfilt(sos, block, axis=0, zi=self._memory[index])
            self._memory[index] = memory
        if self._ramp_pos is None:
            return block * 10.0 ** (self._preamp_target / 20.0) if self._preamp_target else block
        # the preamp moves sample by sample, in dB, across the whole change
        total = self._ramp_steps * STEP
        done = (self._ramp_pos + 1 + np.arange(len(block))) / total
        db = self._preamp_start + (self._preamp_target - self._preamp_start) * np.minimum(done, 1.0)
        self._ramp_pos += len(block)
        if self._ramp_pos >= total:
            self._ramp_pos = None
            self._start = self._target.copy()
        return block * (10.0 ** (db / 20.0))[:, None]

    def _filters(self, gains: np.ndarray):
        """The cascade for these gains (None when no band is in use). Bands join when they leave 0 dB."""
        self._in_use |= (gains != 0) & self._usable
        key = (gains.tobytes(), self._in_use.tobytes())
        if self._cache is None or self._cache[0] != key:
            sos = peaking(np.array(BANDS)[self._in_use], gains[self._in_use], self.rate) if self._in_use.any() else None
            self._cache = (key, sos)
        return self._cache[1]

    def _drop_settled(self):
        """Bands back at 0 dB leave the cascade once their filter memory has died away (no click)."""
        if self._ramp_pos is not None:
            return
        quiet = (self._target == 0) & self._in_use & (np.abs(self._memory).max(axis=(1, 2)) < SETTLED)
        if quiet.any():
            self._in_use &= ~quiet
            self._memory[quiet] = 0.0

    def _gains_now(self) -> np.ndarray:
        """Gains for the step being played: the start of a change moves to the target in equal steps."""
        if self._ramp_pos is None:
            return self._target
        step = min(self._ramp_pos // STEP + 1, self._ramp_steps)
        return self._start + (self._target - self._start) * (step / self._ramp_steps)

    def _preamp_now(self) -> float:
        if self._ramp_pos is None:
            return self._preamp_target
        done = min(self._ramp_pos / (self._ramp_steps * STEP), 1.0)
        return self._preamp_start + (self._preamp_target - self._preamp_start) * done

    @staticmethod
    def _clamp(gains) -> np.ndarray:
        gains = np.asarray(gains, dtype=np.float64)
        if gains.shape != (len(BANDS),):
            raise ValueError(f'Expected {len(BANDS)} gains, got {gains.shape}')
        return np.clip(gains, -MAX_GAIN, MAX_GAIN)
