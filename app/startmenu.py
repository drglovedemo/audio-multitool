"""The app in the Start menu and so in Windows' search (v.8.18.0): one shortcut in the user's own Start menu, no administrator
rights. The app comes as a zip, so nothing else puts it there. Windows only (a Mac's Spotlight finds an app by itself).

A packaged app gets a plain shortcut to its program. From source the shortcut needs run.pyw and the icon too
(``app/shortcut.py``): the one in the project folder is copied when it is there; making it anew takes about a second.
Tests and the hidden pictures never touch the real Start menu (``folder`` is replaced in conftest.py).
"""
from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import QFile, QFileInfo, QStandardPaths

from . import launch, shortcut, trial

NAME = 'Audio Multitool.lnk'
OFFERED = 'start_menu_offered'      # settings.json: True once setup's options step was passed (it starts switched on)


def folder() -> Path:
    """The user's own Start menu programs (Windows knows where, also when it was moved)."""
    if (stand_in := trial.folder('Start menu')) is not None:
        return stand_in
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.ApplicationsLocation))


def _starts(link: Path) -> Path:
    return Path(QFileInfo(str(link)).symLinkTarget())


def state() -> str:
    """'on', 'off', or 'moved' (the shortcut starts a program somewhere else: turning it on again puts that right)."""
    link = folder() / NAME
    if not link.is_file():
        return 'off'
    return 'on' if _starts(link) == launch.program()[0] else 'moved'


def turn_on():
    put(folder())


def put(place: Path):
    """The app's shortcut in this folder."""
    program, script = launch.program()
    place.mkdir(parents=True, exist_ok=True)
    link, own = place / NAME, launch.ROOT / NAME
    if script is None:
        file = QFile(str(program))
        if not file.link(str(link)):
            raise OSError(file.errorString())
    elif own.is_file() and _starts(own) == program:
        shutil.copyfile(own, link)
    else:
        shortcut.create(place)


def turn_off():
    (folder() / NAME).unlink(missing_ok=True)
