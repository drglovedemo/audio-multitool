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
# Parts of Qt that it looks for while it runs: without them the app starts and says nothing. (name of the file without ending, what would be missing)
QT_PARTS = {'qjpeg': 'covers (JPEG)', 'qwebp': 'covers (WebP)', 'qsvg': 'the icons', 'qtbase_es': "Qt's own words in Spanish"}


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


def data_folder(program: Path) -> Path:
    """Where a build keeps its files that are not code."""
    return program / 'Contents' / 'Resources' if program.suffix == '.app' else program.parent / '_internal'


def file_problems(folder: Path, assets: Path = recipe.ROOT / 'assets') -> list[str]:
    """Fonts, pictures and icons of the source that a build lacks or has otherwise. The app starts without them all the same and only looks wrong:
    a letter from another font, a skin without its texture. (The icons in mac-icon are for the build itself.)"""
    wrong = []
    for path in sorted(assets.rglob('*')):
        name = path.relative_to(assets)
        if not path.is_file() or name.parts[0] == 'mac-icon' or path.suffix == '.ico' or path.name == '.DS_Store':
            continue
        built = folder / 'assets' / name
        if not built.is_file() or built.read_bytes() != path.read_bytes():
            wrong.append(f'assets/{name.as_posix()}')
    return ['files missing from this copy, or not as in the source: ' + ', '.join(wrong)] if wrong else []


def qt_problems(program: Path) -> list[str]:
    """Which of ``QT_PARTS`` are nowhere in a build. (A Mac's libraries begin with "lib".)"""
    whole = program if program.suffix == '.app' else program.parent
    there = {path.stem.removeprefix('lib') for path in whole.rglob('*') if path.suffix in ('.dll', '.dylib', '.qm')}
    return [f'a part of Qt is missing: {name}, for {what}' for name, what in QT_PARTS.items() if name not in there]


def outputs_here() -> int:
    """How many sound outputs this computer has, asked with the same Qt outside the app."""
    ask = 'from PySide6.QtCore import QCoreApplication as A; from PySide6.QtMultimedia import QMediaDevices as M; a = A([]); print(len(M.audioOutputs()))'
    done = subprocess.run([sys.executable, '-c', ask], capture_output=True, text=True, timeout=TIMEOUT_S, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return int(done.stdout.split()[-1]) if done.returncode == 0 and done.stdout.split() else 0


def packaged_problems(data: dict, outputs: int) -> list[str]:
    """What only a built copy can have wrong. ``outputs``: how many sound outputs this computer has."""
    found = []
    wanted = (recipe.ROOT / '.python-version').read_text('utf-8').strip()
    if str(data.get('python')).split('.')[:2] != wanted.split('.')[:2]:
        found.append(f'built with Python {data.get("python")} instead of {wanted}: delete the folder with the build\'s own packages in build/ and build again')
    if outputs and not data.get('work', {}).get('sound_outputs'):
        found.append(f'this computer has {outputs} sound output(s), but this copy sees none: the Player would be silent')
    return found


def problems(data: dict) -> list[str]:
    """Everything wrong in a report, in plain words; empty when all is well."""
    found = [f'could not load {name}:\n{error}' for name, error in data.get('failed', {}).items()]
    missing = sorted(set(recipe.app_modules()) - set(data.get('imported', [])))
    if missing:
        found.append('parts of the app missing from this copy: ' + ', '.join(missing))
    if data.get('tool_errors'):
        found.append(f'{data["tool_errors"]} tool page(s) show "could not be loaded"')
    if lacking := {'jpg', 'png', 'webp', 'svg'} - set(data.get('work', {}).get('picture_kinds', [])):
        found.append('pictures of these kinds cannot be shown: ' + ', '.join(sorted(lacking)))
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
    if args.program:
        found += packaged_problems(data, outputs_here()) + file_problems(data_folder(Path(args.program))) + qt_problems(Path(args.program))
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
