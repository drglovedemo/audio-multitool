"""A click on a window that waits for the answer to a question (Windows only).

Such a window is disabled, and Windows plays its error sound for every click on it, as if something went wrong. Here the click
brings the open question to the front instead, without a sound. Windows tells the window about such a click with a
WM_SETCURSOR message; ``native_event`` of the windows that can be blocked passes it on."""
from __future__ import annotations

from functools import cache

WM_SETCURSOR = 0x0020
HTERROR = 0xFFFE                                    # -2 in 16 bits: "this window is disabled"
BUTTON_DOWN = (0x0201, 0x0204, 0x0207, 0x020B)      # left, right, middle, side


def quiet_click(msg) -> bool:
    """True if this WM_SETCURSOR was a click on a blocked window: then it is dealt with, and Windows must not get it."""
    if msg.lParam & 0xFFFF != HTERROR or (msg.lParam >> 16) & 0xFFFF not in BUTTON_DOWN:
        return False
    show_question(msg.hWnd)
    return True


@cache
def _user32():
    import ctypes
    from ctypes import wintypes
    user = ctypes.WinDLL('user32')                  # its own copy: other modules' argument types stay theirs
    user.GetLastActivePopup.restype = wintypes.HWND
    user.GetLastActivePopup.argtypes = [wintypes.HWND]
    user.SetForegroundWindow.argtypes = [wintypes.HWND]
    return user


def show_question(hwnd):
    """Bring what the window waits for to the front (also the system's own file window)."""
    popup = _user32().GetLastActivePopup(hwnd)
    if popup and popup != hwnd:
        _user32().SetForegroundWindow(popup)
        return
    from PySide6.QtWidgets import QApplication
    question = QApplication.activeModalWidget()     # the mini player: the question belongs to the main window
    if question is not None:
        question.raise_()
        question.activateWindow()
