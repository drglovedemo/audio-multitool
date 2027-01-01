"""Start the app with its start-up check on (``app/startcheck.py``) and say whether everything loaded (V7.15).

    python packager/check.py                                    the source version (run.pyw with this Python)
    python packager/check.py "dist/Audio Multitool/Audio Multitool.exe"     a Windows build
    python packager/check.py "dist/Audio Multitool.app"                     a Mac build
    add --times 5 to start it 5 times and give the middle start time

Each start uses temporary settings, a temporary output folder and its own single-copy name, so your real settings, files
and a running copy of the app are never touched. The window opens off-screen. Exit code 0 = everything loaded.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from packager import recipe  # noqa: E402

TIMEOUT_S = 180


def command(program: str | None) -> list[str]:
    if not program:
        return [sys.executable, str(recipe.ROOT / 'run.pyw')]
    path = Path(program)
    if path.suffix == '.app':                    # its program, started directly (``open`` would not pass the settings)
        return [str(path / 'Contents' / 'MacOS' / recipe.NAME)]
    return [str(path)]


def run_once(args: list[str], timeout: float = TIMEOUT_S) -> tuple[dict, float]:
    """Start the app once; return its report and the seconds from starting it to its window being up."""
    with tempfile.TemporaryDirectory(prefix='multitool-check-') as folder:
        work = Path(folder)
        (work / 'settings.json').write_bytes(json.dumps({'output_root': str(work / 'Output')}).encode())
        report = work / 'report.json'
        env = dict(os.environ, AUDIO_MULTITOOL_CONFIG=str(work / 'settings.json'),
                   AUDIO_MULTITOOL_INSTANCE=f'AudioMultitoolCheck-{uuid.uuid4().hex[:8]}',
                   AUDIO_MULTITOOL_CHECK=str(report), AUDIO_MULTITOOL_MOTION='off')
        env.setdefault('QT_QPA_PLATFORM', 'offscreen')
        started = time.time()
        done = subprocess.run(args, env=env, capture_output=True, text=True, timeout=timeout, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if not report.is_file():
            raise RuntimeError(f'The app ended (code {done.returncode}) without writing its report.\n'
                               f'{(done.stderr or done.stdout)[-3000:]}')
        data = json.loads(report.read_bytes())
        return data, data['shown_at'] - started


def problems(data: dict) -> list[str]:
    """Everything wrong in a report, in plain words; empty when all is well."""
    found = [f'could not load {name}:\n{error}' for name, error in data.get('failed', {}).items()]
    missing = sorted(set(recipe.app_modules()) - set(data.get('imported', [])))
    if missing:
        found.append('parts of the app missing from this copy: ' + ', '.join(missing))
    if data.get('tool_errors'):
        found.append(f'{data["tool_errors"]} tool page(s) show "could not be loaded"')
    if data.get('work', {}).get('https_certificates') == 0:
        found.append('no trusted web certificates: the setup window could not download programs')
    if data.get('version') != recipe.version():
        found.append(f'version {data.get("version")} shown, but the source says {recipe.version()}')
    return found


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='python packager/check.py')
    parser.add_argument('program', nargs='?', help='a built app (Windows .exe or Mac .app); none = the source version')
    parser.add_argument('--times', type=int, default=1, help='starts to time (the middle one is given)')
    args = parser.parse_args(argv)
    seconds = []
    for _ in range(max(1, args.times)):
        data, took = run_once(command(args.program))
        seconds.append(took)
    found = problems(data)
    kind = 'packaged' if data.get('packaged') else 'source'
    print(f'{kind} copy, version {data.get("version")}, Python {data.get("python")}: '
          f'{len(data.get("imported", []))} modules, tools {", ".join(data.get("tools", []))}; '
          f'sound outputs seen: {data.get("work", {}).get("sound_outputs")}')
    print(f'window up after {statistics.median(seconds):.2f} s (middle of {len(seconds)}: '
          f'{", ".join(f"{s:.2f}" for s in seconds)})')
    for problem in found:
        print('PROBLEM:', problem)
    print('OK: everything loaded.' if not found else f'{len(found)} problem(s).')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
