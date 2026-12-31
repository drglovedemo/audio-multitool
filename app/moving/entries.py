"""What leads to the app from outside follows it to its new place: the Start menu, a shortcut of the app's own on the desktop, "Open with", Explorer's
menu, "Start with Windows"; on a Mac, Launch Services. Only entries that are there, and only those that lead to the old place or to nothing any more.
Whether Windows starts the app at sign-in (Task Manager) stays as it was."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from core import applog, system

from .. import autostart, fileassoc, launch, rightclick, shortcut, startmenu
from . import place

_PROGRAM = re.compile(r'\s*"([^"]+)"')


def _astray(command, old: str) -> bool:
    """Whether a command, or a path, leads to the program ``old`` or to one that is not there."""
    if not isinstance(command, str) or not command:
        return False
    found = _PROGRAM.match(command)
    program = found[1] if found else command
    return bool(old) and place.same(program, old) or not os.path.isfile(program)


def _link(folder: Path, old: str) -> bool:
    """The app's own shortcut in ``folder``, made again when it led to the old place."""
    from PySide6.QtCore import QFileInfo
    link = folder / startmenu.NAME
    if not link.is_file() or not _astray(QFileInfo(str(link)).symLinkTarget() or 'nothing', old):
        return False
    startmenu.put(folder)
    return True


def follow(old_program: str) -> list[str]:
    """Returns the names of what was written anew. One that fails does not hold up the others: Settings shows it as it is."""
    done = []
    steps = {'start menu': lambda: _link(startmenu.folder(), old_program), 'desktop': lambda: _link(shortcut.desktop_folder(), old_program),
             'open with': lambda: _open_with(old_program), 'chosen by hand': lambda: _chosen_by_hand(old_program), 'right click': lambda: _right_click(old_program), 'start': lambda: _start(old_program)} \
        if system.IS_WINDOWS else {'open with': lambda: _launch_services(old_program)} if system.IS_MAC else {}
    for name, step in steps.items():
        try:
            if step():
                done.append(name)
        except Exception as error:
            applog.write(f'The entry "{name}" could not follow the app: {type(error).__name__}: {error}')
    return done


def _open_with(old: str) -> bool:
    if fileassoc.windows_state() != 'moved' or not _astray(fileassoc.default_registry().get(fileassoc.OPEN_KEY, ''), old):
        return False
    fileassoc.set_up_windows()
    return True


def _chosen_by_hand(old: str) -> bool:
    """What Windows itself writes down when somebody picks the program's file for a type ("Choose another app", then the file)."""
    registry, key = fileassoc.default_registry(), rf'{fileassoc.CLASSES}{fileassoc.ours()[1]}\shell\open\command'
    if not _astray(registry.get(key, ''), old):
        return False
    registry.set(fileassoc.Value(key, '', fileassoc.open_command(*launch.program())))
    return True


def _right_click(old: str) -> bool:
    if rightclick.state() != 'moved' or not any(_astray(command, old) for command in rightclick.commands()):
        return False
    rightclick.write_again()
    return True


def _start(old: str) -> bool:
    if autostart.state() != 'moved' or not _astray(autostart.default_registry().get(autostart.RUN_KEY, autostart.NAME), old):
        return False
    autostart.turn_on()
    return True


def _launch_services(old: str) -> bool:
    """The Mac learns where the app is now, and forgets the old place."""
    bundle = launch.mac_bundle()
    if bundle is None:
        return False
    fileassoc.set_up_mac(bundle)
    if old:
        subprocess.run([system.LSREGISTER, '-u', str(Path(old).parents[2])], capture_output=True)
    return True
