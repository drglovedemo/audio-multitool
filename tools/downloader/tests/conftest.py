"""The downloader's tests never run yt-dlp (they replace ``proc.stream``), but building a command still looks up the
program. On a computer without yt-dlp that lookup failed 34 tests; now it finds a stand-in name, so the tests give the
same result with or without the real program."""
import pytest

from core import proc
from core.errors import ToolMissing


@pytest.fixture(autouse=True)
def yt_dlp_stand_in(monkeypatch):
    real = proc.exe

    def exe(name: str) -> str:
        try:
            return real(name)
        except ToolMissing:
            if name == 'yt-dlp':
                return 'yt-dlp'
            raise
    monkeypatch.setattr(proc, 'exe', exe)
    monkeypatch.setattr(proc, 'version', lambda name: '')        # a failed download asks how old yt-dlp is
