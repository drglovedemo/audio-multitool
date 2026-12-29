"""How long the window takes to react while it is used: skins, light and dark, pages, a list in the Player (Windows, on an
invisible desktop).   .venv\\Scripts\\python.exe perf\\in_use.py [project folder] [songs]

Each number is the time until the window is painted again, animations off; medians of several rounds."""
from __future__ import annotations

import json
import os
import statistics
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent


def inside(root: str, out: str, songs: int):
    sys.path.insert(0, root)
    rows: dict[str, list[float]] = {}
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from core import fonts, skins, theme
    from core.style import AppStyle
    fonts.load()
    app.setStyle(AppStyle())
    theme.apply('light', skin='silver')
    from app.window import MainWindow
    window = MainWindow(lazy=True)
    window.show()

    def settle():
        for _ in range(6):
            app.sendPostedEvents()
            app.processEvents()

    def timed(name, action):
        settle()
        start = time.perf_counter()
        action()
        settle()
        rows.setdefault(name, []).append((time.perf_counter() - start) * 1000)
        Path(out).write_text(json.dumps(rows), encoding='utf-8')
    settle()
    start = time.perf_counter()
    window.build_all()
    settle()
    rows['build the other pages'] = [(time.perf_counter() - start) * 1000]

    def rounds(suffix, keys):
        for mode in ('light', 'dark'):
            for key in [*keys, 'silver']:
                timed(f'skin → {key} {suffix}', lambda k=key, m=mode: theme.apply(m, skin=k))
        for _ in range(2):
            for mode in ('light', 'dark'):
                timed(f'light/dark {suffix}', lambda m=mode: theme.apply(m))
        for _ in range(3):
            for name in [*window.tool_widgets, 'settings']:
                timed(f'page → {name} {suffix}', lambda n=name: window.show_tool(n))
    if not songs:
        rounds('(empty)', [skin.key for skin in skins.available()])
    player = window.tool_widgets['player']
    from tools.player import logic
    tracks = [logic.PlayerTrack(Path(f'C:/none/Artist {i // 40}/Song {i}.mp3'), title=f'Song {i}', artist=f'Artist {i // 40}',
                          album=f'Album {i // 10}') for i in range(songs)] if songs else []
    if tracks:
        window.show_tool('player')
        player.queue.add(tracks)
        timed(f'fill the list ({songs} songs)', player._refill)
        rounds(f'({songs} songs)', ['mono'])
        for _ in range(3):
            timed(f'refill the list ({songs} songs)', player._refill)
    Path(out).write_text(json.dumps(rows), encoding='utf-8')


def main():
    if len(sys.argv) > 3 and sys.argv[1] == '--inside':
        try:
            inside(sys.argv[2], sys.argv[3], int(sys.argv[4]))
        except Exception:
            Path(sys.argv[3]).write_text(json.dumps({'error': traceback.format_exc()}), encoding='utf-8')
        os._exit(0)
    sys.path.insert(0, str(HERE))
    import hidden_desktop
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent
    songs = sys.argv[2] if len(sys.argv) > 2 else '500'
    work = Path(tempfile.mkdtemp(prefix='multitool-in-use-'))
    (work / 'settings.json').write_text(json.dumps({'language': 'en', 'output_root': str(work / 'out'),
                                                    'player': {'volume': 0, 'eq_on': False}}))
    env = dict(os.environ, AUDIO_MULTITOOL_CONFIG=str(work / 'settings.json'), AUDIO_MULTITOOL_MOTION='off',
               AUDIO_MULTITOOL_INSTANCE=work.name)
    hidden_desktop.take_turn()
    program = hidden_desktop.run([sys.executable, __file__, '--inside', root, work / 'rows.json', songs], env, cwd=root)
    try:
        program.wait(55)
    except TimeoutError:
        print('Stopped after 55 s; what was measured until then:')
    finally:
        program.terminate()
    rows = json.loads((work / 'rows.json').read_text(encoding='utf-8'))
    if 'error' in rows:
        sys.exit(rows['error'])
    for name, values in rows.items():
        print(f'{name:<44}{statistics.median(values):>8.0f}{max(values):>8.0f}   (median, slowest)')


if __name__ == '__main__':
    main()
