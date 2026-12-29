"""Screenshots of the real app, taken without showing anything on screen (development tool, not part of the app).

    python design/shots_qt.py [--out shots] [--size 1280x800] [--only download,library,...]

Builds the main window with a throw-away settings file and output folder, then saves one picture per page and one of
the controls gallery (``design/gallery.py``) into ``--out`` (default ``design/shots``, ignored by git). Uses the
normal platform with ``WA_DontShowOnScreen``, so fonts render as in the app but no window appears, takes focus or
steals the mouse. Page scenes with real content can be added in ``SCENES`` (``design/scenes.py``).
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', default=str(ROOT / 'design' / 'shots'))
    parser.add_argument('--size', default='1280x800')
    parser.add_argument('--mode', default='light', choices=('light', 'dark'), help='the look to take pictures in')
    parser.add_argument('--skin', default='silver', help='the skin to take pictures in (core/skins)')
    parser.add_argument('--lang', default='en', choices=('en', 'es'), help='language of the pictures')
    parser.add_argument('--only', default='', help='comma-separated scene names')
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    width, height = (int(n) for n in args.size.lower().split('x'))
    temp = Path(tempfile.mkdtemp(prefix='multitool-shots-'))
    os.environ['AUDIO_MULTITOOL_CONFIG'] = str(temp / 'settings.json')

    from design import silent
    silent.mute()   # scenes show warning boxes: no Windows alert sounds on the PC (design/silent.py)
    from design import clipboard
    clipboard.stand_in()
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    from core import fonts, language, settings
    settings.reset()
    settings.current().set('output_root', str(temp / 'Output'))
    settings.current().set(language.SETTING, language.ENGLISH if args.lang == 'en' else language.SPANISH)
    from app.main import use_language
    use_language(app)
    from core.style import AppStyle
    from core import theme
    fonts.load()
    app.setStyle(AppStyle())
    theme.apply(args.mode, skin=args.skin)
    from app.window import MainWindow
    from design import scenes

    window = MainWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.resize(width, height)
    window.show()
    wanted = {name for name in args.only.split(',') if name}
    saved = []
    for name, scene in scenes.SCENES.items():
        if wanted and name not in wanted:
            continue
        widget = scene(window, temp) or window
        settle(app)
        path = out / f'{name}.png'
        widget.grab().save(str(path))
        saved.append(path.name)
    print('saved', len(saved), 'pictures in', out)
    window.close()
    return 0


def settle(app, ms: int = 450):
    """Let layouts, fades and background reads finish before a picture is taken."""
    from PySide6.QtCore import QEventLoop, QTimer
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    app.processEvents()


if __name__ == '__main__':
    raise SystemExit(main())
