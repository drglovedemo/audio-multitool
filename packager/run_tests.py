"""All of the app's tests on this computer, in parts beside each other (docs/packaging.md, 5.1).

    python packager/run_tests.py [--parts 5]

Since 30 December 2026 these runs, on the owner's Windows PC and MacBook, decide whether a version goes out; GitHub only runs
the tests when asked. Hidden and silent like every test. A test that fails is run once more on its own: some measure time and
fail only because the other parts keep the computer busy. That is said, never hidden. Not part of the app.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)          # no console window on the screen, whoever starts this
FIRST = 'tests/test_sendto.py'          # fails after the Library's cover tests in one program: it goes before them


def files() -> list[str]:
    return sorted(path.relative_to(ROOT).as_posix() for folder in ('tests', 'tools') for path in (ROOT / folder).rglob('test_*.py'))


def split(names: list[str], parts: int) -> list[list[str]]:
    """The files dealt out in turn, so that the slow ones do not all land in one part. None is left out."""
    made: list[list[str]] = [[] for _ in range(max(1, parts))]
    for number, name in enumerate(names):
        made[number % len(made)].append(name)
    for part in made:
        if FIRST in part:
            part.remove(FIRST)
            part.insert(0, FIRST)
    return [part for part in made if part]


def failed_in(output: str) -> list[str]:
    """The names of the tests that failed, from pytest's own list."""
    return re.findall(r'^(?:FAILED|ERROR) (\S.*?::\w+(?:::\w+)?(?:\[.*?\])?)(?= - |$)', output, re.MULTILINE)


def passed_in(output: str) -> int:
    found = re.findall(r'(\d+) passed', output)
    return int(found[-1]) if found else 0


def command(names: list[str]) -> list[str]:
    return [sys.executable, '-m', 'pytest', '-q', '-rfE', *names]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--parts', type=int, default=max(1, min(5, (os.cpu_count() or 4) // 3)))
    args = parser.parse_args()
    if missing := [name for name in ('ffmpeg', 'ffprobe') if shutil.which(name) is None]:
        print('The tests need these programs: ' + ', '.join(missing) + '. On a Mac: brew install ffmpeg')
        return 2
    if shutil.which('yt-dlp') is None:
        print('Without yt-dlp on this computer a few download tests are skipped (on a Mac: brew install yt-dlp).')
    environment = os.environ | {'QT_QPA_PLATFORM': 'offscreen', 'PYTHONUTF8': '1'}
    parts, begun = split(files(), args.parts), time.monotonic()
    print(f'Running all tests in {len(parts)} parts…', flush=True)
    with tempfile.TemporaryDirectory(prefix='audio-multitool-tests-', ignore_cleanup_errors=True) as folder:
        running = []
        for number, part in enumerate(parts):
            log = open(Path(folder) / f'{number}.txt', 'w+', encoding='utf-8', errors='replace')
            running.append((log, subprocess.Popen(command(part), cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT,
                                                   creationflags=NO_WINDOW)))
        outputs = []
        for log, program in running:
            code = program.wait()
            log.seek(0)
            outputs.append((code, log.read()))
            log.close()
    passed, failed = sum(passed_in(text) for _code, text in outputs), [name for _code, text in outputs for name in failed_in(text)]
    broken = [text[-1500:] for code, text in outputs if code and not failed_in(text)]       # it ended without saying what failed
    minutes = (time.monotonic() - begun) / 60
    if broken:
        print('A part of the tests stopped before its end:\n' + '\n---\n'.join(broken))
        return 1
    if failed:
        again = subprocess.run(command(failed), cwd=ROOT, env=environment, capture_output=True, text=True, encoding='utf-8',
                               errors='replace', creationflags=NO_WINDOW)
        if again.returncode:
            print(again.stdout[-4000:])
            print(f'{passed} tests passed, but these failed, also on their own:\n  ' + '\n  '.join(failed_in(again.stdout) or failed))
            return 1
        print('Passed only on the second try, on their own (the computer was busy, or the order matters):\n  ' + '\n  '.join(failed))
        for _code, text in outputs:                 # what went wrong the first time: else nobody can find out why
            if failed_in(text) and '= FAILURES =' in text:
                print(text[text.index('= FAILURES ='):][:6000])
        passed += len(failed)
    print(f'All {passed} tests passed in {minutes:.1f} minutes.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
