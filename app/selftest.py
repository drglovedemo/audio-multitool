"""Runs the app's own automatic tests (pytest) from Settings → Advanced, as a background job.

The tests run in a separate Python process, with their own temporary settings and output
folder (see conftest.py), so they never touch your real settings, library or output folder.
A packaged build (V7.15) has no Python and no test files: there ``unavailable`` says so and the button is off.
"""
from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from core import proc
from core.errors import MultitoolError

from . import launch

ROOT = Path(__file__).resolve().parent.parent

# What can be tested: label shown in Settings -> test folders (relative to ROOT).
SUITES = {
    'All tools': ['tests', 'tools'],
    'Download': ['tools/downloader/tests'],
    'Library & Tags': ['tools/library/tests'],
    'Convert': ['tools/converter/tests'],
    'BPM & Key': ['tools/analyzer/tests'],
    'Player': ['tools/player/tests'],
    'App and shared parts': ['tests'],
}

# 'tools/library/tests/test_library.py::test_save PASSED     [ 42%]'
_RESULT = re.compile(r'^(?P<test>\S+::\S+)\s+(?P<outcome>PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)'
                     r'(?:\s.*?)?(?:\[\s*(?P<percent>\d+)%\])?\s*$')
# '==== 2 failed, 150 passed, 3 skipped in 95.12s (0:01:35) ===='
_COLLECTED = re.compile(r'collected (\d+) items?')
_SUMMARY = re.compile(r'^=+ (?P<text>.*\d+ (?:passed|failed|error|errors|skipped|deselected|warnings?|xfailed|'
                      r'xpassed|no tests ran).*) =+$')


@dataclass
class Outcome:
    passed: bool
    summary: str             # pytest's own last line, e.g. '150 passed, 3 skipped in 95.12s'
    failures: list[str]      # 'file::test' of every failed or broken test


UNAVAILABLE_PACKAGED = ('The automatic tests run in the source version of the app (run.pyw with the project’s .venv). '
                        'This packaged copy was checked automatically when it was built.')


def unavailable() -> str:
    """Why Run tests cannot work in this copy of the app, or '' when it can."""
    return UNAVAILABLE_PACKAGED if launch.packaged() else ''


def command(suite: str, online: bool = False) -> list[str]:
    if suite not in SUITES:
        raise MultitoolError(f'Unknown test set: {suite}')
    args = [python(), '-m', 'pytest', *SUITES[suite], '-v', '--tb=short', '--color=no', '-p', 'no:cacheprovider']
    if online:
        args.append('--online')
    return args


def python() -> str:
    """python.exe rather than pythonw.exe (the app runs under pythonw, which has no console output)."""
    exe = Path(sys.executable)
    console = exe.with_name('python.exe')
    return str(console if exe.name.lower() == 'pythonw.exe' and console.is_file() else exe)


def parse_line(line: str):
    """(test, outcome, percent or None) for a pytest -v result line, else None."""
    match = _RESULT.match(line.strip())
    if not match:
        return None
    percent = match.group('percent')
    return match.group('test'), match.group('outcome'), int(percent) if percent else None


def parse_summary(line: str) -> str | None:
    match = _SUMMARY.match(line.strip())
    return match.group('text') if match else None


def run(job, suite: str, online: bool = False) -> Outcome:
    """Body of the background job: run the tests, report progress, return (or raise) the outcome."""
    if unavailable():
        raise MultitoolError(unavailable())
    try:
        import pytest  # noqa: F401   (only to give a clear message if it is missing)
    except ImportError:
        raise MultitoolError('The test tools are not installed. Install them with:\n'
                             'python -m pip install pytest pytest-qt') from None
    failures: list[str] = []
    summary = ''
    counts = {'passed': 0, 'failed': 0, 'done': 0, 'total': 0}
    started = time.monotonic()
    job.log(f'Running tests: {suite}{" (with online tests)" if online else ""}')
    job.report(None, 'Starting…')

    def on_line(line: str):
        nonlocal summary
        collected = _COLLECTED.search(line)
        if collected and not counts['total']:
            counts['total'] = int(collected.group(1))
        result = parse_line(line)
        if result:
            test, outcome, percent = result
            counts['done'] += 1
            if percent is None and counts['total']:
                percent = min(100, 100 * counts['done'] // counts['total'])
            if outcome in ('FAILED', 'ERROR'):
                failures.append(test)
                counts['failed'] += 1
                job.log(f'✗ {outcome}: {test}')
            elif outcome in ('PASSED', 'XFAIL', 'XPASS'):
                counts['passed'] += 1
            text = f'{counts["passed"]} passed'
            if counts['failed']:
                text += f', {counts["failed"]} failed'
            job.report(percent, f'{text} · {test.split("::")[-1]}')
            return
        found = parse_summary(line)
        if found:
            summary = found
        elif failures and line.strip():
            job.log(line)   # after a failure, pytest prints why: keep it in the log

    code = proc.stream(command(suite, online), on_stdout=on_line, on_stderr=job.log, cancel=job.token,
                       cwd=ROOT)
    summary = summary or f'finished in {time.monotonic() - started:.0f}s'
    job.log(f'Tests finished: {summary}')
    if code == 5:
        raise MultitoolError('No tests were found.')
    if code not in (0, 1):
        raise MultitoolError(f'The tests could not run (exit code {code}). Details are under Activity → Log.')
    if code == 1 or failures:
        names = '\n'.join(failures[:10]) + ('\n…' if len(failures) > 10 else '')
        raise MultitoolError(f'{summary}\n{names}')
    return Outcome(True, summary, [])
