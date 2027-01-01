"""Performance benchmark. Measures; changes nothing in your files.

Run from the project folder:  Mac  .venv/bin/python perf/bench.py      Windows  .venv\\Scripts\\python.exe perf\\bench.py
Everything it makes (test songs, settings, outputs) goes into a temporary folder that is deleted at the end.
Prints a table and writes perf/results-<machine>.json so runs can be compared before and after a change.
"""
from __future__ import annotations

import gc
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)          # no console window on the screen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('AUDIO_MULTITOOL_MOTION', 'off')
WORK = Path(tempfile.mkdtemp(prefix='multitool-bench-'))
os.environ['AUDIO_MULTITOOL_CONFIG'] = str(WORK / 'settings.json')
(WORK / 'settings.json').write_text(json.dumps({'output_root': str(WORK / 'out')}))
N_SONGS = int(os.environ.get('BENCH_SONGS', '300'))
RESULTS: dict[str, float | str] = {}


def timed(label, fn, repeat=1):
    times = []
    value = None
    for _ in range(repeat):
        gc.collect()
        t = time.perf_counter()
        value = fn()
        times.append(time.perf_counter() - t)
    RESULTS[label] = round(statistics.median(times) * 1000, 1)
    print(f'{label:<58} {RESULTS[label]:>9.1f} ms')
    return value


def note(label, value):
    RESULTS[label] = value
    print(f'{label:<58} {value!s:>9}')


from memory import rss_mb  # noqa: E402


# ---------------------------------------------------------------- test songs
def make_songs():
    from core import proc
    ffmpeg = proc.exe('ffmpeg')
    music = WORK / 'music'
    base = WORK / 'base'
    base.mkdir()
    cover = base / 'cover.png'
    subprocess.run([ffmpeg, '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=gray:s=600x600', '-frames:v', '1', str(cover)],
                   check=True, creationflags=NO_WINDOW)
    long_mp3 = base / 'long.mp3'
    subprocess.run([ffmpeg, '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=frequency=330:duration=30', '-f', 'lavfi', '-i',
                    'sine=frequency=440:duration=30', '-filter_complex', 'amerge', '-b:a', '192k', str(base / 'plain.mp3')], check=True, creationflags=NO_WINDOW)
    subprocess.run([ffmpeg, '-loglevel', 'error', '-i', str(base / 'plain.mp3'), '-i', str(cover), '-map', '0', '-map', '1',
                    '-c', 'copy', '-id3v2_version', '3', '-metadata', 'title=Song', '-metadata', 'artist=Bench',
                    '-metadata', 'album=Bench', str(long_mp3)], check=True, creationflags=NO_WINDOW)
    flac = base / 'song.flac'
    subprocess.run([ffmpeg, '-loglevel', 'error', '-i', str(base / 'plain.mp3'), '-metadata', 'title=Song', str(flac)], check=True, creationflags=NO_WINDOW)
    for i in range(N_SONGS):
        folder = music / f'Artist {i // 50}' / f'Album {i // 10}'
        folder.mkdir(parents=True, exist_ok=True)
        src = flac if i % 10 == 9 else long_mp3
        shutil.copy(src, folder / f'{i % 10 + 1:02d} Song {i}{src.suffix}')
    return music, long_mp3, flac


# ---------------------------------------------------------------- start-up
def startup():
    code = ('import time,sys; t=time.perf_counter(); sys.path.insert(0, r"%s");'
            'from PySide6.QtWidgets import QApplication; app=QApplication([]); a=time.perf_counter();'
            'from app.window import MainWindow; b=time.perf_counter(); w=MainWindow(); c=time.perf_counter(); w.show();'
            'app.processEvents(); d=time.perf_counter(); sys.path.insert(0, r"%s"); import memory;'
            'print(a-t, b-a, c-b, d-c, len(sys.modules), memory.rss_mb())') % (ROOT, ROOT / 'perf')
    rows, lazy = [], []
    for _ in range(3):
        out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, env=dict(os.environ), creationflags=NO_WINDOW)
        rows.append([float(x) for x in out.stdout.split()[-6:]])
        out = subprocess.run([sys.executable, '-c', code.replace('MainWindow()', 'MainWindow(lazy=True)')],
                             capture_output=True, text=True, env=dict(os.environ), creationflags=NO_WINDOW)
        lazy.append([float(x) for x in out.stdout.split()[-6:]])
    note('startup: build MainWindow as the app does, first page only (ms)',
         round(statistics.median(r[2] for r in lazy) * 1000))
    note('startup: show + first paint, first page only (ms)', round(statistics.median(r[3] for r in lazy) * 1000))
    med = [statistics.median(r[i] for r in rows) for i in range(6)]
    note('memory: peak at first paint, fresh process (MB)', med[5])
    note('startup: import Qt + QApplication (ms)', round(med[0] * 1000))
    note('startup: import window + tools code (ms)', round(med[1] * 1000))
    note('startup: build MainWindow with all pages (ms)', round(med[2] * 1000))
    note('startup: show + first paint (ms)', round(med[3] * 1000))
    note('startup: modules loaded at first paint', int(med[4]))
    t = time.perf_counter()
    subprocess.run([sys.executable, '-c', 'pass'], creationflags=NO_WINDOW)
    note('startup: bare python interpreter (ms)', round((time.perf_counter() - t) * 1000))
    out = subprocess.run([sys.executable, '-X', 'importtime', '-c', 'import sys; sys.path.insert(0, r"%s"); '
                          'from PySide6.QtWidgets import QApplication; app=QApplication([]); from app.window import MainWindow; '
                          'MainWindow()' % ROOT], capture_output=True, text=True, env=dict(os.environ), creationflags=NO_WINDOW)
    tops = []
    for line in out.stderr.splitlines():
        parts = line.split('|')
        if len(parts) == 3 and parts[1].strip().isdigit() and not parts[2].startswith('  '):
            tops.append((int(parts[1]), parts[2].strip()))
    tops.sort(reverse=True)
    note('startup: slowest top-level imports (ms)', ', '.join(f'{n} {us // 1000}' for us, n in tops[:8]))


# ---------------------------------------------------------------- work code (no window)
def work(music, long_mp3, flac):
    from core import media, parallel, tags
    from tools.player import logic as player_logic
    from tools.library import logic as library_logic
    from tools.analyzer import logic as analyzer_logic
    note('workers: parallel.file_workers()', parallel.file_workers())
    files = timed(f'media.collect {N_SONGS} songs in nested folders', lambda: media.collect([music])[0], 3)
    timed('tags.read_tags one mp3 with cover', lambda: tags.read_tags(long_mp3), 20)
    timed('tags.read_tags one flac', lambda: tags.read_tags(flac), 20)
    timed('media.probe (ffprobe) one mp3', lambda: media.probe(long_mp3), 5)
    timed(f'player logic.load_many {N_SONGS} songs', lambda: player_logic.load_many([music]), 2)
    timed(f'library collect + load_track x{N_SONGS}', lambda: [library_logic.load_track(p) for p in
                                                              library_logic.collect([music])[0]], 2)
    timed('analyzer.analyze one 30 s song (decode + BPM/key)', lambda: analyzer_logic.analyze(long_mp3), 2)
    timed('analyzer decode only, 30 s', lambda: analyzer_logic.decode(long_mp3), 2)
    few = files[:16]
    timed('analyzer.analyze_many 16 songs (parallel)', lambda: analyzer_logic.analyze_many(few), 1)
    return files


def convert(files):
    from core import encode
    from core.safety import OutputGuard
    from tools.converter import logic as conv
    engine = timed('converter get_engine (ffmpeg -encoders etc.)', lambda: conv.get_engine(refresh=True), 1)
    guard = OutputGuard(WORK / 'out')
    s_mp3 = encode.EncodeSettings('libmp3lame', 'mp3', 'mp3', bitrate=192)
    s_flac = encode.EncodeSettings('flac', 'flac', 'flac')
    timed('convert one 30 s song -> MP3 192k', lambda: engine.convert(files[0], guard, 'b1', s_mp3), 2)
    timed('convert one 30 s song -> FLAC', lambda: engine.convert(files[0], guard, 'b2', s_flac), 2)
    from core import parallel
    timed('convert 16 songs -> MP3 in parallel (file_workers)', lambda: parallel.run_all(
        lambda i, p: engine.convert(p, guard, 'b3', s_mp3), files[:16], workers=parallel.file_workers()), 1)


def tag_save(files):
    from core.safety import OutputGuard
    from tools.library import logic as lib
    guard = OutputGuard(WORK / 'out')
    tracks = [lib.load_track(p) for p in files[:20]]
    for t in tracks:
        t.current['title'] = t.current.get('title', '') + ' edited'
    timed('library save_track x20 one by one (copy into Tagged + write)', lambda: [lib.save_track(t, guard) for t in tracks], 1)
    more = [lib.load_track(p) for p in files[20:40]]
    for t in more:
        t.current['title'] = t.current.get('title', '') + ' edited'
    timed('library save_many x20 (as the app does, in parallel)', lambda: lib.save_many(more, guard), 1)


def equalizer():
    import numpy as np
    t = time.perf_counter()
    from tools.player import eq
    note('equalizer: import numpy+scipy+eq (ms)', round((time.perf_counter() - t) * 1000))
    e = eq.Equalizer(48000, 2, [6, 5, 4, 2, 0, -1, 0, 2, 3, 4])
    block = np.random.default_rng(1).standard_normal((48000 // 100, 2)).astype(np.float32) * 0.2   # 10 ms blocks
    def one_second():
        for _ in range(100):
            e.process(block)
    timed('equalizer: 1 s of 48 kHz stereo in 10 ms blocks (CPU ms)', one_second, 5)
    e20 = eq.Equalizer(48000, 2, [3] * 20, freqs=[int(25 * 1.4 ** k) for k in range(20)])
    timed('equalizer: same with 20 bands', lambda: [e20.process(block) for _ in range(100)], 5)


# ---------------------------------------------------------------- the window (offscreen)
def gui(music):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    app = QApplication.instance() or QApplication([])
    from app.window import MainWindow
    w = MainWindow()
    w.show()
    app.processEvents()
    player = w.tool_widgets['player']

    def wait(cond, timeout=120):
        end = time.perf_counter() + timeout
        while not cond() and time.perf_counter() < end:
            app.processEvents()
            time.sleep(0.002)

    # longest GUI freeze while the Player adds a big folder (event-loop lag sampler)
    gaps, last = [], [time.perf_counter()]
    def tick():
        now = time.perf_counter(); gaps.append(now - last[0]); last[0] = now
    timer = QTimer(); timer.setInterval(5); timer.timeout.connect(tick); timer.start()
    t = time.perf_counter()
    player.load([music])
    wait(lambda: len(player.queue.tracks) == N_SONGS)
    note(f'player: add folder of {N_SONGS} to list shown (ms)', round((time.perf_counter() - t) * 1000))
    note('player: longest window freeze while adding (ms)', round(max(gaps) * 1000))
    timer.stop()
    timed(f'player: redraw list _refill() with {N_SONGS} songs', player._refill, 3)
    timed('player: _mark_all() (play marks on every row)', player._mark_all, 3)
    note('memory: peak after Player loaded (MB)', rss_mb())

    library = w.tool_widgets['library']
    gaps.clear(); last[0] = time.perf_counter(); timer.start()
    t = time.perf_counter()
    library.load([music])
    app.processEvents()
    wait(lambda: not library.busy())
    note(f'library: add folder of {N_SONGS} until table filled (ms)', round((time.perf_counter() - t) * 1000))
    note('library: longest window freeze while adding (ms)', round(max(gaps) * 1000))
    timer.stop()
    for name, page in w.tool_widgets.items():
        t = time.perf_counter()
        w.show_tool(name) if hasattr(w, 'show_tool') else None
        app.processEvents()
        RESULTS[f'switch page: {name} (ms)'] = round((time.perf_counter() - t) * 1000, 1)
    print('switch page (ms):', {k[13:-5]: v for k, v in RESULTS.items() if k.startswith('switch page')})
    note('memory: peak at end (MB)', rss_mb())
    player.shutdown()
    w.close()


def main():
    note('machine', f'{platform.system()} {platform.machine()} {platform.processor() or ""} cpus={os.cpu_count()}')
    note('python', platform.python_version())
    startup()
    music, long_mp3, flac = make_songs()
    files = work(music, long_mp3, flac)
    convert(files)
    tag_save(files)
    equalizer()
    gui(music)
    out = ROOT / 'perf' / f'results-{platform.system().lower()}.json'
    out.write_bytes(json.dumps(RESULTS, indent=1).encode())
    print('written', out)


if __name__ == '__main__':
    try:
        main()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
