"""Decoding a song to raw sound with ffmpeg, on a background thread. No Qt.

ffmpeg always writes 32-bit float stereo (``f32le``) at the rate the sound output wants, so the
EQ (phase 4) can work on floats and ffmpeg does the resampling. Seeking is done by starting a new
``Decoder`` at the new position (ffmpeg's first sound arrives 25-50 ms after it starts).
"""
from __future__ import annotations

import threading
from collections import deque
from pathlib import Path

from core import proc
from core.errors import Cancelled, MediaError, MultitoolError

from . import texts

CHANNELS = 2
FRAME_BYTES = 4 * CHANNELS          # one float32 sample per channel
BUFFER_SECONDS = 1.0                # decoded sound kept ready ahead of the output

# What ffmpeg says (with -loglevel error) → what the owner reads after the song's name
PROBLEMS = (                          # (what ffmpeg says, the key of the words in texts.STREAM_PROBLEMS)
    ('No such file or directory', 'missing'),
    ('Permission denied', 'permission'),
    ('Invalid data found', 'invalid'),
    ('matches no streams', 'silent'),
    ('does not contain any stream', 'silent'),
    ('Input/output error', 'io'),
)


def explain(name: str, lines: list[str]) -> MediaError:
    """A plain message for a song ffmpeg could not decode, from ffmpeg's error lines."""
    text = '\n'.join(lines)
    for needle, key in PROBLEMS:
        if needle in text:
            return MediaError(texts.STREAM_NAMED.format(name=name, words=texts.STREAM_PROBLEMS[key]))
    detail = '\n'.join(lines[-3:]).strip()
    return MediaError(texts.STREAM_UNPLAYABLE.format(name=name) + (texts.STREAM_SAID.format(detail=detail) if detail else ''))


def ffmpeg_command(ffmpeg: str, path, rate: int, start: float = 0.0) -> list[str]:
    """ffmpeg arguments that decode the first audio stream of ``path`` from ``start`` seconds to raw
    float32 stereo at ``rate`` Hz on stdout. Cover art and video are ignored."""
    args = [str(ffmpeg), '-hide_banner', '-nostdin', '-loglevel', 'error']
    if start > 0:
        args += ['-ss', f'{start:.3f}']          # before -i: a fast seek
    return args + ['-i', str(path), '-map', '0:a:0', '-vn', '-f', 'f32le', '-ac', str(CHANNELS),
                   '-ar', str(int(rate)), '-']


class Decoder:
    """Runs ffmpeg for one song from one position and keeps up to ``BUFFER_SECONDS`` of its sound.

    ``read(max_bytes)`` never waits: it returns whole frames that are ready (maybe none).
    ``finished`` is True once ffmpeg is done and everything was read. ``error`` then says why the
    song could not be played, if it could not. ``stop()`` kills ffmpeg.
    """

    def __init__(self, path, rate: int, start: float = 0.0, *, ffmpeg: str | None = None,
                 token: proc.CancelToken | None = None, buffer_seconds: float = BUFFER_SECONDS,
                 runner=proc.stream_bytes):
        self.path = Path(path)
        self.rate = int(rate)
        self.start_at = max(0.0, float(start))
        self._ffmpeg = ffmpeg
        self._token = token or proc.CancelToken()
        self._limit = max(FRAME_BYTES, int(buffer_seconds * self.rate) * FRAME_BYTES)
        self._runner = runner
        self._chunks: deque[bytes] = deque()
        self._size = 0
        self._done = False
        self._lock = threading.Condition()
        self._errors: list[str] = []
        self._thread: threading.Thread | None = None
        self.error: MultitoolError | None = None
        self.details = ''                   # ffmpeg's own last words when it failed, for the log
        self.decoded_bytes = 0

    def start(self) -> 'Decoder':
        self._thread = threading.Thread(target=self._run, name='player-decoder', daemon=True)
        self._thread.start()
        return self

    def _run(self):
        try:
            ffmpeg = self._ffmpeg or proc.exe('ffmpeg')
            code = self._runner(ffmpeg_command(ffmpeg, self.path, self.rate, self.start_at), self._add,
                                on_stderr=self._errors.append, cancel=self._token)
            if code:
                self.details = '\n'.join(self._errors[-3:]).strip()
                self.error = explain(self.path.name, self._errors)
        except Cancelled:
            pass
        except MultitoolError as error:
            self.error = error
        except OSError as error:
            self.error = MediaError(texts.STREAM_FAILED.format(name=self.path.name, error=error))
        finally:
            with self._lock:
                self._done = True
                self._lock.notify_all()

    def _add(self, data: bytes):
        """Called by the ffmpeg reader. Waits while the buffer is full (ffmpeg then waits too)."""
        with self._lock:
            while self._size >= self._limit and not self._token.cancelled:
                self._lock.wait(0.05)
            self._token.check()
            self._chunks.append(data)
            self._size += len(data)
            self.decoded_bytes += len(data)

    def available(self) -> int:
        """Bytes ready to read, in whole frames."""
        with self._lock:
            return self._size - self._size % FRAME_BYTES

    def read(self, max_bytes: int) -> bytes:
        """Up to ``max_bytes`` of decoded sound, in whole frames; b'' when none is ready yet."""
        with self._lock:
            want = min(max_bytes, self._size)
            want -= want % FRAME_BYTES
            if want <= 0:
                return b''
            parts, need = [], want
            while need:
                chunk = self._chunks.popleft()
                if len(chunk) > need:
                    self._chunks.appendleft(chunk[need:])
                    chunk = chunk[:need]
                parts.append(chunk)
                need -= len(chunk)
            self._size -= want
            self._lock.notify_all()
            return b''.join(parts)

    @property
    def decoded(self) -> bool:
        """ffmpeg is done (some of its sound may still wait to be read), without an error."""
        with self._lock:
            return self._done and self.error is None

    @property
    def finished(self) -> bool:
        """ffmpeg is done and every whole frame was read."""
        with self._lock:
            return self._done and self._size < FRAME_BYTES

    def stop_in_background(self) -> threading.Thread:
        """``stop()`` on a helper thread, which is returned (V8.6.1). Killing ffmpeg's process tree takes ~240 ms on
        Windows (``taskkill /T``), which held up the sound thread at every Next, Previous and seek. The tree kill itself
        stays: ffmpeg can be a launcher (a Chocolatey or Scoop shim) that starts the real one. Whoever closes the Player
        joins the thread, so no ffmpeg is left running."""
        thread = threading.Thread(target=self.stop, name='player-decoder-stop', daemon=True)
        thread.start()
        return thread

    def stop(self, wait: float = 5.0):
        """Kill ffmpeg (and anything it started) and drop what was decoded."""
        self._token.cancel()
        with self._lock:
            self._lock.notify_all()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(wait)
        with self._lock:
            self._chunks.clear()
            self._size = 0
            self._done = True
