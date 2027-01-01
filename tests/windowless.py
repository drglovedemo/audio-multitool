"""What a test starts in the app's place. The app is a windowed program; the plain python.exe is a console one, and started the way the app is
(by the update's finishing step, by a move) it opens a console window on the screen."""
import sys
from pathlib import Path

# No console, so sys.stdout and sys.stderr are None in it: a stand-in must not print.
PYTHON = str(Path(sys.executable).with_name('pythonw.exe')) if sys.platform == 'win32' else sys.executable
