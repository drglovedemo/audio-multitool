"""Start the Audio Multitool window."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


WARM_UP_MS = 1000               # after start-up, when the Player gets its sound engine ready (see MainWindow.warm_up)


def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv
    files = [a for a in args[1:] if Path(a).exists()]
    # A copy started to open a song while the app runs (Explorer starts one per song) hands it over and quits before
    # Qt is loaded (V5.95). If that does not work, single.claim below tries again the Qt way and may start listening.
    from . import handover
    if handover.send(files):
        return 0
    if os.name == 'nt':
        # Own taskbar icon instead of Python's.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('AudioMultitool.App')
    from core import system
    system.add_program_dirs()
    system.set_mac_app_name('Audio Multitool')
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(args)
    # One running copy (V5.1): under a lock, hand over (if a copy started listening meanwhile) or start listening.
    # Done before the window is built.
    from . import single
    handed_over, server = single.claim(files)
    if handed_over:
        return 0
    incoming = single.Incoming(server, held=True)    # nothing is handed on before the window exists
    app.installEventFilter(incoming)            # the Mac's "open these files" events (Finder, Open with)

    from PySide6.QtCore import QTimer

    from core.theme import QSS, app_icon
    from .window import MainWindow, install_excepthook

    app.setApplicationName('Audio Multitool')
    app.setWindowIcon(app_icon())
    app.setStyle('Fusion')
    app.setStyleSheet(QSS)
    window = MainWindow()
    install_excepthook(window)
    # The Player's sound engine gets ready in the background (V6.05): at once when songs were opened with the app (it
    # then gets ready while the window appears), when the first song arrives (a Mac's Finder sends them as events), or a
    # moment after the window appears, so it never slows that down. Only the first of these does anything.
    if files:
        window.warm_up()
    QTimer.singleShot(WARM_UP_MS, window.warm_up)
    window.show()
    incoming.ready.connect(lambda paths, more: window.warm_up())     # before open_paths: connected first, runs first
    incoming.ready.connect(window.open_paths)
    incoming.wake.connect(window.bring_forward)
    incoming.add(files)                         # audio files go to the Player, anything else to Library & Tags
    incoming.release()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
