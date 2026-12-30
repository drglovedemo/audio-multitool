"""The Player's look-ahead limiter: the maths only (numpy; no files, no Qt).

What it is for
    A boosted song can go past full scale. Instead of bending the loud samples (which distorts), this turns the sound
    down for a moment, smoothly, *before* the loud part arrives, and lets it come back up afterwards.

How it works
    - The sound is looked at in blocks of ``BLOCK`` frames. A block whose loudest sample (either channel) is above
      ``CEILING`` needs so many dB less; both channels are turned down alike, so the stereo picture stays put.
    - **Attack:** the block played now is turned down by what the blocks of the next ``LOOKAHEAD`` need. The mean over
      as many blocks turns the steps into a slope that has arrived when the loud block does, so no sample ever comes
      out above ``CEILING`` (proved by a test, not only by this text).
    - **Release:** after a peak the level stays for ``HOLD`` (longer than half a wave of the lowest bass, so the level
      does not wobble along with it), then returns within ``FAST``. What a song needs all the time is remembered over
      ``SLOW`` and not given back between beats: that keeps the music from "pumping".
    - To look ahead it keeps back a few ms of sound (``held``). Nothing is lost: ``flush`` hands out the rest. The
      result does not depend on how the sound is cut into chunks.
"""
from __future__ import annotations

import math
from collections import deque

import numpy as np

CEILING = 0.95                  # nothing comes out above this (-0.45 dBFS: room for peaks between the samples)
BLOCK = 32                      # frames looked at together (0.7 ms)
LOOKAHEAD = 0.005               # s
HOLD = 0.020                    # s
FAST = 0.12                     # s: time constant of the return after a single peak
SLOW = 1.0                      # s: how long the usual need of the song is remembered
NOTHING = 0.001                 # dB: less than this is no turning down at all

OFF = -1.0                      # the need of a block that is let through as it is


class Limiter:
    """For one stream at ``rate`` with ``channels`` channels. ``fresh``: the sound starts here, so the very first
    sample is limited too; False when it joins sound that is already playing (it then eases in without a step)."""

    def __init__(self, rate: int, channels: int = 2, *, fresh: bool = True):
        step = BLOCK / rate
        self._ahead = max(1, math.ceil(LOOKAHEAD / step))       # blocks looked ahead
        self._hold_blocks = math.ceil(HOLD / step)
        self._fast, self._slow_share = 1 - math.exp(-step / FAST), 1 - math.exp(-step / SLOW)
        self._sound = np.zeros((0, channels))                   # kept back; starts at the start of a block
        self._needs: deque[float] = deque()                     # dB each complete block of it needs
        self._recent = None if fresh else deque([0.0] * self._ahead, self._ahead)
        self._last = 0.0                                        # dB at the end of the last block handed out
        self._level = self._slow = 0.0                          # the release: now, and the song's usual need
        self._hold = 0
        self._active = True

    @property
    def held(self) -> int:
        """Frames kept back."""
        return len(self._sound)

    @property
    def reduction(self) -> float:
        """How many dB the sound is being turned down at this moment."""
        return self._last

    @property
    def quiet(self) -> bool:
        """Nothing is being turned down, or about to be."""
        return (self._last == 0 and self._level == 0 and max(self._needs, default=0.0) <= 0
                and (self._recent is None or not any(self._recent)))

    def process(self, sound: np.ndarray, active: bool = True) -> np.ndarray:
        """``(frames, channels)`` in; out comes what is ready (all but the last few ms). Not ``active``: loud samples of
        this chunk are let through."""
        self._active = active
        known = len(self._needs)
        self._sound = np.concatenate([self._sound, sound]) if len(self._sound) else np.array(sound)
        whole = len(self._sound) // BLOCK
        if whole > known:
            self._needs.extend(self._needed(self._sound[known * BLOCK:whole * BLOCK], active))
        return self._hand_out(whole - self._ahead)

    def flush(self) -> np.ndarray:
        """Everything still kept back: the sound ends here (what follows is a new start)."""
        rest = len(self._sound)
        blocks = math.ceil(rest / BLOCK)
        if not blocks:
            return self._sound
        self._sound = np.concatenate([self._sound, np.zeros((blocks * BLOCK - rest, self._sound.shape[1]))])
        known = len(self._needs)
        if blocks > known:
            self._needs.extend(self._needed(self._sound[known * BLOCK:], self._active))
        self._needs.extend([0.0] * self._ahead)
        out = self._hand_out(blocks)[:rest]
        self._needs.clear()
        self._recent = None
        return out

    @staticmethod
    def _needed(sound: np.ndarray, active: bool) -> list[float]:
        peaks = np.abs(sound).reshape(-1, BLOCK * sound.shape[1]).max(axis=1)
        if not active:
            return [OFF] * len(peaks)
        return (20 * np.log10(np.maximum(np.nan_to_num(peaks), CEILING) / CEILING)).tolist()

    def _hand_out(self, blocks: int) -> np.ndarray:
        """The next ``blocks`` blocks, turned down."""
        if blocks <= 0:
            return self._sound[:0]
        ends = [self._last]
        for _ in range(blocks):
            if self._needs[0] == OFF:
                self._slow = 0.0                                # nothing is limited any more: let go within ``FAST``
            need = self._release(max(0.0, *self._window()))
            if self._recent is None:                            # the very start: at the right level from sample one
                self._recent = deque([need] * self._ahead, self._ahead)
                ends[0] = need
            self._recent.append(need)
            ends.append(sum(self._recent) / self._ahead)
            self._needs.popleft()
        if ends[-1] < NOTHING and not any(self._recent):
            ends[-1] = 0.0
        self._last = ends[-1]
        out, self._sound = self._sound[:blocks * BLOCK], self._sound[blocks * BLOCK:]
        if not any(ends):
            return out
        ends = np.array(ends)
        along = np.arange(1, BLOCK + 1) / BLOCK
        db = (ends[:-1, None] + np.diff(ends)[:, None] * along).reshape(-1, 1)
        return out * 10.0 ** (db / -20)

    def _window(self):
        return [self._needs[i] for i in range(self._ahead + 1)]

    def _release(self, need: float) -> float:
        self._slow += (need - self._slow) * self._slow_share
        if self._slow < NOTHING and need == 0:
            self._slow = 0.0
        if need >= self._level:
            self._level, self._hold = need, self._hold_blocks
        elif self._hold:
            self._hold -= 1
        else:
            floor = max(need, min(self._slow, self._level))
            self._level += (floor - self._level) * self._fast
            if self._level < NOTHING:
                self._level = 0.0
        return self._level
