"""Bringing the window forward when songs are opened from Explorer or Finder (v.8.7.1).

Windows only lets a program take the front when the program that has it allows that. Explorer starts a new copy of the
app for the double-clicked song; that copy is allowed, the running copy (which owns the window) is not. So the new copy
calls ``allow_foreground()`` before it hands the song over, and the running copy then restores and raises the window
with ``raise_window``. A minimized window is restored to the state it had (maximized stays maximized).
The setting (``SETTING``, on unless switched off) only decides whether opening songs does this at all.
"""
from __future__ import annotations

from core import system

SETTING = 'bring_forward_on_open'       # settings.json: False = opening songs from Explorer leaves the window where it is
ASFW_ANY = -1                           # AllowSetForegroundWindow: any process may take the front
SW_SHOW, SW_RESTORE = 5, 9


def enabled(settings) -> bool:
    """On unless the owner switched it off."""
    return settings.get(SETTING) is not False


def allow_foreground() -> None:
    """Called by the copy Explorer started: let the running copy take the front. Never raises."""
    if not system.IS_WINDOWS:
        return
    try:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(ASFW_ANY)
    except (AttributeError, OSError):
        pass


def raise_window(window) -> bool:
    """Windows: restore a minimized window (to maximized if it was) and bring it to the front. False elsewhere or when
    Windows refuses, so the caller can use Qt's own calls."""
    if not system.IS_WINDOWS:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user = ctypes.windll.user32
        for name in ('IsIconic', 'SetForegroundWindow', 'BringWindowToTop'):
            getattr(user, name).argtypes = [wintypes.HWND]
        user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        hwnd = int(window.winId())
        user.ShowWindow(hwnd, SW_RESTORE if user.IsIconic(hwnd) else SW_SHOW)
        user.BringWindowToTop(hwnd)
        return bool(user.SetForegroundWindow(hwnd))
    except (AttributeError, OSError, ValueError):
        return False
