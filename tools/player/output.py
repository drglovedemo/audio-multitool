"""Sending decoded sound to the computer's sound output.

Three layers, so most of it can be tested without a sound card:

- ``Feeder`` (no Qt): the playing logic. It runs on the sound thread and is driven by ``tick()``
  every few milliseconds: it carries out commands (play, pause, seek, volume, stop), moves sound
  from the ``Decoder`` into the sink, works out the played position, notices the end of a song,
  and follows the system's default output. Commands come from any thread through ``post``.
- A **backend** (``QtBackend``, or a fake one in tests): finds the default output and opens sinks.
- ``AudioOutput`` (Qt): owns the sound thread (a ``QThread`` with a ``QTimer`` calling ``tick``)
  and turns the Feeder's events into Qt signals for the page.

Phase 0 findings this follows (PLAYER_ROADMAP.md): the sink is created, fed and freed on the sound
thread; its state is polled (PySide6 6.12 cannot deliver ``stateChanged``); Qt keeps playing to a
device after the system switched away from it, so the Feeder restarts the sink on the new default.
"""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal, Slot

from core.errors import MultitoolError

from . import stream
from .eq_presets import PRESETS

BUFFER_MS = 40                  # sink buffer: 20 ms was clean on both computers, 40 ms gives margin
TICK_MS = 5                     # how often the sound thread tops the sink up
POSITION_EVERY = 0.1            # seconds between position events
FLAT = tuple(float(g) for g in PRESETS['Flat'])
NO_SCIPY = ('The equalizer could not start because the “scipy” package is not installed. Install the '
            'app\'s requirements again (see the README), or switch the equalizer off.')

FLOAT, INT16 = 'float', 'int16'
NO_OUTPUT = ('No sound output found. Connect speakers or headphones, or choose a sound output in '
             'your computer\'s sound settings, then press Play again.')

# Player states, as sent in 'state' events
STOPPED, CONNECTING, PLAYING, PAUSED = 'stopped', 'connecting', 'playing', 'paused'


@dataclass(frozen=True)
class Device:
    """A sound output as the Feeder sees it. ``id`` is stable for one device."""
    id: bytes
    name: str
    rate: int                   # the device's own (preferred) sample rate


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


def to_int16(data: bytes) -> bytes:
    """float32 samples → 16-bit samples, for an output that refuses float."""
    import numpy as np                  # only needed for 16-bit outputs
    samples = np.frombuffer(data, dtype='<f4')
    return (np.clip(samples, -1.0, 1.0) * 32767.0).astype('<i2').tobytes()


def _load_eq():
    """The equalizer module. Importing it loads numpy and scipy (about 0.3 s), so it happens off the GUI
    thread, and ``AudioOutput`` starts it early (``_preload_eq``) so the sound thread rarely has to wait."""
    from . import eq
    return eq


def _preload_eq():
    try:
        _load_eq()
    except ImportError:
        pass                                # the Feeder tries again when it needs it, and says so plainly


class Feeder:
    """The playing logic (see the module text). Only ``post`` and the read-only attributes
    (``position``, ``state``) may be used from other threads; everything else runs in ``tick``."""

    def __init__(self, backend, notify=None, *, decoder=stream.Decoder, buffer_ms: int = BUFFER_MS,
                 clock=time.monotonic, log=None):
        self.backend = backend          # set later by AudioOutput, on the sound thread
        self.notify = notify or (lambda kind, value: None)   # notify(kind, value), from the sound thread
        self._make_decoder = decoder
        self._buffer_ms = buffer_ms
        self._clock = clock
        self._log = log or (lambda text: None)
        self._commands: queue.SimpleQueue = queue.SimpleQueue()
        self._sink = None
        self._device: Device | None = None
        self._format: SinkFormat | None = None
        self._decoder: stream.Decoder | None = None
        self._path = None
        self._pending = b''             # converted sound the sink did not take yet
        self._written = 0               # sink bytes written since the song (or seek) started
        self._was_idle = False
        self._start = 0.0               # song position (s) where the current decoder started
        self._volume = 1.0
        self._eq = None                 # eq.Equalizer for the song being played, only while the EQ is on
        self._eq_gains = FLAT           # the sliders, in dB
        self._eq_on = False             # off until the page says otherwise: sound passes untouched
        self._devices_changed = False
        self._last_position_event = None
        self._dropouts = 0
        self.position = 0.0
        self.state = STOPPED
        self.closed = False

    # --- commands (any thread) -----------------------------------------------------------------
    def post(self, command: str, *args):
        """Queue a command for the sound thread: play(path, start), pause, resume, seek(seconds),
        volume(0..1), eq(gains, on), stop, devices_changed, close."""
        self._commands.put((command, args))

    # --- the sound thread ----------------------------------------------------------------------
    def tick(self):
        """Do queued commands, then keep the sink topped up. Called every TICK_MS on the sound thread."""
        while True:
            try:
                command, args = self._commands.get_nowait()
            except queue.Empty:
                break
            try:
                getattr(self, '_do_' + command)(*args)
            except MultitoolError as error:
                self._fail(str(error))
        if self.state == PLAYING:
            self._feed()

    def _do_play(self, path, start=0.0):
        self._stop_decoder()
        if self.state == PAUSED and self._sink:
            self._sink.resume()
        self._path = path
        self._ensure_sink()
        self._begin(start)

    def _do_pause(self):
        if self.state == PLAYING and self._sink:
            self._sink.suspend()
            self._set_state(PAUSED)

    def _do_resume(self):
        if self.state == PAUSED and self._sink:
            self._sink.resume()
            self._set_state(PLAYING)

    def _do_seek(self, seconds):
        if self._path is None or self.state not in (PLAYING, PAUSED):
            return
        self._stop_decoder()
        self._begin(seconds, keep_state=True)

    def _do_volume(self, value):
        self._volume = max(0.0, min(1.0, float(value)))
        if self._sink:
            self._sink.set_volume(self._volume)

    def _do_eq(self, gains, on):
        """New equalizer settings (ten gains in dB, on or off). Heard within about 0.1 s: the sink holds
        40 ms, and the equalizer spreads the change over 50 ms so it does not click. Turning it off ramps the
        sliders to flat first; once that has finished the sound skips the equalizer altogether."""
        self._eq_gains, self._eq_on = tuple(float(g) for g in gains), bool(on)
        if self._eq is not None:
            self._eq.set_gains(self._eq_target())
        elif self._eq_on and self._decoder is not None:
            self._eq = self._make_eq(FLAT)              # start flat, so the change is ramped in
            self._eq.set_gains(self._eq_target())

    def _do_stop(self):
        self._stop_decoder()
        self._close_sink()
        self._path = None
        self._set_state(STOPPED)

    def _do_close(self, done=None):
        self._do_stop()
        self.closed = True
        if done is not None:
            done.set()

    def _do_devices_changed(self):
        """The list of outputs changed. Act only if the system's default output is now another
        device (macOS reports a reconnecting device in two steps: it appears, then becomes the default)."""
        if self._sink is None:
            return
        new = self.backend.default_output()
        if new is None or new.id == self._device.id:
            return                      # no replacement yet (phase 6 adds a message), or no real change
        if self.state not in (PLAYING, PAUSED):
            self._close_sink()          # the next Play opens the new default
            return
        self._log(f'Sound output changed to {new.name}; moving playback there.')
        at, paused = self.position, self.state == PAUSED
        self._stop_decoder()
        self._close_sink()
        self._ensure_sink()
        self._begin(at)
        if paused:
            self._do_pause()

    # --- helpers -------------------------------------------------------------------------------
    def _ensure_sink(self):
        """Open the default output if no sink is open, or if the system switched to another one.
        Raises NoSoundOutput if there is none or it cannot be opened."""
        device = self.backend.default_output()
        if device is None:
            self._close_sink()
            raise NoSoundOutput(NO_OUTPUT)
        if self._sink is not None and device.id == self._device.id:
            return
        self._close_sink()
        self._set_state(CONNECTING)           # a Bluetooth output can take ~2 s to open
        self.notify('device', device.name)
        sink = None
        for sample in (FLOAT, INT16):         # float first; 16-bit if the device refuses float
            fmt = SinkFormat(device.rate, sample)
            buffer_bytes = fmt.bytes_per_second * self._buffer_ms // 1000
            buffer_bytes -= buffer_bytes % fmt.frame_bytes
            try:
                sink = self.backend.open(device, fmt, buffer_bytes)
                break
            except MultitoolError as error:
                self._log(f'{device.name} refused {sample} sound: {error}')
        if sink is None:
            raise NoSoundOutput(f'The sound output “{device.name}” could not be opened. Choose another '
                                f'output in your computer\'s sound settings, then press Play again.')
        sink.set_volume(self._volume)
        self._sink, self._device, self._format = sink, device, fmt
        self.notify('format', fmt)

    def _begin(self, start, keep_state=False):
        """Start decoding at ``start`` seconds into the open sink."""
        start = max(0.0, float(start))
        self._eq = self._make_eq(self._eq_target()) if self._eq_on else None    # fresh memory at every start
        self._decoder = self._make_decoder(self._path, self._format.rate, start).start()
        self._start = start
        # Up to BUFFER_MS of the old position may still be in the sink: it plays out first, and the
        # position maths below ignores it (played = written - buffered, never below 0).
        self._written = 0
        self._was_idle = False
        self._pending = b''
        self._last_position_event = None
        self._set_position(start, force=True)
        if not (keep_state and self.state == PAUSED):
            self._set_state(PLAYING)

    def _feed(self):
        sink, fmt, decoder = self._sink, self._format, self._decoder
        error = sink.error()
        if error:
            self._stop_decoder()
            self._close_sink()
            self._fail(f'The sound output stopped working ({error}). Press Play to try again.')
            return
        idle = sink.state() == 'idle'
        if idle and not self._was_idle and self._written and not decoder.finished:
            self._dropouts += 1
            self._log(f'Sound dropout {self._dropouts}: the output ran dry (the computer was busy).')
        self._was_idle = idle
        free = sink.free()
        while free >= fmt.frame_bytes:
            if not self._pending:
                want = free // fmt.frame_bytes * stream.FRAME_BYTES
                data = decoder.read(want)
                if not data:
                    break
                data = self._equalize(data)
                self._pending = to_int16(data) if fmt.sample == INT16 else data
            taken = sink.write(self._pending[:free - free % fmt.frame_bytes])
            if taken <= 0:
                break
            self._written += taken
            self._pending = self._pending[taken:]
            free -= taken
        buffered = sink.buffered()
        self._set_position(self._start + max(0, self._written - buffered) / fmt.bytes_per_second)
        if decoder.finished and not self._pending and (buffered <= 0 or sink.state() == 'idle'):
            if decoder.error:
                self._fail(str(decoder.error))
                return
            self._set_position(self.position, force=True)
            self._stop_decoder()
            self._set_state(STOPPED)
            self.notify('ended', self._path)

    def _eq_target(self):
        return self._eq_gains if self._eq_on else FLAT

    def _make_eq(self, gains):
        """An equalizer for the open output's sample rate (a new output device may have another rate)."""
        try:
            eq = _load_eq()
        except ImportError:
            raise MultitoolError(NO_SCIPY) from None
        return eq.Equalizer(self._format.rate, stream.CHANNELS, gains)

    def _equalize(self, data: bytes) -> bytes:
        """Float32 stereo bytes through the equalizer. With the EQ off and its change finished the bytes
        pass untouched (an exact copy, not even the limiter)."""
        if self._eq is None:
            return data
        if not self._eq_on and self._eq.idle:
            self._eq = None
            return data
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
        self._stop_decoder()
        self._set_state(STOPPED)
        self.notify('error', message)

    def _stop_decoder(self):
        if self._decoder is not None:
            self._decoder.stop()
            self._decoder = None
        self._eq = None
        self._pending = b''

    def _close_sink(self):
        if self._sink is not None:
            try:
                self._sink.close()
            finally:
                self._sink, self._device, self._format = None, None, None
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

    def set_volume(self, value: float):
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

    def default_output(self) -> Device | None:
        from PySide6.QtMultimedia import QMediaDevices
        device = QMediaDevices.defaultAudioOutput()
        if device.isNull():
            return None
        key = bytes(device.id())
        self._qt_devices[key] = device
        return Device(key, device.description(), device.preferredFormat().sampleRate() or 48000)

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
    """Lives on the sound thread: creates the backend there and ticks the Feeder every TICK_MS."""
    event = Signal(str, object)

    def __init__(self, feeder, backend_factory):
        super().__init__()
        self.feeder, self._backend_factory, self._timer = feeder, backend_factory, None

    @Slot()
    def setup(self):
        self.feeder.backend = self._backend_factory(lambda *_: self.feeder.post('devices_changed'))
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.feeder.tick)
        self._timer.start(TICK_MS)

    @Slot()
    def shutdown(self):
        """Stop the timer and free the sink on this thread (Qt warns if it happens elsewhere)."""
        if self._timer is not None:
            self._timer.stop()
        self.feeder.post('close')
        self.feeder.tick()
        self.feeder.backend = None


class AudioOutput(QObject):
    """Plays one song at a time on a sound thread of its own. Commands return at once; what happens
    arrives as signals on the GUI thread. Call ``close()`` before the window goes away."""
    state_changed = Signal(str)          # STOPPED, CONNECTING, PLAYING, PAUSED
    position_changed = Signal(float)     # seconds, about 10 times a second while playing
    ended = Signal(object)               # the path that played to its end
    error = Signal(str)                  # a message for the user; playback has stopped
    device_changed = Signal(str)         # name of the output being opened
    _shutdown = Signal()

    def __init__(self, parent=None, *, backend_factory=QtBackend, decoder=stream.Decoder, log=None):
        super().__init__(parent)
        self._feeder = Feeder(None, decoder=decoder, log=log)
        threading.Thread(target=_preload_eq, name='player-eq-import', daemon=True).start()
        self._thread = QThread()
        self._thread.setObjectName('player-sound')
        self._worker = _SoundThreadWorker(self._feeder, backend_factory)
        self._feeder.notify = self._worker.event.emit
        self._worker.moveToThread(self._thread)
        self._worker.event.connect(self._dispatch)
        self._shutdown.connect(self._worker.shutdown, Qt.ConnectionType.BlockingQueuedConnection)
        self._thread.started.connect(self._worker.setup)
        self._thread.start(QThread.Priority.TimeCriticalPriority)

    @property
    def position(self) -> float:
        return self._feeder.position

    @property
    def state(self) -> str:
        return self._feeder.state

    def play(self, path, start: float = 0.0):
        self._feeder.post('play', path, start)

    def pause(self):
        self._feeder.post('pause')

    def resume(self):
        self._feeder.post('resume')

    def seek(self, seconds: float):
        self._feeder.post('seek', seconds)

    def set_volume(self, value: float):
        self._feeder.post('volume', value)

    def set_eq(self, gains, on: bool):
        """The equalizer: ten gains in dB (``eq_presets.BANDS`` order) and whether it is on."""
        self._feeder.post('eq', tuple(gains), bool(on))

    def stop(self):
        self._feeder.post('stop')

    def close(self):
        """Stop playing, kill ffmpeg, free the sound output and end the sound thread (waits)."""
        if self._thread.isRunning():
            self._shutdown.emit()
            self._thread.quit()
            self._thread.wait(5000)

    def _dispatch(self, kind, value):
        signal = {'state': self.state_changed, 'position': self.position_changed, 'ended': self.ended,
                  'error': self.error, 'device': self.device_changed}.get(kind)
        if signal is not None:
            signal.emit(value)
