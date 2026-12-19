"""Right-click → "Add to Audio Multitool queue" in Explorer (v.8.7.0), for audio files and for folders. Windows only.

Per user (``HKEY_CURRENT_USER``, no administrator rights), one verb key per place, all named ``AudioMultitool.Queue``:
- ``Software\\Classes\\SystemFileAssociations\\<extension>\\shell\\AudioMultitool.Queue`` for every audio extension:
  shown on those files whichever app opens them, without taking any default;
- ``Software\\Classes\\Directory\\shell\\AudioMultitool.Queue`` for folders (the app reads the audio inside, recursively).

Each runs this project's ``pythonw.exe run.pyw --queue "%1"`` (a packaged build: its own program), with
``MultiSelectModel = Player`` so a selection of up to 100 items works: Explorer starts one copy per item and
``app.single`` gathers them, in name order, at the end of the queue. On Windows 11 such entries show under
"Show more options" (Shift+right-click); the short menu needs a signed app package, which this app does not have.
Turning it off deletes those keys only. No Qt here; tests pass a fake registry (``default_registry`` is replaced in
conftest.py).
"""
from __future__ import annotations

from pathlib import Path

from . import fileassoc, launch
from .fileassoc import CLASSES, Value

VERB = 'AudioMultitool.Queue'
FLAG = '--queue'
LABEL = 'Add to Audio Multitool queue'


def default_registry():
    return fileassoc.WindowsRegistry()


def command(program: Path, script: Path | None = None) -> str:
    return launch.command_line(program, script, FLAG, '"%1"')


def keys(extensions=None, verb: str = VERB) -> list[str]:
    """Every verb key this feature owns: one per audio extension, then the folders' one (last)."""
    extensions = fileassoc.audio_extensions() if extensions is None else list(extensions)
    return ([f'{CLASSES}SystemFileAssociations\\{extension}\\shell\\{verb}' for extension in extensions]
            + [f'{CLASSES}Directory\\shell\\{verb}'])


def values(program: Path, script: Path | None, icon: Path, extensions=None, verb: str = VERB,
           label: str = LABEL) -> list[Value]:
    line = command(program, script)
    found = []
    for key in keys(extensions, verb):
        found += [Value(key, '', label), Value(key, 'Icon', f'{icon},0'), Value(key, 'MultiSelectModel', 'Player'),
                  Value(key + r'\command', '', line)]
    return found


def state(registry=None, program: Path | None = None) -> str:
    """'on', 'off', or 'moved' (set up from another folder or Python: turning it on again fixes that)."""
    registry = registry or default_registry()
    found = registry.get(keys([])[0] + r'\command', '')
    if not found:
        return 'off'
    this = launch.program() if program is None else (program, fileassoc.ROOT / 'run.pyw')
    return 'on' if found == command(*this) else 'moved'


def turn_on(registry=None, paths=None, label: str = LABEL):
    registry = registry or default_registry()
    program, script, icon = paths or fileassoc.windows_paths()
    for value in values(program, script, icon, label=label):
        registry.set(value)
    if isinstance(registry, fileassoc.WindowsRegistry):      # the real one (tests use a fake)
        fileassoc.notify_shell()


def turn_off(registry=None):
    registry = registry or default_registry()
    for key in keys():
        registry.delete_tree(key)
    if isinstance(registry, fileassoc.WindowsRegistry):      # the real one (tests use a fake)
        fileassoc.notify_shell()
