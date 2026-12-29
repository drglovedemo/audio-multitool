"""A clipboard of their own for the pictures: a scene must neither show what the owner last copied nor replace it."""
from __future__ import annotations


class Clipboard:
    def __init__(self):
        self._text = ''

    def text(self) -> str:
        return self._text

    def setText(self, text: str):       # noqa: N802 (Qt's name)
        self._text = text

    def clear(self):
        self._text = ''


def stand_in():
    """From now on every ``QGuiApplication.clipboard()`` of this process is this one."""
    from PySide6.QtGui import QGuiApplication
    own = Clipboard()
    QGuiApplication.clipboard = staticmethod(lambda: own)
