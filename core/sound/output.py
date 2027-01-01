"""Sending decoded sound to the computer's sound output.

Three layers, so most of it can be tested without a sound card:

- ``Feeder`` (no Qt): the playing logic. It runs on the sound thread and is driven by ``tick()``
  every few milliseconds: it carries out commands (play, pause, seek, volume, stop), moves sound
  from the ``Decoder`` into the sink, works out the played position, notices the end of a song,
  and follows the system's default output. Commands come from any thread through ``post``.
- A **backend** (``QtBackend``, or a fake one in tests): finds the default output and opens sinks.
- ``AudioOutput`` (Qt): owns the sound thread (a ``QThread`` with a ``QTimer`` calling ``tick``)
  and turns the Feeder's events into Qt signals for the page. The timer sleeps while there is nothing to
  do (stopped or paused, nothing queued: ``Feeder.try_sleep``) and a new command wakes it (V8.6.1).

Findings this follows: the sink is created, fed and freed on the sound
thread; its state is polled (PySide6 6.12 cannot deliver ``stateChanged``); Qt keeps playing to a
device after the system switched away from it, so the Feeder restarts the sink on the new default.

The owner can choose the Player's own output (v.8.8.0, ``post('output', id, name)``): the Player then plays there whatever
the system default is (music on the speakers while the computer's sound goes to the headphones). While the chosen output
is missing the system default is used, with a plain note, and the Player moves back to the chosen one when it returns
(the choice is never forgotten). No choice (``id`` None) follows the system default exactly as before. The list of
outputs is read here too (``post('outputs')``, then again after every change), never on the window's thread.

Songs follow each other without a gap (v.8.10.0, ``post('next', path, token)``): the page says what plays after this song.
Once this one is fully decoded the next one's decoder starts, and its sound is written straight after the last sample, into
the same sink and through the same equalizer (every decoder already uses the sink's rate). When the last sample has been
*heard* a ``joined`` event with the token tells the page. Until then every command still means the song being heard. A next
song that cannot be decoded is dropped quietly: the song then ends the old way (``ended``) and the page's Play says why.

When the output goes wrong (phase 6) the Feeder never just stops: an output that reports an error or
stops taking sound is reopened at the same place, and when no output can be opened playback is
**held**: paused, with the song and the place kept and no sink open, so Play carries on later.

The volume is applied here, by the equalizer's module (v.8.24.0), and the sink always plays at full volume: only so does the
equalizer know how much room a boost has (``eq.level_db``). The equalizer therefore exists for every song, on or off; off or
flat it only applies the volume, and at full volume it hands the sound on bit for bit.
"""
from __future__ import annotations

import queue
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal, Slot

from core import startlog
from core.errors import MultitoolError

from . import stream, texts
from .bands import BANDS, PRESETS

BUFFER_MS = 40                  # sink buffer: 20 ms was clean on both computers, 40 ms gives margin
TICK_MS = 5                     # how often the sound thread tops the sink up (only while there is something to do)
POSITION_EVERY = 0.1            # seconds between position events
SEEK_EVERY = 0.08               # s: seeks closer together are merged, the newest wins (held arrow key, V8.6.2)
DEVICE_SETTLE = 0.15            # s: a burst of output changes (Bluetooth connecting) is handled once, after this
STALL_SECONDS = 1.5             # s: an output that holds sound this long without playing any is reopened
MAX_RECOVERIES = 3              # reopenings in a row (without RECOVERED_AFTER of good sound) before giving up
RECOVERED_AFTER = 2.0           # s of sound played after a reopening that count as "working again"
RATES = (48000, 44100)          # tried when an output refuses its own sample rate
RUNNING_DRY = 0.012             # s of sound left: the last ms kept back by the limiter wait no longer for the next song
LET_GO_AFTER = 1.0              # s: an output nothing plays on is closed after this (the next song usually starts sooner)
SHORT_TURN, LONG_TURN = 0.0005, 0.005   # s: Python's turns while something plays, and its usual ones
BUSY_RETRY = 60.0               # s: a chosen output that refused to open (another app holds it) is tried again after this
FLAT = tuple(float(g) for g in PRESETS['Flat'])

FLOAT, INT16 = 'float', 'int16'

# Player states, as sent in 'state' events
STOPPED, CONNECTING, PLAYING, PAUSED = 'stopped', 'connecting', 'playing', 'paused'


@dataclass(frozen=True)
class Device:
    """A sound output as the Feeder sees it. ``id`` is stable for one device."""
    id: bytes
    name: str
    rate: int | None = None     # its own (preferred) sample rate; None: not asked yet (``QtBackend.own_rate``)


@dataclass(frozen=True)
class SinkFormat:
    rate: int
    sample: str = FLOAT         # FLOAT or INT16
    channels: int = stream.CHANNELS

    @property
    def frame_bytes(self) -> int:
        return self.channels * (4 if self.sample == FLOAT else 2)

    @property
    def bytes_per_second(self) -> int:
        return self.rate * self.frame_bytes


class NoSoundOutput(MultitoolError):
    """There is no sound output, or it cannot be opened."""


def describe(fmt: SinkFormat) -> str:
    """'float stereo at 48000 Hz', for the log."""
    return f'{fmt.sample} {"stereo" if fmt.channels == 2 else "mono"} at {fmt.rate} Hz'


def to_int16(data: bytes) -> bytes:
    """float32 samples → 16-bit samples, for an output that refuses float."""
    import numpy as np                  # only needed for 16-bit outputs
    samples = np.frombuffer(data, dtype='<f4')
    return (np.clip(samples, -1.0, 1.0) * 32767.0).astype('<i2').tobytes()


def to_output(data: bytes, fmt: SinkFormat) -> bytes:
    """Decoded float32 stereo bytes in the output's format: unchanged for a float stereo output (the
    usual case), the two channels mixed for a mono one, 16-bit for one that refuses float."""
    if fmt.channels == stream.CHANNELS and fmt.sample == FLOAT:
        return data
    if fmt.channels == 1:
        import numpy as np
        stereo = np.frombuffer(data, dtype='<f4').reshape(-1, stream.CHANNELS)
        data = stereo.mean(axis=1, dtype=np.float32).astype('<f4').tobytes()
    return to_int16(data) if fmt.sample == INT16 else data


def _load_eq():
    """The equalizer module. Importing it loads numpy; scipy (1.0-1.4 s on Windows) only loads when a band leaves 0 dB
    (``eq.load_filters``). ``AudioOutput`` loads both early on a background thread (``_preload_eq``), so the sound thread
    rarely has to wait."""
    from . import eq
    return eq


def _preload_numpy():
    try:
        _load_eq()
    except Exception:                       # noqa: BLE001
        pass                                # said plainly at the first Play


def _preload_eq():
    try:
        _load_eq().load_filters()
    except Exception:                       # noqa: BLE001  (a missing or broken scipy)
        pass                                # the Feeder tries again when it needs it, and says so plainly


class Feeder:
    """The playing logic (see the module text). Only ``post`` and the read-only attributes
    (``position``, ``state``) may be used from other threads; everything else runs in ``tick``."""

    def __init__(self, backend, notify=None, *, decoder=stream.Decoder, buffer_ms: int = BUFFER_MS,
                 clock=time.monotonic, log=None):
        self.tap = None                         # the visualizer's (soundtap.SoundTap), while it is seen
        self.backend = backend          # set later by AudioOutput, on the sound thread
        self.notify = notify or (lambda kind, value: None)   # notify(kind, value), from the sound thread
        self._make_decoder = decoder
        self._buffer_ms = buffer_ms
        self._clock = clock
        self._log = log or (lambda text: None)
        self._commands: queue.SimpleQueue = queue.SimpleQueue()
        self._wake_lock = threading.Lock()
        self._asleep = False            # the sound thread stopped ticking (try_sleep); the next post wakes it
        self.wake = lambda: None        # set by the sound thread: start ticking again (called from the posting thread)
        self.filters_loading = lambda: False    # set by AudioOutput: scipy is loading on a background thread
        self._sink = None
        self._device: Device | None = None
        self._format: SinkFormat | None = None
        self._decoder: stream.Decoder | None = None
        self._stopping: list[threading.Thread] = []   # old decoders being stopped off this thread; close waits (V8.6.1)
        self._path = None
        self._next = None               # (path, token): what plays after this song without a gap, or None
        self._ahead: stream.Decoder | None = None       # the next song's decoder, started once this song is decoded
        self._join_at = None            # sink bytes written when the next song's sound began (not heard yet), or None
        self._joining = None            # (path, token) of that song, while _join_at is set
        self._pending = b''             # converted sound the sink did not take yet
        self._written = 0               # sink bytes written since the song (or seek) started
        self._was_idle = False
        self._start = 0.0               # song position (s) where the current decoder started
        self._volume = 1.0
        self._fade = 1.0                # the sleep timer's, on top of the volume
        self._old_until = None          # sink bytes written before the volume went down in a pause (see _do_volume)
        self._old_place = False         # moved to another place in a pause: what waits in the output is not to be heard any more
        self._eq = None                 # eq.Equalizer for the song being played (EQ off: it only applies the volume)
        self._held_back = 0.0           # dB the song is turned down to make room for a boost, as last told to the page
        self._eq_gains = FLAT           # the sliders, in dB
        self._eq_freqs = tuple(float(f) for f in BANDS)     # their frequencies, Hz (3 to 20 bands since V5.0)
        self._eq_on = False             # off until the page says otherwise
        self._eq_limiter = True         # the limiter while the EQ is on (V5.0: the owner can switch it off)
        self._eq_waiting = False        # bands asked for wait for scipy, which is still loading (V8.6.1)
        self._device_check_at = None    # when to look at the outputs again (after DEVICE_SETTLE)
        self._wanted = None             # (id, name) of the output the owner chose (v.8.8.0); None: the system default
        self._fallback = False          # the chosen output is missing and the system default plays meanwhile
        self._busy_until = None         # the chosen output refused to open: skipped until then (or the next change)
        self._listing = False           # the page wants the list of outputs (sent again after every change)
        self._last_position_event = None
        self._seek_wanted = None        # a merged seek waiting for SEEK_EVERY to pass (V8.6.2)
        self._seek_at = None            # when the last seek started a decoder
        self._dropouts = 0
        self._read = 0                  # decoder bytes taken since the song (or seek) started
        self._played = 0                # sink bytes heard since then
        self._progress_at = 0.0         # when the output last played something
        self._quiet_since = None        # when the playing stopped with the output still open (closed after LET_GO_AFTER)
        self._recoveries = 0            # output reopenings in a row without RECOVERED_AFTER of good sound
        self.position = 0.0
        self.state = STOPPED
        self.closed = False

    # --- commands (any thread) -----------------------------------------------------------------
    def post(self, command: str, *args):
        """Queue a command for the sound thread: play(path, start), next(path or None, token), pause, resume, seek(seconds),
        volume(0..1), eq(gains, on[, freqs, limiter]), output(id or None, name), outputs, stop, devices_changed, close.
        Wakes the sound thread if it was sleeping."""
        with self._wake_lock:
            self._commands.put((command, args))
            wake, self._asleep = self._asleep, False
        if wake:
            self.wake()

    def try_sleep(self) -> bool:
        """Called on the sound thread after a tick: True when nothing needs ticks until the next command (stopped with
        the output closed, or paused, nothing queued, no output check or equalizer setting waiting), so the thread may
        stop its timer.
        ``post`` then calls ``wake``. Under the lock, so a command posted at the same moment is never missed."""
        with self._wake_lock:
            self._asleep = (self.state in (STOPPED, PAUSED) and self._device_check_at is None
                            and not self._eq_waiting and self._seek_wanted is None and self._commands.empty()
                            and not (self.state == STOPPED and self._sink is not None))
            return self._asleep

    # --- the sound thread ----------------------------------------------------------------------
    def tick(self):
        """Do queued commands, then keep the sink topped up. Called every TICK_MS on the sound thread."""
        while True:
            try:
                command, args = self._commands.get_nowait()
            except queue.Empty:
                break
            self._safely(getattr(self, '_do_' + command), *args)
        if self._seek_wanted is not None and self._clock() - self._seek_at >= SEEK_EVERY:
            seconds, self._seek_wanted = self._seek_wanted, None
            self._safely(self._do_seek, seconds)
        if self._device_check_at is not None and self._clock() >= self._device_check_at:
            self._device_check_at = None
            if self._listing:
                self._safely(self._do_outputs)
            self._safely(self._check_device)
        if self._eq_waiting:
            self._safely(self._apply_eq)
        if self.state == PLAYING:
            self._safely(self._feed)
        if self.state != STOPPED or self._sink is None:
            self._quiet_since = None
        elif self._quiet_since is None:
            self._quiet_since = self._clock()
        elif self._clock() - self._quiet_since >= LET_GO_AFTER:
            self._close_sink()          # the list is over: an open output can keep the computer and headphones awake

    def _safely(self, action, *args):
        try:
            action(*args)
        except MultitoolError as error:
            self._fail(str(error))

    def _do_play(self, path, start=0.0):
        self._seek_wanted = self._next = None
        self._stop_decoder()
        paused = self._sink if self.state == PAUSED else None
        self._path = path
        self._recoveries = 0
        self._ensure_sink()
        if paused is not None and self._sink is paused:
            self._empty_sink()
        self._begin(start)

    def _do_next(self, path=None, token=0):
        """What plays after this song, joined to it without a gap (None: nothing, the song just ends). Sent again whenever
        that changes; ``play`` forgets it. If the join is already in the sink it is too late: ``joined`` then carries the
        old token, and the page starts the right song."""
        if self._ahead is not None and (self._next is None or path != self._next[0]):
            self._let_go(self._ahead)
            self._ahead = None
        self._next = (path, token) if path is not None else None

    def _do_pause(self):
        if self.state == PLAYING and self._sink:
            self._sink.suspend()
            self._set_state(PAUSED)

    def _do_resume(self):
        if self.state != PAUSED:
            return
        if self._sink is not None:
            if self._old_place:
                self._empty_sink()
            else:
                self._sink.resume()
            self._progress_at = self._clock()
            self._set_state(PLAYING)
        elif self._path is not None:            # held (the output went away): open whatever output there is now
            at = self.position
            self._recoveries = 0
            if self._open_or_hold(at):
                self._begin(at)

    def _do_seek(self, seconds):
        if self._path is None or self.state not in (PLAYING, PAUSED):
            return
        if self._sink is None:                  # held: only remember the new place for when Play is pressed
            self._start = max(0.0, float(seconds))
            self._set_position(self._start, force=True)
            return
        # Each seek starts an ffmpeg (and stops one in the background). Seeks closer together than SEEK_EVERY (an
        # arrow key held on the slider sends ~30 a second) are merged: the newest waits and ``tick`` starts it once
        # SEEK_EVERY has passed. A single seek after a quiet moment starts at once.
        now = self._clock()
        if self._seek_at is not None and now - self._seek_at < SEEK_EVERY:
            self._seek_wanted = seconds
            self._set_position(max(0.0, float(seconds)), force=True)
            return
        self._seek_wanted = None
        self._seek_at = now
        self._stop_decoder()
        self._old_place = self.state == PAUSED
        self._begin(seconds, keep_state=True)

    def _do_volume(self, value, fade=1.0):
        self._volume = max(0.0, min(1.0, float(value)))
        self._fade = float(fade)
        if self._eq is not None:
            before = self._eq.level
            self._eq.set_volume(self._volume, self._fade)
            if self.state == PAUSED and self._sink is not None:
                self._quieter_in_a_pause(before)
        self._tell_held_back()

    def _quieter_in_a_pause(self, before: float):
        """Up to 50 ms at the old volume wait in the paused output: muted now, they must not be heard when Play goes on.
        The output itself plays that rest quieter, then the full level again (``_feed``)."""
        now = self._eq.settle_level()
        if self._old_until is None:
            self._old_until = [self._written + len(self._pending) + self._eq.held * self._format.frame_bytes, before]
        if self._old_until[1] > 0:
            self._sink.set_volume(min(1.0, now / self._old_until[1]))

    @property
    def volume(self) -> float:
        """The volume asked for (0..1), the sleep timer's fade included."""
        return self._volume * self._fade

    def _tell_held_back(self):
        """Tell the page how far the song is turned down to make room for the equalizer's boost, when that changed."""
        db = 0.0
        if self._eq_on and any(gain > 0 for gain in self._eq_gains):
            try:                        # from the settings, not from the running equalizer: it also counts while stopped
                eq = _load_eq()
            except ImportError:
                return                  # said plainly at the next Play
            rate = self._format.rate if self._format else RATES[0]
            db = -eq.level_db(-eq.preamp_db(self._eq_gains, rate, self._eq_freqs), self._volume, self._eq_limiter)
        if db != self._held_back:
            self._held_back = db
            self.notify('held_back', db)

    def _do_eq(self, gains, on, freqs=None, limiter=True):
        """New equalizer settings: gains in dB, on or off, and (V5.0) the bands' frequencies (None = the standard ten)
        and whether the limiter is on. Heard within about 0.1 s: the sink holds 40 ms, and the equalizer spreads the
        change over 50 ms so it does not click (new, removed and retuned bands too). Turning it off ramps the sliders
        to flat; once that has finished only the volume is applied."""
        freqs = tuple(float(f) for f in (freqs if freqs is not None else BANDS))
        if len(freqs) != len(gains):
            raise ValueError(f'{len(gains)} gains for {len(freqs)} bands')
        self._eq_gains, self._eq_freqs = tuple(float(g) for g in gains), freqs
        self._eq_on, self._eq_limiter = bool(on), bool(limiter)
        self._apply_eq()

    def _apply_eq(self):
        """Hand the settings to the running equalizer. A band leaving 0 dB needs scipy's filters (V8.6.1): while they
        are still loading on the background thread the bands stay as they are and the sound plays on, and ``tick``
        tries again until they are loaded (then the usual 50 ms ramp), instead of stopping the sound thread for a
        second. With no background load under way they are loaded here (in practice only when scipy is missing: the
        plain NO_SCIPY message)."""
        self._eq_waiting = False
        self._tell_held_back()
        if self._eq is None:
            return
        self._eq.set_limiter(self._eq_on and self._eq_limiter)
        target = self._eq_target()
        if any(target) and not self._filters_ready():
            self._eq_waiting = True
            return
        self._eq.set_bands(self._eq_freqs, target)

    def _filters_ready(self) -> bool:
        try:
            eq = _load_eq()
            if eq.filters_ready():
                return True
            if self.filters_loading():
                return False
            eq.load_filters()
            return True
        except Exception:                   # ImportError, or a broken install: a plain message, never a silent drop
            raise MultitoolError(texts.NO_SCIPY) from None

    def _do_stop(self):
        self._seek_wanted = self._next = None
        self._stop_decoder()
        self._close_sink()
        self._path = None
        self._set_state(STOPPED)

    def _do_close(self, done=None):
        self._do_stop()
        deadline = time.monotonic() + 10        # no ffmpeg may outlive the Player (one stop takes ~0.3 s)
        for thread in self._stopping:
            thread.join(max(0.0, deadline - time.monotonic()))
        self._stopping = []
        self.closed = True
        if done is not None:
            done.set()

    def _do_devices_changed(self):
        """The list of outputs changed. Look at it once the burst of changes is over: a Bluetooth output
        connecting can send several in a row, and macOS reports a reconnecting device in two steps."""
        self._device_check_at = self._clock() + DEVICE_SETTLE
        self._busy_until = None             # a chosen output that refused to open gets another try

    def _do_output(self, device_id=None, name=''):
        """The owner chose the Player's output (``device_id`` None: follow the system default). Playing: it moves there
        at once, from the same place (the gap is the output's restart). Paused: the output is let go and the chosen one
        opens at the next Play, at the same place. Stopped: the next Play opens it."""
        self._wanted = (bytes(device_id), str(name)) if device_id else None
        self._fallback = False
        self._busy_until = None
        if self._sink is None:
            return
        new, fallback = self._target()
        if new is not None:
            self._note_fallback(fallback, new)
        if new is not None and new.id == self._device.id:
            return
        if self.state == PLAYING:
            self._log(f'Sound output chosen: {new.name if new else "none"}; moving playback there.')
            self._recoveries = 0
            self._reopen()
        elif self.state == PAUSED:
            at = self.position
            self._stop_decoder()
            self._close_sink()
            self._start = at
            self._set_position(at, force=True)
        else:
            self._close_sink()

    def _do_outputs(self):
        """Send the list of outputs (id, name) to the page; from now on it is sent again after every change."""
        self._listing = True
        self.notify('outputs', [(device.id, device.name) for device in self.backend.outputs()])

    def _target(self):
        """The output to play on and whether it is only a stand-in: the chosen one if it is connected, else the system
        default (a stand-in when an output was chosen). The device may be None (no output at all). A chosen output that
        refused to open is skipped for ``BUSY_RETRY`` seconds (or until the outputs change)."""
        if self._busy_until is not None and self._clock() >= self._busy_until:
            self._busy_until = None
        if self._wanted is not None and self._busy_until is None:
            for device in self.backend.outputs():
                if device.id == self._wanted[0]:
                    return device, False
        return self.backend.default_output(), self._wanted is not None

    def _note_fallback(self, fallback, device):
        """Say it once when the chosen output is missing (or refused to open) and another plays meanwhile, and once
        when it is back."""
        if fallback and not self._fallback:
            busy = self._busy_until is not None
            self._log(f'The chosen sound output {self._wanted[1]} is {"busy" if busy else "not connected"}; '
                      f'using {device.name} meanwhile.')
            words = texts.CHOSEN_BUSY if busy else texts.CHOSEN_MISSING
            self.notify('note', (words.format(name=self._wanted[1], using=device.name), True))
        elif not fallback and self._fallback and self._wanted is not None:
            self._log(f'The chosen sound output {self._wanted[1]} is back.')
            self.notify('note', (texts.CHOSEN_BACK.format(name=self._wanted[1]), False))
        self._fallback = fallback

    def _check_device(self):
        """Act only if the output to play on (the chosen one, else the system default) is now another device, or ours
        went away with nothing to replace it (playback is then held, with a message)."""
        if self._sink is None:
            return                      # nothing open: the next Play opens whatever is the default then
        new, fallback = self._target()
        if new is not None and new.id == self._device.id:
            return                      # no real change (a device only appeared, for example)
        if self.state not in (PLAYING, PAUSED):
            self._close_sink()          # the next Play opens the new default
            return
        if new is None:
            if not self.backend.has_output(self._device):
                self._hold(texts.DISCONNECTED.format(name=self._device.name))
            return                      # ours is still there: keep using it
        self._log(f'Sound output changed to {new.name}; moving playback there.')
        self._recoveries = 0
        self._reopen()

    # --- when the output goes wrong ---------------------------------------------------------------
    def _reopen(self):
        """Close the output and open the system's default again, carrying on at the same place (paused
        stays paused). If no output can be opened, playback is held with a message."""
        at, paused = self.position, self.state == PAUSED
        self._stop_decoder()
        self._close_sink()
        if not self._open_or_hold(at):
            return
        self._begin(at)
        if paused:
            self._do_pause()

    def _open_or_hold(self, at) -> bool:
        try:
            self._ensure_sink()
            return True
        except NoSoundOutput as error:
            self._hold(str(error), at)
            return False

    def _recover(self, reason):
        """The output reported an error or stopped taking sound: reopen it, a few times at most."""
        self._recoveries += 1
        if self._recoveries > MAX_RECOVERIES:
            self._log(f'{reason} It was reopened {MAX_RECOVERIES} times without success.')
            self._hold(texts.NOT_RESPONDING.format(name=self._device.name))
            return
        self._log(f'{reason} Reopening it ({self._recoveries} of {MAX_RECOVERIES}).')
        self._reopen()

    def _hold(self, message, at=None):
        """Stop sending sound but keep the song and the place, paused, so Play carries on (on whatever
        output the computer has by then). Used when no output can be opened."""
        at = self.position if at is None else at
        self._stop_decoder()
        self._close_sink()
        self._recoveries = 0
        self._start = at
        self._set_position(at, force=True)
        self._set_state(PAUSED)
        self._log(message)
        self.notify('error', message)

    # --- helpers -------------------------------------------------------------------------------
    def _formats(self, device):
        """What to ask the output for, best first: float, else 16-bit; its own rate, else 48 or 44.1 kHz;
        stereo, else mono. ffmpeg resamples to the rate that was accepted, so nothing plays at the wrong speed."""
        own_rate = device.rate or self.backend.own_rate(device)
        for channels in (stream.CHANNELS, 1):
            for rate in dict.fromkeys((own_rate, *RATES)):
                for sample in (FLOAT, INT16):
                    yield SinkFormat(rate, sample, channels)

    def _empty_sink(self):
        """A paused output still holds the last moment of what it played. Another song, or another place, must not begin with that (v.9.1.2)."""
        self._old_place = False
        self._old_until = None
        try:
            self._sink.restart()
        except NoSoundOutput:
            self._close_sink()
            self._ensure_sink()                 # (a new one is empty too)

    def _ensure_sink(self):
        """Open the output to play on (the chosen one, else the system default) if no sink is open, or if that is now
        another one. Raises NoSoundOutput if there is none or it cannot be opened."""
        if self._sink is not None and self._wanted is not None and self._device.id == self._wanted[0]:
            return                              # the chosen output is open (no need to list the outputs)
        device, fallback = self._target()
        if device is None:
            self._close_sink()
            raise NoSoundOutput(texts.NO_OUTPUT)
        if self._sink is not None and device.id == self._device.id:
            self._note_fallback(fallback, device)
            return
        self._close_sink()
        self._set_state(CONNECTING)           # a Bluetooth output can take ~2 s to open
        self.notify('device', device.name)
        try:
            sink, fmt = self._open(device)
        except NoSoundOutput:
            # the chosen output is there but will not open (another app may hold it alone): the default stands in,
            # as for a missing one; the chosen one is tried again later (BUSY_RETRY) or when the outputs change
            default = self.backend.default_output() if self._wanted is not None and not fallback else None
            if default is None or default.id == device.id:
                raise
            self._busy_until = self._clock() + BUSY_RETRY
            device, fallback = default, True
            self.notify('device', device.name)
            sink, fmt = self._open(device)
        self._sink, self._device, self._format = sink, device, fmt
        startlog.note('sound output open')
        self._log(f'Sound output: {device.name}, {describe(fmt)}.')
        self.notify('format', fmt)
        self._note_fallback(fallback, device)       # after "Connecting to …", so the page shows it last

    def _open(self, device):
        """A sink on this output in the best format it takes: (sink, format). Raises NoSoundOutput if it takes none."""
        for fmt in self._formats(device):
            buffer_bytes = fmt.bytes_per_second * self._buffer_ms // 1000
            buffer_bytes -= buffer_bytes % fmt.frame_bytes
            try:
                return self.backend.open(device, fmt, buffer_bytes), fmt
            except MultitoolError as error:
                self._log(f'{device.name} refused {describe(fmt)}: {error}')
        raise NoSoundOutput(texts.OUTPUT_COULD_NOT_OPEN.format(name=device.name))

    def _begin(self, start, keep_state=False):
        """Start decoding at ``start`` seconds into the open sink."""
        start = max(0.0, float(start))
        self._eq = self._make_eq(self._eq_target(), self._eq_on and self._eq_limiter)     # fresh memory at every start
        self._tell_held_back()
        self._decoder = self._make_decoder(self._path, self._format.rate, start).start()
        self._start = start
        # Up to BUFFER_MS of the old position may still be in the sink: it plays out first, and the
        # position maths below ignores it (played = written - buffered, never below 0).
        self._written = 0
        if self._old_until is not None:
            self._old_until[0] = 0
        self._read = 0
        self._played = 0
        self._progress_at = self._clock()
        self._was_idle = False
        self._pending = b''
        self._last_position_event = None
        self._set_position(start, force=True)
        if not (keep_state and self.state == PAUSED):
            self._set_state(PLAYING)

    def _feed(self):
        self._prepare_next()
        sink, fmt, decoder = self._sink, self._format, self._decoder
        error = sink.error()
        if error:
            self._recover(f'The sound output {self._device.name} reported a problem ({error}).')
            return
        idle = sink.state() == 'idle'
        if idle and not self._was_idle and self._written and not decoder.finished:
            self._dropouts += 1
            self._log(f'Sound dropout {self._dropouts}: the output ran dry (the computer was busy).')
        self._was_idle = idle
        if sink.buffered() <= 0:
            self._progress_at = self._clock()   # nothing waiting to be played: the output cannot be stuck
        free = sink.free()
        while free >= fmt.frame_bytes:
            if not self._pending:
                want = free // fmt.frame_bytes * stream.FRAME_BYTES
                data = decoder.read(want)
                if not data and self._may_join():
                    data = self._ahead.read(want)
                    if data:
                        self._join()
                        decoder = self._decoder
                if data:
                    self._read += len(data)
                    data = self._equalize(data)
                elif self._eq.held and decoder.finished and not self._waits_for_next(sink, fmt):
                    data = self._eq.flush().tobytes()       # the last few ms, which the limiter kept back
                else:
                    break
                if not data:
                    continue                                # all of it kept back: the limiter looks ahead first
                tap = self.tap
                if tap is not None:
                    tap.push(data)
                self._pending = to_output(data, fmt)
            taken = sink.write(self._pending[:free - free % fmt.frame_bytes])
            if taken <= 0:
                break
            self._written += taken
            self._pending = self._pending[taken:]
            free -= taken
        buffered = sink.buffered()
        if (tap := self.tap) is not None:
            tap.heard((len(self._pending) + buffered) // fmt.frame_bytes, fmt.rate)
        if self._old_until is not None and self._written - buffered >= self._old_until[0]:
            self._old_until = None              # what was at the old volume has been played
            sink.set_volume(1.0)
        played = max(0, self._written - buffered)
        now = self._clock()
        if played > self._played:
            self._played, self._progress_at = played, now
            if played >= RECOVERED_AFTER * fmt.bytes_per_second:
                self._recoveries = 0
        elif buffered > 0 and sink.state() != 'suspended' and now - self._progress_at > STALL_SECONDS:
            self._recover(f'The sound output {self._device.name} stopped taking sound.')
            return
        if self._join_at is not None and self._seek_wanted is None and self._written - buffered >= self._join_at:
            played = self._joined_heard(buffered)
        if self._seek_wanted is not None:
            return                              # the place is already the one asked for; ``tick`` goes there in a moment
        self._set_position(self._start + played / fmt.bytes_per_second)
        if decoder.finished and not self._pending and (buffered <= 0 or sink.state() == 'idle'):
            if self._join_at is not None:       # idle with a last bit the output never counts as played
                self._joined_heard(0)
                return
            if decoder.error:
                details = getattr(decoder, 'details', '')
                if details:
                    self._log(f'ffmpeg said: {details}')
                self._fail(str(decoder.error))
                return
            if self._start == 0 and self._read == 0:
                self._fail(texts.EMPTY.format(name=Path(str(self._path)).name))
                return
            if self._may_join() and not self._ahead.finished:
                self._join()                    # the next song is late (a slow drive): it starts as soon as it has sound
                self._joined_heard(0)
                return
            self._set_position(self.position, force=True)
            self._stop_decoder()
            self._set_state(STOPPED)
            self.notify('ended', self._path)

    def _prepare_next(self):
        """Start decoding the next song once this one is fully decoded (at most a second of it is still to be heard)."""
        if self._next is not None and self._ahead is None and self._join_at is None and self._decoder.decoded:
            self._ahead = self._make_decoder(self._next[0], self._format.rate, 0.0).start()

    def _may_join(self) -> bool:
        """This song was read to its end without a problem and the next one is being decoded. Not while a seek waits
        (it goes back into this song), and not for a song that gave no sound at all (that is an error)."""
        return (self._ahead is not None and self._decoder.finished and not self._decoder.error
                and self._seek_wanted is None and (self._start > 0 or self._read > 0))

    def _waits_for_next(self, sink, fmt) -> bool:
        """The next song's first sound may still arrive in time to follow the last ms the limiter keeps back."""
        return (self._may_join() and not self._ahead.finished
                and sink.buffered() > RUNNING_DRY * fmt.bytes_per_second)

    def _join(self):
        """The next song's sound follows in the sink from here on. The equalizer carries on: its filters are still
        ringing with the end of this song. The song being heard stays this one until ``_joined_heard``."""
        self._let_go(self._decoder)
        self._decoder, self._ahead = self._ahead, None
        # what the limiter still keeps back belongs to the song before
        self._join_at = self._written + self._eq.held * self._format.frame_bytes
        self._joining = self._next
        self._read = 0

    def _joined_heard(self, buffered) -> int:
        """The song before has been heard to its last sample: count from the start of the new one and tell the page.
        Returns the sink bytes of the new song heard so far."""
        path, token = self._joining
        self._written -= self._join_at
        if self._old_until is not None:
            self._old_until[0] -= self._join_at
        self._played = played = max(0, self._written - buffered)
        self._progress_at = self._clock()
        self._path, self._start, self._next, self._join_at = path, 0.0, None, None
        self.notify('joined', token)
        self._set_position(played / self._format.bytes_per_second, force=True)
        return played

    def _eq_target(self):
        return self._eq_gains if self._eq_on else (0.0,) * len(self._eq_freqs)

    def _make_eq(self, gains, limiter=True):
        """An equalizer for the open output's sample rate (a new output device may have another rate). Flat, it needs
        only numpy; with a band off 0 dB it needs scipy's filters, and a song starting waits for them (V8.6.1)."""
        try:
            eq = _load_eq()
            if any(gains):
                eq.load_filters()
        except ImportError:
            raise MultitoolError(texts.NO_SCIPY) from None
        self._eq_waiting = False
        return eq.Equalizer(self._format.rate, stream.CHANNELS, gains, freqs=self._eq_freqs, limiter=limiter,
                            volume=self._volume, fade=self._fade)

    def _equalize(self, data: bytes) -> bytes:
        """Float32 stereo bytes through the equalizer and the volume."""
        import numpy as np
        samples = np.frombuffer(data, dtype='<f4').reshape(-1, stream.CHANNELS)
        return self._eq.process(samples).tobytes()

    def _set_position(self, seconds, force=False):
        self.position = seconds
        now = self._clock()
        if force or self._last_position_event is None or now - self._last_position_event >= POSITION_EVERY:
            self._last_position_event = now
            self.notify('position', seconds)

    def _set_state(self, state):
        if state != self.state:
            self.state = state
            self.notify('state', state)

    def _fail(self, message):
        self._seek_wanted = self._next = None
        self._stop_decoder()
        self._set_state(STOPPED)
        self.notify('error', message)

    def _stop_decoder(self):
        """Drop the decoder, and the next song's if it was started (``_next`` stays: it is started again in time)."""
        for decoder in (self._decoder, self._ahead):
            if decoder is not None:
                self._let_go(decoder)
        self._decoder = self._ahead = self._join_at = None
        self._eq = None
        self._eq_waiting = False
        self._pending = b''

    def _let_go(self, decoder):
        """Stop a decoder. A real one is stopped on a helper thread (``stop_in_background``: the process-tree kill
        takes ~240 ms on Windows); ``_do_close`` waits for those. Decoders without it (the tests' stand-ins) stop here."""
        later = getattr(decoder, 'stop_in_background', None)
        if later is None:
            decoder.stop()
        else:
            self._stopping = [thread for thread in self._stopping if thread.is_alive()]
            self._stopping.append(later())

    def _close_sink(self):
        if self._sink is not None:
            try:
                self._sink.close()
            finally:
                self._sink, self._device, self._format = None, None, None
                self._old_until = None
                self._old_place = False
                self._written = 0


# --- Qt: the real sound output -------------------------------------------------------------------
# QtMultimedia is imported inside the backend, so it loads only when the Player first plays.

class QtSink:
    """One open ``QAudioSink`` in push mode, as the Feeder uses it. Lives on the sound thread."""

    _STATES = {'ActiveState': 'active', 'IdleState': 'idle', 'SuspendedState': 'suspended',
               'StoppedState': 'stopped'}
    _FATAL = ('OpenError', 'IOError', 'FatalError')     # UnderrunError only means "ran dry" (idle)

    def __init__(self, sink, device):
        self._sink, self._io = sink, device

    def free(self) -> int:
        return max(0, self._sink.bytesFree())

    def buffered(self) -> int:
        return max(0, self._sink.bufferSize() - self._sink.bytesFree())

    def write(self, data: bytes) -> int:
        return max(0, int(self._io.write(data)))

    def state(self) -> str:
        return self._STATES.get(self._sink.state().name, 'stopped')

    def error(self) -> str:
        name = self._sink.error().name
        return name if name in self._FATAL else ''

    def suspend(self):
        self._sink.suspend()

    def resume(self):
        self._sink.resume()

    def restart(self):
        """Throw away what waits in it, and take sound again (6 to 9 ms, measured)."""
        self._sink.reset()
        self._sink.setVolume(1.0)
        self._io = self._sink.start()
        problem = self._sink.error().name
        if self._io is None or problem != 'NoError':
            raise NoSoundOutput(f'could not start again ({problem})')

    def set_volume(self, value: float):
        """Only for what is left in the sink at an older volume (``Feeder._quieter_in_a_pause``); else always 1."""
        self._sink.setVolume(value)

    def close(self):
        """Stop and free the sink now, on the sound thread (the last reference goes here)."""
        self._sink.stop()
        self._sink = self._io = None


class QtBackend:
    """The computer's sound outputs through Qt Multimedia. Create it on the sound thread: the
    outputs-changed signal is delivered there."""

    def __init__(self, on_change=None):
        from PySide6.QtMultimedia import QMediaDevices
        self._media = QMediaDevices()
        if on_change:
            self._media.audioOutputsChanged.connect(on_change)
        self._qt_devices = {}

    def has_output(self, device: Device) -> bool:
        """Is this output still connected?"""
        from PySide6.QtMultimedia import QMediaDevices
        return any(bytes(output.id()) == device.id for output in QMediaDevices.audioOutputs())

    def outputs(self) -> list[Device]:
        """Every connected output (v.8.8.0: the owner can choose one for the Player)."""
        from PySide6.QtMultimedia import QMediaDevices
        found = []
        for qt_device in QMediaDevices.audioOutputs():
            if qt_device.isNull():
                continue
            key = bytes(qt_device.id())
            self._qt_devices[key] = qt_device
            found.append(Device(key, qt_device.description()))
        return found

    def default_output(self) -> Device | None:
        from PySide6.QtMultimedia import QMediaDevices
        device = QMediaDevices.defaultAudioOutput()
        if device.isNull():
            return None
        key = bytes(device.id())
        self._qt_devices[key] = device
        return Device(key, device.description())

    def own_rate(self, device: Device) -> int:
        """The output's preferred sample rate. Asked only for the output about to be opened (v.8.13.4): some drivers take
        over half a second to answer, and Qt stops all of Python meanwhile. Asking every output for the list in the menu
        froze the window for that long at each start."""
        return self._qt_devices[device.id].preferredFormat().sampleRate() or 48000

    def open(self, device: Device, fmt: SinkFormat, buffer_bytes: int) -> QtSink:
        from PySide6.QtMultimedia import QAudioFormat, QAudioSink
        qt_device = self._qt_devices[device.id]
        qt_format = QAudioFormat()
        qt_format.setSampleRate(fmt.rate)
        qt_format.setChannelCount(fmt.channels)
        qt_format.setSampleFormat(QAudioFormat.SampleFormat.Float if fmt.sample == FLOAT
                                  else QAudioFormat.SampleFormat.Int16)
        if not qt_device.isFormatSupported(qt_format):
            raise NoSoundOutput(f'{fmt.sample} at {fmt.rate} Hz is not supported')
        sink = QAudioSink(qt_device, qt_format)
        sink.setBufferSize(buffer_bytes)
        io = sink.start()
        # Compare by name: in PySide6 6.12 sink.error() is not the same enum type as QAudio.Error,
        # so `sink.error() != QAudio.Error.NoError` is always True.
        problem = sink.error().name
        if io is None or problem != 'NoError':
            sink.stop()
            raise NoSoundOutput(f'could not start ({problem})')
        return QtSink(sink, io)


class _SoundThreadWorker(QObject):
    """Lives on the sound thread: creates the backend there and ticks the Feeder every TICK_MS while there is something
    to do. When the Feeder has nothing to do (stopped or paused) the timer stops, so an idle Player does not wake the
    computer 200 times a second; the next command wakes it through ``_wake`` (V8.6.1)."""
    event = Signal(str, object)
    _wake = Signal()

    def __init__(self, feeder, backend_factory):
        super().__init__()
        self.feeder, self._backend_factory, self._timer = feeder, backend_factory, None
        self._closing = False
        self._wake.connect(self._woken, Qt.ConnectionType.QueuedConnection)    # runs on the sound thread
        feeder.wake = self._wake.emit

    @Slot()
    def setup(self):
        self.feeder.backend = self._backend_factory(lambda *_: self.feeder.post('devices_changed'))
        # numpy applies the volume: loaded now, in the background, so the first Play does not wait for it
        threading.Thread(target=_preload_numpy, name='player-numpy-import', daemon=True).start()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)

    @Slot()
    def _tick(self):
        self.feeder.tick()
        if self.feeder.try_sleep():
            self._timer.stop()

    @Slot()
    def _woken(self):
        """A command arrived while the timer slept: carry it out now and tick again."""
        if self._timer is None or self._closing:
            return
        if not self._timer.isActive():
            self._timer.start(TICK_MS)
        self._tick()

    @Slot()
    def shutdown(self):
        """Stop the timer and free the sink on this thread (Qt warns if it happens elsewhere)."""
        self._closing = True
        if self._timer is not None:
            self._timer.stop()
        self.feeder.post('close')
        self.feeder.tick()
        self.feeder.backend = None


_sounding: set[int] = set()                     # the outputs that play now


def sounding() -> bool:
    """Whether something plays now, so that long work can give way."""
    return bool(_sounding)


def _let_sound_go_first(output, on: bool):
    """While something plays, Python goes from one thread to the next ten times as often (v.9.0.1). The sound thread needs its turn many times for
    every few ms of sound; beside long work of another thread (a DJ set being put in order) each turn could take 5 ms, and the output ran dry: a pop."""
    (_sounding.add if on else _sounding.discard)(id(output))
    sys.setswitchinterval(SHORT_TURN if _sounding else LONG_TURN)


class AudioOutput(QObject):
    """Plays songs on a sound thread of its own. Commands return at once; what happens
    arrives as signals on the GUI thread. Call ``close()`` before the window goes away."""
    state_changed = Signal(str)          # STOPPED, CONNECTING, PLAYING, PAUSED
    position_changed = Signal(float)     # seconds, about 10 times a second while playing
    ended = Signal(object)               # the path that played to its end, with nothing joined to it
    joined = Signal(int)                 # the song before ended and the one given to ``set_next`` plays (its token)
    error = Signal(str)                  # a message for the user; playback has stopped, or is held (paused)
    device_changed = Signal(str)         # name of the output being opened
    rate_changed = Signal(int)           # the sample rate of the output that was opened (V5.0: bands too high are off)
    outputs_listed = Signal(object)      # [(id bytes, name)]: the connected outputs (after ``list_outputs``, then on changes)
    held_back = Signal(float)            # dB the song is turned down to make room for the equalizer's boost (0: not at all)
    note = Signal(str, bool)             # a note for the owner that stops nothing, and whether it warns (chosen output)
    _shutdown = Signal()

    def __init__(self, parent=None, *, backend_factory=QtBackend, decoder=stream.Decoder, log=None, preload_eq=True, buffer_ms: int = BUFFER_MS):
        super().__init__(parent)
        self._feeder = Feeder(None, decoder=decoder, log=log, buffer_ms=buffer_ms)
        self._eq_thread = None
        self._feeder.filters_loading = lambda: self._eq_thread is not None and self._eq_thread.is_alive()
        if preload_eq:
            self.preload_eq()
        self._thread = QThread()
        self._thread.setObjectName('player-sound')
        self._worker = _SoundThreadWorker(self._feeder, backend_factory)
        self._feeder.notify = self._worker.event.emit
        self._worker.moveToThread(self._thread)
        self._worker.event.connect(self._dispatch)
        self._shutdown.connect(self._worker.shutdown, Qt.ConnectionType.BlockingQueuedConnection)
        self._thread.started.connect(self._worker.setup)
        self._thread.start(QThread.Priority.TimeCriticalPriority)

    def preload_eq(self):
        """Start loading the equalizer's maths (numpy, and scipy: 1.0-1.4 s on Windows) on a background thread, once, so
        the sound thread rarely waits for it. The Player calls it at the first Play, or earlier when the EQ is on
        (V6.05). A flat EQ does not wait for scipy at all (V8.6.1)."""
        if self._eq_thread is None:
            self._eq_thread = threading.Thread(target=_preload_eq, name='player-eq-import', daemon=True)
            self._eq_thread.start()

    @property
    def position(self) -> float:
        return self._feeder.position

    @property
    def state(self) -> str:
        return self._feeder.state

    def play(self, path, start: float = 0.0):
        self._feeder.post('play', path, start)

    def set_next(self, path, token: int):
        """What plays after the current song without a gap (``path`` None: nothing). Give it again after every change;
        ``play`` forgets it. ``joined(token)`` says when it has taken over."""
        self._feeder.post('next', path, token)

    def pause(self):
        self._feeder.post('pause')

    def resume(self):
        self._feeder.post('resume')

    def seek(self, seconds: float):
        self._feeder.post('seek', seconds)

    def set_tap(self, tap):
        """Who sees the sound as it is played (``soundtap.SoundTap``, v.8.35.0); None: nobody."""
        self._feeder.tap = tap

    @property
    def volume(self) -> float:
        """The volume the sound thread plays at (0..1)."""
        return self._feeder.volume

    def set_volume(self, value: float, fade: float = 1.0):
        """The volume (0..1), and the sleep timer's fade on top of it."""
        self._feeder.post('volume', value, fade)

    def set_eq(self, gains, on: bool, freqs=None, limiter: bool = True):
        """The equalizer: gains in dB, whether it is on, the bands' frequencies (None = ``eq_presets.BANDS``), and
        whether the limiter is on."""
        self._feeder.post('eq', tuple(gains), bool(on), tuple(freqs) if freqs is not None else None, bool(limiter))

    def set_output(self, device_id: bytes | None, name: str = ''):
        """Play on this output (v.8.8.0), or with ``device_id`` None follow the system default."""
        self._feeder.post('output', device_id, name)

    def list_outputs(self):
        """Ask for the connected outputs: they arrive through ``outputs_listed`` (again after every change)."""
        self._feeder.post('outputs')

    def stop(self):
        self._feeder.post('stop')

    def close(self):
        _let_sound_go_first(self, False)
        self._close()

    def _close(self):
        """Stop playing, kill ffmpeg, free the sound output and end the sound thread (waits)."""
        if self._thread.isRunning():
            self._shutdown.emit()
            self._thread.quit()
            self._thread.wait(5000)

    def _dispatch(self, kind, value):
        if kind == 'state':
            _let_sound_go_first(self, value == PLAYING)
        if kind == 'note':
            self.note.emit(*value)
            return
        if kind == 'format':
            self.rate_changed.emit(int(value.rate))
            return
        signal = {'state': self.state_changed, 'position': self.position_changed, 'ended': self.ended, 'joined': self.joined,
                  'error': self.error, 'device': self.device_changed, 'outputs': self.outputs_listed,
                  'held_back': self.held_back}.get(kind)
        if signal is not None:
            signal.emit(value)
