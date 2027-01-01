"""core.proc.stream_bytes and core.proc.feed: a program's raw output (for the Player's audio), and its raw input (a DJ set as one file)."""
from __future__ import annotations

import os
import sys

import pytest

from core import proc
from core.errors import Cancelled, ProcessFailed, ToolMissing

PY = sys.executable


class RecordingToken(proc.CancelToken):
    def __init__(self):
        super().__init__()
        self.seen = []

    def attach(self, process):
        self.seen.append(process)
        super().attach(process)


def test_passes_every_byte_and_the_error_lines():
    script = ('import sys; sys.stdout.buffer.write(bytes(range(256)) * 1000); '
              'sys.stderr.write("first note\\nsecond note\\n")')
    chunks, notes = [], []
    code = proc.stream_bytes([PY, '-c', script], chunks.append, on_stderr=notes.append, chunk_size=4096)
    assert code == 0
    assert b''.join(chunks) == bytes(range(256)) * 1000
    assert all(len(chunk) <= 4096 for chunk in chunks)
    assert notes == ['first note', 'second note']


def test_returns_the_exit_code():
    assert proc.stream_bytes([PY, '-c', 'import sys; sys.exit(3)'], lambda data: None) == 3


def test_cancel_kills_the_program():
    script = 'import sys\nwhile True:\n    sys.stdout.buffer.write(b"x" * 65536); sys.stdout.buffer.flush()'
    token = RecordingToken()
    with pytest.raises(Cancelled):
        proc.stream_bytes([PY, '-c', script], lambda data: token.cancel(), cancel=token)
    [process] = token.seen
    assert process.poll() is not None


def test_a_failing_callback_stops_the_program():
    script = 'import sys\nwhile True:\n    sys.stdout.buffer.write(b"x" * 65536); sys.stdout.buffer.flush()'
    token = RecordingToken()

    def boom(data):
        raise RuntimeError('reader failed')

    with pytest.raises(RuntimeError):
        proc.stream_bytes([PY, '-c', script], boom, cancel=token)
    assert token.seen[0].poll() is not None


def test_a_missing_program_is_a_plain_error(tmp_path):
    with pytest.raises(ToolMissing):
        proc.stream_bytes([str(tmp_path / 'nothing-here')], lambda data: None)


def test_an_already_cancelled_token_starts_nothing():
    token = RecordingToken()
    token.cancel()
    with pytest.raises(Cancelled):
        proc.stream_bytes([PY, '-c', 'pass'], lambda data: None, cancel=token)
    assert token.seen == []


@pytest.mark.skipif(os.name != 'nt', reason='Windows only')
def test_a_damaged_program_file_is_an_error_not_a_windows_box(tmp_path):
    """Without SEM_FAILCRITICALERRORS Windows opens "Unsupported 16-Bit Application" and waits for OK (v.8.10.0)."""
    import ctypes
    assert ctypes.windll.kernel32.GetErrorMode() & 0x0001
    damaged = tmp_path / 'ffprobe.exe'
    damaged.write_bytes(b'not a program')
    with pytest.raises(ToolMissing):
        proc.run([damaged, '-version'])


# ----- feed: the other way round -----

COPY = 'import sys, shutil; shutil.copyfileobj(sys.stdin.buffer, open(sys.argv[1], "wb"))'


def test_a_program_gets_every_byte(tmp_path):
    pieces = [bytes([n % 256]) * (n * 37) for n in range(300)]
    assert proc.feed([PY, '-c', COPY, str(tmp_path / 'out')], iter(pieces)) == 0
    assert (tmp_path / 'out').read_bytes() == b''.join(pieces)


def test_feed_returns_the_exit_code_and_the_error_lines():
    notes = []
    assert proc.feed([PY, '-c', 'import sys; sys.stdin.buffer.read(); sys.stderr.write("no\\nway\\n"); sys.exit(4)'], [b'x' * 10], on_stderr=notes.append) == 4
    assert notes == ['no', 'way']


def test_a_program_that_ends_early_is_an_error_with_its_last_words():
    def endless():
        while True:
            yield b'x' * 65536
    with pytest.raises(ProcessFailed, match='enough'):
        proc.feed([PY, '-c', 'import sys; sys.stderr.write("enough"); sys.exit(1)'], endless())


def test_cancel_and_a_failing_source_end_the_program_that_is_fed():
    wait = 'import sys\nwhile sys.stdin.buffer.read(65536): pass'
    token = RecordingToken()

    def cancelled():
        while True:
            yield b'x' * 65536
            token.cancel()
    with pytest.raises(Cancelled):
        proc.feed([PY, '-c', wait], cancelled(), cancel=token)
    assert token.seen[0].poll() is not None
    token = RecordingToken()

    def broken():
        yield b'x'
        raise RuntimeError('source failed')
    with pytest.raises(RuntimeError, match='source failed'):
        proc.feed([PY, '-c', wait], broken(), cancel=token)
    assert token.seen[0].poll() is not None
