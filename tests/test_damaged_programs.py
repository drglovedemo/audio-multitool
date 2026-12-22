"""An .exe that is not a program is refused before Windows sees it (docs/lessons.md: two at once could end the app)."""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from core import proc, texts
from core.errors import ToolMissing

pytestmark = pytest.mark.skipif(os.name != 'nt', reason='Windows only')

NOT_PE = {
    'text': b'program',
    'empty': b'',
    'web page': b'<!DOCTYPE html>' + b' ' * 200,
    'zeros': bytes(4096),
    'DOS program': b'MZ' + bytes(58) + (64).to_bytes(4, 'little') + b'NE\0\0' + bytes(64),
    'cut off': b'MZ' + bytes(58) + (4096).to_bytes(4, 'little'),
}


@pytest.fixture
def started(monkeypatch):
    """Nothing is ever started here: a returning bug fails the test instead of the whole run."""
    calls = []

    def fake(args, **options):
        calls.append(args)
        raise OSError('started')
    monkeypatch.setattr(subprocess, 'Popen', fake)
    return calls


@pytest.mark.parametrize('content', NOT_PE.values(), ids=NOT_PE.keys())
@pytest.mark.parametrize('start', [lambda path: proc.run([path, '-version']),
                                   lambda path: proc.stream([path, '-version']),
                                   lambda path: proc.stream_bytes([path, '-version'], lambda data: None)],
                         ids=['run', 'stream', 'stream_bytes'])
def test_a_damaged_exe_never_reaches_windows(tmp_path, started, content, start):
    path = tmp_path / 'ffprobe.exe'
    path.write_bytes(content)
    with pytest.raises(ToolMissing) as problem:
        start(path)
    assert started == [] and texts.NOT_A_PROGRAM in str(problem.value) and str(path) in str(problem.value)


def test_real_programs_and_what_cannot_be_checked_are_left_to_windows(tmp_path, started):
    script = tmp_path / 'yt-dlp.cmd'
    script.write_bytes(b'@echo off\r\n')
    for path in (sys.executable, script, tmp_path / 'not-there.exe', 'ffmpeg'):
        assert not proc.is_damaged_exe(path)
        with pytest.raises(ToolMissing, match='started'):
            proc.run([path])
    assert len(started) == 4
