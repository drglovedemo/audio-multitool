"""How long a start with a song takes, step by step, on an invisible desktop (Windows): the app's own start-up log.

    .venv\\Scripts\\python.exe perf\\cold_start.py [runs] [program.exe or project folder ...]

With several programs or folders the runs take turns, so a busy moment on the computer hits all of them alike.
Settings, song and the one-copy name are temporary. A project folder runs with a sound output that is none (``no_sound``);
a packaged program cannot be told to: it opens the computer's own at volume 0, so time it only when that disturbs nobody.
Prints medians in milliseconds."""
from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hidden_desktop  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NO_SOUND = Path(__file__).resolve().with_name('no_sound.py')
WORK = Path(tempfile.gettempdir()) / 'multitool-cold-start'


def song() -> Path:
    path = WORK / 'Song.mp3'
    if not path.exists():
        WORK.mkdir(exist_ok=True)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=frequency=330:duration=60', '-b:a',
                        '192k', '-metadata', 'title=Song', str(path)], check=True, creationflags=0x08000000)
    return path


def one(target: Path, settings: dict) -> dict[str, float]:
    folder = WORK / uuid.uuid4().hex[:8]
    folder.mkdir(parents=True)
    config = folder / 'settings.json'
    config.write_text(json.dumps(settings))
    env = dict(os.environ, AUDIO_MULTITOOL_CONFIG=str(config), AUDIO_MULTITOOL_INSTANCE=f'perf-{folder.name}',
               AUDIO_MULTITOOL_TRIAL=str(folder / 'trial'))
    args = [target, song()] if target.suffix == '.exe' else [sys.executable, NO_SOUND, target / 'run.pyw', song()]
    program = hidden_desktop.run(args, env, cwd=target.parent if target.suffix == '.exe' else target)
    log = folder / 'startup-times.log'
    try:
        end = time.time() + 60
        while not log.exists():
            if time.time() > end or program.poll() is not None:
                raise RuntimeError(f'no start-up log from {target}')
            time.sleep(0.05)
        time.sleep(0.2)
        text = log.read_text(encoding='utf-8')
    finally:
        program.terminate()
    return {name.strip(): float(s) * 1000 for name, s in re.findall(r'([^|]+?) (\d+\.\d+) s', text.split('  ', 1)[1])}


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    targets = [Path(a).resolve() for a in sys.argv[2:]] or [ROOT]
    settings = {'language': 'en', 'output_root': str(WORK / 'out'), 'skin': os.environ.get('PERF_SKIN', 'silver'),
                'player_media_keys': False, 'update_checked': time.time(), 'player': {'volume': 0, 'eq_on': False}}
    found: dict[Path, list[dict]] = {t: [] for t in targets}
    hidden_desktop.take_turn()
    for turn in range(runs + 1):
        for target in targets:
            times = one(target, settings)
            if turn:                                    # the first turn only fills the disk cache
                found[target].append(times)
    for target, rows in found.items():
        print(f'\n{target.name} ({runs} runs)   median   lowest')
        steps = sorted(rows[0], key=lambda n: statistics.median(r.get(n, 0) for r in rows))
        for step in steps:
            values = [r[step] for r in rows if step in r]
            print(f'  {step:<24}{statistics.median(values):>8.0f}{min(values):>9.0f}')


if __name__ == '__main__':
    main()
