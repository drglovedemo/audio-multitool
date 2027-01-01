"""Made-up songs and a sound card that is none, for the tests of the DJ set's player."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from core.sound import output
from core.sound.stream import FRAME_BYTES
from tools.analyzer import dsp
from tools.analyzer.live import heard
from tools.analyzer.tests.conftest import drums

_listen = heard.listen                      # (tests put another one in its place)
SONGS: dict[str, np.ndarray] = {}           # path -> stereo at dsp.RATE


def song(name: str, bpm: float, bars: int = 24, lead: float = 0.0, tail: float = 0.0, style: str = 'rock', loud: float = 0.5, seed: int = 1) -> Path:
    """So many bars that begin after ``lead`` seconds of silence; ``tail``: silence at the end."""
    long = bars * 240 / bpm
    beat = drums(bpm, long, style, seed)[:int(long * dsp.RATE)]
    hum = np.sin(2 * np.pi * 220 * np.arange(len(beat)) / dsp.RATE) * 0.1
    sound = (beat + hum) / np.abs(beat + hum).max() * loud
    sound = np.concatenate([np.zeros(int(lead * dsp.RATE)), sound, np.zeros(int(tail * dsp.RATE))]).astype('<f4')
    path = Path(name)
    SONGS[str(path)] = np.stack([sound, sound], axis=1)
    return path


def hear(path) -> heard.Heard:
    """``heard.listen`` without FFmpeg."""
    def runner(_args, on_chunk, **_more):
        data = SONGS[str(path)].tobytes()
        for start in range(0, len(data), 65536):
            on_chunk(data[start:start + 65536])
        return 0
    return _listen(Path(path), runner=runner)


class Ready:
    """A decoder whose song is there at once. ``late``: so many reads give nothing first."""
    late = 0
    made: list = []

    def __init__(self, path, rate, start=0.0):
        self.path, self.error, self.details = path, None, ''
        sound = SONGS.get(str(path))
        if sound is None:
            from core.errors import MediaError
            self.error, sound = MediaError(f'{path} is broken'), np.zeros((0, 2), np.float32)
        if rate != dsp.RATE and len(sound):
            places = np.arange(int(len(sound) * rate / dsp.RATE)) * dsp.RATE / rate
            sound = np.stack([np.interp(places, np.arange(len(sound)), sound[:, 0])] * 2, axis=1).astype(np.float32)
        self.data, self.at, self.stopped, self.waits = sound[round(start * rate):], 0, False, Ready.late
        Ready.made.append(self)

    def start(self):
        return self

    def available(self):
        if self.waits:
            self.waits -= 1
            return 0
        return (len(self.data) - self.at) * FRAME_BYTES

    def read(self, most):
        found = self.data[self.at:self.at + most // FRAME_BYTES]
        self.at += len(found)
        return found.astype('<f4').tobytes()

    @property
    def decoded(self):
        """All of it is here, but for a hiccup."""
        return self.error is None and not self.waits

    @property
    def finished(self):
        return self.at >= len(self.data) and not self.waits

    def stop(self):
        self.stopped = True


class SilentCard:
    """An output that takes everything at once and plays it as fast as it is asked."""
    device = output.Device(b'none', 'None', 22050)

    def __init__(self, _on_change=None):
        pass

    def default_output(self):
        return self.device

    def has_output(self, _device):
        return True

    def outputs(self):
        return [self.device]

    def open(self, _device, fmt, buffer_bytes):
        return SilentSink(fmt, buffer_bytes)


class SilentSink:
    def __init__(self, fmt, size):
        import time
        self.fmt, self.size, self.queued, self.held, self.clock = fmt, size, 0, False, time.monotonic
        self.last = self.clock()

    def _play(self):
        now = self.clock()
        if not self.held:
            self.queued = max(0, self.queued - int((now - self.last) * SPEED * self.fmt.rate) * self.fmt.frame_bytes)
        self.last = now

    def free(self):
        self._play()
        return self.size - self.queued

    def buffered(self):
        self._play()
        return self.queued

    def write(self, data):
        self.queued += len(data)
        return len(data)

    def state(self):
        return 'suspended' if self.held else 'active' if self.buffered() else 'idle'

    def error(self):
        return ''

    def suspend(self):
        self._play()
        self.held = True

    def resume(self):
        self._play()
        self.held = False

    def restart(self):
        self._play()
        self.queued, self.held = 0, False

    def set_volume(self, _value):
        pass

    def close(self):
        pass


SPEED = 6                           # times as fast as real


OPEN: list = []                     # every output of this test: its thread must end before Python does


def silent_output(_parent, **options):
    """What ``core.sound.output.AudioOutput`` is, on a card that makes no sound."""
    OPEN.append(output.AudioOutput(None, backend_factory=SilentCard, preload_eq=False, **options))
    return OPEN[-1]


def close_all():
    while OPEN:
        OPEN.pop().close()
