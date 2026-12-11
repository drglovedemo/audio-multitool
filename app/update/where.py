"""Where this copy of the app is (V7.45): what an update replaces and what starts it. Small and quick on purpose: it
is loaded while the window is built, the rest of the update only when it is used (start-up rule). No Qt.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

NAME = 'Audio Multitool'


class Copy(NamedTuple):
    """A copy of the packaged app: ``folder`` is what gets replaced (the folder holding ``Audio Multitool.exe``, or
    ``Audio Multitool.app``), ``program`` what starts it."""
    folder: Path
    program: Path


def program_in(folder: Path) -> Path:
    """The program inside an app folder (Windows) or ``.app`` (Mac)."""
    if folder.suffix == '.app':
        return folder / 'Contents' / 'MacOS' / NAME
    return folder / f'{NAME}.exe'


def this_copy() -> Copy | None:
    """The running packaged app, or None for the source version (it is updated with git)."""
    from app import launch
    if not launch.packaged():
        return None
    bundle = launch.mac_bundle()
    folder = bundle if bundle is not None else Path(sys.executable).resolve().parent
    return Copy(folder, Path(sys.executable).resolve())
