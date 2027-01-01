"""How fast is the app, and did a change make it slower? Measures; changes nothing in your files.

Run from the project folder:  Mac  .venv/bin/python perf/bench.py      Windows  .venv\\Scripts\\python.exe perf\\bench.py
    --only start,pages   only these parts (start, pages, lists, songs, player, sets)
    --rounds 7           how often each part is measured (each time in a new process; the middle value counts)
    --against FOLDER     compare with another copy of the code instead (a git worktree of an older version), both taking turns: the only fair way
    --save               keep these numbers in perf/results-<system>.json, to be compared with from then on
    --songs FOLDER       real songs for the part "sets" instead of made-up ones

It takes about three minutes, shows no window and makes no sound. It compares with the saved numbers of this kind of computer and ends with an error (exit
code 1) only when something became CLEARLY slower: ``LIMITS`` leaves much room, because the same start can take twice as long on a busy computer. A small piece
of plain work (``yardstick``) is timed in between; when that is slower too, the limits give way as much. Everything it makes goes into a temporary folder.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)          # no console window on the screen
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = HERE / f'results-{platform.system().lower()}.json'
MANY = 5000                 # rows of a large library
YARDSTICK = 'yardstick: plain Python work (ms)'


class Limit(NamedTuple):
    times: float            # so many times the saved number is a clear loss …
    least: float            # … if it is also this much more


# by the unit at the end of a number's name
LIMITS = {'ms': Limit(1.5, 15), 'MB': Limit(1.25, 15), 'modules': Limit(1.08, 15), 'times as fast as it plays': Limit(1.5, 0)}
MORE_IS_BETTER = 'times as fast as it plays'
SLOW = ('songs', 'sets')     # measured half as often: each takes long, and so much work differs less from round to round
NOTED = 1.05                # with --against: this much is worth a word, if it is more than what the rounds differ


# ---------------------------------------------------------------- the parts. Each runs in a process of its own, with the code of ``root``

def _window(**how) -> Any:
    """The app's window as ``app.main`` makes it, in a hidden Qt."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        from core import tidying
        tidying.start(app)
    except ImportError:                 # (before v.9.2.0)
        pass
    from app.window import MainWindow
    from core import fonts, theme
    from core.style import AppStyle
    fonts.load()
    app.setStyle(AppStyle())
    theme.apply('light', skin='mono')
    window = MainWindow(lazy=True, **how)
    window.show()
    settle()
    return window


def leave():
    """End this process at once; what still waits in the background does not count. (Windows: os._exit stood still for good one time in five, with Qt
    loaded and other threads at work: Qt for Python's own clean-up waits for a thread that is not there any more.)"""
    sys.stdout.flush()
    if os.name == 'nt':
        import ctypes
        end = ctypes.WinDLL('kernel32').TerminateProcess
        end.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        end(-1, 0)
    os._exit(0)


def settle():
    """Everything that is waiting to be laid out and painted."""
    from PySide6.QtWidgets import QApplication
    for _ in range(4):
        QApplication.sendPostedEvents()
        QApplication.processEvents()


def wait_for(there, seconds: float = 60):
    from PySide6.QtWidgets import QApplication
    end = time.perf_counter() + seconds
    while not there():
        if time.perf_counter() > end:
            raise TimeoutError('it did not come')
        QApplication.processEvents()
        time.sleep(0.001)


def took(action, times: int = 1) -> float:
    """The middle time of ``action()`` until everything is painted (ms)."""
    found = []
    for _ in range(times):
        settle()
        begun = time.perf_counter()
        action()
        settle()
        found.append((time.perf_counter() - begun) * 1000)
    return statistics.median(found)


def start(_work, begun) -> dict:
    """An ordinary start, from the program's first moment."""
    import memory
    window = _window()
    shown = time.time() - begun
    modules, used = len(sys.modules), memory.now()['MB']
    window.build_rest()
    wait_for(lambda: not window._waiting and window._settings_page is not None)
    settle()
    return {'start: until the window is there (ms)': shown * 1000, 'start: until every page is there (ms)': (time.time() - begun) * 1000,
            'start: modules loaded with the window (modules)': modules, 'memory: when the window is there (MB)': used,
            'memory: with every page (MB)': memory.now()['MB']}


def pages(_work, _begun) -> dict:
    """Going from page to page, other skins, the settings file."""
    from core import settings, skins, theme
    window = _window()
    window.build_all()
    names = [*window.tool_widgets, 'settings']
    for name in names:
        window.show_tool(name)
        settle()
    found = [statistics.median(each) for each in zip(*([took(lambda name=name: window.show_tool(name)) for name in names] for _ in range(5)))]
    keys = [skin.key for skin in skins.available()]
    changes = [took(lambda key=key, mode=mode: theme.apply(mode, skin=key)) for mode in ('light', 'dark') for key in keys]
    analyzer, kept, numbers = window.tool_widgets['analyzer'], settings.current(), iter(range(99))

    def write():
        kept.set('bench', next(numbers))
        kept.flush()
    window.show_tool('analyzer')
    settle()
    return {'pages: another page, the slowest (ms)': max(found), 'pages: another page (ms)': statistics.median(found),
            'pages: open DJ sets (ms)': took(lambda: analyzer._show_page(analyzer.set_view)),
            'skins: another skin (ms)': statistics.median(changes),
            'settings: one change until it is on the drive (ms)': took(write, 15)}


def lists(_work, _begun) -> dict:
    """A large library: nothing is read from the drive, only the lists are filled."""
    from core import theme
    from tools.library.logic import Track
    from tools.player.logic import PlayerTrack
    window = _window()
    window.build_all()
    places = [Path(f'C:/none/Artist {n // 40}/Album {n // 10}/Song {n}.mp3') for n in range(MANY)]
    player, library = window.tool_widgets['player'], window.tool_widgets['library']
    window.show_tool('player')
    player.queue.add([PlayerTrack(path, title=path.stem, artist=f'Artist {n // 40}', album=f'Album {n // 10}') for n, path in enumerate(places)])
    found = {f'player: show {MANY} songs (ms)': took(player._refill, 3)}
    window.show_tool('library')
    tracks = [Track(path, 'MP3', 'mp3', False, dict(title=path.stem, artist=f'Artist {n // 40}'), dict(title=path.stem, artist=f'Artist {n // 40}'), duration=200.0)
              for n, path in enumerate(places)]
    found[f'library: show {MANY} songs (ms)'] = took(lambda: library._loaded((tracks, [], {}, 0)))
    found[f'skins: another skin with {MANY} songs (ms)'] = statistics.median(took(lambda key=key: theme.apply('dark', skin=key)) for key in ('silver', 'mono', 'silver'))
    found[f'pages: another page with {MANY} songs (ms)'] = statistics.median(took(lambda name=name: window.show_tool(name)) for name in ('player', 'library') * 3)
    return found


def songs(work, _begun) -> dict:
    """Files: tags, conversion and analysis of a few songs at once."""
    from core import encode, parallel
    from core.safety import OutputGuard
    from tools.analyzer import logic as analyzer
    from tools.converter import logic as converter
    from tools.library import logic as library
    files, guard = sorted((work / 'songs').glob('*.mp3')), OutputGuard(Path(tempfile.mkdtemp(dir=work)))
    engine = converter.get_engine(refresh=True)
    kind = encode.EncodeSettings('libmp3lame', 'mp3', 'mp3', bitrate=192)

    def once(action) -> float:
        begun = time.perf_counter()
        action()
        return (time.perf_counter() - begun) * 1000
    found = {'songs: read the tags of 160 (ms)': once(lambda: [library.load_track(path) for path in files * 10]),
             'songs: convert 16 of 30 s to MP3 (ms)': once(lambda: parallel.run_all(lambda _n, path: engine.convert(path, guard, 'Converted', kind), files,
                                                                                     workers=parallel.file_workers())),
             'songs: tempo and key of 16 of 30 s (ms)': once(lambda: analyzer.analyze_many(files))}
    tracks = [library.load_track(path) for path in files]
    for track in tracks:
        track.current['title'] = 'Another title'
    return {**found, 'songs: save the tags of 16 (ms)': once(lambda: library.save_many(tracks, guard))}


def player(work, begun) -> dict:
    """A start with a song until it is heard, and other songs in the running app. The sound goes nowhere (``no_sound``)."""
    import no_sound
    files, heard = sorted((work / 'songs').glob('*.mp3')), []           # heard: (when, the song), for every bit of sound
    window = _window(first='player')
    page = window.tool_widgets['player']
    no_sound.use()
    no_sound.heard.append(lambda size: size and heard.append((time.time(), page.audio._feeder._path)))
    window.warm_up()
    window.open_paths(files[:1])
    wait_for(lambda: heard)
    found, times = {'player: a start with a song until it is heard (ms)': (heard[0][0] - begun) * 1000}, []
    page.load(files[1:])
    wait_for(lambda: len(page.queue) == len(files))
    window.build_all()
    settle()
    for number in range(1, 8):
        wait_for(lambda until=time.time() + 0.3: time.time() > until)           # the song before plays
        asked, path = time.time(), page.queue.tracks[number].path
        heard.clear()
        page.play_row(number)
        wait_for(lambda path=path: any(song == path for _at, song in list(heard)))
        times.append(next(at for at, song in heard if song == path) - asked)
    page.shutdown()
    return {**found, 'player: another song until it is heard (ms)': statistics.median(times) * 1000}


def sets(work, _begun) -> dict:
    """A DJ set of 20 songs: listening to them, the best order, the card for a transition, and the mix as a file."""
    import no_sound
    from core import proc
    from core.safety import OutputGuard
    from tools.analyzer import logic, mixfile, setlist, setview
    from tools.analyzer.live import chain
    from tools.analyzer.live.knobs import How
    no_sound.use()
    files = sorted((work / 'set').iterdir())[:20]
    results = json.loads((work / 'set.json').read_text('utf-8')) if (work / 'set.json').exists() else None
    if results is None:             # once: what the analysis says is not what this part is about
        from tools.analyzer import memory as remembered
        results = [remembered.to_stored(found) for found in logic.analyze_many(files)]
        (work / 'set.json').write_text(json.dumps(results), encoding='utf-8')
    from tools.analyzer import memory as remembered
    found = [setlist.song(path, remembered.from_stored(path, one), title=f'Song {n}', seconds=one['seconds']) for n, (path, one) in enumerate(zip(files, results))]
    clock, token = time.perf_counter, proc.CancelToken()
    begun = clock()
    chain.planner().learn(found, cancel=token)
    heard = clock()
    order = setlist.propose(found, mixes=setview._mixes(found, False, token))
    planned = clock()
    found = [found[n] for n in order]
    chain.planner().mixes(found, [How()] * (len(found) - 1))
    numbers = {'sets: listen to 20 songs (ms)': (heard - begun) * 1000, 'sets: the best order of 20 songs (ms)': (planned - heard) * 1000,
               'sets: every transition of 20 songs (ms)': (clock() - planned) * 1000}
    window = _window()
    window.build_all()
    page = window.tool_widgets['analyzer']
    view = page.set_view
    window.show_tool('analyzer')
    view.set.start(found)
    view.refresh()
    page._show_page(view)
    cards = []
    for number in range(5):
        cards.append(took(lambda n=number: view.transition.show(n)))
        wait_for(lambda: view.transition.card.mix is not None)
    numbers['sets: open the card of a transition (ms)'] = statistics.median(cards)
    begun = clock()
    made = mixfile.make(found[:5], [How()] * 4, 'Bench', 'FLAC', OutputGuard(Path(tempfile.mkdtemp(dir=work))))
    numbers[f'sets: the mix of 5 songs as FLAC ({MORE_IS_BETTER})'] = made.seconds / (clock() - begun)
    return numbers


PARTS = {part.__name__: part for part in (start, pages, lists, songs, player, sets)}


def make_songs(work: Path, parts, real: Path | None):
    """The songs that the parts read: made up, or for the DJ set copies of real ones."""
    sys.path.insert(0, str(ROOT))
    from core import proc
    ffmpeg = proc.exe('ffmpeg')
    if {'songs', 'player'} & set(parts):
        (work / 'songs').mkdir()
        for n in range(16):
            subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', f'sine=frequency={220 + 20 * n}:duration=30', '-f', 'lavfi', '-i', 'color=c=gray:s=600x600',
                            '-frames:v', '1', '-ac', '2', '-b:a', '192k', '-metadata', f'title=Song {n}', '-metadata', 'artist=Bench', str(work / 'songs' / f'{n:02} Song.mp3')],
                           check=True, creationflags=NO_WINDOW)
    if 'sets' in parts:
        (work / 'set').mkdir()
        if real is not None:
            for path in sorted(path for path in real.iterdir() if path.suffix in ('.mp3', '.m4a', '.flac', '.wav'))[:20]:
                shutil.copy2(path, work / 'set' / path.name)
            return
        from tools.analyzer.tests.conftest import song, write_wav
        for n in range(20):
            write_wav(work / 'set' / f'{n:02}.wav', song(('A minor', 'F# minor', 'E major', 'Bb major')[n % 4], 118 + n * 7 % 12, 60))


# ---------------------------------------------------------------- measuring and comparing

def one_round(part: str, root: Path, work: Path) -> dict[str, float]:
    """One part in a new process with settings of its own."""
    folder = Path(tempfile.mkdtemp(dir=work))
    (folder / 'settings.json').write_text(json.dumps({'language': 'en', 'output_root': str(folder / 'out'), 'skin': 'mono', 'player_media_keys': False,
                                                      'update_checked': time.time(), 'player': {'volume': 50, 'eq_on': False}}), encoding='utf-8')
    env = dict(os.environ, AUDIO_MULTITOOL_CONFIG=str(folder / 'settings.json'), AUDIO_MULTITOOL_TRIAL=str(folder / 'trial'), AUDIO_MULTITOOL_MOTION='off',
               AUDIO_MULTITOOL_INSTANCE=folder.name, QT_QPA_PLATFORM='offscreen', PYTHONUTF8='1')
    done = subprocess.run([sys.executable, str(HERE / 'bench.py'), '--inside', part, str(root), str(work), str(time.time())], env=env, cwd=root,
                          capture_output=True, encoding='utf-8', errors='replace', timeout=300, creationflags=NO_WINDOW)
    if done.returncode:
        sys.exit(f'The part "{part}" failed with the code in {root}:\n{done.stderr[-3000:]}')
    return json.loads(done.stdout.splitlines()[-1])


def yardstick() -> float:
    begun, total = time.perf_counter(), 0
    for n in range(1_500_000):
        total += n % 7
    return (time.perf_counter() - begun) * 1000


def measure(parts, roots, rounds: int, work: Path) -> list[dict[str, list[float]]]:
    """Every number of every round, for each copy of the code. They take turns; the first round only
    fills the computer's memory of files."""
    found: list[dict[str, list[float]]] = [{} for _ in roots]
    for part in parts:
        slow = part in SLOW
        for turn in range(1 if slow else 0, (rounds + 1) // 2 + 1 if slow else rounds + 1):
            order = list(enumerate(roots))
            for which, root in order if turn % 2 else reversed(order):
                numbers = one_round(part, root, work)
                if turn:
                    for name, value in {**numbers, YARDSTICK: yardstick()}.items():
                        found[which].setdefault(name, []).append(value)
    return found


def unit(name: str) -> str:
    return name.rsplit('(', 1)[1].rstrip(')')


def verdict(name: str, now: float, before: float, busy: float = 1.0) -> str:
    """'', 'slower' or 'CLEARLY SLOWER' ("more" for memory). ``busy``: how much slower the computer itself is now."""
    limit = LIMITS[unit(name)]
    worse, good = (now, before) if unit(name) != MORE_IS_BETTER else (before, now)
    room = max(1.0, busy) if unit(name) in ('ms', MORE_IS_BETTER) else 1.0
    words = 'slower' if room != 1.0 or unit(name) in ('ms', MORE_IS_BETTER) else 'more'
    if worse > good * limit.times * room and worse - good > limit.least:
        return f'CLEARLY {words.upper()}'
    return words if worse > good * (1 + (limit.times - 1) / 2) * room and worse - good > limit.least / 2 else ''


def spread(values: list[float]) -> float:
    """Half of what the middle half of the rounds differs."""
    if len(values) < 3:
        return 0.0
    low, _middle, high = statistics.quantiles(values, n=4, method='inclusive')
    return (high - low) / 2


def about(root: Path) -> dict[str, str]:
    """What was measured, where and when."""
    def git(*args) -> str:
        return subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, creationflags=NO_WINDOW).stdout.strip()
    version = re.search(r'__version__ = .([\d.]+)', (root / 'core' / '__init__.py').read_text('utf-8'))[1]
    changed = ' and changes that are not in it' if git('status', '--porcelain', '--', 'app', 'core', 'tools') else ''
    return {'version': version, 'commit': git('rev-parse', '--short', 'HEAD') + changed, 'python': platform.python_version(),
            'system': f'{platform.system()} {platform.release()} {platform.machine()}', 'computer': f'{platform.processor()}, {os.cpu_count()} threads',
            'date': date.today().isoformat()}


def show(words: str, first: list[float] | float | None, second: list[float] | None, said: str = ''):
    def text(values) -> str:
        if values is None:
            return f'{"":>17}'
        middle = statistics.median(values) if isinstance(values, list) else values
        return f'{middle:>9.1f}' + (f' ±{spread(values):<6.1f}' if isinstance(values, list) else ' ' * 8)
    print(f'{words:<66}{text(first)}{text(second)} {said}'.rstrip())


def compare_copies(here: dict, there: dict, other: Path) -> int:
    print(f'\n{"":<66}{other.name[:16]:>9}{"":8}{"this copy":>9}{"":8} (middle of the rounds, ± half of what the middle half differs)')
    worse = []
    for name, values in here.items():
        before = there[name]
        pairs = statistics.median(now / max(old, 1e-9) for now, old in zip(values, before)) - 1          # two that ran one after the other
        loss = pairs if unit(name) != MORE_IS_BETTER else -pairs
        apart = abs(statistics.median(values) - statistics.median(before)) > spread(values) + spread(before)
        said = f'{pairs:+.1%}' + (' WORSE' if loss > NOTED - 1 and apart and name != YARDSTICK else '')
        worse += [name] * said.endswith('WORSE')
        show(name, before, values, said)
    print('\nWORSE by more than the rounds differ: ' + '; '.join(worse) if worse else '\nNothing is slower by more than the rounds differ.')
    return 1 if worse else 0


def compare_saved(found: dict, now: dict, saved: dict) -> int:
    before, was = saved.get('numbers', {}), saved.get('about', {})
    print(f'\nNow: {", ".join(now.values())}' + (f'\nSaved: {", ".join(was.values())}' if was else '\nNothing is saved for this kind of computer yet: --save.'))
    fits = was.get('computer') == now['computer']
    if before and not fits:
        print('The saved numbers are from another computer: they are shown, but nothing is called slower. Keep your own with --save.')
    elif before and was.get('python') != now['python']:
        print('(The saved numbers are from another Python: a difference may come from that.)')
    busy = statistics.median(found[YARDSTICK]) / before.get(YARDSTICK, float('inf'))
    if fits and busy > 1.15:
        print(f'The computer itself is {busy - 1:.0%} slower now than it was then (busy?): the limits give way as much.')
    print(f'\n{"":<66}{"saved":>9}{"":8}{"now":>9}')
    worse = []
    for name, values in found.items():
        said = verdict(name, statistics.median(values), before[name], busy) if fits and name in before and name != YARDSTICK else ''
        worse += [name] * said.startswith('CLEARLY')
        show(name, before.get(name), values, said)
    print('\nCLEARLY SLOWER: ' + '; '.join(worse) if worse else '\nNothing is clearly slower than what was saved.' if before and fits else '')
    return 1 if worse else 0


def main(args=None) -> int:
    parser = argparse.ArgumentParser(description='How fast the app is, compared with the saved numbers or with another copy of the code.')
    parser.add_argument('--only', default=','.join(PARTS), help='parts, with commas between: ' + ', '.join(PARTS))
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--against', type=Path, help='another copy of the code')
    parser.add_argument('--songs', type=Path, help='real songs for the DJ set')
    parser.add_argument('--save', action='store_true', help='keep these numbers to compare with')
    chosen = parser.parse_args(args)
    parts = [part.strip().lower() for part in chosen.only.split(',') if part.strip()]
    if unknown := [part for part in parts if part not in PARTS]:
        parser.error(f'there is no part called {", ".join(unknown)}; there are {", ".join(PARTS)}')
    sys.stdout.reconfigure(encoding='utf-8')                # type: ignore[union-attr]
    begun, roots = time.perf_counter(), [ROOT, *([chosen.against.resolve()] if chosen.against else [])]
    with tempfile.TemporaryDirectory(prefix='multitool-bench-', ignore_cleanup_errors=True) as folder:
        os.environ['AUDIO_MULTITOOL_CONFIG'] = str(Path(folder) / 'settings.json')
        make_songs(Path(folder), parts, chosen.songs)
        found = measure(parts, roots, max(1, chosen.rounds), Path(folder))
    now = about(ROOT)
    saved = json.loads(RESULTS.read_text('utf-8')) if RESULTS.exists() else {}
    code = compare_copies(found[0], found[1], roots[1]) if chosen.against else compare_saved(found[0], now, saved)
    print(f'{time.perf_counter() - begun:.0f} seconds.')
    if chosen.save:
        if set(parts) != set(PARTS) or chosen.against or chosen.songs:
            sys.exit('Only all parts together, with the made-up songs, can be saved.')
        numbers = {name: round(statistics.median(values), 1) for name, values in found[0].items()}
        RESULTS.write_bytes((json.dumps({'about': now, 'numbers': numbers}, indent=1) + '\n').encode())
        print(f'Saved in perf/{RESULTS.name}.')
        return 0
    return code


if __name__ == '__main__':
    if sys.argv[1:2] == ['--inside']:
        sys.path.insert(0, sys.argv[3])
        print(json.dumps(PARTS[sys.argv[2]](Path(sys.argv[4]), float(sys.argv[5]))), flush=True)
        leave()
    sys.exit(main())
