"""Look for mistakes in the code before it is merged, on this computer (docs/packaging.md). Not part of the app.

    python packager/quality.py [--online]           before a merge, and before run_tests.py for a release
    python packager/quality.py --look "dist/Audio Multitool"        a folder, zip or file that goes out: private data and secrets only

Ruff (likely mistakes and security, ruff.toml), pyright (names and arguments that do not exist, pyrightconfig.json) and a search for private
data and secrets run beside each other, without any window and with low priority. ``--online`` also asks PyPI whether a locked package has a
known security hole; only the packages' public names and versions are sent. The programs live in build/quality-env of the main project folder,
made when it is missing (that once needs the internet). The answer is 0 when all is well, 1 when something was found or could not be checked.
"""
from __future__ import annotations

import argparse
import getpass
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from packager.mac_build import names_in  # noqa: E402

PINS = ROOT / 'packager' / 'requirements-quality.txt'
LOCKED = ('requirements-lock.txt', 'packager/requirements-build.txt', 'packager/requirements-quality.txt')
OWN = ('app', 'core', 'tools', 'packager', 'perf', 'design', 'conftest')
AT_ONCE = 3
# No console window, and the person at the computer goes first (both only exist on Windows).
HIDDEN = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
OK, FOUND, NOT_CHECKED = 'ok', 'found', 'not checked'
WORDS = {OK: 'Fine       ', FOUND: 'PROBLEM    ', NOT_CHECKED: 'NOT CHECKED'}
UNSEEN = 'It knows Python packages only. Not covered: the Qt inside PySide6, Python itself, ffmpeg, yt-dlp and Deno. Keep those new.'


@dataclass
class Result:
    name: str
    state: str
    lines: list[str] = field(default_factory=list)


def run(*args, timeout: float = 300, **more) -> subprocess.CompletedProcess:
    return subprocess.run([str(arg) for arg in args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace',
                          stdin=subprocess.DEVNULL, creationflags=HIDDEN, timeout=timeout, **more)


def git(*args) -> str:
    done = run('git', *args)
    if done.returncode:
        raise RuntimeError(f'git {args[0]}: {done.stderr.strip()[-300:]}')
    return done.stdout


def last_words(done: subprocess.CompletedProcess) -> list[str]:
    return [line[:200] for line in (done.stderr or done.stdout).strip().splitlines() if line.strip()][-5:]


# ----- the programs -----

def environment() -> Path:
    """build/quality-env of the main project folder: work copies (git worktrees) use the same one."""
    return Path(git('rev-parse', '--path-format=absolute', '--git-common-dir').strip()).parent / 'build' / 'quality-env'


def prepare(folder: Path) -> Path:
    """The environment's Python, with exactly the pinned programs in it."""
    python = folder / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    note, wanted = folder / 'installed.txt', PINS.read_bytes()
    if python.exists() and note.exists() and note.read_bytes() == wanted:
        return python
    print('Getting the programs for these checks ready (only the first time and after a new version of them)…', flush=True)
    if not python.exists():
        done = run(sys.executable, '-m', 'venv', folder)
        if done.returncode:
            sys.exit('The folder for the programs could not be made:\n' + '\n'.join(last_words(done)))
    done = run(python, '-m', 'pip', 'install', '-q', '--disable-pip-version-check', '-r', PINS, timeout=900)
    if done.returncode:
        sys.exit('The programs for these checks could not be installed (is there internet?). Nothing was checked.\n' + '\n'.join(last_words(done)))
    note.write_bytes(wanted)
    return python


# ----- likely mistakes -----

def mistakes(python: Path) -> Result:
    name = 'Likely mistakes and security (ruff)'
    done = run(python, '-m', 'ruff', 'check', '.', '--output-format', 'concise', '--no-cache')
    if done.returncode not in (0, 1):
        return Result(name, NOT_CHECKED, last_words(done))
    return Result(name, FOUND if done.returncode else OK, done.stdout.strip().splitlines() if done.returncode else [])


# What pyright says without being right: it does not see what another part of the code hands over. Everything else it says is shown.
NOISE = re.compile(r'''^No\ overloads\ for\ |                                        # Popen(**options), dict.get(None)
                       ^Cannot\ assign\ to\ attribute\ |                              # a None that gets its value later
                       ^Object\ of\ type\ .*\ is\ not\ callable|
                       ^Cannot\ access\ attribute\ .*\ for\ class\ "(?:object|int|str|list\[.*|IO\[.*)"$''', re.VERBOSE)
NO_IMPORT = re.compile(r'^Import "(\w+)[\w.]*" could not be resolved')


def real(message: str) -> bool:
    """Is this message of pyright worth a look? A package that is not installed here (PySide6, numpy) is not."""
    first = message.splitlines()[0] if message else ''
    missing = NO_IMPORT.match(first)
    return missing[1] in OWN if missing else not NOISE.match(first)


def names(python: Path) -> Result:
    name = 'Names and arguments that do not exist (pyright)'
    done = run(python, '-m', 'pyright', '--pythonpath', python, '--outputjson', env=os.environ | {'PYRIGHT_PYTHON_IGNORE_WARNINGS': '1'})
    try:
        said = json.loads(done.stdout)
        looked_at, messages = said['summary']['filesAnalyzed'], said['generalDiagnostics']
    except (ValueError, KeyError, TypeError):
        return Result(name, NOT_CHECKED, last_words(done))
    if not looked_at:
        return Result(name, NOT_CHECKED, ['It found no files to look at.'])
    lines = [f'{os.path.relpath(one["file"], ROOT)}:{one["range"]["start"]["line"] + 1}: {one["message"].splitlines()[0]}'
             for one in messages if one.get('severity') == 'error' and real(one['message'])]
    return Result(name, FOUND if lines else OK, lines)


# ----- private data and secrets -----

SECRETS = re.compile(r'''(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{30,} | github_pat_\w{40,} | glpat-[\w-]{20,} | (?:AKIA|ASIA)[0-9A-Z]{16}
                         | AIza[\w-]{35} | xox[abeoprs]-[\w-]{10,} | sk-(?=[a-z_-]*[0-9A-Z])[\w-]{20,} | [rs]k_live_\w{16,} | npm_[A-Za-z0-9]{36}
                         | pypi-[\w-]{50,} | hf_[A-Za-z0-9]{30,} | eyJ[\w-]{15,}\.eyJ[\w-]{15,}\.[\w-]{15,})
                         | -----BEGIN\ [A-Z ]*PRIVATE\ KEY''', re.VERBOSE)
WRITTEN_DOWN = re.compile(r'''\b[a-z]+://[^\s/:@'"<>{}]+:[^\s/@'"<>{}]+@          # a name and password in a link
                              | (?i:password|passwd|secret|token|api_?key)['"]?[ \t]*[:=][ \t]*['"][^'"\s{}<>]{12,}['"]''', re.VERBOSE)
MAIL = re.compile(r'[\w.+-]*\w@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b')
NOBODYS_MAIL = re.compile(r'(?i)no-?reply|^git@|@(?:[\w-]+\.)*example\.\w+$|\.(?:example|invalid|test)$')
HOME = re.compile(r'(?:\b[A-Za-z]:[\\/]+Users|(?<![\w.])/Users|(?<![\w.])/home)[\\/]+(\w[\w.-]*)')
NOBODYS_HOME = {'x', 'me', 'you', 'name', 'user', 'somebody', 'someone', 'Public', 'Shared', 'runner'}
ADDRESS = re.compile(r'(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])')
SECRET, WRITTEN, A_MAIL, A_HOME, AN_ADDRESS, THIS = ('a key or token', 'a password or key written down', 'an e-mail address', 'a home folder with a name',
                                                     'an address in a private network', "this computer's or its user's name")
# Looked at and fine. The ONE list: (file, kind): why.
ACCEPTED = {
    ('tests/certificates/setup.test.pem', SECRET): 'made for the tests, for a site that does not exist (setup.test)',
    ('tests/test_links.py', A_MAIL): 'a link that only looks like YouTube',
    ('tests/test_playlist.py', AN_ADDRESS): 'an invented network drive',
}


def this_computer() -> list[str]:
    """The names nobody else should read, asked for now and written down nowhere. Very short or general ones would be found everywhere."""
    found = {getpass.getuser(), Path.home().name, platform.node().split('.')[0]}
    return sorted(name for name in found if len(name) > 2 and name.lower() not in ('user', 'admin', 'root', 'runner', 'owner', 'localhost'))


def private_in(text: str, here: list[str]) -> list[tuple[int, str]]:
    """(line, what kind of thing) for everything private in a text. What it is exactly is never said: that would copy it into the next log."""
    kinds = [(SECRET, SECRETS, None), (WRITTEN, WRITTEN_DOWN, None), (A_MAIL, MAIL, lambda mail: not NOBODYS_MAIL.search(mail[0])),
             (A_HOME, HOME, lambda home: home[1] not in NOBODYS_HOME), (AN_ADDRESS, ADDRESS, None)]
    if here:
        kinds.append((THIS, re.compile(r'(?<![A-Za-z0-9])(?:' + '|'.join(map(re.escape, here)) + r')(?![A-Za-z0-9])', re.IGNORECASE), None))
    return sorted({(text.count('\n', 0, hit.start()) + 1, kind) for kind, pattern, counts in kinds for hit in pattern.finditer(text)
                   if counts is None or counts(hit)})


def private_files(paths: list[str], here: list[str]) -> list[str]:
    lines = []
    for path in paths:
        if any(kind == THIS for _line, kind in private_in(path, here)):
            lines.append(f'A file name holds {THIS} ({Path(path).suffix or "no ending"}, in {Path(path).parent.name or "the main folder"})')
        try:
            data = (ROOT / path).read_bytes()
        except OSError:                     # deleted here, but not yet in git
            continue
        if b'\0' not in data[:8000]:        # (pictures and fonts: --look finds names in them)
            lines += [f'{path}:{line}: {kind}' for line, kind in private_in(data.decode('utf-8', 'replace'), here) if (path, kind) not in ACCEPTED]
    return lines


def private() -> Result:
    """The files git has or is about to get, and the commits that are not on GitHub yet."""
    here = this_computer()
    lines = private_files(sorted(set(git('ls-files', '-z', '--cached', '--others', '--exclude-standard').split('\0')) - {''}), here)
    waiting = [] if run('git', 'rev-parse', '-q', '--verify', 'origin/main').returncode else ['--not', '--remotes=origin']
    for commit in git('log', '--format=%h%n%ae%n%ce%n%B%x00', '-n', '200', 'HEAD', *waiting).split('\0'):
        number, _, text = commit.strip().partition('\n')
        lines += [f'Commit {number}, its author or message: {kind}' for kind in dict.fromkeys(kind for _line, kind in private_in(text, here))]
    return Result('Private data and secrets', FOUND if lines else OK, lines)


def look(path: Path) -> Result:
    """A folder, zip or file that goes out: names of this computer, and keys. (Programs are full of other people's e-mail addresses.)"""
    with tempfile.TemporaryDirectory(prefix='multitool-look-') as work:
        folder = path
        if path.is_file():
            folder = Path(work)
            if zipfile.is_zipfile(path):
                with zipfile.ZipFile(path) as packed:
                    packed.extractall(folder)
            else:
                shutil.copy(path, folder)
        home, user = str(Path.home()), getpass.getuser()
        places = [home, home.replace('\\', '/'), home.replace('\\', '\\\\'), f'\\{user}\\', f'/{user}/']
        lines = [f'{name}: {THIS}' for name in names_in(folder, places)]
        # (Qt knows the words a private key begins with: in a program they only count with the key behind them.)
        keys = re.compile(rb'(?:' + SECRETS.pattern.encode() + rb')(?:-----\s+[\w+/=]{40,}|(?<!PRIVATE\ KEY))', re.VERBOSE)
        lines += [f'{file.relative_to(folder)}: {SECRET}' for file in sorted(folder.rglob('*'))
                  if file.is_file() and not file.is_symlink() and keys.search(file.read_bytes())]
    return Result(f'Private data and secrets in {path.name}', FOUND if lines else OK, lines)


# ----- known security holes -----

def pinned(text: str) -> dict[str, str]:
    """Package -> version. Also those for the other system only: pip-audit alone would leave them out without a word."""
    return dict(re.findall(r'^([A-Za-z0-9][\w.-]*)==([^\s;#]+)', text, re.MULTILINE))


def holes(python: Path) -> Result:
    name, lines, unsure = 'Known security holes in the locked packages (pip-audit)', [], []
    for file in LOCKED:
        pins = pinned((ROOT / file).read_text('utf-8'))
        with tempfile.TemporaryDirectory(prefix='multitool-audit-') as work:        # an empty cache: an old answer must not pass for a new one
            asked = Path(work) / 'asked.txt'
            asked.write_bytes('\n'.join(f'{package}=={version}' for package, version in pins.items()).encode())
            try:
                done = run(python, '-m', 'pip_audit', '-r', asked, '--no-deps', '--disable-pip', '--cache-dir', Path(work) / 'cache', '-f', 'json',
                           '--progress-spinner', 'off', timeout=120)
            except subprocess.TimeoutExpired:
                return Result(name, NOT_CHECKED, ['PyPI did not answer in time.'])
        found, open_ones = read_audit(done.stdout, pins)
        lines += [f'{file}: {line}' for line in found]
        unsure += [f'{file}: {line}' for line in open_ones]
        if not done.stdout.strip():
            return Result(name, NOT_CHECKED, ['PyPI could not be asked (is there internet?).', *last_words(done)[-1:]])
    return Result(name, FOUND if lines else NOT_CHECKED if unsure else OK, [*lines, *unsure])


def read_audit(said: str, pins: dict[str, str]) -> tuple[list[str], list[str]]:
    """pip-audit's answer: (the holes, the packages it has no answer for)."""
    def plain(name):
        return re.sub(r'[-_.]+', '-', name).lower()
    try:
        answers = {plain(one['name']): one for one in json.loads(said)['dependencies']}
    except (ValueError, KeyError, TypeError):
        return [], ['no answer']
    found, unsure = [], []
    for package, version in pins.items():
        one = answers.get(plain(package), {})
        if 'vulns' not in one:
            unsure.append(f'{package} {version}: no answer')
        for hole in {hole['id']: hole for hole in one.get('vulns', [])}.values():
            put_right = ', '.join(hole.get('fix_versions') or []) or 'no version yet'
            found.append(f'{package} {version}: {" ".join([hole["id"], *hole.get("aliases", [])])}; put right in: {put_right}')
    return found, unsure


# ----- all of it -----

def carefully(part, name: str) -> Result:
    """A check that breaks off has checked nothing: that is said, and never counts as fine."""
    try:
        return part()
    except Exception as error:
        return Result(name, NOT_CHECKED, [f'{type(error).__name__}: {error}'])


def report(results: list[Result], most: int = 60) -> int:
    for one in results:
        print(f'{WORDS[one.state]}  {one.name}')
        for line in one.lines[:most]:
            print(f'               {line}')
        if len(one.lines) > most:
            print(f'               … and {len(one.lines) - most} more')
    return int(any(one.state != OK for one in results))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Checks of the code before a merge.')
    parser.add_argument('--online', action='store_true', help='also ask PyPI about known security holes')
    parser.add_argument('--look', type=Path, metavar='PATH', help='only look for private data and secrets in this folder, zip or file')
    args = parser.parse_args(argv)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    begun = time.monotonic()
    if args.look:
        if not args.look.exists():
            sys.exit(f'Not found: {args.look}')
        return report([look(args.look.resolve())])
    python = prepare(environment())
    parts = [(lambda: mistakes(python), 'Ruff'), (lambda: names(python), 'Pyright'), (private, 'Private data and secrets')]
    if args.online:
        parts.append((lambda: holes(python), 'Known security holes'))
    with ThreadPoolExecutor(AT_ONCE) as pool:
        results = [waiting.result() for waiting in [pool.submit(carefully, *part) for part in parts]]
    bad = report(results)
    print(UNSEEN if args.online else 'Known security holes were not looked for: add --online (before a release, and about once a month).')
    print(f'{"There is something to look at" if bad else "All is well"} ({time.monotonic() - begun:.0f} seconds).')
    return bad


if __name__ == '__main__':
    sys.exit(main())
