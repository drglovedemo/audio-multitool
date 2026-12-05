"""'Send to' between tools. Tools never import each other; they exchange file lists here."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class Bus(QObject):
    files = Signal(str, list)      # (target tool id, [paths])
    show_tool = Signal(str)        # ask the window to switch to a tool's tab

    def send(self, target: str, paths, *, show: bool = True):
        paths = [str(p) for p in paths]
        if not paths:
            return
        self.files.emit(target, paths)
        if show:
            self.show_tool.emit(target)
