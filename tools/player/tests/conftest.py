"""Stand-ins for the sound card and the decoder, so the Player's engine can be tested anywhere
(the GitHub test computers have no sound output)."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from core.sound import output, stream


class Clock:
    """Time that only moves when a test moves it (or, with ``speed``, real time sped up)."""

    def __init__(self, speed=None):
        import time
        self._time, self.t, self.speed = time, 0.0, speed

    def __call__(self):
        return self._time.monotonic() * self.speed if self.speed else self.t


class FakeSink:
    """Plays (keeps) bytes at the format's rate as the clock moves. Same methods as output.QtSink.
    ``stuck``: takes sound but never plays it (a frozen output). ``keep=False``: only counts what it plays."""

    def __init__(self, fmt, size, clock, fail='', stuck=False, keep=True):
        self.fmt, self.size, self.clock = fmt, size, clock
        self.queued = bytearray()
        self.played = bytearray()
        self.played_bytes = 0
        self.suspended = self.closed = False
        self.volume = 1.0
        self.fail, self.stuck, self.keep = fail, stuck, keep
        self._last = clock()

    def _update(self):
        now = self.clock()
        elapsed, self._last = now - self._last, now
        if self.suspended or self.closed or self.stuck:
            return
        n = int(elapsed * self.fmt.bytes_per_second)
        n -= n % self.fmt.frame_bytes
        n = min(n, len(self.queued))
        if self.keep:
            self.played += self._at_volume(self.queued[:n])
        self.played_bytes += n
        del self.queued[:n]

    def free(self):
        self._update()
        return self.size - len(self.queued)

    def buffered(self):
        self._update()
        return len(self.queued)

    def write(self, data):
        n = min(len(data), self.free())
        self.queued += data[:n]
        return n

    def state(self):
        self._update()
        return 'suspended' if self.suspended else ('active' if self.queued else 'idle')

    def error(self):
        return self.fail

    def suspend(self):
        self._update()
        self.suspended = True

    def resume(self):
        self._update()
        self.suspended = False

    def restart(self):
        self._update()
        self.queued.clear()
        self.suspended, self.volume = False, 1.0

    def set_volume(self, value):
        self._update()
        self.volume = value

    def _at_volume(self, data):
        if self.volume == 1.0:
            return data
        kind = '<f4' if self.fmt.sample == output.FLOAT else '<i2'
        return (np.frombuffer(bytes(data), kind) * self.volume).astype(kind).tobytes()

    def close(self):
        self.closed = True


SPEAKERS = output.Device(b'speakers', 'Speakers', 44100)
AIRPODS = output.Device(b'airpods', 'AirPods', 48000)
INTERFACE = output.Device(b'interface', 'Interface', 96000)


class FakeBackend:
    """The computer's outputs. ``refuse``: sample types no output takes; ``allow(fmt)``: what formats
    are taken; ``gone``: ids of outputs that were unplugged; ``sinks``: options for every new FakeSink. ``devices``: the
    outputs connected to the computer (those in ``gone`` are not listed)."""

    def __init__(self, clock, default=SPEAKERS, refuse=(), on_change=None, allow=None, **sinks):
        self.clock, self.default, self.refuse, self.on_change = clock, default, set(refuse), on_change
        self.allow, self.sinks = allow, sinks
        self.gone = set()
        self.busy = set()         # ids of outputs that are listed but refuse to open (another app holds them)
        self.devices = [SPEAKERS, AIRPODS, INTERFACE]
        self.listed = 0           # how often the outputs were listed
        self.opened = []          # (device, format, sink)
        self.tries = []           # every format asked for

    def default_output(self):
        return self.default

    def has_output(self, device):
        return device.id not in self.gone

    def outputs(self):
        self.listed += 1
        return [device for device in self.devices if device.id not in self.gone]

    def open(self, device, fmt, buffer_bytes):
        self.tries.append(fmt)
        if fmt.sample in self.refuse or (self.allow and not self.allow(fmt)) or device.id in self.busy:
            raise output.NoSoundOutput(f'{fmt.sample} refused')
        sink = FakeSink(fmt, buffer_bytes, self.clock, **self.sinks)
        self.opened.append((device, fmt, sink))
        return sink

    @property
    def sink(self):
        return self.opened[-1][2] if self.opened else None


def tone(seconds, rate, start=0.0, frequency=440.0):
    """float32 stereo bytes of a sine wave, from ``start`` seconds."""
    t = np.arange(int(round((seconds - start) * rate))) / rate + start
    mono = (0.5 * np.sin(2 * np.pi * frequency * t)).astype('<f4')
    return np.repeat(mono, 2).tobytes()


class FakeDecoder:
    """A Decoder with a ready-made tone instead of ffmpeg. Every one made is kept in ``made``."""
    made: list = []
    seconds = 1.0
    fail = None

    def __init__(self, path, rate, start=0.0):
        self.path, self.rate, self.start_at = path, rate, start
        self.data = tone(self.seconds, rate, start)
        self.offset = 0
        self.stopped = False
        self.error = None
        FakeDecoder.made.append(self)

    def start(self):
        if FakeDecoder.fail:
            self.data, self.error = b'', FakeDecoder.fail
        return self

    def read(self, max_bytes):
        n = min(max_bytes, len(self.data) - self.offset)
        n -= n % stream.FRAME_BYTES
        chunk = self.data[self.offset:self.offset + n]
        self.offset += n
        return chunk

    @property
    def decoded(self):
        """Like the real one, which keeps about a second ready: only near the end of the song."""
        left = len(self.data) - self.offset
        return self.error is None and left <= stream.BUFFER_SECONDS * self.rate * stream.FRAME_BYTES

    @property
    def finished(self):
        return self.offset >= len(self.data)

    def stop(self):
        self.stopped = True


@pytest.fixture
def fakes():
    FakeDecoder.made, FakeDecoder.seconds, FakeDecoder.fail = [], 1.0, None
    return SimpleNamespace(Clock=Clock, FakeSink=FakeSink, FakeBackend=FakeBackend, FakeDecoder=FakeDecoder,
                           tone=tone, SPEAKERS=SPEAKERS, AIRPODS=AIRPODS, INTERFACE=INTERFACE)


@pytest.fixture(autouse=True)
def no_key_stays_down():
    """Qt remembers Ctrl or Alt from a test's last key press; in the next test ``setCurrentItem`` would then switch a
    selected row off, as a Ctrl+click does. A plain key press ends that."""
    yield
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget
    if QApplication.instance() is not None and QApplication.keyboardModifiers() != Qt.KeyboardModifier.NoModifier:
        QTest.keyClick(QWidget(), Qt.Key.Key_F35)
        assert QApplication.keyboardModifiers() == Qt.KeyboardModifier.NoModifier
