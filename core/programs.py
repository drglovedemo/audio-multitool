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
import re
from datetime import date
from pathlib import Path

from . import settings, system, texts

# Every program the app needs. ffmpeg and ffprobe do the audio work, yt-dlp downloads, deno helps yt-dlp with YouTube.
NEEDED = ('ffmpeg', 'ffprobe', 'yt-dlp', 'deno')
FOLDER_NAME = 'programs'
OLD_DAYS = 60                   # a yt-dlp this old is worth updating: sites change, and an old one stops working
SEEN = 'program_versions'       # settings.json: the versions last seen (``note_version``)
OLD_PREFIX = '.setup-old-'      # beside the programs: copies set aside while their new ones move in (app/setup/install.py)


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


def put_back(aside: Path) -> list[str]:
    """Move the programs of one ``.setup-old-…`` folder back, except those whose new copy is in place already. Returns
    the names moved."""
    back = []
    for kept in sorted(aside.iterdir()):
        target = aside.parent / kept.name
        if not os.path.lexists(target):
            os.rename(kept, target)
            back.append(kept.name)
    if not any(aside.iterdir()):
        aside.rmdir()
    return back


def put_back_unfinished(log=lambda text: None) -> None:
    """At start-up: the app ended in the moment between "the old copy is set aside" and "the new one is in place", so the
    old copy goes back. Fast when there is nothing to do."""
    for aside in sorted(folder().glob(OLD_PREFIX + '*')):
        try:
            back = put_back(aside)
        except OSError as error:
            log(f'The old program in {aside} could not be put back: {error}')
            continue
        if back:
            log('An update was cut off; put the old copy back: ' + ', '.join(back))


# ---------- how old a program is (v.8.10.0; yt-dlp's version is its release date) ----------

def age_days(version: str | None, today: date | None = None) -> int | None:
    """How many days ago a version named after its date ("2026.08.01") came out; None for any other version."""
    found = re.match(r'(\d{4})\.(\d{1,2})\.(\d{1,2})(?!\d)', version or '')
    if not found:
        return None
    try:
        released = date(*map(int, found.groups()))
    except ValueError:
        return None
    return max(0, ((today or date.today()) - released).days)


def age_text(days: int) -> str:
    """An age in words: "5 days old", "3 weeks old", "4 months old"."""
    if days < 1:
        return texts.AGE_TODAY
    if days < 14:
        return texts.AGE_DAYS.format(count=days)
    if days < 60:
        return texts.AGE_WEEKS.format(count=days // 7)
    if days < 730:
        return texts.AGE_MONTHS.format(count=round(days / 30.44))
    return texts.AGE_YEARS.format(count=days // 365)


def _file_now(name: str) -> dict | None:
    """Which file a program is right now, to notice that another copy (or an update) took its place."""
    path = find(name)
    try:
        info = os.stat(path) if path else None
    except OSError:
        info = None
    return info and {'path': path, 'changed': info.st_mtime_ns, 'size': info.st_size}


def note_version(name: str, version: str) -> None:
    """Remember a version a program just gave (``core.proc.version``), for ``seen_version``. Written only when it
    changed. Call it on the window's thread, like every change of a setting."""
    now = _file_now(name)
    seen = settings.current().get(SEEN) or {}
    if now is not None and seen.get(name) != (entry := {**now, 'version': version}):
        settings.current().set(SEEN, {**seen, name: entry})


def seen_version(name: str) -> str | None:
    """The version noted for the copy in use, or None when none was noted since that file last changed. Fast: the
    program is not started, so a page may ask this on the window's thread."""
    seen = (settings.current().get(SEEN) or {}).get(name)
    now = _file_now(name)
    if not isinstance(seen, dict) or now is None or any(seen.get(key) != value for key, value in now.items()):
        return None
    return seen.get('version')
