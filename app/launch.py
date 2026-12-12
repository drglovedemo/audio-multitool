"""What starts this copy of the app (V7.15): from source, the project's own ``pythonw.exe`` with ``run.pyw``; as a
packaged build (PyInstaller, ``packager/``), the app's own program. Start with Windows and "Open with" write this command
into Windows, so it must name whichever copy set them up. No Qt here.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # the project folder (in a packaged build: its ``_internal`` folder)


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


def start_new_copy():
    """Start another copy of the app the way the owner starts it, on its own (Restart now after a new language,
    v.8.4.0). The caller then quits; the new copy waits for nothing, so this copy must already have stopped listening
    for other copies (``single.Incoming.stop_listening``)."""
    import os
    import subprocess
    program_path, script = program()
    bundle = mac_bundle()
    args = ['open', '-n', str(bundle)] if bundle else [str(program_path)] + ([str(script)] if script else [])
    options = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                   cwd=str(ROOT))
    if os.name != 'nt':
        return subprocess.Popen(args, start_new_session=True, **options)
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:                    # leave a job the app may run in (some launchers end their job's programs when they close)
        return subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        return subprocess.Popen(args, creationflags=flags, **options)


def mac_bundle() -> Path | None:
    """The packaged Mac app's own ``Audio Multitool.app`` (its program is in ``Contents/MacOS``), else None."""
    if not packaged():
        return None
    parents = Path(sys.executable).parents
    return parents[2] if len(parents) > 2 and parents[2].suffix == '.app' else None
