"""core.proc.stream_bytes: reading a program's raw output (for the Player's audio)."""
from __future__ import annotations

import sys

import pytest

from core import proc
from core.errors import Cancelled, ToolMissing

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


# ----- V8.6.1: a token that kills only the program (the Player's ffmpeg) -----
def test_a_kill_one_token_stops_the_program_without_the_slow_tree_kill(monkeypatch):
    trees = []
    monkeypatch.setattr(proc, 'kill_tree', lambda process: trees.append(process))
    script = 'import sys\nwhile True:\n    sys.stdout.buffer.write(b"x" * 65536); sys.stdout.buffer.flush()'
    seen = []
    token = proc.CancelToken(kill=proc.kill_one)
    attach = token.attach
    token.attach = lambda process: (seen.append(process), attach(process))
    with pytest.raises(Cancelled):
        proc.stream_bytes([PY, '-c', script], lambda data: token.cancel(), cancel=token)
    assert seen[0].poll() is not None and trees == []       # stopped, and taskkill /T was never run


def test_tokens_still_kill_the_whole_tree_by_default(monkeypatch):
    """Background jobs (yt-dlp starts ffmpeg) keep the tree kill."""
    trees = []
    monkeypatch.setattr(proc, 'kill_tree', lambda process: (trees.append(process), process.kill()))
    script = 'import sys\nwhile True:\n    sys.stdout.buffer.write(b"x" * 65536); sys.stdout.buffer.flush()'
    token = proc.CancelToken()
    with pytest.raises(Cancelled):
        proc.stream_bytes([PY, '-c', script], lambda data: token.cancel(), cancel=token)
    assert len(trees) >= 1


def test_kill_one_on_a_program_that_already_ended_does_nothing():
    import subprocess
    process = subprocess.Popen([PY, '-c', 'pass'])
    process.wait()
    proc.kill_one(process)
    assert process.returncode == 0
