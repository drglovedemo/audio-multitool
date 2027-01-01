"""Self-update of the packaged app (V7.45): versions, release lists, the once-a-day check, download checks, the
finishing step (its helper script really runs on this computer, on a fake app folder in the test's own temporary
folder), Settings → Updates and the restart.

Nothing here uses the internet unless ``--online`` is given, and the project folder is never touched: the "app" being
replaced is a folder the test makes, holding a small stand-in program.
"""
from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import pytest
from PySide6.QtWidgets import QComboBox

from app.update import prepare, releases, runner, swap, texts, where
from core import __version__, shown_version, system
from core.errors import Cancelled
from core.proc import CancelToken
from tests.windowless import PYTHON

ROOT = Path(__file__).resolve().parent.parent
NEWER, OLDER = '99.5', '0.5'            # always newer / older than the app's own version


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def a_zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as bundle:
        for name, data in members.items():
            bundle.writestr(name, data)
    return buffer.getvalue()


APP_ZIP = a_zip({'Audio Multitool/Audio Multitool.exe': b'the new program',
                 'Audio Multitool/_internal/base_library.zip': b'parts'})


def a_release(version: str, system_name: str = 'windows', *, data: bytes = APP_ZIP, draft=False, digest=True,
              asset=True, notes='- What changed') -> dict:
    name = releases.asset_name(version, system_name)
    entry = {'name': name, 'size': len(data), 'browser_download_url': f'{releases.DOWNLOADS}V{version}/{name}',
             'digest': f'sha256:{sha(data)}' if digest else None}
    return {'tag_name': f'V{version}', 'name': f'Audio Multitool {version}', 'draft': draft, 'prerelease': True,
            'body': f'## V{version}\n\n{notes}', 'html_url': f'{releases.RELEASES_PAGE}/tag/V{version}',
            'assets': [entry] if asset else []}


class FakeSource:
    """GitHub for these tests: a release list and the files it names ({address: bytes})."""

    def __init__(self, listing, files=None, fail: str | None = None, on_piece=None):
        self.text = listing if isinstance(listing, str) else json.dumps(listing)
        self.files, self.fail, self.on_piece = files or {}, fail, on_piece
        self.asked = 0

    def listing(self):
        self.asked += 1
        if self.fail:
            raise prepare.UpdateFailed(self.fail)
        return self.text

    def save(self, url, path, progress, cancel):
        data, digest = self.files[url], hashlib.sha256()
        with open(path, 'xb') as out:
            for start in range(0, len(data), 1000):
                cancel.check()
                piece = data[start:start + 1000]
                out.write(piece)
                digest.update(piece)
                progress(start + len(piece), len(data))
                if self.on_piece:
                    self.on_piece()
        return digest.hexdigest()


def leftovers(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir() if p.name.startswith(prepare.WORK_PREFIX))


# ---------- version numbers and release lists ----------

def test_versions_count_in_hundredths():
    key = releases.version_key
    assert key('7.35') == (7, 35, 0) and key('V7.4') == (7, 40, 0) and key('7.05') == (7, 5, 0) and key('8') == (8, 0, 0)
    assert releases.newer('7.4', '7.35') and releases.newer('7.45', '7.4') and releases.newer('8', '7.95')
    assert releases.newer('7.1', '7.05') and not releases.newer('7.35', '7.35') and not releases.newer('7.3', '7.35')
    for wrong in ('', 'latest', '7.355', 'v7.3-beta', '7.', '8.0.0.1', 'v.8.0.0', '8.0.0-beta'):
        assert key(wrong) is None and not releases.newer(wrong, '1'), wrong


def test_semver_versions_after_the_switch():
    """From 8.0.0 on versions are semver; they must be newer than every old-style one, and compare number by number."""
    key, newer = releases.version_key, releases.newer
    assert key('8.0.0') == (8, 0, 0) and key('V8.10.2') == (8, 10, 2)
    assert newer('8.0.0', '7.75') and newer('8.0.0', '7.95') and not newer('7.75', '8.0.0')
    assert newer('8.10.0', '8.9.0') and newer('8.0.1', '8.0.0') and newer('9.0.0', '8.99.99')
    assert not newer('8.0.0', '8.0.0') and not newer('8.0.0', '8.0.1')


def test_the_newest_release_for_this_computer_is_chosen():
    listing = json.dumps([a_release('7.4'), a_release('7.6', draft=True), a_release('7.5'), a_release('7.3'),
                          {'tag_name': 'nightly', 'assets': []}, 'not a release'])
    found = releases.newest(listing, '7.35', 'windows')
    assert found.version == '7.5' and found.tag == 'V7.5' and found.file == 'Audio-Multitool-7.5-windows.zip'
    assert found.sha256 == sha(APP_ZIP) and found.url.startswith(releases.DOWNLOADS) and '- What changed' in found.notes
    assert releases.newest(listing, '7.5', 'windows') is None             # nothing newer than this one
    assert releases.newest(listing, '7.35', None) is None                 # no ready-made app for this computer


def test_a_stable_release_is_found_like_a_pre_release():
    """From v.8.8.1 releases are stable (no longer marked pre-release); copies that update from 8.8.0 must see them."""
    for system_name in ('windows', 'mac'):
        stable = a_release('8.8.1', system_name)
        stable['prerelease'] = False
        listing = json.dumps([stable, a_release('8.8.0', system_name)])
        assert releases.newest(listing, '8.8.0', system_name).version == '8.8.1'


def test_releases_without_this_computers_download_or_its_checksum_are_skipped():
    listing = json.dumps([a_release('7.7', asset=False), a_release('7.6', digest=False), a_release('7.5', 'mac'),
                          a_release('7.4')])
    assert releases.newest(listing, '7.35', 'windows').version == '7.4'
    assert releases.newest(listing, '7.35', 'mac').version == '7.5'
    with pytest.raises(ValueError):
        releases.parse('{"message": "API rate limit exceeded"}', 'windows')


def test_the_quiet_check_runs_at_most_once_a_day():
    now = 1_800_000_000.0
    assert releases.due(None, now) and releases.due(0, now) and releases.due(True, now)
    assert not releases.due(now - 3600, now) and not releases.due(now - 86000, now)
    assert releases.due(now - 86400, now)
    assert releases.due(now + 86400 * 30, now)                  # the clock was turned back: check again


# ---------- getting a new version ready ----------

@pytest.fixture
def installed(tmp_path, monkeypatch):
    """A pretend packaged copy in the test's folder (a Windows-style app folder on every system)."""
    folder = tmp_path / 'apps' / prepare.NAME
    folder.mkdir(parents=True)
    (folder / f'{prepare.NAME}.exe').write_bytes(b'the old program')
    copy = prepare.Copy(folder, folder / f'{prepare.NAME}.exe')
    monkeypatch.setattr(where, 'this_copy', lambda: copy)
    monkeypatch.setattr(releases, 'this_system', lambda: 'windows')
    return copy


@pytest.fixture
def no_start_check(monkeypatch):
    started = []

    def fake(command, expected, work, own_folder, cancel):
        started.append((Path(command[0]), expected))
        return {'version': expected, 'imported': ['app'], 'seconds': 0.1}
    monkeypatch.setattr(prepare, 'start_check', fake)
    return started


def release_of(version=NEWER, **changes):
    return releases.parse(json.dumps([a_release(version, **changes)]), 'windows')[0]


def test_prepare_downloads_checks_unpacks_and_tests_next_to_the_app(installed, no_start_check):
    release = release_of()
    lines = []
    ready = prepare.prepare(release, installed, web=FakeSource([], {release.url: APP_ZIP}), cancel=CancelToken(),
                            log=lines.append)
    assert ready.work.parent == installed.folder.parent and ready.work.name.startswith(prepare.WORK_PREFIX)
    assert (ready.new / f'{prepare.NAME}.exe').read_bytes() == b'the new program'
    assert no_start_check == [(ready.new / f'{prepare.NAME}.exe', NEWER)]
    assert not (ready.work / 'download.zip').exists()
    assert (installed.folder / f'{prepare.NAME}.exe').read_bytes() == b'the old program'       # untouched
    assert any('checksum matches' in line for line in lines)


def test_a_wrong_checksum_is_refused_and_nothing_is_left(installed, no_start_check):
    release = dataclasses.replace(release_of(), sha256=sha(b'something else'))
    with pytest.raises(prepare.UpdateFailed) as failure:
        prepare.prepare(release, installed, web=FakeSource([], {release.url: APP_ZIP}), cancel=CancelToken())
    assert 'does not match the checksum' in str(failure.value)
    assert leftovers(installed.folder.parent) == [] and no_start_check == []


def test_a_release_without_a_checksum_is_refused(installed, no_start_check):
    release = dataclasses.replace(release_of(), sha256='')
    with pytest.raises(prepare.UpdateFailed, match='no checksum'):
        prepare.prepare(release, installed, web=FakeSource([], {release.url: APP_ZIP}), cancel=CancelToken())
    assert leftovers(installed.folder.parent) == []


def test_cancel_leaves_nothing_behind(installed, no_start_check):
    release, token = release_of(), CancelToken()
    big = a_zip({'Audio Multitool/Audio Multitool.exe': os.urandom(50_000)})
    release = dataclasses.replace(release, sha256=sha(big))
    web = FakeSource([], {release.url: big}, on_piece=token.cancel)
    with pytest.raises(Cancelled):
        prepare.prepare(release, installed, web=web, cancel=token)
    assert leftovers(installed.folder.parent) == []


def test_a_zip_without_the_app_or_with_names_outside_its_folder_is_refused(installed, no_start_check, tmp_path):
    for members, problem in (({'Audio Multitool/readme.txt': b'x'}, 'is not in it'),
                             ({'Audio Multitool/../evil.txt': b'x'}, 'outside its folder'),
                             ({'Other/Audio Multitool.exe': b'x'}, 'outside its folder'),
                             ({'/Audio Multitool/x': b'x'}, 'outside its folder')):
        data = a_zip(members)
        release = release_of(data=data)
        with pytest.raises(prepare.UpdateFailed, match=problem):
            prepare.prepare(release, installed, web=FakeSource([], {release.url: data}), cancel=CancelToken())
    assert leftovers(installed.folder.parent) == [] and not (tmp_path / 'apps' / 'evil.txt').exists()


def test_only_the_apps_own_github_page_is_downloaded_from():
    with pytest.raises(prepare.UpdateFailed, match='not on the app'):
        prepare.GitHub().save('https://example.test/Audio-Multitool-9-windows.zip', Path('unused'), None, None)


class ShakyWeb:
    """Fails the first ``failures`` tries the way the internet does, then works (V7.7 retries)."""

    def __init__(self, failures, error):
        self.failures, self.error, self.tries = failures, error, 0

    def _try(self, result):
        self.tries += 1
        if self.tries <= self.failures:
            raise self.error()
        return result

    def text(self, url, cancel=None):
        return self._try('[]')

    def save(self, url, path, progress, cancel):
        path.write_bytes(b'part')                      # a failed try leaves a piece behind; the next one starts clean
        return self._try('abc')


def _unreachable(raw):
    from app.setup import install
    import urllib.error
    def make():
        try:
            raise urllib.error.URLError(raw)
        except urllib.error.URLError as error:
            return install._unreachable('https://github.com/x', error)
    return make


def shaky_github(web):
    lines = []
    github = prepare.GitHub(lines.append, waits=(0, 0))
    github.web = web
    return github, lines


def test_a_dropped_connection_is_tried_again_and_logged(tmp_path):
    timed_out = TimeoutError('[WinError 10060] A connection attempt failed')
    github, lines = shaky_github(ShakyWeb(2, _unreachable(timed_out)))
    url = releases.DOWNLOADS + 'V9/Audio-Multitool-9-windows.zip'
    assert github.save(url, tmp_path / 'download.zip', None, CancelToken()) == 'abc'
    assert github.web.tries == 3 and len(lines) == 2 and 'WinError 10060' in lines[0]
    github, lines = shaky_github(ShakyWeb(5, _unreachable(timed_out)))
    with pytest.raises(Exception) as caught:
        github.listing()
    assert github.web.tries == 3 and 'gave up after 3 tries' in lines[-1]
    message = str(caught.value)
    assert message == 'Could not reach github.com (the connection timed out). Check the internet connection and try again.'


def test_a_missing_file_is_not_tried_again():
    from app.setup import install
    import urllib.error

    def not_found():
        error = urllib.error.HTTPError('https://github.com/x', 404, 'Not Found', {}, None)
        try:
            raise install._refused('https://github.com/x', error) from error
        except install.SetupFailed as failed:
            return failed
    github, lines = shaky_github(ShakyWeb(5, not_found))
    with pytest.raises(Exception):
        github.listing()
    assert github.web.tries == 1 and lines == []


def test_connection_problems_are_said_plainly():
    import socket
    from app.setup import install, texts as setup_texts
    assert install.plain_reason(TimeoutError()) == setup_texts.REASON_TIMED_OUT
    assert install.plain_reason(socket.gaierror(11001, 'getaddrinfo failed')) == setup_texts.REASON_NO_NAME
    assert install.plain_reason(ConnectionResetError()) == setup_texts.REASON_DROPPED
    assert install.plain_reason(ConnectionRefusedError()) == setup_texts.REASON_REFUSED
    assert install.plain_reason('something else') == setup_texts.REASON_NO_ANSWER


FAKE_CHECKED_APP = '''
import json, os, sys, time
if sys.argv[1] == 'crash':
    sys.exit(3)
assert os.environ['PYINSTALLER_RESET_ENVIRONMENT'] == '1' and '_PYI_SOMETHING' not in os.environ
with open(os.environ['AUDIO_MULTITOOL_CHECK'], 'w') as out:
    json.dump({'shown_at': time.time(), 'version': sys.argv[1], 'imported': ['app', 'core'], 'failed': {},
               'tool_errors': 0}, out)
'''


def test_the_new_copys_start_check_must_report_the_expected_version(tmp_path, monkeypatch):
    monkeypatch.setenv('_PYI_SOMETHING', 'set by the old copy')
    script = tmp_path / 'fake_app.py'
    script.write_bytes(FAKE_CHECKED_APP.encode())
    report = prepare.start_check([sys.executable, script, '7.45'], '7.45', tmp_path / 'one', None, CancelToken())
    assert report['version'] == '7.45'
    with pytest.raises(prepare.UpdateFailed, match='says it is version 7.4, not 7.45'):
        prepare.start_check([sys.executable, script, '7.4'], '7.45', tmp_path / 'two', None, CancelToken())
    with pytest.raises(prepare.UpdateFailed, match='closed without reporting'):
        prepare.start_check([sys.executable, script, 'crash'], '7.45', tmp_path / 'three', None, CancelToken())


def test_a_new_copy_gets_none_of_the_old_copys_own_settings(monkeypatch, tmp_path):
    own = tmp_path / 'Audio Multitool'
    monkeypatch.setenv('_PYI_APPLICATION_HOME_DIR', str(own))
    monkeypatch.setenv('QT_PLUGIN_PATH', str(own / '_internal' / 'PySide6' / 'plugins'))
    monkeypatch.setenv('PATH', os.pathsep.join([str(own / '_internal'), str(tmp_path / 'elsewhere')]))
    monkeypatch.setenv(prepare.SOURCE_ENV, str(tmp_path))
    env = prepare.child_env(own)
    assert '_PYI_APPLICATION_HOME_DIR' not in env and 'QT_PLUGIN_PATH' not in env and prepare.SOURCE_ENV not in env
    assert env['PATH'] == str(tmp_path / 'elsewhere') and env['PYINSTALLER_RESET_ENVIRONMENT'] == '1'


def test_an_app_folder_that_cannot_be_replaced_is_reported(installed, monkeypatch):
    assert prepare.cannot_write(installed) is None
    assert leftovers(installed.folder.parent) == []

    def refuse(**_):
        raise PermissionError(13, 'Access is denied')
    monkeypatch.setattr(prepare.tempfile, 'mkdtemp', refuse)
    problem = prepare.cannot_write(installed)
    assert str(installed.folder) in problem and 'Access is denied' in problem
    monkeypatch.setattr(system, 'IS_MAC', True)
    moved = prepare.Copy(Path('/private/var/folders/x/AppTranslocation/ABC/d/Audio Multitool.app'), Path('x'))
    assert prepare.cannot_write(moved) == texts.TRANSLOCATED


def test_leftovers_next_to_the_app_are_swept_but_never_a_running_update(installed, monkeypatch):
    parent = installed.folder.parent
    old, young, kept = (parent / f'{prepare.WORK_PREFIX}{name}' for name in ('old', 'young', 'kept'))
    for folder in (old, young, kept):
        (folder / 'new').mkdir(parents=True)
    long_ago = time.time() - 3600
    for folder in (old, kept):
        os.utime(folder, (long_ago, long_ago))
    assert prepare.sweep(installed, keep=kept, busy=lambda: True) == []
    assert prepare.sweep(installed, keep=kept) == [old]
    assert leftovers(parent) == sorted([young.name, kept.name]) and installed.folder.is_dir()


def made_ready(installed) -> prepare.Prepared:
    release = release_of()
    return prepare.prepare(release, installed, web=FakeSource([], {release.url: APP_ZIP}), cancel=CancelToken())


def test_an_update_made_ready_earlier_is_found_again(installed, no_start_check):
    ready, lines = made_ready(installed), []
    assert prepare.find_ready(release_of(), installed, log=lines.append) == ready
    assert any('already downloaded and tested' in line for line in lines)
    assert prepare.find_ready(release_of(), installed, busy=lambda: True) is None      # a finishing step is at work


@pytest.mark.parametrize('change', ['contents', 'missing', 'extra', 'other version', 'other download', 'other app',
                                    'no note', 'broken note', 'old', 'failed', 'started'])
def test_a_prepared_update_that_is_not_exactly_the_tested_one_is_never_used(installed, no_start_check, change):
    ready, release, copy = made_ready(installed), release_of(), installed
    part = ready.new / '_internal' / 'base_library.zip'
    if change == 'contents':
        part.write_bytes(b'pants')                      # the same size
    elif change == 'missing':
        part.unlink()
    elif change == 'extra':
        (ready.new / 'extra.dll').write_bytes(b'')
    elif change == 'other version':
        release = release_of('99.6')
    elif change == 'other download':
        release = dataclasses.replace(release, sha256=sha(b'published again'))
    elif change == 'other app':
        copy = prepare.Copy(installed.folder.parent / 'Second copy', installed.program)
    elif change == 'no note':
        (ready.work / prepare.READY_FILE).unlink()
    elif change == 'broken note':
        (ready.work / prepare.READY_FILE).write_bytes(b'[1')
    else:                                               # what a finishing step that moved folders leaves
        (ready.work / change).mkdir()
    assert prepare.find_ready(release, copy) is None


@pytest.mark.parametrize('name', ['another', 'the same'])
def test_a_ready_folder_somebody_else_put_there_is_never_used(installed, no_start_check, name):
    """Where another account of the computer may make folders beside the app, it could put a copy of a ready update there, note and all,
    and change it later. Only the folder this app made itself counts."""
    ready = made_ready(installed)
    planted = ready.work.with_name(prepare.WORK_PREFIX + 'planted')
    shutil.copytree(ready.work, planted)
    ready.work.rename(ready.work.with_name('put away'))
    if name == 'the same':
        planted.rename(ready.work)
    assert prepare.find_ready(release_of(), installed) is None


def test_a_note_that_cannot_be_written_does_not_stop_the_update(installed, no_start_check, monkeypatch):
    def refuse(folder, cancel=None):
        raise PermissionError(13, 'Access is denied')
    monkeypatch.setattr(prepare, 'fingerprint', refuse)
    ready = made_ready(installed)
    assert ready.new.is_dir() and not (ready.work / prepare.READY_FILE).exists()


@pytest.mark.skipif(not system.IS_MAC, reason='ditto is the Mac\'s')
def test_the_mac_zip_is_unpacked_with_its_links(tmp_path):
    app = tmp_path / 'made' / f'{prepare.NAME}.app'
    (app / 'Contents' / 'MacOS').mkdir(parents=True)
    (app / 'Contents' / 'MacOS' / prepare.NAME).write_bytes(b'program')
    (app / 'Contents' / 'Frameworks').symlink_to('MacOS')
    archive = tmp_path / 'app.zip'
    subprocess.run(['ditto', '-c', '-k', '--keepParent', app, archive], check=True)
    unpacked = prepare.unpack_mac(archive, tmp_path / 'new', CancelToken())
    assert prepare.program_in(unpacked).read_bytes() == b'program'
    assert (unpacked / 'Contents' / 'Frameworks').is_symlink()


# ---------- the finishing step (the helper script really runs) ----------

FAKE_APP = '''
import sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
version = (here / 'version.txt').read_text()
with open(sys.argv[1], 'a') as log:
    log.write(f'started {version}\\n')
if (here / 'crash').exists():
    sys.exit(3)
sys.path.insert(0, sys.argv[2])
from app.update import swap
swap.confirm_started(version)          # what the real app does a moment after its window is up
time.sleep(1)
'''


def fake_copy(folder: Path, version: str, crash: bool = False) -> Path:
    folder.mkdir(parents=True)
    (folder / 'version.txt').write_bytes(version.encode())
    (folder / 'fake_app.py').write_bytes(FAKE_APP.encode())
    if crash:
        (folder / 'crash').write_bytes(b'')
    return folder


def run_helper(tmp_path, *, crash=False, old_lives_s=1.0, close_s=30, hold=None):
    """A fake app folder (version 1.0) and a prepared new copy (2.0) next to it, an "old app" process that ends
    after ``old_lives_s``, then the real helper. Returns (install folder, work folder, its result, the app log)."""
    apps = tmp_path / 'apps'
    install = fake_copy(apps / prepare.NAME, '1.0')
    work = apps / f'{prepare.WORK_PREFIX}test'
    new = fake_copy(work / 'new' / prepare.NAME, '2.0', crash)
    log = tmp_path / 'started.txt'
    old = subprocess.Popen([sys.executable, '-c', f'import time; time.sleep({old_lives_s})'],
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    plan = swap.Plan(pid=old.pid, install=install, new=new, work=work, old_version='1.0', new_version='2.0',
                     start=(PYTHON, str(install / 'fake_app.py'), str(log), str(ROOT)))
    held = open(hold(install), 'rb') if hold else None
    try:
        helper = swap.start_helper(plan, dict(os.environ), close_s=close_s, move_s=3, start_s=30)
        # Waiting for it also reaps it as it ends, so the helper on a Mac sees that it ended.
        threading.Thread(target=old.wait, daemon=True).start()
        helper.wait(timeout=180)
    finally:
        if held:
            held.close()
        if old.poll() is None:
            old.kill()
    result = swap.take_result()
    # Let the started stand-in finish, so its folder can be cleaned up. On a busy computer it starts after the helper has ended.
    starts = {'not-closed': 0, 'did-not-start': 2}.get(result.code if result else '', 1)
    deadline = time.time() + 15
    while time.time() < deadline and (log.read_text().count('\n') if log.exists() else 0) < starts:
        time.sleep(0.1)
    time.sleep(1.3)
    return install, work, result, (log.read_text().split('\n')[:-1] if log.exists() else [])


def test_the_helper_swaps_in_the_new_copy_and_deletes_the_old_one(tmp_path):
    install, work, result, started = run_helper(tmp_path)
    assert result is not None and result.code == 'ok', result
    assert (result.old_version, result.new_version) == ('1.0', '2.0') and result.message == texts.RESULTS['ok']
    assert (install / 'version.txt').read_text() == '2.0'
    assert not work.exists()                                    # the old copy went with the temporary folder
    assert started == ['started 2.0']
    assert not (swap.state_folder() / swap.RUNNING).exists() and swap.take_result() is None


def test_the_helper_puts_the_old_copy_back_when_the_new_one_does_not_start(tmp_path):
    install, work, result, started = run_helper(tmp_path, crash=True)
    assert result.code == 'did-not-start', result
    assert result.message == texts.RESULTS['did-not-start'].format(old='1.0')
    assert (install / 'version.txt').read_text() == '1.0'
    assert started == ['started 2.0', 'started 1.0']            # the old version is started again
    assert any('closed at once' in line for line in result.log)


@pytest.mark.parametrize('crash', [False, True])
@pytest.mark.parametrize('name', ["it's $HOME `x` $(exit) & %TEMP% \u00e9 \u65e5\u672c", 'O\u2019Brien\u2019s \u2018apps\u2019 \u201ax\u201b', 'apps [new] (1)'],
                         ids=['signs', 'curly quotes', 'brackets'])
def test_the_helper_works_in_a_folder_with_any_name(tmp_path, name, crash):
    """PowerShell takes curly quotes for plain ones, and brackets in a folder's name for a pattern."""
    (tmp_path / name).mkdir()
    install, _, result, started = run_helper(tmp_path / name, crash=crash)
    assert result.code == ('did-not-start' if crash else 'ok'), result
    assert (install / 'version.txt').read_text() == ('1.0' if crash else '2.0')
    assert started == (['started 2.0', 'started 1.0'] if crash else ['started 2.0'])


def test_the_helper_changes_nothing_when_the_app_does_not_close(tmp_path):
    install, work, result, started = run_helper(tmp_path, old_lives_s=30, close_s=2)
    assert result.code == 'not-closed'
    assert (install / 'version.txt').read_text() == '1.0' and (work / 'new' / prepare.NAME).is_dir()
    assert started == []


@pytest.mark.skipif(not system.IS_WINDOWS, reason='only Windows refuses to rename a folder with an open file')
def test_the_helper_changes_nothing_when_the_folder_is_in_use(tmp_path):
    install, work, result, started = run_helper(tmp_path, hold=lambda folder: folder / 'version.txt')
    assert result.code == 'in-use'
    assert (install / 'version.txt').read_text() == '1.0' and (work / 'new' / prepare.NAME).is_dir()
    assert started == ['started 1.0']                           # the old version is started again


def test_what_an_earlier_try_left_does_not_answer_for_the_next_one(tmp_path, monkeypatch):
    work = tmp_path / 'work'
    work.mkdir()
    plan = swap.Plan(pid=1, install=tmp_path / 'app', new=work / 'new', work=work, old_version='1', new_version='2',
                     start=('app',))
    (work / 'helper-started').write_bytes(b'1')
    plan.marker.write_bytes(b'2')

    class Refused:
        returncode = 1

        def poll(self):
            return 1
    monkeypatch.setattr(swap, 'launch', lambda plan, env=None: Refused())
    with pytest.raises(prepare.UpdateFailed):           # before: "it runs", and the app closed for nothing
        swap.start_helper(plan)
    assert not plan.marker.exists()


def test_a_new_copy_confirms_only_its_own_update(tmp_path):
    marker = tmp_path / 'started'
    (swap.state_folder() / swap.RUNNING).write_bytes(json.dumps({'from': '1.0', 'to': '2.0',
                                                                 'marker': str(marker)}).encode())
    assert swap.confirm_started('1.0') is None and not marker.exists()
    assert swap.confirm_started('2.0')['from'] == '1.0' and marker.read_text() == '2.0'


# ---------- Settings → Updates, the bottom bar, the restart ----------

def make_page(isolated_settings, lines=None):
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    return SettingsPage(Context(isolated_settings, JobManager(), Bus(), (lines if lines is not None else []).append,
                                current_guard))


@pytest.fixture
def github(monkeypatch):
    """The release list the app sees: one newer release for this computer."""
    release = a_release(NEWER)
    source = FakeSource([release, a_release(OLDER)], {release['assets'][0]['browser_download_url']: APP_ZIP})
    monkeypatch.setattr(prepare, 'source', lambda log=None: source)
    return source


def checked(qtbot, updates):
    qtbot.waitUntil(lambda: updates.state != runner.CHECKING, timeout=10000)


@pytest.mark.gui
def test_the_source_version_only_says_it_is_updated_with_git(qtbot, isolated_settings):
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    box = page.updates_box
    assert not page.updates.supported and box.status.text() == texts.SOURCE_COPY
    for control in (box.check_button, box.update_button, box.restart_button, box.releases_button):
        assert control.isHidden()
    assert box.notes is None
    page.updates.quiet_check()                  # does nothing at all
    assert isolated_settings.get(runner.CHECKED_KEY) == 0


@pytest.mark.gui
def test_check_for_updates_shows_the_new_version_its_notes_and_update(qtbot, isolated_settings, installed, github):
    isolated_settings.set(runner.THEN_KEY, releases.TELL)       # (the usual choice would go on by itself)
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    box, updates = page.updates_box, page.updates
    assert box.status.text() == '' and not box.check_button.isHidden() and box.update_button.isHidden()
    box.check_button.click()
    checked(qtbot, updates)
    assert box.status.text() == texts.STATUS_AVAILABLE.format(version=NEWER)
    assert not box.update_button.isHidden() and not box.notes.isHidden()
    assert 'What changed' in box.notes.toPlainText()
    assert box.update_button.accessibleName() == texts.UPDATE_NAME.format(version=NEWER)
    assert updates.note == texts.NOTE_AVAILABLE.format(version=NEWER)
    assert isolated_settings.get(runner.FOUND_KEY)['version'] == NEWER


@pytest.mark.gui
def test_nothing_newer_says_so(qtbot, isolated_settings, installed, monkeypatch):
    source = FakeSource([a_release(OLDER)])
    monkeypatch.setattr(prepare, 'source', lambda log=None: source)
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    page.updates_box.check_button.click()
    checked(qtbot, page.updates)
    assert page.updates_box.status.text().startswith('This is the newest version')
    assert page.updates_box.update_button.isHidden() and page.updates.note == ''


@pytest.mark.gui
def test_the_quiet_check_asks_github_once_a_day_and_never_shows_its_problems(qtbot, isolated_settings, installed,
                                                                             monkeypatch):
    isolated_settings.set(runner.THEN_KEY, releases.TELL)
    source = FakeSource([], fail='Could not reach api.github.com (no connection).')
    monkeypatch.setattr(prepare, 'source', lambda log=None: source)
    lines = []
    page = make_page(isolated_settings, lines)
    qtbot.addWidget(page)
    updates = page.updates
    updates.quiet_check()
    qtbot.waitUntil(lambda: any('could not check' in line for line in lines), timeout=10000)
    assert source.asked == 1 and updates.state != runner.FAILED and page.updates_box.status.text() == ''
    assert isolated_settings.get(runner.CHECKED_KEY) == 0          # not reached: the next start tries again
    source.fail, source.text = None, json.dumps([a_release(OLDER)])
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.CURRENT, timeout=10000)
    assert source.asked == 2 and time.time() - isolated_settings.get(runner.CHECKED_KEY) < 60
    assert updates.note == '' and page.updates_box.status.text().startswith('This is the newest version')
    source.text = json.dumps([a_release(NEWER)])
    updates.quiet_check()                       # the same day: GitHub is not asked again
    time.sleep(0.3)
    assert source.asked == 2
    isolated_settings.set(runner.CHECKED_KEY, time.time() - 25 * 3600)
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.AVAILABLE, timeout=10000)
    assert source.asked == 3 and updates.note == texts.NOTE_AVAILABLE.format(version=NEWER)


@pytest.mark.gui
def test_an_app_that_stays_open_checks_again_after_a_day(qtbot, isolated_settings, installed, github, monkeypatch):
    isolated_settings.set(runner.THEN_KEY, releases.TELL)
    monkeypatch.setattr(runner, 'QUIET_CHECK_MS', 0)
    monkeypatch.setattr(runner, 'AGAIN_MS', 30)
    isolated_settings.set(runner.CHECKED_KEY, time.time())
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    page.updates.startup()
    qtbot.wait(300)
    assert github.asked == 0                                                    # not before a day has passed
    isolated_settings.set(runner.CHECKED_KEY, time.time() - 25 * 3600)
    qtbot.waitUntil(lambda: page.updates.state == runner.AVAILABLE, timeout=10000)
    qtbot.wait(150)
    assert github.asked == 1


@pytest.mark.gui
def test_a_release_found_earlier_shows_without_asking_again(qtbot, isolated_settings, installed, github):
    isolated_settings.set(runner.FOUND_KEY, dataclasses.asdict(release_of(NEWER)))
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    assert page.updates.state == runner.AVAILABLE and github.asked == 0
    assert not page.updates_box.update_button.isHidden()
    isolated_settings.set(runner.FOUND_KEY, dataclasses.asdict(release_of(OLDER)))
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    assert page.updates.state == runner.IDLE and page.updates.note == ''


@pytest.mark.gui
def test_update_runs_as_a_job_and_cancel_brings_update_back(qtbot, isolated_settings, installed, github,
                                                            no_start_check):
    isolated_settings.set(runner.THEN_KEY, releases.TELL)
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    box, updates = page.updates_box, page.updates
    box.check_button.click()
    checked(qtbot, updates)
    github.on_piece = lambda: time.sleep(0.05)          # slow enough to press Cancel
    box.update_button.click()
    assert box.update_button.text() == texts.BUTTON_CANCEL and not box.bar.isHidden()
    assert not box.update_button.property('role')           # Cancel is not the main button
    assert not box.check_button.isEnabled()
    box.update_button.click()
    qtbot.waitUntil(lambda: updates.state != runner.RUNNING, timeout=10000)
    assert box.status.text() == texts.STATUS_CANCELLED and box.update_button.text() == texts.BUTTON_UPDATE
    assert box.update_button.property('role') == 'primary'
    assert leftovers(installed.folder.parent) == []
    github.on_piece = None
    box.update_button.click()
    qtbot.waitUntil(lambda: updates.state == runner.READY, timeout=10000)
    assert box.status.text() == texts.STATUS_READY.format(version=NEWER)
    assert not box.restart_button.isHidden() and box.update_button.isHidden() and box.bar.isHidden()
    assert updates.note == texts.NOTE_READY.format(version=NEWER)
    assert leftovers(installed.folder.parent) == [updates.prepared.work.name]


def test_how_often_it_looks():
    now = 1_800_000_000
    assert list(releases.EVERY) == list(texts.EVERY_CHOICES) and list(releases.THEN) == list(texts.THEN_CHOICES)
    assert not releases.due(now - 6 * 86400, now, releases.EVERY['week']) and releases.due(now - 7 * 86400, now, releases.EVERY['week'])
    assert not releases.due(now - 29 * 86400, now, releases.EVERY['month']) and releases.due(now - 30 * 86400, now, releases.EVERY['month'])


def new_page(qtbot, isolated_settings, lines=None, **saved):
    for key, value in saved.items():
        isolated_settings.set(key, value)
    page = make_page(isolated_settings, lines)
    qtbot.addWidget(page)
    return page


def settled(qtbot):
    qtbot.waitUntil(lambda: not [t for t in threading.enumerate() if t.name.startswith('update-')], timeout=10000)
    qtbot.wait(50)


@pytest.mark.gui
def test_every_start_checks_once_and_not_again_on_the_timer(qtbot, isolated_settings, installed, github):
    updates = new_page(qtbot, isolated_settings, update_every='start', update_then='tell', update_checked=time.time()).updates
    for _ in range(3):
        updates.quiet_check()
        settled(qtbot)
    assert github.asked == 1 and updates.state == runner.AVAILABLE
    updates = new_page(qtbot, isolated_settings).updates                # the next start
    updates.quiet_check()
    settled(qtbot)
    assert github.asked == 2


@pytest.mark.gui
def test_never_looks_by_itself_but_the_button_works(qtbot, isolated_settings, installed, github):
    page = new_page(qtbot, isolated_settings, update_every='never', update_then='tell')
    page.updates.quiet_check()
    settled(qtbot)
    assert github.asked == 0 and page.updates.state == runner.IDLE
    page.updates_box.check_button.click()
    checked(qtbot, page.updates)
    assert github.asked == 1 and page.updates.state == runner.AVAILABLE


@pytest.mark.gui
def test_wrong_saved_choices_are_the_usual_ones(qtbot, isolated_settings, installed):
    updates = new_page(qtbot, isolated_settings, update_every='hourly', update_then=7).updates
    assert (updates.every, updates.then) == ('day', 'ready')


@pytest.mark.gui
def test_the_two_settings_are_saved_and_can_be_searched(qtbot, isolated_settings, installed):
    page = new_page(qtbot, isolated_settings)
    every, then = (row.findChild(QComboBox) for row in page.update_rows)
    assert (every.currentData(), then.currentData()) == ('day', 'ready')
    every.setCurrentIndex(every.findData('month'))
    then.setCurrentIndex(then.findData('tell'))
    assert isolated_settings.get('update_every') == 'month' and isolated_settings.get('update_then') == 'tell'


@pytest.mark.gui
def test_get_it_ready_is_the_default_and_asks_without_a_window(qtbot, isolated_settings, installed, github, no_start_check):
    page = new_page(qtbot, isolated_settings)
    updates, asked = page.updates, []
    updates.ready.connect(lambda: asked.append('window'))
    updates.ready_quietly.connect(lambda: asked.append('quietly'))
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.READY, timeout=10000)
    assert asked == ['quietly'] and not updates.job.ask_before_close
    assert isolated_settings.get(runner.UNDER_WAY_KEY) == ''


@pytest.mark.gui
def test_check_for_updates_only_looks_also_with_get_it_ready(qtbot, isolated_settings, installed, github, no_start_check):
    page = new_page(qtbot, isolated_settings)
    updates = page.updates
    assert updates.then == releases.GET_READY
    updates.check_now()
    qtbot.waitUntil(lambda: updates.state == runner.AVAILABLE, timeout=5000)
    qtbot.wait(150)
    assert updates.state == runner.AVAILABLE and updates.job is None
    assert not page.updates_box.update_button.isHidden()


@pytest.mark.gui
def test_a_background_problem_is_logged_and_waits_for_the_next_check(qtbot, isolated_settings, installed, github, no_start_check,
                                                                     monkeypatch):
    tries, lines, real = [], [], prepare.prepare

    def broken(*args, **more):
        tries.append(True)
        raise prepare.UpdateFailed('the line dropped')
    monkeypatch.setattr(prepare, 'prepare', broken)
    page = new_page(qtbot, isolated_settings, lines)
    updates = page.updates
    updates.quiet_check()
    qtbot.waitUntil(lambda: bool(tries) and updates.state == runner.AVAILABLE, timeout=10000)
    for _ in range(3):
        updates.quiet_check()                   # not time yet
        settled(qtbot)
    assert len(tries) == 1 and any('the line dropped' in line and 'next check' in line for line in lines)
    assert page.updates_box.status.text() == texts.STATUS_AVAILABLE.format(version=NEWER) and not page.updates_box.update_button.isHidden()
    monkeypatch.setattr(prepare, 'prepare', real)
    isolated_settings.set(runner.CHECKED_KEY, time.time() - 25 * 3600)
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.READY, timeout=10000)


@pytest.mark.gui
def test_where_the_app_cannot_be_replaced_it_only_tells(qtbot, isolated_settings, installed, github, monkeypatch):
    monkeypatch.setattr(prepare, 'cannot_write', lambda copy: 'Access is denied.')
    page = new_page(qtbot, isolated_settings)
    page.updates.quiet_check()
    qtbot.waitUntil(lambda: page.updates.blocked, timeout=10000)
    assert page.updates.job is None and page.updates.state == runner.AVAILABLE and page.updates.message_role == 'ok'
    assert page.updates.note == texts.NOTE_AVAILABLE.format(version=NEWER) and not page.updates_box.releases_button.isHidden()


@pytest.mark.gui
def test_one_cut_off_by_closing_goes_on_at_the_next_start_even_with_never(qtbot, isolated_settings, installed, github, no_start_check):
    page = new_page(qtbot, isolated_settings)
    updates = page.updates
    github.on_piece = lambda: time.sleep(0.05)
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.RUNNING, timeout=10000)
    updates.ctx.jobs.stop(10)                   # the app closes
    assert isolated_settings.get(runner.UNDER_WAY_KEY) == NEWER
    github.on_piece = None
    updates = new_page(qtbot, isolated_settings, update_every='never').updates
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.READY, timeout=10000)
    assert github.asked == 1 and isolated_settings.get(runner.UNDER_WAY_KEY) == ''


@pytest.mark.gui
def test_a_cancelled_one_does_not_come_back_by_itself(qtbot, isolated_settings, installed, github, no_start_check):
    updates = new_page(qtbot, isolated_settings).updates
    github.on_piece = lambda: time.sleep(0.05)
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.RUNNING, timeout=10000)
    updates.cancel()
    qtbot.waitUntil(lambda: updates.state == runner.AVAILABLE, timeout=10000)
    updates.quiet_check()
    settled(qtbot)
    assert updates.state == runner.AVAILABLE and isolated_settings.get(runner.UNDER_WAY_KEY) == ''


@pytest.mark.gui
def test_choosing_get_it_ready_starts_with_the_one_already_found(qtbot, isolated_settings, installed, github, no_start_check):
    updates = new_page(qtbot, isolated_settings, update_then='tell').updates
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.state == runner.AVAILABLE, timeout=10000)
    settled(qtbot)
    assert updates.job is None
    isolated_settings.set('update_then', 'ready')
    qtbot.waitUntil(lambda: updates.state == runner.READY, timeout=10000)


@pytest.mark.gui
def test_the_bottom_bar_is_silent_about_a_background_problem(qtbot, isolated_settings, installed, github, no_start_check, window,
                                                             monkeypatch):
    def broken(*args, **more):
        raise prepare.UpdateFailed('the line dropped')
    monkeypatch.setattr(prepare, 'prepare', broken)
    updates = window.settings_page.updates
    updates.quiet_check()
    qtbot.waitUntil(lambda: updates.job is not None and not updates.job.active and updates.state == runner.AVAILABLE, timeout=10000)
    qtbot.wait(50)
    assert 'dropped' not in window.bottom_bar.text.text() and updates.job in window.jobs.jobs


@pytest.mark.gui
def test_the_strip_takes_no_focus_and_later_puts_it_away(qtbot, isolated_settings, installed, github, no_start_check, window, monkeypatch):
    updates = window.settings_page.updates
    window.setFocus()
    before = window.focusWidget()
    updates.quiet_check()
    qtbot.waitUntil(lambda: window.restart_strip is not None, timeout=10000)
    strip = window.restart_strip
    assert strip.isVisible() and window.update_question is None and window.focusWidget() is before
    assert NEWER in strip.words.text() and window.isVisible()
    strip.later_button.click()
    assert not strip.isVisible() and updates.state == runner.READY
    wanted = []
    monkeypatch.setattr(window, 'restart_for_update', lambda: wanted.append(True))
    updates.restart_wanted.disconnect()
    updates.restart_wanted.connect(window.restart_for_update)
    strip.ask()
    strip.restart_button.click()
    assert wanted == [True]


def next_start(qtbot, isolated_settings):
    """Settings as the next start builds it, after its first quiet check."""
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    page.updates.quiet_check()
    qtbot.waitUntil(lambda: not [t for t in threading.enumerate() if t.name.startswith('update-')], timeout=10000)
    qtbot.wait(50)
    return page


@pytest.mark.gui
def test_an_update_left_for_later_is_still_ready_at_the_next_start(qtbot, isolated_settings, installed, github,
                                                                  no_start_check):
    ready = made_ready(installed)
    long_ago = time.time() - 3600
    os.utime(ready.work, (long_ago, long_ago))                  # old enough to be swept as a leftover
    isolated_settings.set(runner.FOUND_KEY, dataclasses.asdict(release_of()))
    isolated_settings.set(runner.CHECKED_KEY, time.time())
    questions = []
    page = next_start(qtbot, isolated_settings)
    page.updates.ready.connect(lambda: questions.append(True))
    box, updates = page.updates_box, page.updates
    assert updates.state == runner.READY and updates.prepared == ready and ready.new.is_dir()
    assert not box.restart_button.isHidden() and box.update_button.isHidden()
    assert updates.note == texts.NOTE_READY.format(version=NEWER) and not questions and github.asked == 0
    box.check_button.click()                                    # still the newest: Restart now comes back
    qtbot.waitUntil(lambda: updates.state == runner.READY, timeout=10000)
    assert updates.prepared == ready and not box.restart_button.isHidden()


@pytest.mark.gui
def test_a_newer_version_replaces_the_one_that_was_ready(qtbot, isolated_settings, installed, monkeypatch,
                                                         no_start_check):
    isolated_settings.set(runner.THEN_KEY, releases.TELL)
    made_ready(installed)
    isolated_settings.set(runner.FOUND_KEY, dataclasses.asdict(release_of()))
    monkeypatch.setattr(prepare, 'source', lambda log=None: FakeSource([a_release('99.6')]))
    updates = next_start(qtbot, isolated_settings).updates      # a day has passed: it asks GitHub too
    qtbot.waitUntil(lambda: updates.state == runner.AVAILABLE, timeout=10000)
    assert updates.release.version == '99.6' and updates.prepared is None


@pytest.mark.gui
def test_why_the_last_try_did_not_finish_stays_readable_next_to_restart_now(qtbot, isolated_settings, installed,
                                                                            github, no_start_check):
    made_ready(installed)
    isolated_settings.set(runner.FOUND_KEY, dataclasses.asdict(release_of()))
    isolated_settings.set(runner.CHECKED_KEY, time.time())
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    (swap.state_folder() / swap.RESULT).write_bytes(f'in-use\n{__version__}\n{NEWER}\n\nC:/apps\n'.encode())
    page.updates.after_update()
    page.updates.quiet_check()
    qtbot.waitUntil(lambda: page.updates.state == runner.READY, timeout=10000)
    assert texts.RESULTS['in-use'] in page.updates_box.status.text() and not page.updates_box.restart_button.isHidden()


@pytest.mark.gui
def test_a_folder_that_cannot_be_replaced_offers_the_releases_page(qtbot, isolated_settings, installed, github,
                                                                   monkeypatch):
    isolated_settings.set(runner.THEN_KEY, releases.TELL)
    monkeypatch.setattr(prepare, 'cannot_write', lambda copy: texts.NOT_WRITABLE.format(folder=copy.folder,
                                                                                      reason='Access is denied'))
    page = make_page(isolated_settings)
    qtbot.addWidget(page)
    box, updates = page.updates_box, page.updates
    box.check_button.click()
    checked(qtbot, updates)
    box.update_button.click()
    qtbot.waitUntil(lambda: updates.state != runner.RUNNING, timeout=10000)
    assert 'cannot replace itself' in box.status.text() and box.status.property('role') == 'error'
    assert not box.releases_button.isHidden() and box.update_button.isHidden()


@pytest.fixture
def window(qtbot):
    from app.window import MainWindow
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window.jobs.active(), timeout=15000)
    return window


class FakeHelper:
    killed = False

    def kill(self):
        self.killed = True


def ready_window(qtbot, window):
    """With Just tell me and the Update button."""
    window.settings.set(runner.THEN_KEY, releases.TELL)
    updates = window.settings_page.updates
    updates.check_now()
    checked(qtbot, updates)
    assert window.bottom_bar.note.text() == texts.NOTE_AVAILABLE.format(version=NEWER)
    assert not window.bottom_bar.note.isHidden()
    updates.start_update()
    qtbot.waitUntil(lambda: window.update_question is not None, timeout=10000)
    return updates


@pytest.mark.gui
def test_the_bottom_bar_note_opens_settings_updates(qtbot, isolated_settings, installed, github, window):
    isolated_settings.set(runner.THEN_KEY, releases.TELL)
    updates = window.settings_page.updates
    updates.check_now()
    checked(qtbot, updates)
    window.bottom_bar.note.click()
    assert window.tabs.currentWidget() is window.settings_page


@pytest.mark.gui
def test_restart_now_starts_the_finishing_step_and_quits(qtbot, isolated_settings, installed, github, no_start_check,
                                                         window, monkeypatch):
    updates = ready_window(qtbot, window)
    question = window.update_question
    assert question.text().startswith(f'Version {NEWER} is ready')
    quit_calls, helper = [], FakeHelper()
    monkeypatch.setattr(updates, 'finish', lambda: helper)
    monkeypatch.setattr(window, '_quit_application', lambda: quit_calls.append(True))
    [restart] = [b for b in question.buttons() if b.text() == texts.BUTTON_RESTART]
    restart.click()
    assert quit_calls == [True] and not window.isVisible() and not helper.killed


@pytest.mark.gui
def test_later_keeps_restart_now_and_a_refused_close_stops_the_finishing_step(
        qtbot, isolated_settings, installed, github, no_start_check, window, monkeypatch):
    updates = ready_window(qtbot, window)
    [later] = [b for b in window.update_question.buttons() if b.text() == texts.BUTTON_LATER]
    later.click()
    assert updates.state == runner.READY and not window.settings_page.updates_box.restart_button.isHidden()
    helper = FakeHelper()
    (swap.state_folder() / swap.RUNNING).write_bytes(b'{}')
    monkeypatch.setattr(updates, 'finish', lambda: helper)
    monkeypatch.setattr('app.window.confirm', lambda *a, **k: False)       # "Cancel the running jobs?" → No
    job = window.jobs.submit('Busy', 'test', lambda job: [time.sleep(0.05) or job.token.check() for _ in range(100)])
    window.settings_page.updates_box.restart_button.click()
    assert window.isVisible() and helper.killed and not (swap.state_folder() / swap.RUNNING).exists()
    job.cancel()
    qtbot.waitUntil(lambda: not job.active, timeout=10000)


@pytest.mark.gui
def test_a_finishing_step_that_cannot_start_leaves_the_app_open(qtbot, isolated_settings, installed, github,
                                                               no_start_check, window, monkeypatch):
    updates = ready_window(qtbot, window)
    window.update_question.close()

    def refuse():
        raise prepare.UpdateFailed(texts.HELPER_FAILED.format(reason='Access is denied'))
    monkeypatch.setattr(updates, 'finish', refuse)
    assert window.restart_for_update() is False
    assert window.isVisible() and 'could not be started' in window.settings_page.updates_box.status.text()


@pytest.mark.gui
def test_after_an_update_the_new_version_confirms_and_says_so(qtbot, isolated_settings, installed, window, tmp_path):
    marker = tmp_path / 'started'
    (swap.state_folder() / swap.RUNNING).write_bytes(json.dumps({'from': '7.0', 'to': __version__,
                                                                 'marker': str(marker)}).encode())
    updates = window.settings_page.updates
    updates.after_update()
    assert marker.read_text() == __version__
    assert window.bottom_bar.note.text() == texts.NOTE_UPDATED.format(version=shown_version())
    assert window.settings_page.updates_box.status.text() == texts.STATUS_UPDATED.format(old='7.0', new=__version__)


@pytest.mark.gui
def test_an_update_that_did_not_finish_is_explained_at_the_next_start(qtbot, isolated_settings, installed, window):
    (swap.state_folder() / swap.RESULT).write_bytes(
        f'did-not-start\n{__version__}\n{NEWER}\n\nC:/apps\n10:00:00 version {NEWER} closed at once\n'.encode())
    updates = window.settings_page.updates
    updates.after_update()
    assert window.bottom_bar.note.text() == texts.NOTE_NOT_FINISHED.format(version=NEWER)
    status = window.settings_page.updates_box.status
    assert texts.RESULTS['did-not-start'].format(old=__version__) in status.text()
    assert status.property('role') == 'error'
    assert any('closed at once' in line for line in window.log_view.toPlainText().splitlines())
    assert not (swap.state_folder() / swap.RESULT).exists()


# ---------- the real release list (only with --online) ----------

@pytest.mark.online
def test_the_real_release_list_has_downloads_with_checksums():
    listing = prepare.GitHub().listing()
    for system_name in ('windows', 'mac'):
        usable = releases.parse(listing, system_name)
        assert any(r.version == '7.35' for r in usable), system_name
        assert all(len(r.sha256) == 64 and r.url.startswith(releases.DOWNLOADS) for r in usable)
        assert releases.newest(listing, '0.1', system_name) is not None
