"""Start with Windows (V7.05): one value in the user's own "Run" list (HKEY_CURRENT_USER, no admin rights), named
"Audio Multitool", that starts this project's pythonw.exe with ``run.pyw --background``: the app starts hidden in the
tray at sign-in, so a song opened later plays at once. Turning it off deletes that value only. Windows only.
No Qt here; the registry is passed in (tests use a fake one, ``default_registry`` is replaced in conftest.py)."""
from __future__ import annotations

from pathlib import Path

from .fileassoc import ROOT, Value

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME = 'Audio Multitool'
FLAG = '--background'               # run.pyw's argument for a start without a window


def default_registry():
    from .fileassoc import WindowsRegistry
    return WindowsRegistry()


def command(pythonw: Path, script: Path) -> str:
    return f'"{pythonw}" "{script}" {FLAG}'


def this_command() -> str:
    from .shortcut import pythonw
    return command(pythonw(), ROOT / 'run.pyw')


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
