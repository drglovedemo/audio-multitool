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


def mac_bundle() -> Path | None:
    """The packaged Mac app's own ``Audio Multitool.app`` (its program is in ``Contents/MacOS``), else None."""
    if not packaged():
        return None
    parents = Path(sys.executable).parents
    return parents[2] if len(parents) > 2 and parents[2].suffix == '.app' else None
