"""Start with Windows (V7.05): one value in the user's own "Run" list (HKEY_CURRENT_USER, no admin rights), named
"Audio Multitool", that starts this project's pythonw.exe with ``run.pyw --background`` (a packaged build: its own
program with ``--background``, V7.15): the app starts hidden in the tray at sign-in, so a song opened later plays at
once. Turning it off deletes that value only. Windows only.
No Qt here; the registry is passed in (tests use a fake one, ``default_registry`` is replaced in conftest.py)."""
from __future__ import annotations

from pathlib import Path

from . import launch
from .fileassoc import Value

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME = 'Audio Multitool'
FLAG = '--background'               # run.pyw's argument for a start without a window


def default_registry():
    from .fileassoc import WindowsRegistry
    return WindowsRegistry()


def command(program: Path, script: Path | None = None) -> str:
    return launch.command_line(program, script, FLAG)


def this_command() -> str:
    """The command for this copy: the project's pythonw.exe + run.pyw, or the packaged app's own program."""
    return command(*launch.program())


def state(registry=None) -> str:
    """'on', 'off', or 'moved' (set up from another folder or Python: turning it on again fixes that)."""
    registry = registry or default_registry()
    found = registry.get(RUN_KEY, NAME)
    if not found:
        return 'off'
    return 'on' if found == this_command() else 'moved'


def turn_on(registry=None):
    (registry or default_registry()).set(Value(RUN_KEY, NAME, this_command()))


def turn_off(registry=None):
    (registry or default_registry()).delete_value(RUN_KEY, NAME)
