"""What starts this copy of the app (V7.15): from source, the project's own ``pythonw.exe`` with ``run.pyw``; as a
packaged build (PyInstaller, ``packager/``), the app's own program. Start with Windows and "Open with" write this command
into Windows, so it must name whichever copy set them up. No Qt here.
"""
from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # the project folder (in a packaged build: its ``_internal`` folder)


TOUR = '--tour='        # + a tour's key: the copy that was started for it begins with it (never a separate word: that could be a file)


def packaged() -> bool:
    """True in a packaged build: PyInstaller sets ``sys.frozen`` (a function, so tests can pretend)."""
    return bool(getattr(sys, 'frozen', False))


def program() -> tuple[Path, Path | None]:
    """``(program, script)``: the packaged app's own program and no script, or the project's pythonw.exe and run.pyw."""
    if packaged():
        return Path(sys.executable), None
    from .shortcut import pythonw
    return pythonw(), ROOT / 'run.pyw'


def command_line(program: Path, script: Path | None, *args: str) -> str:
    """A Windows command line: the program and the script in quotes (folders can have spaces), then ``args`` as given."""
    return ' '.join([f'"{program}"'] + ([f'"{script}"'] if script else []) + list(args))


def start_new_copy(*args: str):
    """Start another copy of the app the way the owner starts it, on its own (Restart now after a new language,
    v.8.4.0). The caller then quits; the new copy waits for nothing, so this copy must already have stopped listening
    for other copies (``single.Incoming.stop_listening``). ``args``: what the new copy is told, e.g. ``TOUR`` and a tour's key."""
    program_path, script = program()
    bundle = mac_bundle()
    told = list(args)
    args = (['open', '-n', str(bundle)] + (['--args', *told] if told else []) if bundle
            else [str(program_path)] + ([str(script)] if script else []) + told)
    return on_its_own(args, cwd=str(ROOT))


def on_its_own(args, **options):
    """Start a program that goes on after this one ends. Never with DETACHED_PROCESS: a console program (the project's python.exe, in a test) then
    opens a console window of its own on the screen; with CREATE_NO_WINDOW its console is never shown. The app itself has none."""
    import os
    import subprocess
    options = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True) | options
    if os.name != 'nt':
        return subprocess.Popen(args, start_new_session=True, **options)
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:                    # leave a job the app may run in (some launchers end their job's programs when they close)
        return subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        return subprocess.Popen(args, creationflags=flags, **options)


@cache
def original_bundle(bundle: Path) -> Path | None:
    """Where a Mac app really is that macOS runs from a random read-only place (it still has its download mark). Only asks: the mark stays. None when
    this macOS does not say (the call is not in Apple's documentation)."""
    try:
        import ctypes

        from core import objc
        ask = objc.framework('Security').SecTranslocateCreateOriginalPathForURL
        ask.restype, ask.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p]
        with objc.pool():
            found = Path(objc.path_of(ask(objc.file_url(bundle), None)))
        return found if found.suffix == '.app' and found.is_dir() else None
    except (AttributeError, OSError):
        return None


def mac_bundle() -> Path | None:
    """The packaged Mac app's own ``Audio Multitool.app`` (its program is in ``Contents/MacOS``), else None."""
    if not packaged():
        return None
    parents = Path(sys.executable).parents
    return parents[2] if len(parents) > 2 and parents[2].suffix == '.app' else None
