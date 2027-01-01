"""Build the Mac app for a release on your own Mac and hand it to packager/release.py (docs/packaging.md, 5.1).

    git switch main && git pull
    python packager/mac_build.py [--no-upload] [--no-tests | --untested]

It runs all tests, and only if they pass builds exactly what is on GitHub's ``main``, in an environment of its own
(build/mac-env). It starts the app once with its start-up check, looks for names of this computer in it, and uploads it as a
draft release ``mac-build-<version>`` that only the owner sees. ``python packager/release.py --macbook`` then takes it from
there, checks it, publishes it and removes the draft. Nothing is published here. Needs ``gh`` signed in. Not part of the app.

``--no-tests``: they passed on this Mac with exactly these files already (packager/run_tests.py left a record of it).
``--untested``: the owner asks to skip them; release.py then wants ``--untested`` too.
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ENV = ROOT / 'build' / 'mac-env'
OLDEST = (14, 0)            # the app must start on this macOS too (what PySide6 itself asks for)


def draft_tag(version: str) -> str:
    return f'mac-build-{version}'


def run(*args, show: bool = False) -> str:
    done = subprocess.run([str(arg) for arg in args], cwd=ROOT, text=True, encoding='utf-8', capture_output=not show)
    if done.returncode:
        sys.exit(f'Failed: {" ".join(map(str, args[:4]))}…\n{(done.stderr or "").strip()[-800:]}')
    return (done.stdout or '').strip()


def python_problem(version: str, wanted: str, target: str | None, machine: str) -> str:
    """Why this Python cannot make an app for other people's Macs ('' if it can). ``target``: the oldest macOS it is made for."""
    if machine != 'arm64':
        return 'This Python is not made for Apple silicon.'
    if version.split('.')[:2] != wanted.split('.')[:2]:
        return f'This is Python {version}, but the app is built with {wanted}. Install that from python.org.'
    numbers = tuple(int(part) for part in (target or '99').split('.')[:2])
    if numbers > OLDEST:
        return (f'This Python only runs on macOS {target} or newer (Homebrew makes it for your own macOS), and so would the app. '
                f'Use Python {wanted} from python.org.')
    return ''


def tree_problem(changes: str, mine: str, wanted: str) -> str:
    """Why the files here are not the release's ('' if they are)."""
    if changes:
        return 'There are changes here that are not on GitHub. Nothing was built.'
    if mine != wanted:
        return "The files here are not the ones on GitHub's main. Run: git switch main && git pull"
    return ''


def names_in(folder: Path, names: list[str]) -> list[str]:
    """The files in ``folder`` that hold one of these names (of this computer or its owner)."""
    looked_for = [name.encode() for name in names if name]
    return sorted(str(path.relative_to(folder)) for path in folder.rglob('*') if path.is_file() and not path.is_symlink()
                  and any(name in data for data in [path.read_bytes()] for name in looked_for))


def label(version: str, tree: str, archive: Path, python: str, tested: bool) -> dict:
    """What release.py checks: which files the app was made from, whether all tests passed on them, and that the download arrived whole."""
    return {'version': version, 'tree': tree, 'file': archive.name, 'python': python, 'tested': tested,
            'sha256': hashlib.sha256(archive.read_bytes()).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-upload', action='store_true', help='only test, build and check')
    parser.add_argument('--no-tests', action='store_true', help='they passed on this Mac with these files already')
    parser.add_argument('--untested', action='store_true', help='the owner asked to skip the tests')
    args = parser.parse_args()
    if sys.platform != 'darwin':
        sys.exit('This builds the Mac app: run it on a Mac.')
    import platform
    from core import __version__ as version
    python = platform.python_version()
    wanted = (ROOT / '.python-version').read_text('utf-8').strip()
    if problem := python_problem(python, wanted, sysconfig.get_config_var('MACOSX_DEPLOYMENT_TARGET'), platform.machine()):
        sys.exit(problem)
    run('git', 'fetch', '-q', 'origin')
    tree = run('git', 'rev-parse', 'HEAD^{tree}')
    if problem := tree_problem(run('git', 'status', '--porcelain'), tree, run('git', 'rev-parse', 'origin/main^{tree}')):
        sys.exit(problem)
    from packager import run_tests
    if args.no_tests and not args.untested and (problem := run_tests.untested(version, tree, 'darwin', wanted)):
        sys.exit(problem)
    if not args.no_upload:
        run('gh', 'auth', 'status')
    print(f'Building Audio Multitool {version} for the Mac…', flush=True)
    own = ENV / 'bin' / 'python'
    if not own.exists():
        run(sys.executable, '-m', 'venv', ENV)
    run(own, '-m', 'pip', 'install', '-q', '-r', ROOT / 'packager' / 'requirements-build.txt', show=True)
    if not args.no_tests and not args.untested:
        run(own, ROOT / 'packager' / 'run_tests.py', show=True)
        if problem := run_tests.untested(version, tree, 'darwin', wanted):
            sys.exit(problem)
    run(own, ROOT / 'packager' / 'build.py', show=True)
    from packager import recipe
    app, archive = recipe.DIST / f'{recipe.NAME}.app', recipe.mac_archive()
    if found := names_in(app, [str(Path.home()), f'/{getpass.getuser()}/']):
        sys.exit('The app holds a folder name of this computer, so it was not uploaded:\n  ' + '\n  '.join(found[:20]))
    print(f'The app is ready and starts: {app}')
    if args.no_upload:
        return 0
    paper = recipe.DIST / 'mac-build.json'
    paper.write_bytes(json.dumps(label(version, tree, archive, python, not args.untested), indent=1).encode())
    tag = draft_tag(version)
    if subprocess.run(['gh', 'release', 'view', tag], cwd=ROOT, capture_output=True).returncode:
        run('gh', 'release', 'create', tag, '--draft', '--target', run('git', 'rev-parse', 'origin/main'), '--title', tag,
            '--notes', 'The Mac app, waiting for packager/release.py. Never publish this draft.')
    run('gh', 'release', 'upload', tag, archive, paper, '--clobber')
    print(f'Uploaded as the draft {tag}. Now the release can be published from the other computer.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
