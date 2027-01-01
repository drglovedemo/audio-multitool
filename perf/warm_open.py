"""How long a double-click on a song takes while the app is already open, on an invisible desktop (Windows, v.8.13.4):
the second copy of the app only hands its song to the running one and quits; this times it from its start to its end.

    .venv\\Scripts\\python.exe perf\\warm_open.py [runs] [program.exe or project folder ...]

One running copy per program or folder; the second copies take turns, so a busy moment on the computer hits all of them
alike. Settings, song and the one-copy name are temporary; what plays is heard nowhere (a packaged program: volume 0, see
``cold_start.py``). Prints milliseconds."""
from __future__ import annotations

import ctypes
import json
import os
import statistics
import sys
import time
import uuid
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cold_start  # noqa: E402
import hidden_desktop  # noqa: E402


def lifetime(program) -> float:
    """Milliseconds from the program's creation to its end, by Windows' own clock (waits for its end)."""
    ctypes.windll.kernel32.WaitForSingleObject(wintypes.HANDLE(program.handle), 30000)
    created, ended, a, b = (wintypes.FILETIME() for _ in range(4))
    ctypes.windll.kernel32.GetProcessTimes(wintypes.HANDLE(program.handle), *map(ctypes.byref, (created, ended, a, b)))
    return sum(sign * ((t.dwHighDateTime << 32) | t.dwLowDateTime) for sign, t in ((1, ended), (-1, created))) / 1e4


def command(target: Path) -> tuple[list, Path]:
    if target.suffix == '.exe':
        return [target], target.parent
    return [sys.executable, target / 'run.pyw'], target


def running_copy(target: Path):
    """Start the copy that stays open; (program, its environment) once its pipe answers."""
    folder = cold_start.WORK / uuid.uuid4().hex[:8]
    folder.mkdir(parents=True)
    config = folder / 'settings.json'
    config.write_text(json.dumps({'language': 'en', 'output_root': str(cold_start.WORK / 'out'),
                                  'player_media_keys': False, 'update_checked': time.time(),
                                  'player': {'volume': 0, 'eq_on': False}}))
    name = f'perf-{folder.name}'
    env = dict(os.environ, AUDIO_MULTITOOL_CONFIG=str(config), AUDIO_MULTITOOL_INSTANCE=name, AUDIO_MULTITOOL_TRIAL=str(folder / 'trial'))
    args, cwd = command(target)
    if target.suffix != '.exe':
        args.insert(1, cold_start.NO_SOUND)
    program = hidden_desktop.run(args, env, cwd=cwd)
    end = time.time() + 60
    while name not in os.listdir('//./pipe/'):
        if time.time() > end or program.poll() is not None:
            program.terminate()
            raise RuntimeError(f'{target} did not start')
        time.sleep(0.1)
    return program, env


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    targets = [Path(a).resolve() for a in sys.argv[2:]] or [cold_start.ROOT]
    hidden_desktop.take_turn()
    song, open_copies = cold_start.song(), []
    found: list[list[float]] = [[] for _ in targets]
    try:
        for target in targets:
            open_copies.append(running_copy(target))
        time.sleep(4)                                       # the open windows finish building their other pages
        for turn in range(runs + 2):
            for number, target in enumerate(targets):
                args, cwd = command(target)
                second = hidden_desktop.run([*args, song], open_copies[number][1], cwd=cwd)
                try:
                    code = second.wait(30)
                finally:
                    second.terminate()
                if code != 0 or open_copies[number][0].poll() is not None:
                    raise RuntimeError(f'{target}: the second copy ended with {code}')
                if turn > 1:                                # the first turns only fill the disk cache
                    found[number].append(lifetime(second))
                time.sleep(0.3)
    finally:
        for program, _ in open_copies:
            program.terminate()
    for target, times in zip(targets, found):
        print(f'{statistics.median(times):6.0f} median {min(times):6.0f} lowest   {target}')


if __name__ == '__main__':
    main()
