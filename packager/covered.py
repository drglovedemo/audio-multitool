"""Which lines of the code that guards somebody's files and the app itself the tests go through (``python packager/run_tests.py --coverage``).
It says where a test is missing and judges nothing: a line that ran is not a line that was checked. Not part of the app.

coverage.py is not among the app's packages: it comes from the quality environment (packager/quality.py), behind all of the app's own.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WATCHED = ('core/safety.py', 'core/tagsave.py', 'core/proc.py', 'core/soundbytes.py', 'app/update/*', 'app/moving/*', 'app/setup/install.py')
START = 'import sys; sys.path.append(sys.argv.pop(1)); from coverage.cmdline import main; sys.exit(main())'
HIDDEN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def packages() -> Path | None:
    """The folder of packages with a coverage.py for this Python, or None."""
    from packager import quality
    try:
        home = quality.environment()
    except (OSError, RuntimeError):
        return None
    version = f'python{sys.version_info.major}.{sys.version_info.minor}'
    for folder in (home / 'Lib' / 'site-packages', home / 'lib' / version / 'site-packages'):
        if (folder / 'coverage').is_dir() and coverage(folder, 'debug', 'sys').returncode == 0:
            return folder
    return None


def coverage(folder: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, '-c', START, str(folder), *map(str, args)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                          errors='replace', creationflags=HIDDEN)


def command(folder: Path, data: Path) -> list[str]:
    """What stands before pytest's own words, in place of ``python``. Each part of the run writes a file of its own beside ``data``."""
    return [sys.executable, '-c', START, str(folder), 'run', '--parallel-mode', f'--data-file={data}', '--include=' + ','.join(WATCHED)]


def report(folder: Path, data: Path) -> str:
    """A line for each file: how many lines, how many no test went through, and which."""
    together = coverage(folder, 'combine', f'--data-file={data}', data.parent)
    told = coverage(folder, 'report', f'--data-file={data}', '--show-missing') if together.returncode == 0 else together
    return told.stdout.strip() if told.returncode == 0 else 'Coverage could not be worked out: ' + (told.stderr or told.stdout).strip()[-500:]
