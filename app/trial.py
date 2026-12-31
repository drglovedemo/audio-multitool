"""Testing only (``ENV``): one folder stands in for everything of this account's that the app writes outside its own settings,
so a real packaged copy can be tried out without touching any of it: ``Programs``, ``Downloads``, ``Desktop``, ``Start menu``, ``Recycle Bin``,
``registry.json`` and ``opens.json``. Windows' Settings is not opened then. Without that variable nothing here does anything. No Qt."""
from __future__ import annotations

import json
import os
from pathlib import Path

ENV = 'AUDIO_MULTITOOL_TRIAL'


def folder(name: str) -> Path | None:
    """The stand-in for ``name``, or None: this is no trial."""
    base = os.environ.get(ENV)
    return Path(base) / name if base else None


def registry():
    path = folder('registry.json')
    return None if path is None else FileRegistry(path)


def opened_types() -> list[str] | None:
    """Stands in for what Windows or macOS says about which types open with the app: a list in ``opens.json``. None: this is no trial."""
    path = folder('opens.json')
    if path is None:
        return None
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        return []


class FileRegistry:
    """A registry in a file, one change to a line: [key, name, data], or [key] and [key, name] for what was taken away. (The menu in Explorer can
    have almost two thousand values: a file written anew for each would take minutes.)"""

    def __init__(self, path: Path):
        self.path, self._size, self._values = path, 0, {}

    def _read(self) -> dict:
        size = self.path.stat().st_size if self.path.exists() else 0
        if size != self._size:                          # another copy of the app wrote too
            self._values = {}
            for line in self.path.read_text('utf-8').splitlines():
                self._apply(json.loads(line))
            self._size = size
        return self._values

    def _apply(self, change: list):
        match change:
            case [key, name, data]:
                self._values[key, name] = data
            case [key, name]:
                self._values.pop((key, name), None)
            case [key]:
                for where in [where for where in self._values if where[0] == key or where[0].startswith(key + '\\')]:
                    del self._values[where]

    def _write(self, *change):
        self._read()
        self._apply(list(change))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, 'a', encoding='utf-8', newline='\n') as out:
            out.write(json.dumps(change) + '\n')
        self._size = self.path.stat().st_size

    def values(self) -> dict:
        return dict(self._read())

    def set(self, value):
        self._write(value.key, value.name, value.data)

    def get(self, key: str, name: str):
        return self._read().get((key, name))

    def delete_value(self, key: str, name: str):
        if (key, name) in self._read():
            self._write(key, name)

    def delete_if_empty(self, key: str):
        pass                            # a key without anything in it is not kept here

    def delete_tree(self, key: str):
        if any(where[0] == key or where[0].startswith(key + '\\') for where in self._read()):
            self._write(key)
