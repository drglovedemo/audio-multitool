"""Hours of use in a few minutes: does the app keep taking more memory, threads or windows, and for how long does its window ever stand still?

    Mac  .venv/bin/python perf/long_session.py      Windows  .venv\\Scripts\\python.exe perf\\long_session.py
    --only skins,windows     only these parts (skins, windows, player, library, sets, all)
    --songs FOLDER           real songs (copies: they are only read) instead of made-up ones
    --times 0.3              less of everything
    --code FOLDER            another copy of the code, to see whether an older version does it too

Each part is one process that does the same things over and over. Every line says what it used after so many times: what still grows late in a part is a leak
(the first rounds fill what the app keeps on purpose). "held" is the longest time the window did not answer since the line before, "tidied" the
longest time Python looked for unused objects (ms). Nothing is seen or heard: on Windows it runs on an invisible desktop with the real drawing (``hidden_desktop``), on a Mac in a hidden Qt. Exit code 1: something grew to the end.
"""
from __future__ import annotations

import argparse
import faulthandler
import functools
import gc
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)          # no console window on the screen
TICK_MS = 10
WHERE = 'MULTITOOL_LONG_WHERE'      # set by --where
LONG_MS = 150               # the window stood still for so long: where it was is written down
LATE = {'MB': 12, 'threads': 4, 'handles': 40, 'gdi': 15, 'user': 15, 'widgets': 10, 'objects': 8000}      # more than this in the second half of a part: it grows


class Session:
    """The running app, and what is written down about it."""

    def __init__(self, out: Path, songs: Path, times: float):
        import bench
        import no_sound
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        self.begun, self.found, self._noting = time.perf_counter(), {}, False
        self.out, self.times, self.songs = out, times, sorted(path for path in songs.iterdir() if path.suffix in ('.mp3', '.m4a', '.flac', '.wav'))
        from core import jobs
        jobs.KEPT_JOBS = 20                     # (the list of finished jobs is full sooner than with 200)
        self.bench, self.rows, self.held, self.held_in, self.now = bench, [], 0.0, '', 'start'
        self.kinds: list[Counter] = []          # how many widgets of each kind, at every line
        self.more: list[str] = []               # … and which there are more of than after the first round
        self.window: Any = bench._window()
        self.tidied: list[float] = []           # ms of every time Python looked for unused objects by itself since the last line
        gc.callbacks.append(self._tidies)
        no_sound.use()
        self.window.warm_up()
        self.window.build_all()
        self.app: Any = QApplication.instance()
        self.pages: dict[str, Any] = self.window.tool_widgets
        self._last, self._timer = time.perf_counter(), QTimer()
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self.where: dict[str, int] = {}         # where the window's thread was, each time it stood still for long
        if os.environ.get(WHERE):
            threading.Thread(target=self._look, daemon=True).start()
        self.wait(1)

    def _look(self):
        """Where the window's thread stands still. CAREFUL: to read another thread's place while it runs can crash Python 3.15 itself (``sys._current_frames``; done all
        the time it crashed within 30 seconds, 3 of 3; without it 20 minutes under full load went well). So only when asked for, and a crash then says nothing."""
        me, seen = threading.main_thread().ident, 0.0
        while True:
            time.sleep(0.02)
            if self._last != seen and time.perf_counter() - self._last > LONG_MS / 1000 and not self._noting:
                seen = self._last
                threads, frames = {thread.ident: thread.name for thread in threading.enumerate()}, sys._current_frames()
                lines = self._lines(frames[me])
                if not lines:               # it only waits for its turn: another thread does not let Python go
                    lines = next(([f'a thread ({threads.get(number)}):', *found] for number, frame in frames.items() if number != threading.get_ident()
                                  and (found := self._lines(frame))), [])
                place = f'{self.now}: ' + ' '.join(lines[:1] + lines[1:][-1:])
                self.where[place] = self.where.get(place, 0) + 1

    def _tidies(self, phase: str, _info: dict):
        if phase == 'start':
            self._tidying = time.perf_counter()
        elif not self._noting:
            self.tidied.append((time.perf_counter() - self._tidying) * 1000)
            if threading.current_thread() is not threading.main_thread():
                self.found['tidied on another thread'] = {threading.current_thread().name: 'a Qt object could be deleted there'}

    @staticmethod
    def _lines(frame) -> list[str]:
        """Where a thread is, without this tool's own lines and Python's."""
        return [f'{Path(one.filename).stem}.{one.name}' for one in traceback.extract_stack(frame) if Path(one.filename).parent != HERE and 'site-packages' not in one.filename and not one.filename.startswith((sys.base_prefix, '<'))]

    def _tick(self):
        now = time.perf_counter()
        late = (now - self._last) * 1000 - TICK_MS
        if late > self.held:
            self.held, self.held_in = late, self.now
        self._last = now

    def wait(self, seconds: float = 0.03):
        end = time.perf_counter() + seconds
        self.until(lambda: time.perf_counter() >= end, seconds + 5)

    def until(self, there, seconds: float = 120):
        self.bench.wait_for(there, seconds)

    def do(self, what: str, action, seconds: float = 0.03):
        """One thing a person does, and a moment to let it happen."""
        self.now = what
        action()
        self.wait(seconds)

    def often(self, count: int) -> int:
        return max(6, round(count * self.times))

    def note(self, step):
        """What is used now, once everything that was let go is really gone."""
        import memory
        from PySide6.QtCore import QCoreApplication, QEvent
        held, where, self._noting = self.held, self.held_in, True
        for _ in range(3):
            self.bench.settle()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            if gc.isenabled():                  # (else the app does it itself: what it leaves lying counts too)
                gc.collect()
        self.kinds.append(Counter(type(widget).__name__ for widget in self.app.allWidgets()))
        if len(self.kinds) > 2 and (more := self.kinds[-1] - self.kinds[1]):
            self.more = [f'{count} {kind}' for kind, count in more.most_common(6)]
        self.rows.append({'after': step, 's': round(time.perf_counter() - self.begun), **memory.now(), 'widgets': len(self.app.allWidgets()), 'objects': len(gc.get_objects()), 'tidied': round(max(self.tidied, default=0)),
                          'held': round(held), 'in': where})
        self.tidied.clear()
        self.write()
        self.held, self._last, self._noting = 0.0, time.perf_counter(), False

    def write(self, **more):
        self.found.update(more)
        self.out.write_text(json.dumps({'rows': self.rows, 'more': self.more, 'found': {**self.found, 'stood still over': self.where}}), encoding='utf-8')

    # ----- what several parts need -----
    def analyzed(self, songs):
        page = self.pages['analyzer']
        self.window.show_tool('analyzer')
        self.do('analyze', lambda: page.load(songs))
        self.until(lambda: not page.busy() and all(entry.result or entry.error for entry in page.entries.values()), 300)
        return page

    def dj_set(self, songs):
        page = self.analyzed(songs)
        view = page.set_view
        self.do('make a DJ set', page.make_set)
        self.until(lambda: not view.busy and len(view.set) > 1, 300)
        self.until(lambda: not self.window.ctx.jobs.active(), 300)
        return view


def skins(session: Session):
    from core import skins as every, theme
    session.pages['player'].load(session.songs[:6])
    session.wait(1)
    keys = [(mode, skin.key) for mode in ('light', 'dark') for skin in every.available()]
    session.note(0)
    for number in range(1, session.often(112) + 1):
        mode, key = keys[number % len(keys)]
        session.do(f'skin {key}', lambda mode=mode, key=key: theme.apply(mode, skin=key))
        if number % len(keys) == 0:
            session.note(number)


def windows(session: Session):
    """Every page and every window, opened and closed."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialog

    from core import details
    from tools.downloader import logic as downloads, ui as download_page
    from tools.library import logic as library_logic
    window, pages = session.window, session.pages
    download_page.AlbumDialog = functools.partial(download_page.AlbumDialog, namer=lambda *_a, **_k: [], lister=lambda *_a, **_k: [       # (no internet)
        downloads.Listing('https://example.com/album', 'Album', [downloads.album_track({'title': f'Song {n}', 'url': f'https://example.com/{n}'}, '') for n in range(8)])])
    view = session.dj_set(session.songs[:6])
    player, library = pages['player'], pages['library']
    player.load(session.songs[:6])
    library.load(session.songs[:6])
    session.until(lambda: len(player.queue) == 6 and not library.busy())
    pages['downloader'].urls.setPlainText('https://example.com/album')
    session.until(lambda: pages['converter'].engine is not None, 30)

    def shut():
        """Whatever is open over the window is closed, as with Esc."""
        while (menu := QApplication.activePopupWidget()) is not None:
            menu.close()
        for other in QApplication.topLevelWidgets():
            if other is not window and other.isWindow() and other.isVisible():
                other.reject() if isinstance(other, QDialog) else other.close()

    def over(action):
        def both():
            QTimer.singleShot(60, shut)
            action()
        return both
    page = pages['analyzer']
    opens = {'F1': window.show_shortcuts, 'setup': window.settings_page.open_setup, 'artwork': lambda: pages['downloader'].artwork_dialog().show(),
             'album': pages['downloader'].start_album, 'tidy': library.tidy_names, 'rename': library.rename_files,
             'export': lambda: library.export(library_logic.APPLE), 'save tags': page.save_tags, 'save set': view.save_set,
             'capabilities': pages['converter'].show_capabilities, 'mini player': player.toggle_mini_player,
             'file info': lambda: (player._select_song(player.queue.tracks[0], False), player.list_menu.file_info()),
             'details': lambda: details.show_details(window, 'Title', 'Words', 'More')}
    missed = {}
    session.note(0)
    for number in range(1, session.often(100) + 1):
        for name in (*pages, 'settings'):
            session.do(f'page {name}', lambda name=name: window.show_tool(name))
        window.show_tool('analyzer')
        session.do('DJ sets', lambda: page._show_page(view))
        session.do('the list', page.show_list)
        for name, action in opens.items():
            try:
                session.do(f'window {name}', over(action), 0.08)
            except Exception:
                missed[name] = traceback.format_exc(limit=-3)
        if number % max(1, session.often(100) // 10) == 0:
            session.note(number)
    session.write(failed=missed)


def player(session: Session):
    """Other songs, over and over, some after a pause or from another place."""
    page = session.pages['player']
    session.window.show_tool('player')
    page.load(session.songs)
    session.until(lambda: len(page.queue) == len(session.songs))
    session.note(0)
    for number in range(1, session.often(200) + 1):
        session.do('another song', (lambda: page.next()) if number % 3 else lambda: page.play_row(number % len(page.queue)), 0.4)
        if number % 5 == 0:
            session.do('another place', lambda: page.seek(60), 0.2)
        if number % 7 == 0:
            session.do('pause', page.toggle_play, 0.1)
            session.do('go on', page.toggle_play, 0.1)
        if number % session.often(25) == 0:
            session.note(number)


def library(session: Session):
    """Music while there are 5,000 songs in the list, and somebody looks around."""
    from tools.player.logic import PlayerTrack
    page = session.pages['player']
    page.load(session.songs[:10])
    session.until(lambda: len(page.queue) == 10)
    page.queue.add([PlayerTrack(Path(f'C:/none/{n // 10}/Song {n}.mp3'), title=f'Song {n}', artist=f'Artist {n // 40}', album=f'Album {n // 10}')
                    for n in range(5000)])
    session.do('show 5000 songs', page._refill, 1)
    session.do('play', lambda: page.play_row(0), 1)
    session.note(0)
    for turn in range(1, 7):
        end = time.perf_counter() + 25 * session.times
        while time.perf_counter() < end:
            for name in ('library', 'analyzer', 'player', 'settings', 'player'):
                session.do(f'page {name}', lambda name=name: session.window.show_tool(name), 0.3)
        session.note(turn)
    session.write(music={'times the sound ran dry': page.audio._feeder._dropouts, 'state at the end': page.audio.state})


def _hash(paths) -> dict[str, str]:
    import hashlib
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def _mix(session: Session, view, songs: int, wait: bool = True) -> list:
    """Save the first songs of the set as one file. What was made comes into the list."""
    from tools.analyzer import mixfile
    made, real = [], mixfile.make
    mixfile.make = lambda *args, **more: made.append(real(*args, **more)) or made[-1]
    session.do('save the mix', lambda: view.save_mix('Long session', list(view.set.songs[:songs]), 'FLAC'))
    if wait:
        session.until(lambda: made, 300)
        session.until(lambda: not session.window.ctx.jobs.active(), 60)
    return made


def _transitions(session: Session, view, count: int):
    """Play the set and go through so many transitions, as somebody who seeks to just before each."""
    session.do('play the set', view.play)
    deck = view.player
    for _ in range(count):
        session.until(lambda: deck.state == 'playing' and deck.mix is not None, 60)
        before = deck.current
        session.do('near the transition', lambda: deck.seek(max(0.0, deck.mix.out_at - 2)))
        session.until(lambda before=before: deck.current != before, 90)


def _look_at_mix(made, songs) -> dict:
    """Is the finished mix whole: its length, its chapters, no clipping, no hole."""
    import numpy as np

    from core import media, proc
    info = media.probe(made.path, chapters=True)
    sound = np.frombuffer(proc.run([proc.exe('ffmpeg'), '-v', 'error', '-i', made.path, '-f', 's16le', '-ac', '2', '-'], text=False, timeout=120).stdout, '<i2').reshape(-1, 2)
    rate = int(media.audio_streams(info)[0]['sample_rate'])
    top = np.abs(sound.astype(np.int32)).max(axis=1)
    short = rate // 20
    loud = top[:len(top) // short * short].reshape(-1, short).max(axis=1)
    holes, run = 0, 0
    for quiet in loud[20:-100] < 33:            # below -60 dBFS for twentieths of a second, not at the very start and end
        run = run + 1 if quiet else 0
        holes = max(holes, run)
    full = top >= 32767
    row = np.flatnonzero(np.convolve(full, np.ones(3), 'valid') == 3).size
    return {'planned s': round(made.seconds, 2), 'file s': round(float(info['format']['duration']), 2), 'decoded s': round(len(sound) / rate, 2),
            'chapters': len(info['chapters']), 'songs': songs, 'chapters beside their song (s)': round(max((abs(float(one['start_time']) - start)
            for one, start in zip(info['chapters'], made.starts)), default=0), 4), 'peak dBFS': round(20 * float(np.log10(max(1, top.max()) / 32768)), 2),
            'samples at full': int(full.sum()), 'three at full in a row': int(row), 'longest silence inside (s)': holes / 20}


def sets(session: Session):
    """DJ sets: 30 songs, other orders, every transition's card, playing through transitions, one file."""
    before = _hash(session.songs)
    view = session.dj_set(session.songs)
    session.do('30 songs', lambda: view.set.take_out([one.id for one in view.set.songs[30:]]))
    view.refresh()
    session.note('analyzed')
    shapes = [view.shape_box.itemData(n) for n in range(view.shape_box.count()) if view.shape_box.itemData(n)]
    for turn in range(1, session.often(6) + 1):
        for shape in shapes[:3]:
            session.do(f'order: {shape}', lambda shape=shape: (view.shape_box.setCurrentIndex(view.shape_box.findData(shape)), view.order_again()))
            session.until(lambda: not view.busy and not session.window.ctx.jobs.active(), 120)
        for number in range(len(view.set) - 1):
            session.do('the card of a transition', lambda number=number: view.transition.show(number), 0.05)
        session.until(lambda: view.transition.card.mix is not None, 60)
        session.do('the card is closed', view.transition.close)
        session.note(f'ordered and looked at {turn}x')
    for turn in range(1, 4):
        _transitions(session, view, 3)
        session.do('stop', view.player.stop, 0.5)
        session.note(f'{turn * 3} transitions')
    made = []
    for turn in range(1, 4):
        made += _mix(session, view, 30 if turn == 1 else 8)
        session.note(f'{turn} mixes')
    session.write(mix={**_look_at_mix(made[0], min(30, len(view.set))), 'songs unchanged': _hash(session.songs) == before})


def all_at_once(session: Session):
    """Analysis, planning, playing and saving a mix at the same time."""
    view = session.dj_set(session.songs[:20])
    page, player = session.pages['analyzer'], session.pages['player']
    player.load(session.songs)
    session.until(lambda: len(player.queue) == len(session.songs))
    session.note(0)
    for turn in range(1, session.often(6) + 1):
        made = _mix(session, view, 8, wait=False)
        session.do('play', lambda turn=turn: player.play_row(turn))
        session.do('analyze again', lambda: page.analyze(list(page.entries), again=True))
        while not made or page.busy() or session.window.ctx.jobs.active():
            session.do('order again', view.order_again)
            session.until(lambda: not view.busy, 120)
            for number in range(5):
                session.do('the card of a transition', lambda number=number: view.transition.show(number), 0.1)
            session.do('another page', lambda: session.window.show_tool('player'), 0.1)
            session.do('back', lambda: session.window.show_tool('analyzer'), 0.1)
        session.do('pause', player.hush, 0.2)
        session.note(turn)


PARTS = {'skins': skins, 'windows': windows, 'player': player, 'library': library, 'sets': sets, 'all': all_at_once}


def grows(rows: list[dict]) -> list[str]:
    """What still went up in the second half of a part, and in both halves of that."""
    rows = rows[1:]
    if len(rows) < 5:
        return []
    middle, later, last = rows[len(rows) // 2], rows[len(rows) * 3 // 4], rows[-1]
    return [name for name, most in LATE.items() if name in last and last[name] - middle[name] > most
            and last[name] - later[name] > most / 4 and later[name] - middle[name] > most / 4]


def _crash(words: str) -> str:
    """Of all that is known about a crash: the thread it happened in, then what the app's other threads were doing."""
    threads = words.split('\n\n')
    return '\n\n'.join([*(each for each in threads if 'Current thread' in each), *(each for each in threads if 'Current thread' not in each and str(ROOT) in each)])


def one(part: str, songs: Path, times: float, work: Path, code: Path = ROOT) -> dict:
    """A part in a process of its own, with settings of its own."""
    folder = Path(tempfile.mkdtemp(dir=work))
    (folder / 'settings.json').write_text(json.dumps({'language': 'en', 'output_root': str(folder / 'out'), 'skin': 'mono', 'player_media_keys': False,
                                                      'close_to_tray': False, 'update_checked': time.time(), 'player': {'volume': 50, 'eq_on': False}}), encoding='utf-8')
    env = dict(os.environ, AUDIO_MULTITOOL_CONFIG=str(folder / 'settings.json'), AUDIO_MULTITOOL_TRIAL=str(folder / 'trial'), AUDIO_MULTITOOL_INSTANCE=folder.name, PYTHONUTF8='1')
    args, out = [sys.executable, str(HERE / 'long_session.py'), '--inside', str(code), part, str(folder / 'rows.json'), str(songs), str(times)], folder / 'rows.json'
    if os.name == 'nt':
        sys.path.insert(0, str(HERE))
        import hidden_desktop
        env.pop('QT_QPA_PLATFORM', None)
        program = hidden_desktop.run(args, env, cwd=code)
        try:
            code = program.wait(1200)
        finally:
            program.terminate()
    else:
        code = subprocess.run(args, env=dict(env, QT_QPA_PLATFORM='offscreen'), cwd=code, creationflags=NO_WINDOW, timeout=1200).returncode
    found: dict[str, Any] = json.loads(out.read_text('utf-8')) if out.exists() else {'rows': []}
    if not found.get('found', {}).pop('ended', None) and 'error' not in found:
        crash = Path(f'{out}.crash')
        found['error'] = f'IT CRASHED (code {code:#x}):\n' + (_crash(crash.read_text('utf-8', 'replace')) if crash.exists() else '')
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description='Long use in short: leaks, and how long the window stands still.')
    parser.add_argument('--only', default=','.join(PARTS), help='parts, with commas between: ' + ', '.join(PARTS))
    parser.add_argument('--songs', type=Path, help='a folder with real songs')
    parser.add_argument('--times', type=float, default=1.0)
    parser.add_argument('--code', type=Path, default=ROOT, help='another copy of the code')
    parser.add_argument('--where', action='store_true', help='also say where the window stood still; this alone can crash Python (see _look)')
    chosen, bad = parser.parse_args(), []
    os.environ.pop(WHERE, None)
    if chosen.where:
        os.environ[WHERE] = '1'
    with tempfile.TemporaryDirectory(prefix='multitool-long-', ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        if chosen.songs is None:
            sys.path[:0] = [str(HERE), str(ROOT)]
            import bench
            bench.make_songs(work, ['sets'], None)
        for part in chosen.only.split(','):
            begun = time.perf_counter()
            found = one(part, chosen.songs.resolve() if chosen.songs else work / 'set', chosen.times, work, chosen.code.resolve())
            rows = found['rows']
            print(f'\n{part}  ({time.perf_counter() - begun:.0f} s)')
            if rows:
                names = list(rows[-1])
                print('  ' + ''.join(f'{name:>{26 if name in ("after", "in") else 9}}' for name in names))
                for row in rows:
                    print('  ' + ''.join(f'{row.get(name, "")!s:>{26 if name in ("after", "in") else 9}}' for name in names))
                for name, lines in found.get('found', {}).items():
                    if lines:
                        print(f'  {name}{f" {LONG_MS} ms (how often)" if name.startswith("stood") else ""}:', *(f'\n    {key}: {value}' for key, value in lines.items()))
            more = grows(rows)
            print('  GROWS: ' + ', '.join(more) + (f' (more than after the first round: {", ".join(found["more"])})' if 'widgets' in more else '') if more else '  nothing keeps growing')
            bad += [part] * bool(more or 'error' in found)
            if 'error' in found:
                print(found['error'])
    return 1 if bad else 0


def inside(code: str, part: str, out: str, songs: str, times: str):
    sys.path[:0] = [code, str(HERE)]
    try:
        if os.name == 'nt':
            from design import silent
            silent.mute()                               # no sounds of Windows itself
        faulthandler.enable(open(out + '.crash', 'w', encoding='utf-8'), all_threads=True)          # (open until the end)
        session = Session(Path(out), Path(songs), float(times))
        PARTS[part](session)
        session.write(ended=True)
    except BaseException:
        known = json.loads(Path(out).read_text('utf-8')) if Path(out).exists() else {'rows': []}
        Path(out).write_text(json.dumps({**known, 'error': traceback.format_exc()}), encoding='utf-8')
    import bench
    bench.leave()


if __name__ == '__main__':
    if sys.argv[1:2] == ['--inside']:
        inside(*sys.argv[2:])
    sys.stdout.reconfigure(encoding='utf-8')                # type: ignore[union-attr]
    sys.exit(main())
