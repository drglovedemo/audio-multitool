"""All of the app's tests on this computer, in parts beside each other (docs/packaging.md, 5.1).

    python packager/run_tests.py [--parts 5] [--recycle-bin] [--coverage]

Since 30 December 2026 these runs, on the owner's Windows PC and MacBook, decide whether a version goes out (the Mac's also
run on a rented one, when asked). Hidden and silent like every test, and on Windows behind the programs somebody is working with. A test that fails is run
once more on its own: some measure time and fail only because the other parts keep the computer busy. That is said, never hidden.
``--recycle-bin``: also the test that leaves a small file in this computer's real Recycle Bin. ``--coverage``: also says which lines of the code
that guards files no test goes through (packager/covered.py); slower, and not for a release.

A complete run without a failure writes dist/tests.json: which files were tested, and how it went. packager/release.py asks for it. It is a
guard against mistakes (tests of other files, of changes that were never committed), not against somebody who writes it by hand. Not part of the app.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from packager import covered, recipe  # noqa: E402

PAPER = recipe.DIST / 'tests.json'
REAL_BIN = 'AUDIO_MULTITOOL_REAL_BIN'       # tests/test_originals.py
# No window of their own (started from a program without one, each part would open a console), and the owner's programs go first. What a test
# starts gets both from it.
HIDDEN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
BEHIND = HIDDEN | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
# Settings of pytest from outside: with ``-k`` or ``--deselect`` in one of them "all tests" would be fewer.
FROM_OUTSIDE = ('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD')
CODE = ('app', 'core', 'tools', 'tests', 'assets', 'packager', 'conftest.py', 'run.pyw')
MADE_HERE = ('.pyc', '.ico', '.DS_Store')   # files git ignores that Python, the app and a Mac make themselves


def files() -> list[str]:
    return sorted(path.relative_to(ROOT).as_posix() for folder in ('tests', 'tools') for path in (ROOT / folder).rglob('test_*.py'))


def split(names: list[str], parts: int) -> list[list[str]]:
    """The files dealt out in turn, so that the slow ones do not all land in one part. None is left out."""
    made: list[list[str]] = [[] for _ in range(max(1, parts))]
    for number, name in enumerate(names):
        made[number % len(made)].append(name)
    return [part for part in made if part]


# ---------- what pytest said ----------

def failed_in(output: str) -> list[str]:
    """The names of the tests that failed, from pytest's own list. (One can be there twice: it failed, and so did cleaning up after it.)"""
    return list(dict.fromkeys(re.findall(r'^(?:FAILED|ERROR) (\S.*?::\w+(?:::\w+)?(?:\[.*?\])?)(?= - |$)', output, re.MULTILINE)))


def stopped_early(code: int, output: str) -> bool:
    """Did a part end before its last test? It may have named a failure and still have left out the rest (pytest.exit, Ctrl+C, a crash). pytest's
    codes: 0 all passed, 1 some failed; its line of exclamation marks says that it stopped."""
    return code not in (0, 1) or bool(code) and not failed_in(output) or re.search(r'^!{5,} .* !{5,}$', output, re.MULTILINE) is not None


def last_words(code: int, output: str, most: int = 6000) -> str:
    """What says why a part stopped. After a crash that is where Python was (the test's own line is in it), not the end: there only the names of the
    loaded libraries stand."""
    at = output.find('Fatal Python error')
    if at < 0:
        return f'(code {code})\n{output[-1500:]}'
    crash = output[at:].split('\nExtension modules:', 1)[0]
    return f'(code {code}) …{output[max(0, at - 300):at]}{crash[:most]}'


def number_in(output: str, what: str) -> int:
    """The number before ``what`` ("passed", "deselected") in pytest's last line."""
    found = re.findall(rf'(\d+) {what}', output)
    return int(found[-1]) if found else 0


def passed_in(output: str) -> int:
    return number_in(output, 'passed')


def skipped_in(output: str) -> Counter:
    """How many tests were left out, for each reason."""
    reasons = Counter()
    for number, reason in re.findall(r'^SKIPPED \[(\d+)\] .*?:\d+: (.*)$', output, re.MULTILINE):
        reasons[reason.strip()] += int(number)
    return reasons


# ---------- the record for release.py ----------

def git(*args) -> str:
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8', creationflags=HIDDEN).stdout


def state() -> dict:
    """The files as they are now: git's number for what is committed, what is not, and when a file last changed (so also a change that was
    taken back, or another branch for a moment)."""
    known = [ROOT / name for name in git('ls-files', '-z').split('\0') if name]
    return {'tree': git('rev-parse', 'HEAD^{tree}').strip(), 'changes': git('status', '--porcelain').strip(),
            'newest': max((path.stat().st_mtime_ns for path in known if path.is_file()), default=0)}


def unknown_files() -> list[str]:
    """Files beside the code that git is told to ignore (.gitignore: every picture and sound). A test that needs one passes only here."""
    listed = git('ls-files', '-z', '--others', '--ignored', '--exclude-standard', '--', *CODE).split('\0')
    return [name for name in listed if name and not name.endswith(MADE_HERE)]


def other_packages(text: str | None = None, installed=None) -> list[str]:
    """Packages here that are not the ones the app is built with (requirements-lock.txt)."""
    text = (ROOT / 'requirements-lock.txt').read_text('utf-8') if text is None else text
    wrong = []
    for name, wanted, only_on in re.findall(r'^([\w.-]+)==([^\s;]+)(?:[^\S\n]*;[^\S\n]*sys_platform == "(\w+)")?', text, re.MULTILINE):
        try:
            have = (installed or metadata.version)(name)
        except metadata.PackageNotFoundError:
            have = 'missing'
        if have != wanted and only_on in ('', sys.platform):
            wrong.append(f'{name} {have} instead of {wanted}')
    return wrong


def no_record(before: dict, after: dict, unknown: list[str], packages: list[str], deselected: int) -> str:
    """Why this complete run without a failure does not count for a release ('' if it does)."""
    if before['changes'] or after['changes']:
        return 'there are changes here that are not committed'
    if before != after:
        return 'files were changed while the tests ran'
    if unknown:
        return ('git ignores these files beside the code, so nobody else has them (git add -f, or move them away): ' + ', '.join(unknown[:5]))
    if packages:
        return 'other packages than the app is built with (python -m pip install -r requirements-lock.txt): ' + ', '.join(packages[:5])
    if deselected:
        return f'{deselected} tests were left out'
    return ''


def record(before: dict, outcome: dict) -> dict:
    return {'version': recipe.version(), 'tree': before['tree'], 'platform': sys.platform, 'python': platform.python_version(), **outcome,
            'when': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}


def problem(paper: dict, version: str, tree: str, system: str, python: str = '') -> str:
    """Why these files do not count as tested on ``system`` ('' if they do). ``python``: the version the app is built with, as "3.15"."""
    where = 'the Mac' if system == 'darwin' else 'Windows'
    again = f'Run on {where}, with everything committed: python packager/run_tests.py'
    if not paper:
        return f'There is no complete test run of these files on {where}. {again}'
    if paper.get('version') != version or paper.get('tree') != tree:
        return f'The last complete test run on {where} was of other files than the target. {again}'
    if paper.get('platform') != system:
        return f'The tests here did not run on {where}. {again}'
    if python and str(paper.get('python')).split('.')[:2] != python.split('.')[:2]:
        return f'The tests ran with Python {paper.get("python")}, but the app is built with {python}. {again}'
    if paper.get('deselected') or not paper.get('passed') or paper.get('files') != len(files()):
        return f'The last test run on {where} was not of all tests. {again}'
    return ''


def read(path: Path) -> dict:
    try:
        found = json.loads(path.read_text('utf-8'))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def papers() -> list[dict]:
    """The records here and in git's other work folders of this project: a branch is often tested in one of its own before it is merged."""
    places = [line.removeprefix('worktree ') for line in git('worktree', 'list', '--porcelain').splitlines() if line.startswith('worktree ')]
    found = [read(PAPER), *(read(Path(place) / 'dist' / PAPER.name) for place in places)]
    return [paper for paper in found if paper]


def untested(version: str, tree: str, system: str, python: str = '', found: list[dict] | None = None) -> str:
    """``problem`` of the best record there is."""
    problems = [problem(paper, version, tree, system, python) for paper in (papers() if found is None else found)]
    return '' if '' in problems else problems[0] if problems else problem({}, version, tree, system, python)


# ---------- the run ----------

def command(names: list[str]) -> list[str]:
    return [sys.executable, '-m', 'pytest', '-q', '-rfEs', *names]


def run_parts(parts: list[list[str]], environment: dict, python: list[str]) -> list[tuple[int, str]]:
    """(return code, what pytest said) of each part. ``python``: what starts it, before ``-m pytest``."""
    with tempfile.TemporaryDirectory(prefix='audio-multitool-tests-', ignore_cleanup_errors=True) as folder:
        running = []
        try:
            for number, part in enumerate(parts):
                log = open(Path(folder) / f'{number}.txt', 'w+', encoding='utf-8', errors='replace')
                running.append((log, subprocess.Popen([*python, *command(part)[1:]], cwd=ROOT, env=environment, stdout=log,
                                                       stderr=subprocess.STDOUT, creationflags=BEHIND)))
            outputs = []
            for log, program in running:
                code = program.wait()
                log.seek(0)
                outputs.append((code, log.read()))
            return outputs
        finally:                                    # Ctrl+C does not reach programs without a window
            for log, program in running:
                if program.poll() is None:
                    program.kill()
                    program.wait()
                log.close()


def say_skipped(reasons: Counter):
    if reasons:
        print(f'Left out: {reasons.total()} tests')
        for reason, number in reasons.most_common():
            print(f'  {number:4}  {reason}')


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--parts', type=int, default=max(1, min(5, (os.cpu_count() or 4) // 3)))
    parser.add_argument('--recycle-bin', action='store_true', help="also the test that leaves a small file in this computer's Recycle Bin")
    parser.add_argument('--coverage', action='store_true', help='also say which lines of the code that guards files no test goes through')
    args = parser.parse_args(argv)
    PAPER.unlink(missing_ok=True)                   # whatever happens now: the last run's result is not this one's
    if missing := [name for name in ('ffmpeg', 'ffprobe') if shutil.which(name) is None]:
        print('The tests need these programs: ' + ', '.join(missing) + '. On a Mac: brew install ffmpeg')
        return 2
    if args.coverage and (packages := covered.packages()) is None:
        print('coverage.py is not here. This makes the environment it lives in: python packager/quality.py')
        return 2
    environment = {name: value for name, value in os.environ.items() if name not in (*FROM_OUTSIDE, REAL_BIN)}
    environment |= {'QT_QPA_PLATFORM': 'offscreen', 'PYTHONUTF8': '1'} | ({REAL_BIN: '1'} if args.recycle_bin else {})
    try:
        before = state()
    except (OSError, subprocess.CalledProcessError):
        before = None                               # a copy without git: the tests run, a release needs git anyway
    names, begun = files(), time.monotonic()
    parts = split(names, args.parts)
    print(f'Running all tests in {len(parts)} parts…', flush=True)
    with tempfile.TemporaryDirectory(prefix='audio-multitool-coverage-', ignore_cleanup_errors=True) as folder:
        data = Path(folder) / 'lines'
        outputs = run_parts(parts, environment, covered.command(packages, data) if args.coverage else [sys.executable])
        lines = covered.report(packages, data) if args.coverage else ''
    first, failed = sum(passed_in(text) for _code, text in outputs), [name for _code, text in outputs for name in failed_in(text)]
    skipped = sum((skipped_in(text) for _code, text in outputs), Counter())
    minutes = (time.monotonic() - begun) / 60
    if broken := [last_words(code, text) for code, text in outputs if stopped_early(code, text)]:
        print('A part of the tests stopped before its end:\n' + '\n---\n'.join(broken))
        return 1
    if failed:
        again = subprocess.run(command(failed), cwd=ROOT, env=environment, capture_output=True, text=True, encoding='utf-8',
                               errors='replace', creationflags=BEHIND)
        if again.returncode or passed_in(again.stdout) < len(failed):           # (left out the second time is not passed)
            print(again.stdout[-4000:])
            print(f'{first} tests passed, but these failed, also on their own:\n  ' + '\n  '.join(failed_in(again.stdout) or failed))
            return 1
        print('Passed only on the second try, on their own (the computer was busy, or the order matters):\n  ' + '\n  '.join(failed))
        for _code, text in outputs:                 # what went wrong the first time: else nobody can find out why
            if failed_in(text) and '= FAILURES =' in text:
                print(text[text.index('= FAILURES ='):][:6000])
    say_skipped(skipped)
    if lines:
        print(f'Lines the tests went through, and the numbers of those they did not:\n{lines}')
    tries = f'{len(failed)} of them only on the second try' if failed else 'each on the first try'
    print(f'All {first + len(failed)} tests passed in {minutes:.1f} minutes, {tries}.')
    deselected = sum(number_in(text, 'deselected') for _code, text in outputs)
    why = 'it measured which lines the tests go through' if args.coverage else no_record(before, state(), unknown_files(), other_packages(), deselected) if before else 'this folder has no git'
    if why:
        print(f'This run does not count for a release: {why}.')
        return 0
    outcome = {'passed': first + len(failed), 'skipped': skipped.total(), 'retried': failed, 'files': len(names), 'deselected': deselected}
    PAPER.parent.mkdir(exist_ok=True)
    PAPER.write_bytes(json.dumps(record(before, outcome), indent=1).encode())
    return 0


if __name__ == '__main__':
    sys.exit(main())
