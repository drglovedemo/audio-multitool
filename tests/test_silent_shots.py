"""The hidden screenshot tool keeps Windows quiet (design/silent.py). Runs in its own process so the test process
itself is never changed."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

CHECK = r'''
import ctypes, sys
sys.path.insert(0, sys.argv[1])
from design import silent
assert silent.mute()
ctypes.windll.user32.MessageBeep(0)
ctypes.windll.winmm.PlaySoundW("SystemExclamation", None, 0x12003)
print(silent.muted_calls)
'''


@pytest.mark.skipif(os.name != 'nt', reason='Windows only: Mac and Linux need nothing')
def test_alert_sounds_are_swallowed_in_the_screenshot_process():
    done = subprocess.run([sys.executable, '-c', CHECK, str(ROOT)], capture_output=True, text=True, timeout=60,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == '2'   # both calls reached the silent stand-in, none reached Windows


def test_screenshot_tool_mutes_before_qt_starts():
    source = (ROOT / 'design' / 'shots_qt.py').read_text(encoding='utf-8')
    assert source.index('silent.mute()') < source.index('QApplication(')
