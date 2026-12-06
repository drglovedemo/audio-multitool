"""Start the Audio Multitool window."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    if os.name == 'nt':
        # Own taskbar icon instead of Python's.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('AudioMultitool.App')
    from core import system
    system.add_program_dirs()
    system.set_mac_app_name('Audio Multitool')
    from PySide6.QtWidgets import QApplication

    from core.theme import QSS, app_icon
    from .window import MainWindow, install_excepthook

    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName('Audio Multitool')
    app.setWindowIcon(app_icon())
    app.setStyle('Fusion')
    app.setStyleSheet(QSS)
    window = MainWindow()
    install_excepthook(window)
    window.show()
    files = [a for a in (argv if argv is not None else sys.argv)[1:] if Path(a).exists()]
    if files:
        window.bus.send('library', files)
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
