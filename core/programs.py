"""The external programs the app needs, and the app's own programs folder (V7.3).

Programs installed by Settings → Programs (or the setup window) live in a ``programs`` folder next to settings.json:
``%APPDATA%\\Audio Multitool\\programs`` on Windows, ``~/Library/Application Support/Audio Multitool/programs`` on a
Mac.
Nothing there needs admin rights. ``core.proc.exe`` looks for a program in this order: the path set in Settings, this
folder, then PATH. The tests point settings.json elsewhere (``AUDIO_MULTITOOL_CONFIG``), and this folder moves with it,
so they never see or change the real programs.

No Qt here, and nothing slow: this is used while the window starts.
"""
from __future__ import annotations

import os
from pathlib import Path

from . import settings, system

# Every program the app needs. ffmpeg and ffprobe do the audio work, yt-dlp downloads, deno helps yt-dlp with YouTube.
NEEDED = ('ffmpeg', 'ffprobe', 'yt-dlp', 'deno')
FOLDER_NAME = 'programs'


def folder() -> Path:
    """The app's own programs folder (it may not exist yet)."""
    return settings.config_path().parent / FOLDER_NAME


def file_name(name: str) -> str:
    """'ffmpeg' → 'ffmpeg.exe' on Windows, 'ffmpeg' on a Mac."""
    return f'{name}.exe' if system.IS_WINDOWS else name


def home(name: str) -> Path:
    """The folder a program built as a folder lives in (v.8.6.2: yt-dlp on Windows): ``programs/yt-dlp/``."""
    return folder() / name


def installed(name: str) -> Path | None:
    """The app's own copy of a program, when there is one that may be started: a folder build
    (``programs/yt-dlp/yt-dlp.exe``) first, else a single file (``programs/yt-dlp.exe``, as installed before v.8.6.2)."""
    for path in (home(name) / file_name(name), folder() / file_name(name)):
        if path.is_file() and (system.IS_WINDOWS or os.access(path, os.X_OK)):
            return path
    return None


def find(name: str) -> str | None:
    """Where a program is found (Settings path, the programs folder, then PATH), or None. Fast: nothing is started."""
    from . import proc                  # proc uses this module, so it is imported here, not at the top
    from .errors import ToolMissing
    try:
        return proc.exe(name)
    except ToolMissing:
        return None


def missing(names=NEEDED) -> list[str]:
    """The needed programs that are not found anywhere, in the order of ``NEEDED``."""
    return [name for name in names if find(name) is None]
