"""Playing a short piece of sound that is already decoded (v.8.27.0: one change of a DJ set). One at a time.

Not the Player: nothing goes into its list. ``Bus.hush`` asks it to pause first. The output is the one chosen in the Player, or the
system's; the volume is the Player's. Qt Multimedia is loaded with the first clip, never at the start.
"""
from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QTimer, Signal

from . import settings, texts
from .errors import MultitoolError

RATES = (48000, 44100)


def _device():
    """The output to play on: the Player's choice while it is there, else the system's."""
    from PySide6.QtMultimedia import QMediaDevices
    chosen = settings.current().section('player', {'output': None})['output']
    wanted = chosen.get('id') if isinstance(chosen, dict) else None
    for device in QMediaDevices.audioOutputs() if wanted else ():
        if bytes(device.id()).hex() == wanted:
            return device
    return QMediaDevices.defaultAudioOutput()


def good_rate() -> int:
    """The output's own sample rate (some drivers take half a second to say it: in the background)."""
    device = _device()
    rate = 0 if device.isNull() else device.preferredFormat().sampleRate()
    return rate if 8000 <= rate <= 192000 else RATES[0]


class ClipPlayer(QObject):
    ended = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sink = self._buffer = None
        self._end = QTimer(self)
        self._end.setSingleShot(True)
        self._end.timeout.connect(self.stop)

    @property
    def playing(self) -> bool:
        return self._sink is not None

    def play(self, samples: bytes, rate: int, seconds: float):
        """float32 stereo. MultitoolError when there is no output that takes it."""
        self.stop()
        self._sink, self._buffer = self._open(samples, rate)
        self._end.start(round(seconds * 1000) + 250)

    def _open(self, samples: bytes, rate: int):
        from PySide6.QtMultimedia import QAudioFormat, QAudioSink
        device = _device()
        if device.isNull():
            raise MultitoolError(texts.CLIP_NO_OUTPUT)
        wanted = QAudioFormat()
        wanted.setSampleRate(rate)
        wanted.setChannelCount(2)
        wanted.setSampleFormat(QAudioFormat.SampleFormat.Float)
        buffer = QBuffer(self)
        buffer.setData(QByteArray(samples))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        sink = QAudioSink(device, wanted, self)
        volume = settings.current().section('player', {'volume': 80})['volume']
        loud = max(0.0, min(1.0, volume / 100)) if isinstance(volume, (int, float)) else 0.8
        sink.setVolume(loud)            # as the Player counts it
        sink.start(buffer)
        if sink.error().name != 'NoError':
            sink.stop()
            sink.deleteLater()
            buffer.deleteLater()
            raise MultitoolError(texts.CLIP_NO_OUTPUT)
        return sink, buffer

    def stop(self):
        if self._sink is None:
            return
        self._end.stop()
        sink, buffer, self._sink, self._buffer = self._sink, self._buffer, None, None
        sink.stop()
        sink.deleteLater()
        buffer.deleteLater()
        self.ended.emit()
