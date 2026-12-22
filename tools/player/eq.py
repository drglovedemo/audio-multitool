"""The Player's equalizer: the maths only (numpy and scipy; no files, no Qt).

How it works
    - Each band is a **peaking filter** from the "Audio EQ Cookbook" (Robert Bristow-Johnson): it
      raises or lowers the sound around its frequency by its gain in dB and leaves the rest alone.
      One octave wide (``Q``), so neighbouring bands blend smoothly. The bands run one after the
      other (a cascade) in one ``scipy.signal.sosfilt`` call.
    - 3 to 20 bands at any frequencies (V5.0); the standard ten (``BANDS``) when none are given.
      Each band lives in a **slot** that keeps its frequency and filter memory. A new band is a new
      slot that rises from 0 dB; a removed band's slot falls to 0 dB and is dropped once quiet; a
      retuned band is both at once (the old frequency fades out while the new one fades in). A
      0 dB peaking filter with empty memory changes nothing, so joining and leaving are exact.
    - A band at 0 dB is not computed at all (once its filter has gone quiet, see ``SETTLED``). scipy, whose
      ``sosfilt`` runs the bands, is imported only when a band first leaves 0 dB (``load_filters``; V8.6.1):
      importing it takes 1.0-1.4 s on Windows, and a flat EQ never needs it.
    - The filters' memory is kept between calls, so cutting the sound into chunks of any size gives
      the same result as processing it in one go.
    - A gain change is spread over ``RAMP_SECONDS`` in small steps (``STEP`` frames each), so moving
      a slider does not click. The steps are counted from the start of the change, not from the
      chunk, so the result still does not depend on the chunk size.
    - **No clipping:** an automatic preamp lowers everything by the highest point of the combined
      curve (with only cuts it stays at 0 dB), and a soft limiter bends any sample above ``KNEE``
      smoothly towards ``CEILING``, just under full scale. The limiter is on unless the owner
      switches it off (V5.0, ``set_limiter``), and works only while the bands really boost, that is while
      the preamp is below 0 dB (v.8.10.0): a flat EQ leaves every sample exactly as it was, loud peaks too.
      Coming in and going out blends over ``RAMP_SECONDS``, so it does not click either.
    - Bands too close to (or above) half the sample rate cannot be built and are switched off.

Use one ``Equalizer`` per stream, from one thread (the Player's sound thread). A new sample rate
needs a new ``Equalizer``.
"""
from __future__ import annotations

import math

import numpy as np

# plain data, also read by the page at start-up
from .eq_presets import BANDS, MAX_BAND_SHARE, MAX_GAIN, PRESETS  # noqa: F401  (re-exported)

Q = 1.41                        # one octave wide
RAMP_SECONDS = 0.05             # a slider change is spread over this long
STEP = 32                       # frames per step of a change (0.7 ms); 64 left a faint zipper at 1 kHz
SETTLED = 1e-10                 # a 0 dB band whose filter memory is below this is dropped
TINY = 1e-30                    # filter memory below this is silence; numbers near 1e-308 cost the processor 8x more
KNEE = 0.89                     # the limiter leaves samples up to this alone (-1 dBFS)…
CEILING = 0.99                  # … and never goes above this (just under full scale)

_sosfilt = None                 # scipy.signal.sosfilt once load_filters has imported it


def load_filters():
    """scipy's ``sosfilt``, which runs the bands, imported the first time it is asked for (1.0-1.4 s on Windows, so the
    Player starts it on a background thread). Raises ImportError when scipy is missing."""
    global _sosfilt
    if _sosfilt is None:
        from scipy.signal import sosfilt
        _sosfilt = sosfilt
    return _sosfilt


def filters_ready() -> bool:
    """scipy's filters are loaded: a band can leave 0 dB without waiting for the import."""
    return _sosfilt is not None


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


def usable(rate: float, bands=BANDS) -> np.ndarray:
    """Which bands can be built at this sample rate (True/False per band)."""
    return np.asarray(bands, dtype=np.float64) <= MAX_BAND_SHARE * rate / 2.0


def response_db(gains_db, rate: float, freqs, bands=BANDS) -> np.ndarray:
    """The combined curve (dB) of the bands (at ``bands`` Hz, these gains), at the frequencies ``freqs``. Without the
    preamp."""
    on = usable(rate, bands) & (np.asarray(gains_db, dtype=np.float64) != 0)
    total = np.zeros(np.asarray(freqs).shape)
    if not on.any():
        return total
    sos = peaking(np.asarray(bands, dtype=np.float64)[on], np.asarray(gains_db, dtype=np.float64)[on], rate)
    z = np.exp(-1j * 2.0 * np.pi * np.asarray(freqs, dtype=np.float64) / rate)   # z⁻¹
    for b0, b1, b2, _, a1, a2 in sos:
        h = (b0 + b1 * z + b2 * z * z) / (1.0 + a1 * z + a2 * z * z)
        total = total + 20.0 * np.log10(np.abs(h))
    return total


def preamp_db(gains_db, rate: float, bands=BANDS) -> float:
    """The automatic preamp: minus the highest point of the combined curve (0 when nothing is boosted)."""
    gains = np.asarray(gains_db, dtype=np.float64)
    if not (gains > 0).any():
        return 0.0
    top = min(20000.0, 0.99 * rate / 2.0)
    centres = np.asarray(bands, dtype=np.float64)[usable(rate, bands)]
    grid = np.concatenate([np.geomspace(20.0, top, 400), centres[centres <= top]])
    return -max(0.0, float(response_db(gains, rate, grid, bands).max()))


def soft_limit(samples: np.ndarray) -> np.ndarray:
    """Leaves samples up to ``KNEE`` alone and bends louder ones smoothly towards ``CEILING`` (in place)."""
    size = np.abs(samples)
    over = size > KNEE
    if over.any():
        room = CEILING - KNEE
        samples[over] = np.sign(samples[over]) * (KNEE + room * np.tanh((size[over] - KNEE) / room))
    return samples


class Equalizer:
    """3 to 20 bands (the standard ten by default), with their filter memory, for one stream of sound at ``rate`` with
    ``channels`` channels. ``freqs`` are the bands' frequencies in Hz, all different."""

    def __init__(self, rate: int, channels: int = 2, gains=None, *, freqs=BANDS, limiter: bool = True,
                 ramp_seconds: float = RAMP_SECONDS):
        self.rate, self.channels = int(rate), int(channels)
        self._ramp_steps = math.ceil(ramp_seconds * self.rate / STEP)
        freqs = self._check_freqs(freqs)
        target = self._clamp(gains if gains is not None else [0.0] * len(freqs), len(freqs))
        # one slot per band; slots of removed or retuned bands stay until their sound has died away
        self._freqs = np.array(freqs, dtype=np.float64)
        self._order = list(range(len(freqs)))             # band k (in the order asked for) -> its slot
        self._target = target
        self._start = target.copy()                       # gains when the current change began
        self._memory = np.zeros((len(freqs), 2, self.channels))   # each slot's filter state
        self._in_use = np.zeros(len(freqs), dtype=bool)   # slots in the cascade right now
        self._usable = usable(self.rate, self._freqs)
        self._preamp_target = preamp_db(target, self.rate, self._freqs)
        self._preamp_start = self._preamp_target
        self._ramp_pos = None                             # frames into the current change, or None
        self._cache = None                                # (key, sos) of the last cascade
        self._limiter = bool(limiter)                     # the limiter asked for
        self._limit_on = self._limiter and self._preamp_target < 0    # … and needed: only while the bands boost
        self._limit_mix = 1.0 if self._limit_on else 0.0  # how much of the limited sound is heard (0..1)
        self._limit_from = self._limit_mix                # the mix when the current switch began
        self._limit_pos = None                            # frames into the current switch, or None

    # --- settings ---

    @property
    def gains(self) -> tuple[float, ...]:
        """The gains asked for (dB per band), even while a change is still being spread out."""
        return tuple(float(self._target[slot]) for slot in self._order)

    @property
    def freqs(self) -> tuple[float, ...]:
        """The bands' frequencies (Hz), in the order they were asked for."""
        return tuple(float(self._freqs[slot]) for slot in self._order)

    @property
    def idle(self) -> bool:
        """No change under way, no band off 0 dB and none being computed any more: apart from the limiter, the sound
        passes through unchanged."""
        return self._ramp_pos is None and not self._in_use.any() and not (self._target != 0).any()

    @property
    def passes_through(self) -> bool:
        """Idle and the limiter fully out: the sound comes out exactly as it went in, so the Player may skip the
        equalizer altogether (EQ off, or on and flat)."""
        return self.idle and self._limit_pos is None and self._limit_mix == 0.0

    @property
    def limiter(self) -> bool:
        """The limiter is switched on (it works only while the bands boost)."""
        return self._limiter

    @property
    def preamp(self) -> float:
        """The preamp (dB) for the gains asked for."""
        return self._preamp_target

    def set_gains(self, gains):
        """New gains for the bands (dB, clamped to ±``MAX_GAIN``); heard gradually over ``RAMP_SECONDS``."""
        self.set_bands(self.freqs, gains)

    def set_gain(self, band: int, gain_db: float):
        gains = list(self.gains)
        gains[band] = gain_db
        self.set_gains(gains)

    def set_bands(self, freqs, gains):
        """New bands and gains. A band at a new frequency starts at 0 dB and rises; a band no longer asked for falls to
        0 dB and leaves once quiet; the gains move as with ``set_gains``. All over ``RAMP_SECONDS``, without a click."""
        freqs = self._check_freqs(freqs)
        wanted = self._clamp(gains, len(freqs))
        now, preamp_now = self._gains_now().copy(), self._preamp_now()
        slot_of = {float(f): i for i, f in enumerate(self._freqs)}
        new = [float(f) for f in freqs if float(f) not in slot_of]
        if new:                                           # new slots start at 0 dB with empty memory (exact)
            for f in new:
                slot_of[f] = len(self._freqs) + new.index(f)
            count = len(new)
            self._freqs = np.concatenate([self._freqs, new])
            now = np.concatenate([now, np.zeros(count)])
            self._target = np.concatenate([self._target, np.zeros(count)])
            self._memory = np.concatenate([self._memory, np.zeros((count, 2, self.channels))])
            self._in_use = np.concatenate([self._in_use, np.zeros(count, dtype=bool)])
            self._usable = usable(self.rate, self._freqs)
        target = np.zeros(len(self._freqs))
        order = [slot_of[float(f)] for f in freqs]
        target[order] = wanted
        if np.array_equal(target, self._target) and order == self._order and not new:
            return
        self._order = order
        self._start, self._preamp_start = now, preamp_now
        self._target = target
        self._preamp_target = preamp_db(wanted, self.rate, freqs)
        self._ramp_pos = 0 if self._ramp_steps else None
        if self._ramp_pos is None:
            self._start, self._preamp_start = target.copy(), self._preamp_target
        self._blend_limiter()

    def set_limiter(self, on: bool):
        """Switch the soft limiter on or off; the sound blends from one to the other over ``RAMP_SECONDS``."""
        self._limiter = bool(on)
        self._blend_limiter()

    def _blend_limiter(self):
        """Blend the limiter in or out if it is now needed or no longer needed."""
        on = self._limiter and self._preamp_target < 0
        if on == self._limit_on:
            return
        self._limit_from = self._limit_now()
        self._limit_on = on
        self._limit_pos = 0 if self._ramp_steps else None
        if self._limit_pos is None:
            self._limit_mix = 1.0 if on else 0.0

    def bands_in_use(self) -> list[int]:
        """The bands being computed at the moment (index into the bands, in the order asked for)."""
        return [k for k, slot in enumerate(self._order) if self._in_use[slot]]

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
        out = self._limit(out).astype(np.float32)
        return out[:, 0] if mono else out

    def _limit(self, out: np.ndarray) -> np.ndarray:
        """The soft limiter, blended in or out while it is being switched."""
        if self._limit_pos is None:
            return soft_limit(out) if self._limit_mix == 1.0 else out
        total = self._ramp_steps * STEP
        done = np.minimum((self._limit_pos + 1 + np.arange(len(out))) / total, 1.0)
        mix = self._limit_from + ((1.0 if self._limit_on else 0.0) - self._limit_from) * done
        limited = soft_limit(out.copy())
        self._limit_pos += len(out)
        if self._limit_pos >= total:
            self._limit_pos, self._limit_mix = None, (1.0 if self._limit_on else 0.0)
        else:
            self._limit_mix = float(mix[-1])
        return out + (limited - out) * mix[:, None]

    def _limit_now(self) -> float:
        if self._limit_pos is None:
            return self._limit_mix
        done = min(self._limit_pos / (self._ramp_steps * STEP), 1.0)
        return self._limit_from + ((1.0 if self._limit_on else 0.0) - self._limit_from) * done

    def _run_block(self, block: np.ndarray) -> np.ndarray:
        """One piece during which the filters do not change (a whole chunk, or part of one step)."""
        gains = self._gains_now()
        sos = self._filters(gains)
        if sos is not None:
            index = np.flatnonzero(self._in_use)
            before = self._memory[index]
            filtered, memory = load_filters()(sos, block, axis=0, zi=before)
            if not np.isfinite(memory).all():
                # a damaged file can hold samples that are no number; one would stay in the filters for good
                filtered, memory = load_filters()(sos, np.nan_to_num(block, nan=0.0, posinf=0.0, neginf=0.0),
                                                  axis=0, zi=before)
            memory[np.abs(memory) < TINY] = 0.0
            block, self._memory[index] = filtered, memory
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
        key = (gains.tobytes(), self._in_use.tobytes(), self._freqs.tobytes())
        if self._cache is None or self._cache[0] != key:
            sos = peaking(self._freqs[self._in_use], gains[self._in_use], self.rate) if self._in_use.any() else None
            self._cache = (key, sos)
        return self._cache[1]

    def _drop_settled(self):
        """Bands back at 0 dB leave the cascade once their filter memory has died away (no click); the slots of bands
        no longer asked for are then removed."""
        if self._ramp_pos is not None:
            return
        if not self._in_use.any() and len(self._order) == len(self._freqs):
            return                                        # a flat EQ: nothing computed, no slot left over (V8.6.1)
        quiet = (self._target == 0) & self._in_use & (np.abs(self._memory).max(axis=(1, 2)) < SETTLED)
        if quiet.any():
            self._in_use &= ~quiet
            self._memory[quiet] = 0.0
        asked = np.zeros(len(self._freqs), dtype=bool)
        asked[self._order] = True
        gone = ~asked & ~self._in_use
        if gone.any():
            keep = np.flatnonzero(~gone)
            new_index = {int(old): new for new, old in enumerate(keep)}
            self._freqs, self._target, self._start = self._freqs[keep], self._target[keep], self._start[keep]
            self._memory, self._in_use = self._memory[keep], self._in_use[keep]
            self._usable = usable(self.rate, self._freqs)
            self._order = [new_index[slot] for slot in self._order]
            self._cache = None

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
    def _check_freqs(freqs) -> list[float]:
        freqs = [float(f) for f in freqs]
        if not freqs or len(set(freqs)) != len(freqs) or min(freqs) <= 0:
            raise ValueError(f'Band frequencies must be positive and all different, got {freqs}')
        return freqs

    @staticmethod
    def _clamp(gains, count: int = len(BANDS)) -> np.ndarray:
        gains = np.asarray(gains, dtype=np.float64)
        if gains.shape != (count,):
            raise ValueError(f'Expected {count} gains, got {gains.shape}')
        return np.clip(gains, -MAX_GAIN, MAX_GAIN)
