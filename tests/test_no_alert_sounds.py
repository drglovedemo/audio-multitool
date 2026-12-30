"""The app never plays the Windows error sound (v.8.21.1). Runs on the real Windows platform in a process of its own, with
Windows' sound calls replaced by a counter (design/silent.py) and nothing on the screen; tests here use ``offscreen``, where Qt
never makes these sounds."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ROOT

CHECK = r"""
import ctypes, sys
from ctypes import wintypes
sys.path.insert(0, sys.argv[1])
from design import silent
assert silent.mute()
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QAccessibleEvent
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QMessageBox
from app import activity, titlebar
from core import blocked, style
app = QApplication([])
app.setStyle(style.AppStyle())
QAccessible.setActive(True)                 # as when a screen reader or another helper program listens

def sounds(action):
    before = silent.muted_calls
    action()
    app.processEvents()
    return silent.muted_calls - before

class Window(QMainWindow):
    def nativeEvent(self, kind, message):
        return titlebar.native_event(self, kind, message)

window, words = Window(), QLabel('Saved 1 song')
window.setCentralWidget(words)
window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
window.show()

# The counter works: the old way does make a sound
alert = lambda: QAccessible.updateAccessibility(QAccessibleEvent(words, QAccessible.Event.Alert))
assert sounds(alert) == 1
assert sounds(lambda: activity.tell_reader(words, 'Saved 1 song')) == 0
assert sounds(lambda: activity.tell_reader(words, 'Not saved', urgent=True)) == 0

popup = activity.MessagePopup(window)
assert sounds(lambda: popup.show_message('Saved 1 song')) == 0

for kind in QMessageBox.Icon:
    box = QMessageBox(kind, 'Title', 'Words', parent=window)
    signed = not box.iconPixmap().isNull()
    box.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    assert sounds(box.open) == 0, kind
    assert (not box.iconPixmap().isNull()) == signed, kind      # the sign is still there
    box.close()

# A click on the window behind a question
raised = []
blocked.show_question = raised.append
box = QMessageBox(QMessageBox.Icon.Question, 'Title', 'Words', parent=window)
box.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
box.open()
hwnd = int(window.winId())
user = ctypes.WinDLL('user32')
user.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user.IsWindowEnabled.argtypes = [wintypes.HWND]
assert not user.IsWindowEnabled(hwnd)
user.SendMessageW(hwnd, blocked.WM_SETCURSOR, hwnd, 0x0201 << 16 | blocked.HTERROR)
assert raised == [hwnd]
user.SendMessageW(hwnd, blocked.WM_SETCURSOR, hwnd, 0x0200 << 16 | 1)       # a normal mouse move goes on to Qt
assert raised == [hwnd]
print('quiet')
"""


@pytest.mark.skipif(os.name != 'nt', reason='Windows only: a Mac plays no such sounds')
def test_messages_boxes_and_blocked_clicks_make_no_windows_sound(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != 'QT_QPA_PLATFORM'}
    done = subprocess.run([sys.executable, '-c', CHECK, str(ROOT)], capture_output=True, text=True, timeout=120, env=env,
                          cwd=tmp_path, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == 'quiet'


def test_no_code_brings_the_sounds_back():
    """``Event.Alert`` and ``beep()`` are what plays them; a new use must go through ``app.activity.tell_reader``."""
    for folder in ('app', 'core', 'tools'):
        for path in Path(ROOT, folder).rglob('*.py'):
            if 'tests' in path.parts:
                continue
            code = path.read_text(encoding='utf-8')
            for sound in ('QAccessibleEvent(', '.beep(', 'MessageBeep', 'winsound'):
                assert sound not in code, f'{path.name}: {sound}'
