"""Double-click (or use the Audio Multitool shortcut) to start the app without a console window."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import startfail  # noqa: E402


def start() -> int:
    from app.main import main
    return main()


if __name__ == '__main__':
    sys.exit(startfail.run(start))      # a start that fails says so (there is no console to show it)
