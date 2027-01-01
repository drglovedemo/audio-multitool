"""Publish the GitHub release of the version on ``main`` in one step (docs/packaging.md, 5.1). On the owner's Windows PC:

    python packager/release.py <mac-run-id> [--target <commit>]
    python packager/release.py --macbook    [--target <commit>]
    python packager/release.py <mac-run-id> --untested      only when the owner asks to skip the tests: a run with what=build will do

The tests must have passed on exactly the target's files: on Windows here (packager/run_tests.py leaves a record), on the Mac in the run below.
The Mac app comes from a green **Mac** run (GetMac: all tests, then the build) or, as the backup, from the draft that
packager/mac_build.py uploaded from the MacBook. The Windows app is built here, unless it already was from the same files
(packager/windows_build.py). Both must be made of exactly the target's files (default: ``origin/main``). It zips the Windows folder
with ``Audio Multitool/`` at the top (what the self-update expects), uses the CHANGELOG entries since the last published version as
the notes, and uploads both as a draft that only the owner sees. When GitHub has exactly the bytes sent from here, it publishes ``V<version>``
(a normal, stable release) on the target and checks that the self-update finds it. Prints a few short lines; stops with a plain message if anything is off. Needs ``gh`` signed in. Not part of
the app. The tag may be there already, if it is on the target commit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import plistlib
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TOP = 'Audio Multitool'


def run(*args, retries: int = 1) -> str:
    for attempt in range(retries):
        done = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding='utf-8', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if done.returncode == 0:
            return done.stdout.strip()
        if attempt + 1 < retries:
            time.sleep(10)
    sys.exit(f'Failed: {" ".join(args[:4])}…\n{done.stderr.strip()[-600:]}')


def tree(commit: str) -> str:
    return run('git', 'rev-parse', f'{commit}^{{tree}}')


def refusal(version: str, tagged: str, target: str, published: set[str]) -> str:
    """Why this version cannot be published ('' if it can). ``tagged``: the commit its tag is on ('' without a tag);
    ``published``: the versions GitHub has a release of."""
    if version in published:
        return f'V{version} is already released. For new changes raise the version first; if a release was just interrupted, it did go out: look at it with gh release view V{version}.'
    if tagged and tagged != target:
        return f'The tag V{version} is on {tagged[:7]}, not on the target {target[:7]}: put that right first.'
    return ''


def notes(version: str, published: set[str] = frozenset(), text: str | None = None) -> str:
    """The version's CHANGELOG entry, and those of versions before it that were never published."""
    text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8') if text is None else text
    start = text.find(f'## v.{version} ')                 # semver entries (8.0.0 on); older ones were "## V7.75 "
    if start < 0:
        start = text.find(f'## V{version} ')
    if start < 0:
        sys.exit(f'CHANGELOG.md has no entry for v.{version}.')
    body = text[text.index('\n', start) + 1:]
    body = body.split('\n---', 1)[0]
    for heading in re.finditer(r'^## [vV]\.?(\S+) ', body, re.MULTILINE):
        if heading[1] in published:
            body = body[:heading.start()]
            break
    return body.strip() + '\n'


def run_problem(info: dict, untested: bool = False) -> str:
    """Why this run's Mac app cannot be released ('' if it can): only one whose tests passed before it was built, unless ``untested``."""
    if info['workflowName'] != 'Mac' or info['conclusion'] != 'success':
        return f'That is not a green Mac run ({info["workflowName"]}: {info["conclusion"] or "not finished"}).'
    steps = {step['name']: step['conclusion'] for job in info['jobs'] for step in job['steps']}
    if steps.get('Run all tests') != 'success' and not untested or steps.get('Build and check') != 'success':
        return 'That run did not both test and build. Start one with: gh workflow run Mac --ref main'
    return ''


def macbook_problem(paper: dict, version: str, tree_: str, archive: Path, untested: bool = False) -> str:
    """Why the app built on the owner's Mac cannot be released ('' if it can): only one whose tests passed there, unless ``untested``."""
    if paper.get('version') != version:
        return f'The Mac app in the draft is version {paper.get("version")}, not {version}.'
    if paper.get('tree') != tree_:
        return 'The Mac app in the draft was built from different files than the target: build it again on the Mac.'
    if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest() != paper.get('sha256'):
        return 'The Mac app did not arrive whole: try again.'
    if not paper.get('tested') and not untested:
        return 'The Mac app in the draft was built without tests. On the Mac: python packager/mac_build.py'
    return ''


def mac_zip_problem(archive: Path, version: str) -> str:
    """Why this Mac download is not the version's ('' if it is). Its name says so; this asks the app inside."""
    try:
        with zipfile.ZipFile(archive) as bundle:
            if (broken := bundle.testzip()) is not None:
                return f'The Mac app did not arrive whole ({broken}): try again.'
            inside = plistlib.loads(bundle.read(f'{TOP}.app/Contents/Info.plist')).get('CFBundleShortVersionString')
    except (OSError, KeyError, zipfile.BadZipFile, plistlib.InvalidFileException) as error:
        return f'The Mac download is not a whole app ({error}): try again.'
    return '' if inside == version else f'The app in the Mac download is version {inside}, not {version}.'


def sha256(path: Path) -> str:
    with open(path, 'rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def published_problem(found: dict, version: str, sums: dict[str, str]) -> str:
    """What is wrong with the release as GitHub now lists it ('' if nothing). ``found``: {system: what the self-update sees};
    ``sums``: {system: checksum of the file made or checked here}."""
    if any(release is None or release.version != version for release in found.values()):
        return 'the self-update would not see it for both systems'
    if wrong := [release.file for system, release in found.items() if release.sha256 != sums[system]]:
        return f'GitHub has other bytes than were sent: {", ".join(wrong)}'
    return ''


def at_github(version: str, draft: bool = False) -> dict:
    """{system: what the self-update sees of this version}. ``draft``: as if it were published already (the self-update passes over drafts)."""
    from app.update import releases
    listing = json.loads(run('gh', 'api', 'repos/drglovedemo/audio-multitool/releases?per_page=20', retries=4))
    if draft:
        listing = [release | {'draft': False} for release in listing if release.get('draft') and release.get('tag_name') == f'V{version}']
    return {system: releases.newest(json.dumps(listing), '0.0', system) for system in ('windows', 'mac')}


def zip_windows(folder: Path, out: Path) -> None:
    if not (folder / f'{TOP}.exe').is_file():
        sys.exit('The Windows download has no Audio Multitool.exe.')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(folder.rglob('*')):
            if path.is_file():
                archive.write(path, f'{TOP}/{path.relative_to(folder).as_posix()}')
    with zipfile.ZipFile(out) as archive:
        if archive.testzip() is not None or not all(n.startswith(f'{TOP}/') for n in archive.namelist()):
            sys.exit('The Windows zip did not check out.')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id', nargs='?')
    parser.add_argument('--macbook', action='store_true')
    parser.add_argument('--untested', action='store_true', help='the owner asked to publish without tests')
    parser.add_argument('--target', default='origin/main')
    args = parser.parse_args()
    if bool(args.run_id) == args.macbook:
        parser.error('either a Mac run, or --macbook')
    from core import __version__ as version
    from packager import run_tests, windows_build
    from packager.mac_build import draft_tag
    from packager.recipe import DIST

    run('git', 'fetch', '-q', 'origin', retries=4)
    target = run('git', 'rev-parse', args.target)
    tagged = run('git', 'rev-list', '-n', '1', f'V{version}') if run('git', 'tag', '-l', f'V{version}') else ''
    listed = json.loads(run('gh', 'release', 'list', '--limit', '1000', '--json', 'tagName,isDraft', retries=4))
    published = {release['tagName'].lstrip('vV') for release in listed if not release['isDraft']}
    if problem := refusal(version, tagged, target, published):
        sys.exit(problem)
    if args.run_id:
        info = json.loads(run('gh', 'run', 'view', args.run_id, '--json', 'workflowName,conclusion,headSha,jobs', retries=4))
        if problem := run_problem(info, args.untested):
            sys.exit(problem)
        if tree(info['headSha']) != tree(target):
            sys.exit('That Mac app was made from different files than the target. Start one with: gh workflow run Mac --ref main')
    if tree('HEAD') != tree(target) or run('git', 'status', '--porcelain'):
        sys.exit("The files here are not the target's: the Windows app is built from them. Commit, and switch to main.")
    if unknown := run_tests.unknown_files():
        sys.exit('git ignores these files beside the code, so the Windows app would hold what nobody else has. Move them away: ' + ', '.join(unknown[:5]))
    not_tested = run_tests.untested(version, tree(target), 'win32', (ROOT / '.python-version').read_text('utf-8').strip())
    if not_tested and not args.untested:
        sys.exit(not_tested)
    app = DIST / TOP

    def windows_problem() -> str:
        paper = json.loads(windows_build.PAPER.read_text('utf-8')) if windows_build.PAPER.is_file() else {}
        return windows_build.problem(paper, version, tree(target), app)
    if windows_problem():
        print('Building the Windows app…', flush=True)
        windows_build.main([])
        if problem := windows_problem():
            sys.exit(problem)

    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        if args.macbook:
            run('gh', 'release', 'download', draft_tag(version), '-D', str(work / 'mac'), retries=2)
        else:
            run('gh', 'run', 'download', args.run_id, '-n', 'Audio-Multitool-Mac', '-D', str(work / 'mac'), retries=4)
        windows = work / f'Audio-Multitool-{version}-windows.zip'
        mac = work / 'mac' / f'Audio-Multitool-{version}-mac.zip'
        if not mac.is_file():
            sys.exit(f'The Mac download has no {mac.name}.')
        if args.macbook and (problem := macbook_problem(json.loads((work / 'mac' / 'mac-build.json').read_text('utf-8')), version,
                                                   tree(target), mac, args.untested)):
            sys.exit(problem)
        if problem := mac_zip_problem(mac, version):
            sys.exit(problem)
        zip_windows(app, windows)
        sums = {'windows': sha256(windows), 'mac': sha256(mac)}
        (work / 'notes.md').write_bytes(notes(version, published).encode('utf-8'))
        if any(release['isDraft'] and release['tagName'] == f'V{version}' for release in listed):       # left by a try that was interrupted
            run('gh', 'release', 'delete', f'V{version}', '--yes')
        run('gh', 'release', 'create', f'V{version}', '--draft', '--target', target, '--title', f'Audio Multitool v.{version}',
            '--notes-file', str(work / 'notes.md'), str(windows), str(mac))

    for wait in (0, 3, 10, 30):                       # (GitHub may need a moment for the checksum of what it got)
        time.sleep(wait)
        if not (problem := published_problem(at_github(version, draft=True), version, sums)):
            break
    else:
        run('gh', 'release', 'delete', f'V{version}', '--yes')
        sys.exit(f'Nothing was published, and the draft is gone again: {problem}. Run this again.')
    run('gh', 'release', 'edit', f'V{version}', '--draft=false', '--latest', retries=3)
    for wait in (0, 3, 10, 30):
        time.sleep(wait)
        if not (problem := published_problem(at_github(version), version, sums)):
            break
    else:
        sys.exit(f'Published V{version}, but {problem}: look at the release now (gh release view V{version}).')
    if args.macbook:                                  # its app is in the release now
        run('gh', 'release', 'delete', draft_tag(version), '--yes')
    print(f'Released V{version} on {target[:7]} (Windows from this PC, Mac from {'the MacBook' if args.macbook else f'run {args.run_id}'}); the self-update finds it on Windows and Mac.')
    if args.untested:
        print(f'Published with --untested. {not_tested or "Windows: all tests had passed on these files."} The Mac app was taken without asking for its tests.')


if __name__ == '__main__':
    main()
