"""The Player's equalizer and volume: the maths only (numpy and scipy; no files, no Qt).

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
    - **Volume and boost share the room (v.8.24.0):** the volume is applied here, after the bands, not by the sound
      output. At half volume 6 dB are free, so a 6 dB boost needs no cut at all and is really heard as louder. Only what
      does not fit is taken off the whole song (``level_db``): before, all of a boost always was, so raising the bass
      mostly turned the rest down.
    - **No clipping:** with the limiter on (``set_limiter``; the owner can switch it off) the last ``SQUEEZE`` dB are
      left to a look-ahead limiter (``limiter.py``), which turns loud moments down without distorting them. It works only
      while a band boosts: a flat EQ, or one that only cuts, leaves every sample as it was (times the volume).
    - The limiter keeps back a few ms of sound, so ``process`` can return fewer frames than it got; ``flush`` gives the
      rest when the sound ends. Flat or off, nothing is kept back, and at full volume the sound passes bit for bit.
    - Bands too close to (or above) half the sample rate cannot be built and are switched off.

Use one ``Equalizer`` per stream, from one thread (the Player's sound thread). A new sample rate
needs a new ``Equalizer``.
"""
from __future__ import annotations

import math

import numpy as np

# plain data, also read by the page at start-up
from .eq_presets import BANDS, MAX_BAND_SHARE, MAX_GAIN, PRESETS  # noqa: F401  (re-exported)
from .limiter import Limiter

Q = 1.41                        # one octave wide
RAMP_SECONDS = 0.05             # a slider change is spread over this long
STEP = 32                       # frames per step of a change (0.7 ms); 64 left a faint zipper at 1 kHz
SETTLED = 1e-10                 # a 0 dB band whose filter memory is below this is dropped
TINY = 1e-30                    # filter memory below this is silence; numbers near 1e-308 cost the processor 8x more
SQUEEZE = 3.0                   # dB of a boost left to the limiter before the song is turned down (more is audible)
BEND = 5.0                      # how gradually the volume slider flattens out where the room ends (``level_db``)
WILD = 8.0                      # a damaged file can hold samples a billion times too loud: none counts for more than this
FAINT = 1e-3                    # level changes that touch a level under this (mute) are linear, not in dB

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
    """The cut that makes room for the whole boost: minus the highest point of the combined curve (0 when nothing is
    boosted). How much of it is really needed depends on the volume: ``level_db``."""
    gains = np.asarray(gains_db, dtype=np.float64)
    if not (gains > 0).any():
        return 0.0
    top = min(20000.0, 0.99 * rate / 2.0)
    centres = np.asarray(bands, dtype=np.float64)[usable(rate, bands)]
    grid = np.concatenate([np.geomspace(20.0, top, 400), centres[centres <= top]])
    return -max(0.0, float(response_db(gains, rate, grid, bands).max()))


def level_db(boost: float, volume: float, limiter: bool = True) -> float:
    """How far the whole sound is turned down (dB, at most 0) for a curve that boosts by at most ``boost`` dB, at this
    volume (0..1), on top of the volume itself.

    Volume and cut together never go above ``-boost`` (plus ``SQUEEZE`` with the limiter). They approach that bend by
    bend instead of stopping there, so the top of the volume slider still does a little."""
    top = -max(0.0, boost - (SQUEEZE if limiter else 0.0))
    if top == 0 or volume <= 0:
        return 0.0
    db = 20.0 * math.log10(volume)
    soft = -top / BEND
    return min(0.0, -soft * float(np.logaddexp(-db / soft, -top / soft)) - db)


class Equalizer:
    """3 to 20 bands (the standard ten by default), with their filter memory, for one stream of sound at ``rate`` with
    ``channels`` channels. ``freqs`` are the bands' frequencies in Hz, all different."""

    def __init__(self, rate: int, channels: int = 2, gains=None, *, freqs=BANDS, limiter: bool = True,
                 volume: float = 1.0, fade: float = 1.0, ramp_seconds: float = RAMP_SECONDS):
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
        self._boost = -preamp_db(target, self.rate, self._freqs)     # the highest point of the curve asked for, dB
        self._ramp_pos = None                             # frames into the current change, or None
        self._cache = None                                # (key, sos) of the last cascade
        self._limiter = bool(limiter)                     # the limiter asked for
        self._squeezer: Limiter | None = None             # the limiter at work
        self._started = False                             # some sound went through already
        self._volume, self._fade = min(1.0, max(0.0, float(volume))), float(fade)
        self._level = self._level_from = self._level_to = self._wanted_level()     # factor for the whole sound
        self._level_pos = None                            # frames into the current level change, or None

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
        """No change of the bands under way, no band off 0 dB and none being computed any more: apart from the volume,
        the sound passes through unchanged."""
        return self._ramp_pos is None and not self._in_use.any() and not (self._target != 0).any()

    @property
    def passes_through(self) -> bool:
        """Idle, at full volume, and nothing kept back: the sound comes out exactly as it went in."""
        return self.idle and self._squeezer is None and self._level_pos is None and self._level == 1.0

    @property
    def held(self) -> int:
        """Frames the limiter keeps back at the moment (``flush`` gives them)."""
        return self._squeezer.held if self._squeezer else 0

    @property
    def volume(self) -> float:
        return self._volume

    @property
    def limiter(self) -> bool:
        """The limiter is switched on (it works only while a band boosts)."""
        return self._limiter

    @property
    def preamp(self) -> float:
        """How far the whole sound is turned down (dB) for the boost asked for, at this volume."""
        return level_db(self._boost, self._volume, self._limiter)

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
        now = self._gains_now().copy()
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
        self._start = now
        self._target = target
        self._boost = -preamp_db(wanted, self.rate, freqs)
        self._ramp_pos = 0 if self._ramp_steps else None
        if self._ramp_pos is None:
            self._start = target.copy()
        self._aim()

    def set_limiter(self, on: bool):
        """Switch the limiter on or off; the level follows over ``RAMP_SECONDS``."""
        self._limiter = bool(on)
        self._aim()

    def set_volume(self, volume: float, fade: float = 1.0):
        """The volume (0..1, a factor); heard gradually over ``RAMP_SECONDS``, together with the room it gives or takes.
        ``fade`` (the sleep timer) comes on top and gives no room, so it is heard evenly with a boost too."""
        self._volume, self._fade = min(1.0, max(0.0, float(volume))), float(fade)
        self._aim()

    @property
    def level(self) -> float:
        """The factor the whole sound is at now."""
        return self._level

    def settle_level(self) -> float:
        """Go to the level asked for at once (nothing plays at the moment, so nothing can click); returns it."""
        self._level_pos, self._level = None, self._level_to
        return self._level

    def _wanted_level(self) -> float:
        return self._volume * self._fade * 10.0 ** (self.preamp / 20.0)

    def _aim(self):
        """Start moving the level to where volume and boost now want it."""
        wanted = self._wanted_level()
        if wanted == self._level_to:
            return
        self._level_from, self._level_to = self._level, wanted
        self._level_pos = 0 if self._ramp_steps else None
        if self._level_pos is None:
            self._level = wanted

    def bands_in_use(self) -> list[int]:
        """The bands being computed at the moment (index into the bands, in the order asked for)."""
        return [k for k, slot in enumerate(self._order) if self._in_use[slot]]

    # --- processing ---

    def process(self, samples: np.ndarray) -> np.ndarray:
        """Equalize a chunk: ``(frames, channels)`` (or ``(frames,)`` for mono), float. Returns float32
        in the same form, up to a few ms fewer frames while the limiter works (``held``). Call it with the chunks in
        playing order."""
        if self.passes_through:
            self._started = True
            return np.asarray(samples, dtype=np.float32)
        x = np.asarray(samples, dtype=np.float64)
        if not np.abs(x).max(initial=0.0) <= WILD:        # (a sample that is no number too): it would ring on in the filters
            x = np.clip(np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0), -WILD, WILD)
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
        out = self._squeeze(self._leveled(out)).astype(np.float32)
        self._started = True
        return out[:, 0] if mono else out

    def flush(self) -> np.ndarray:
        """The frames kept back, at the end of the sound: ``(frames, channels)``, float32."""
        if self._squeezer is None:
            return np.zeros((0, self.channels), dtype=np.float32)
        return self._squeezer.flush().astype(np.float32)

    def _leveled(self, out: np.ndarray) -> np.ndarray:
        """The volume and the room for the boost, moving sample by sample while they change."""
        if self._level_pos is None:
            return out if self._level == 1.0 else out * self._level
        total = self._ramp_steps * STEP
        done = np.minimum((self._level_pos + 1 + np.arange(len(out))) / total, 1.0)
        a, b = self._level_from, self._level_to
        if min(a, b) > FAINT:                             # in dB, like the bands, so the two together never bulge
            level = a * (b / a) ** done
        else:
            level = a + (b - a) * done
        self._level_pos += len(out)
        if self._level_pos >= total:
            self._level_pos, self._level = None, b
        elif len(level):
            self._level = float(level[-1])
        return out * level[:, None]

    def _squeeze(self, out: np.ndarray) -> np.ndarray:
        """The limiter, while a band boosts (or did a moment ago)."""
        boosts = self._limiter and (self._boost > 0 or bool((self._start > 0).any()))
        if self._squeezer is None:
            if not boosts:
                return out
            self._squeezer = Limiter(self.rate, self.channels, fresh=not self._started)
        if not boosts and self._squeezer.quiet:
            rest, self._squeezer = self._squeezer.flush(), None
            return np.concatenate([rest, out])
        return self._squeezer.process(out, boosts)

    def _run_block(self, block: np.ndarray) -> np.ndarray:
        """One piece during which the filters do not change (a whole chunk, or part of one step)."""
        gains = self._gains_now()
        sos = self._filters(gains)
        if sos is not None:
            index = np.flatnonzero(self._in_use)
            filtered, memory = load_filters()(sos, block, axis=0, zi=self._memory[index])
            memory[np.abs(memory) < TINY] = 0.0
            block, self._memory[index] = filtered, memory
        if self._ramp_pos is None:
            return block
        self._ramp_pos += len(block)
        if self._ramp_pos >= self._ramp_steps * STEP:
            self._ramp_pos = None
            self._start = self._target.copy()
        return block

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
