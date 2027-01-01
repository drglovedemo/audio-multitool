"""Program setup (V7.3): the lookup order, the installer and the setup window.

Nothing here uses the internet unless ``--online`` is given: downloads come from a fake ``Web`` that serves bytes made
by the test, and the programs it "installs" go into the test's own settings folder (``conftest.isolated_settings``),
never into the real programs folder.
"""
from __future__ import annotations

import hashlib
import io
import os
import sys
import time
import urllib.error
import zipfile
from email.message import Message
from pathlib import Path

import pytest

from app import texts as app_texts
from app.setup import install, runner, sources, texts
from core import programs, proc, system
from core.errors import Cancelled, ToolMissing

LATEST = 'https://example.test/latest/tools.zip'
PINNED = 'https://example.test/v9/tools-9.zip'


def make_program(path: Path, text: str = 'program') -> Path:
    """A stand-in program file. The pages' own checks try to start it; core.proc refuses it on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())
    if not system.IS_WINDOWS:
        os.chmod(path, 0o755)
    return path


def own(name: str) -> Path:
    return programs.folder() / programs.file_name(name)


def a_zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as bundle:
        for name, data in members.items():
            bundle.writestr(name, data)
    return buffer.getvalue()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FakeWeb:
    """The internet for these tests: ``files`` {address: bytes}; ``redirects`` {latest address: exact address}."""

    def __init__(self, files: dict, redirects: dict | None = None, on_piece=None, down=()):
        self.files, self.redirects, self.on_piece, self.down = files, redirects or {}, on_piece, set(down)
        self.asked: list[tuple[str, str]] = []

    def _refuse(self, url):
        if url in self.down:                    # the site turns this computer away, as gyan.dev does GitHub's
            raise install.SetupFailed(texts.HTTP_ERROR.format(host='example.test', code=503), unreachable=True,
                                      reason=texts.REASON_HTTP.format(code=503))

    def pin(self, url, cancel=None):
        self.asked.append(('pin', url))
        self._refuse(url)
        return self.redirects.get(url, url)

    def text(self, url, cancel=None):
        self.asked.append(('text', url))
        self._refuse(url)
        if url not in self.files:
            raise install.SetupFailed(f'not found: {url}')
        return self.files[url].decode()

    def save(self, url, path, progress, cancel):
        self.asked.append(('save', url))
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


FFMPEG_ZIP = a_zip({'build-9/bin/ffmpeg-file': b'the ffmpeg program',
                    'build-9/bin/ffprobe-file': b'the ffprobe program',
                    'build-9/doc/ffmpeg.html': b'<html>'})
TEST_RECIPES = {
    'ffmpeg': sources.Recipe('ffmpeg', 'example.test', (
        sources.Download(LATEST, '.sha256', (('ffmpeg', 'ffmpeg-file'), ('ffprobe', 'ffprobe-file'))),)),
    'yt-dlp': sources.Recipe('yt-dlp', 'example.test', (
        sources.Download('https://example.test/latest/yt-dlp-file', 'SUMS', (('yt-dlp', ''),)),)),
    'deno': sources.Recipe('deno', 'example.test', (
        sources.Download('https://example.test/latest/deno.zip', '.sha256sum', (('deno', 'deno-file'),)),)),
}


@pytest.fixture
def recipes(monkeypatch):
    """Test recipes instead of the real publishers, and no real program is started."""
    started = []

    def runs(path, program, cancel=None):
        started.append((Path(path).parent, program))
        return f'{program} version test'
    monkeypatch.setattr(sources, '_recipes', lambda: TEST_RECIPES)
    monkeypatch.setattr(install, 'check_runs', runs)
    return started


@pytest.fixture
def empty_path(monkeypatch, tmp_path):
    """PATH holds only an empty folder of the test's own, so the computer's real programs are not found."""
    folder = tmp_path / 'on-path'
    folder.mkdir()
    monkeypatch.setenv('PATH', str(folder))
    return folder


def ffmpeg_web(**changes) -> FakeWeb:
    files = {PINNED: FFMPEG_ZIP, PINNED + '.sha256': sha(FFMPEG_ZIP).encode()}
    files.update(changes)
    return FakeWeb(files, {LATEST: PINNED})


def leftovers() -> list[str]:
    folder = programs.folder()
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


# ---------- where programs are found ----------

def test_the_programs_folder_is_next_to_the_test_settings_never_the_real_one(isolated_settings):
    assert programs.folder() == isolated_settings.path.parent / 'programs'
    assert programs.folder() != system.app_data_dir('Audio Multitool') / 'programs'


def test_lookup_order_is_settings_path_then_programs_folder_then_path(isolated_settings, empty_path, tmp_path):
    with pytest.raises(ToolMissing, match='Settings → Advanced'):
        proc.exe('ffmpeg')
    on_path = make_program(empty_path / programs.file_name('ffmpeg'))
    assert Path(proc.exe('ffmpeg')) == on_path
    in_folder = make_program(own('ffmpeg'))
    assert Path(proc.exe('ffmpeg')) == in_folder
    chosen = make_program(tmp_path / 'chosen' / programs.file_name('ffmpeg'))
    isolated_settings.set('tool_paths', {'ffmpeg': str(chosen), 'ffprobe': '', 'yt-dlp': ''})
    assert Path(proc.exe('ffmpeg')) == chosen
    # A path chosen in Settings that is gone is an error, not quietly replaced by another copy.
    isolated_settings.set('tool_paths', {'ffmpeg': str(tmp_path / 'gone.exe'), 'ffprobe': '', 'yt-dlp': ''})
    with pytest.raises(ToolMissing, match='does not exist'):
        proc.exe('ffmpeg')
    assert runner.broken_path('ffmpeg') == str(tmp_path / 'gone.exe')


def test_missing_lists_what_is_not_found_and_deno_is_looked_up_the_same_way(empty_path):
    assert programs.missing() == ['ffmpeg', 'ffprobe', 'yt-dlp', 'deno']
    make_program(own('deno'))
    make_program(own('ffprobe'))
    assert programs.missing() == ['ffmpeg', 'yt-dlp']
    assert programs.find('deno') == str(own('deno'))


@pytest.mark.skipif(system.IS_WINDOWS, reason='Mac: a file that is not marked as a program is not used')
def test_a_file_not_marked_as_a_program_is_not_used(empty_path):
    path = make_program(own('ffmpeg'))
    os.chmod(path, 0o644)
    assert programs.installed('ffmpeg') is None


def test_programs_the_app_starts_find_the_programs_folder_first(empty_path):
    assert proc._env()['PATH'] == str(empty_path)              # no programs folder yet: PATH unchanged
    programs.folder().mkdir(parents=True)
    assert proc._env()['PATH'].split(os.pathsep) == [str(programs.folder()), str(empty_path)]


def test_update_ytdlp_lets_a_spare_copy_update_itself(empty_path, monkeypatch):
    """v.8.10.0: never the copy in use (it was started itself before)."""
    from tools.downloader import logic
    copy = make_program(own('yt-dlp'))
    started = []

    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None, cwd=None):
        started.append(args)
        on_stdout('Latest version: 2030.01.01, Current version: 2030.01.01')
        on_stdout('yt-dlp is up to date (2030.01.01)')
        return 0
    monkeypatch.setattr(proc, 'stream', fake_stream)
    assert logic.update_ytdlp() == 'yt-dlp is up to date (2030.01.01)'
    (program, option), = started
    assert option == '-U' and Path(program).name == copy.name and Path(program).parent.parent == copy.parent
    assert copy.read_bytes() == b'program' and leftovers() == [copy.name]


# ---------- checksums ----------

@pytest.mark.parametrize('text, file, expected', [
    (f'{"a" * 64}  yt-dlp\n{"b" * 64}  yt-dlp.exe\n{"c" * 64}  yt-dlp_macos\n', 'yt-dlp.exe', 'b' * 64),
    (f'{"a" * 64} *bin/tool.zip\n', 'tool.zip', 'a' * 64),
    ('D' * 64 + '\n', 'ffmpeg-9.1-essentials_build.zip', 'd' * 64),                  # gyan.dev: just the checksum
    ('\r\nAlgorithm : SHA256\r\nHash      : ' + 'E' * 64 + '\r\nPath      : C:\\a\\deno\\deno-x.zip\r\n',
     'deno-x.zip', 'e' * 64),                                                         # Deno for Windows (PowerShell)
    (f'{"a" * 64}  one.zip\n{"b" * 64}  two.zip\n', 'three.zip', None),              # not listed: nothing to trust
    ('a' * 65 + '\n', 'x.zip', None),                                                 # not a SHA-256
])
def test_published_checksums_are_read_from_each_publishers_format(text, file, expected):
    assert install.published_sha256(text, file) == expected


# ---------- installing (fake downloads) ----------

def test_install_puts_checked_programs_in_place_and_leaves_nothing_else(recipes, empty_path):
    web, lines, reports = ffmpeg_web(), [], []
    placed = install.install('ffmpeg', web=web, log=lines.append, report=lambda p, m=None: reports.append((p, m)))
    assert placed == [own('ffmpeg'), own('ffprobe')]
    assert own('ffmpeg').read_bytes() == b'the ffmpeg program'
    assert own('ffprobe').read_bytes() == b'the ffprobe program'
    assert leftovers() == sorted([programs.file_name('ffmpeg'), programs.file_name('ffprobe')])
    # the exact version's checksum, then that same version's file
    assert web.asked == [('pin', LATEST), ('text', PINNED + '.sha256'), ('save', PINNED)]
    assert any(sha(FFMPEG_ZIP) in line for line in lines)
    assert [program for _, program in recipes] == ['ffmpeg', 'ffprobe']        # both started before moving in
    assert all(folder.parent.name.startswith(install.WORK_PREFIX) for folder, _ in recipes)   # tried there first
    assert reports[-1] == (98, texts.STATUS_PLACING) and any((p or 0) >= 89 for p, _ in reports)
    assert programs.missing(['ffmpeg', 'ffprobe']) == []


def test_only_the_missing_program_of_a_group_is_installed(recipes, empty_path):
    install.install('ffmpeg', only=['ffprobe'], web=ffmpeg_web())
    assert own('ffprobe').is_file() and not own('ffmpeg').exists()


def test_a_download_is_the_program_itself_when_no_zip_is_named(recipes, empty_path):
    data = b'the yt-dlp program'
    web = FakeWeb({'https://example.test/v3/yt-dlp-file': data,
                   'https://example.test/v3/SUMS': f'{"0" * 64}  other\n{sha(data)}  yt-dlp-file\n'.encode()},
                  {'https://example.test/latest/yt-dlp-file': 'https://example.test/v3/yt-dlp-file'})
    install.install('yt-dlp', web=web)
    assert own('yt-dlp').read_bytes() == data


def test_a_wrong_checksum_is_refused_and_leaves_nothing(recipes, empty_path):
    with pytest.raises(install.SetupFailed, match='does not match the checksum'):
        install.install('ffmpeg', web=ffmpeg_web(**{PINNED + '.sha256': ('0' * 64).encode()}))
    assert leftovers() == [] and recipes == []                  # nothing kept, nothing started


def test_no_published_checksum_means_no_install(recipes, empty_path):
    with pytest.raises(install.SetupFailed, match='did not publish a checksum'):
        install.install('ffmpeg', web=ffmpeg_web(**{PINNED + '.sha256': b'no checksum here'}))
    assert leftovers() == []


def test_cancel_during_the_download_leaves_nothing(recipes, empty_path):
    token = proc.CancelToken()
    web = ffmpeg_web()
    web.on_piece = token.cancel
    with pytest.raises(Cancelled):
        install.install('ffmpeg', web=web, cancel=token)
    assert leftovers() == []


def test_a_program_that_does_not_start_is_not_installed_nor_its_partner(recipes, empty_path, monkeypatch):
    def runs(path, program, cancel=None):
        if program == 'ffprobe':
            raise install.SetupFailed(texts.DOES_NOT_RUN.format(program=program, output='Bad CPU type'))
        return 'ok'
    monkeypatch.setattr(install, 'check_runs', runs)
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.install('ffmpeg', web=ffmpeg_web())
    assert leftovers() == []


def test_a_failure_while_moving_in_takes_back_what_was_moved(recipes, empty_path, monkeypatch):
    real_place, calls = install._place, []

    def place(source, target, program):
        calls.append(program)
        if len(calls) == 2:
            raise PermissionError(13, 'Access is denied', str(target))
        real_place(source, target, program)
    monkeypatch.setattr(install, '_place', place)
    with pytest.raises(PermissionError):
        install.install('ffmpeg', web=ffmpeg_web())
    assert calls == ['ffmpeg', 'ffprobe'] and leftovers() == []


def test_an_existing_program_is_never_overwritten(recipes, empty_path):
    mine = make_program(own('ffmpeg'), 'already here')
    web = ffmpeg_web()
    with pytest.raises(install.SetupFailed, match='already in the app'):
        install.install('ffmpeg', web=web)
    assert mine.read_bytes() == b'already here' and web.asked == []
    # also when it appears while the download runs: moving in refuses to replace it
    source = make_program(programs.folder() / 'new-copy')
    with pytest.raises(install.SetupFailed, match='already in the app'):
        install._place(source, mine, 'ffmpeg')
    assert mine.read_bytes() == b'already here'


@pytest.mark.parametrize('pinned, message', [('https://elsewhere.test/v9/tools.zip', 'leads to another site'),
                                             ('http://example.test/v9/tools.zip', 'not secure')])
def test_a_latest_address_that_leads_elsewhere_is_refused(recipes, empty_path, pinned, message):
    web = FakeWeb({pinned: FFMPEG_ZIP, pinned + '.sha256': sha(FFMPEG_ZIP).encode()}, {LATEST: pinned})
    with pytest.raises(install.SetupFailed, match=message):
        install.install('ffmpeg', web=web)
    assert ('save', pinned) not in web.asked and leftovers() == []


@pytest.mark.parametrize('archive, message', [
    (a_zip({'bin/ffmpeg-file': b'x'}), 'ffprobe-file is not in it'),
    (a_zip({'a/ffmpeg-file': b'x', 'b/ffmpeg-file': b'y', 'ffprobe-file': b'z'}), 'more than once'),
    (b'PK not really a zip', 'damaged'),
])
def test_an_unexpected_archive_is_refused(recipes, empty_path, archive, message):
    with pytest.raises(install.SetupFailed, match=message):
        install.install('ffmpeg', web=ffmpeg_web(**{PINNED: archive, PINNED + '.sha256': sha(archive).encode()}))
    assert leftovers() == []


def test_names_inside_the_zip_never_reach_the_disk(recipes, empty_path, tmp_path):
    archive = a_zip({'../../escaped/ffmpeg-file': b'ffmpeg', '../ffprobe-file': b'ffprobe'})
    install.install('ffmpeg', web=ffmpeg_web(**{PINNED: archive, PINNED + '.sha256': sha(archive).encode()}))
    assert own('ffmpeg').read_bytes() == b'ffmpeg' and not (tmp_path / 'escaped').exists()
    assert not list(tmp_path.rglob('escaped'))


# ---------- a program built as a folder (v.8.6.2: yt-dlp on Windows) ----------

FOLDER_ZIP_URL = 'https://example.test/v4/yt-dlp_win.zip'


def folder_web(archive: bytes, monkeypatch) -> FakeWeb:
    """The yt-dlp test recipe as a folder build, and its download."""
    member = programs.file_name('yt-dlp')
    recipe = sources.Recipe('yt-dlp', 'example.test', (
        sources.Download('https://example.test/latest/yt-dlp_win.zip', 'SUMS', (('yt-dlp', member),), whole=True),))
    monkeypatch.setattr(sources, '_recipes', lambda: dict(TEST_RECIPES, **{'yt-dlp': recipe}))
    return FakeWeb({FOLDER_ZIP_URL: archive, 'https://example.test/v4/SUMS': f'{sha(archive)}  yt-dlp_win.zip\n'.encode()},
                   {'https://example.test/latest/yt-dlp_win.zip': FOLDER_ZIP_URL})


def test_a_folder_build_is_installed_whole_and_found_before_an_old_single_file(recipes, empty_path, monkeypatch):
    # An install from before v.8.6.2 keeps working (Windows only: on a Mac the file and the folder share one name).
    old = make_program(own('yt-dlp'), 'old one-file copy') if system.IS_WINDOWS else None
    if old:
        assert programs.installed('yt-dlp') == old
    exe = programs.file_name('yt-dlp')
    archive = a_zip({exe: b'yt-dlp', '_internal/lib/x.pyd': b'lib', '_internal/base.zip': b'base'})
    placed = install.install('yt-dlp', web=folder_web(archive, monkeypatch))
    home = programs.home('yt-dlp')
    assert placed == [home] and (home / exe).read_bytes() == b'yt-dlp'
    assert (home / '_internal' / 'lib' / 'x.pyd').read_bytes() == b'lib'
    assert [program for _, program in recipes] == ['yt-dlp']     # its version was checked before moving in
    if not system.IS_WINDOWS:
        os.chmod(home / exe, 0o755)
    assert programs.installed('yt-dlp') == home / exe and Path(proc.exe('yt-dlp')) == home / exe
    assert leftovers() == sorted(['yt-dlp'] + ([old.name] if old else []))
    with pytest.raises(install.SetupFailed, match='already in the app'):        # never over an installed folder
        install.install('yt-dlp', web=folder_web(archive, monkeypatch))


@pytest.mark.parametrize('members, message', [
    ({'../escaped.exe': b'x', 'PROGRAM': b'y'}, 'damaged'),
    ({'/abs.exe': b'x', 'PROGRAM': b'y'}, 'damaged'),
    ({'_internal/C:/escaped.exe': b'x', 'PROGRAM': b'y'}, 'damaged'),      # a drive further on also leads out of the folder
    ({'sub/PROGRAM': b'y'}, 'is not in it'),
])
def test_a_folder_build_with_unsafe_or_missing_names_is_refused(recipes, empty_path, monkeypatch, tmp_path, members,
                                                                 message):
    exe = programs.file_name('yt-dlp')
    archive = a_zip({name.replace('PROGRAM', exe): data for name, data in members.items()})
    with pytest.raises(install.SetupFailed, match=message):
        install.install('yt-dlp', web=folder_web(archive, monkeypatch))
    assert leftovers() == [] and not list(tmp_path.rglob('escaped.exe'))


def test_the_real_windows_yt_dlp_is_the_folder_build():
    download, = sources.WINDOWS['yt-dlp'].downloads
    assert download.url.endswith('/yt-dlp_win.zip') and download.whole
    assert download.files == (('yt-dlp', 'yt-dlp.exe'),)
    assert not any(d.whole for recipe in sources.MAC_APPLE_SILICON.values() for d in recipe.downloads)


RELEASE_API = 'https://api.example.test/repos/someone/builds/releases/latest'
ASSET_URL = 'https://github.com/someone/builds/releases/download/9.1/tools-9.1-build.zip'


def with_mirror(monkeypatch, asset_url=ASSET_URL, digest=None):
    """The ffmpeg test recipe with a GitHub-release mirror, and that release's listing."""
    recipe = sources.Recipe('ffmpeg', 'example.test', TEST_RECIPES['ffmpeg'].downloads, mirror=(
        sources.Download(RELEASE_API, sources.GITHUB_DIGEST, (('ffmpeg', 'ffmpeg-file'), ('ffprobe', 'ffprobe-file')),
                         asset=r'tools-[0-9.]+-build\.zip'),), mirror_publisher='the mirror')
    monkeypatch.setattr(sources, '_recipes', lambda: dict(TEST_RECIPES, ffmpeg=recipe))
    listing = {'tag_name': '9.1', 'assets': [
        {'name': 'tools-9.1-build.7z', 'browser_download_url': ASSET_URL[:-4] + '.7z', 'digest': 'sha256:' + '1' * 64},
        {'name': 'tools-9.1-build.zip', 'browser_download_url': asset_url,
         'digest': digest if digest is not None else 'sha256:' + sha(FFMPEG_ZIP).upper()}]}
    import json
    return {RELEASE_API: json.dumps(listing).encode(), asset_url: FFMPEG_ZIP}


def test_when_the_first_site_refuses_the_same_build_comes_from_the_mirror(recipes, empty_path, monkeypatch):
    files = with_mirror(monkeypatch)
    web, lines = FakeWeb(files, down={LATEST}), []
    install.install('ffmpeg', web=web, log=lines.append)
    assert own('ffmpeg').read_bytes() == b'the ffmpeg program' and own('ffprobe').is_file()
    assert web.asked == [('pin', LATEST), ('text', RELEASE_API), ('save', ASSET_URL)]
    assert 'example.test could not be reached (error 503); downloading the same build from the mirror instead.' in lines
    assert not [p for p in programs.folder().iterdir() if p.name.startswith(install.WORK_PREFIX)]


def test_a_wrong_checksum_is_never_retried_from_the_mirror(recipes, empty_path, monkeypatch):
    files = with_mirror(monkeypatch)
    files.update({PINNED: FFMPEG_ZIP, PINNED + '.sha256': ('0' * 64).encode()})
    web = FakeWeb(files, {LATEST: PINNED})
    with pytest.raises(install.SetupFailed, match='does not match the checksum'):
        install.install('ffmpeg', web=web)
    assert ('text', RELEASE_API) not in web.asked and leftovers() == []


@pytest.mark.parametrize('asset_url, digest, message', [
    (ASSET_URL, '', 'did not publish a checksum'),                                  # GitHub lists no checksum
    (ASSET_URL, 'sha256:' + '0' * 64, 'does not match the checksum'),
    ('https://elsewhere.test/tools-9.1-build.zip', None, 'leads to another site'),
])
def test_the_mirror_is_checked_like_the_first_site(recipes, empty_path, monkeypatch, asset_url, digest, message):
    web = FakeWeb(with_mirror(monkeypatch, asset_url, digest), down={LATEST})
    with pytest.raises(install.SetupFailed, match=message):
        install.install('ffmpeg', web=web)
    assert leftovers() == []


def test_a_release_without_exactly_one_matching_file_is_refused(recipes, empty_path, monkeypatch):
    files = with_mirror(monkeypatch)
    files[RELEASE_API] = b'{"assets": []}'
    with pytest.raises(install.SetupFailed, match='no single release file'):
        install.install('ffmpeg', web=FakeWeb(files, down={LATEST}))
    files[RELEASE_API] = b'not json'
    with pytest.raises(install.SetupFailed, match='no single release file'):
        install.install('ffmpeg', web=FakeWeb(files, down={LATEST}))
    assert leftovers() == []


def test_old_leftovers_of_a_crash_are_swept_but_not_a_running_install(empty_path):
    programs.folder().mkdir(parents=True)
    old = programs.folder() / f'{install.WORK_PREFIX}old'
    fresh = programs.folder() / f'{install.WORK_PREFIX}fresh'
    for folder in (old, fresh):
        folder.mkdir()
        (folder / 'download-0').write_bytes(b'x')
    day_ago = time.time() - install.STALE_S - 60
    os.utime(old, (day_ago, day_ago))
    install._sweep(programs.folder())
    assert not old.exists() and fresh.exists()


def test_a_system_without_downloads_gets_how_to_install_by_hand(monkeypatch):
    monkeypatch.setattr(sources, '_recipes', lambda: {})
    with pytest.raises(install.SetupFailed, match='cannot install'):
        install.install('deno')
    assert sources.manual('deno') in (texts.MANUAL_OTHER, texts.MANUAL_MAC.format(package='deno'))


# ---------- the pieces that touch the outside world (with fakes) ----------

def test_the_version_check_starts_a_real_program_and_reads_its_answer(monkeypatch):
    monkeypatch.setitem(sources.VERSION_CHECK, 'python', ('--version', r'Python \d'))
    assert install.check_runs(Path(sys.executable), 'python').startswith('Python 3')
    monkeypatch.setitem(sources.VERSION_CHECK, 'python', ('--version', r'ffmpeg version'))
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.check_runs(Path(sys.executable), 'python')
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.check_runs(Path(sys.executable).with_name('no-such-program.exe'), 'python')


@pytest.mark.parametrize('verify, team, ok', [(0, 'KU3N25YGLU', True), (0, 'SOMEONEELS', False),
                                              (1, 'KU3N25YGLU', False)])
def test_the_mac_signature_must_be_valid_and_from_the_publishers_team(monkeypatch, tmp_path, verify, team, ok):
    import subprocess

    def fake_run(args, **kwargs):
        if '--verify' in args:
            return subprocess.CompletedProcess(args, verify, '', '' if not verify else 'invalid signature')
        return subprocess.CompletedProcess(args, 0, '', f'Executable=x\nAuthority=Developer ID Application\n'
                                                        f'TeamIdentifier={team}\n')
    monkeypatch.setattr(proc, 'run', fake_run)
    if ok:
        install._check_signature(tmp_path / 'ffmpeg', 'ffmpeg', sources.RIEDL_TEAM)
    else:
        with pytest.raises(install.SetupFailed, match='not signed by its publisher'):
            install._check_signature(tmp_path / 'ffmpeg', 'ffmpeg', sources.RIEDL_TEAM)


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, length: int | None = None):
        super().__init__(data)
        self.headers = Message()
        if length is not None:
            self.headers['Content-Length'] = str(length)


class FakeOpener:
    def __init__(self, answer):
        self.answer, self.opened = answer, []

    def open(self, request, timeout=None):
        self.opened.append(request.full_url)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_web_downloads_hash_as_they_go_and_check_the_length(tmp_path):
    web, data = install.Web(), b'x' * 700_000
    web._follow = FakeOpener(FakeResponse(data, len(data)))
    seen = []
    digest = web.save('https://example.test/file', tmp_path / 'one', lambda done, total: seen.append((done, total)),
                      proc.CancelToken())
    assert digest == sha(data) and (tmp_path / 'one').read_bytes() == data and seen[-1] == (len(data), len(data))
    web._follow = FakeOpener(FakeResponse(data, len(data) + 5))
    with pytest.raises(install.SetupFailed, match='stopped before the end'):
        web.save('https://example.test/file', tmp_path / 'two', lambda *a: None, proc.CancelToken())
    web._follow = FakeOpener(FakeResponse(b'', install.MAX_BYTES + 1))
    with pytest.raises(install.SetupFailed, match='much larger'):
        web.save('https://example.test/file', tmp_path / 'three', lambda *a: None, proc.CancelToken())
    token = proc.CancelToken()
    token.cancel()
    web._follow = FakeOpener(FakeResponse(data, len(data)))
    with pytest.raises(Cancelled):
        web.save('https://example.test/file', tmp_path / 'four', lambda *a: None, token)


def test_web_turns_network_trouble_into_plain_messages(tmp_path):
    import ssl
    web = install.Web()
    web._follow = FakeOpener(urllib.error.URLError(OSError('getaddrinfo failed')))
    with pytest.raises(install.SetupFailed, match='Could not reach example.test'):
        web.text('https://example.test/SUMS')
    web._follow = FakeOpener(urllib.error.URLError(ssl.SSLCertVerificationError('certificate verify failed')))
    with pytest.raises(install.SetupFailed, match='date and time'):
        web.save('https://example.test/file', tmp_path / 'x', lambda *a: None, proc.CancelToken())
    web._follow = FakeOpener(urllib.error.HTTPError('https://example.test/SUMS', 404, 'Not Found', Message(), None))
    with pytest.raises(install.SetupFailed, match=r'error \(404\)'):
        web.text('https://example.test/SUMS')


def test_web_pins_a_latest_address_to_where_it_leads():
    web = install.Web()
    headers = Message()
    headers['Location'] = '/releases/download/v9/tool.zip'
    web._stay = FakeOpener(urllib.error.HTTPError('https://example.test/latest/tool.zip', 302, 'Found', headers, None))
    assert web.pin('https://example.test/latest/tool.zip') == 'https://example.test/releases/download/v9/tool.zip'
    web._stay = FakeOpener(FakeResponse(b'already exact'))
    assert web.pin('https://example.test/v9/tool.zip') == 'https://example.test/v9/tool.zip'


def test_web_never_uses_plain_http():
    web = install.Web()
    with pytest.raises(install.SetupFailed, match='not secure'):
        web.text('http://example.test/SUMS')
    handler = install._HttpsOnlyRedirects()
    request = install.urllib.request.Request('https://example.test/latest/x.zip')
    with pytest.raises(install.SetupFailed, match='not secure'):
        handler.redirect_request(request, None, 302, 'Found', Message(), 'http://example.test/x.zip')


def test_every_real_source_is_https_with_a_checksum_and_mac_ffmpeg_is_signature_checked():
    for table in (sources.WINDOWS, sources.MAC_APPLE_SILICON):
        assert set(table) == set(sources.UNITS)
        for unit, recipe in table.items():
            assert recipe.unit == unit
            assert bool(recipe.mirror) == bool(recipe.mirror_publisher)
            for download in recipe.downloads + recipe.mirror:
                assert download.url.startswith('https://') and download.checksum
                assert {program for program, _ in download.files} <= set(sources.UNITS[unit])
    assert all(d.team == sources.RIEDL_TEAM for d in sources.MAC_APPLE_SILICON['ffmpeg'].downloads)
    assert sources.unit_of('ffprobe') == 'ffmpeg' and sources.unit_of('deno') == 'deno'
    expected = system.IS_WINDOWS or (system.IS_MAC and os.uname().machine == 'arm64')
    assert (sources.recipe('ffmpeg') is not None) == expected


# ---------- the setup window, Settings and the main window ----------

@pytest.fixture
def windows_recipes(monkeypatch):
    """The window tests use the Windows recipes on every system (only their names are shown)."""
    monkeypatch.setattr(sources, '_recipes', lambda: sources.WINDOWS)


@pytest.fixture
def fake_install(monkeypatch):
    """Installs that make stand-in program files instead of downloading; ``behaviour[unit]`` can change that."""
    behaviour = {}
    calls = []

    def fake(unit, *, only=None, cancel=None, report=None, log=None, **kwargs):
        calls.append((unit, list(only or [])))
        report(50, 'Downloading… 1 of 2 MB')
        action = behaviour.get(unit)
        if action == 'fail':
            raise install.SetupFailed(texts.NO_CONNECTION.format(host='example.test', reason='offline'))
        if action == 'wait':
            while not cancel.cancelled:
                time.sleep(0.01)
            cancel.check()
        return [make_program(own(name)) for name in (only or sources.UNITS[unit])]
    monkeypatch.setattr(install, 'install', fake)
    # The stand-ins cannot start: they answer Settings' question for their version here, else it would call them broken
    monkeypatch.setattr(proc, 'version', lambda name: proc.exe(name) and f'{name} 1.0')
    return behaviour, calls


def window_with(qtbot, *found):
    """A main window with only these programs found (in the programs folder; PATH is empty), once the pages' own
    start-up checks have ended (a running job's text would cover the bottom bar's message)."""
    from app.window import MainWindow
    for name in found:
        make_program(own(name))
    window = MainWindow()
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: not window.jobs.active(), timeout=15000)
    return window


def finished(qtbot, installs, unit):
    qtbot.waitUntil(lambda: installs.job(unit) is not None and not installs.running(unit), timeout=5000)
    qtbot.waitUntil(lambda: getattr(installs.job(unit), 'setup_handled', False), timeout=5000)


@pytest.mark.gui
def test_no_setup_window_when_every_program_is_found(qtbot, empty_path, windows_recipes):
    from app.setup.window import SetupWindow
    window = window_with(qtbot, *programs.NEEDED)
    assert window.offer_setup() is None
    assert window.findChildren(SetupWindow) == []
    window.check_programs()
    assert window.bottom_bar.text.text() == 'Ready'


@pytest.mark.gui
def test_a_missing_program_opens_the_setup_window_and_install_works(qtbot, empty_path, windows_recipes, fake_install):
    behaviour, calls = fake_install
    window = window_with(qtbot, 'ffmpeg', 'ffprobe', 'yt-dlp')
    window.check_programs()
    assert window.bottom_bar.text.text() == texts.BAR_MISSING.format(count=1, names='deno')
    setup = window.offer_setup()
    assert setup is not None and setup.isVisible() and setup.windowTitle() == texts.WINDOW_TITLE
    rows = setup.rows
    assert rows['ffmpeg'].status.text() == texts.STATUS_FOUND and not rows['ffmpeg'].action.isVisible()
    assert rows['deno'].status.text() == texts.STATUS_MISSING and rows['deno'].action.text() == texts.BUTTON_INSTALL
    assert rows['deno'].action.accessibleName() == 'Install deno'
    assert "Gyan's GitHub releases" in rows['ffmpeg'].detail.text()
    assert not setup.install_all.isVisible()               # one group missing: its own button is enough
    rows['deno'].action.click()
    finished(qtbot, setup.installs, 'deno')
    assert calls == [('deno', ['deno'])]
    assert rows['deno'].status.text() == texts.STATUS_INSTALLED and not rows['deno'].action.isVisible()
    assert setup.summary.isVisible() and setup.summary.text() == texts.ALL_READY
    assert window.bottom_bar.text.text() == 'Ready'
    assert window.offer_setup() is None                     # nothing missing any more: no window
    setup.done_button.click()
    assert not setup.isVisible()


@pytest.mark.gui
def test_install_all_starts_every_missing_group(qtbot, empty_path, windows_recipes, fake_install):
    behaviour, calls = fake_install
    window = window_with(qtbot, 'deno')
    setup = window.offer_setup()
    assert setup.install_all.isVisible()
    setup.install_all.click()
    for unit in ('ffmpeg', 'yt-dlp'):
        finished(qtbot, setup.installs, unit)
    assert sorted(calls) == [('ffmpeg', ['ffmpeg', 'ffprobe']), ('yt-dlp', ['yt-dlp'])]
    page = window.settings_page                 # Settings asks the new copies for their version after an install
    qtbot.waitUntil(lambda: page.programs_summary.text() not in ('', app_texts.CHECKING), timeout=15000)
    assert programs.missing() == [] and not setup.install_all.isVisible()


@pytest.mark.gui
def test_a_failed_install_says_why_and_offers_try_again(qtbot, empty_path, windows_recipes, fake_install):
    behaviour, calls = fake_install
    behaviour['yt-dlp'] = 'fail'
    window = window_with(qtbot, 'ffmpeg', 'ffprobe', 'deno')
    setup = window.offer_setup()
    setup.rows['yt-dlp'].action.click()
    finished(qtbot, setup.installs, 'yt-dlp')
    row = setup.rows['yt-dlp']
    assert 'Could not reach example.test' in row.status.text() and row.status.property('role') == 'error'
    assert row.action.text() == texts.BUTTON_TRY_AGAIN
    behaviour['yt-dlp'] = None
    row.action.click()
    finished(qtbot, setup.installs, 'yt-dlp')
    assert row.status.text() == texts.STATUS_INSTALLED


@pytest.mark.gui
def test_cancel_stops_an_install_and_install_comes_back(qtbot, empty_path, windows_recipes, fake_install):
    behaviour, calls = fake_install
    behaviour['ffmpeg'] = 'wait'
    window = window_with(qtbot, 'yt-dlp', 'deno')
    setup = window.offer_setup()
    row = setup.rows['ffmpeg']
    row.action.click()
    qtbot.waitUntil(lambda: row.action.text() == texts.BUTTON_CANCEL and row.bar.isVisible(), timeout=5000)
    assert row.action.accessibleName() == 'Cancel installing ffmpeg and ffprobe'
    row.action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert row.status.text() == texts.STATUS_CANCELLED and row.action.text() == texts.BUTTON_INSTALL
    assert not row.bar.isVisible() and programs.missing() == ['ffmpeg', 'ffprobe']


@pytest.mark.gui
def test_settings_offers_install_for_missing_programs_and_run_setup_again(qtbot, empty_path, windows_recipes,
                                                                        fake_install, isolated_settings):
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    make_program(own('ffmpeg'))
    make_program(own('ffprobe'))
    lines = []
    page = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lines.append, current_guard))
    qtbot.addWidget(page)                       # not shown: showing it would start the stand-in programs
    page.show_programs(page._check_number, {'ffmpeg': (True, '9.1'), 'ffprobe': (True, '9.1'),
                                            'yt-dlp': (False, 'not found'), 'deno': (False, '')})
    visible = {name: b.text() for name, b in page.install_buttons.items() if not b.isHidden()}
    # (v.8.10.0: the app's own ffmpeg can be updated, one button for it and ffprobe)
    assert visible == {'ffmpeg': texts.BUTTON_UPDATE, 'yt-dlp': texts.BUTTON_INSTALL, 'deno': texts.BUTTON_INSTALL}
    assert page.deno.text() == texts.DENO_MISSING_INSTALL
    assert page.install_buttons['deno'].accessibleName() == 'Install deno'
    page.install_buttons['deno'].click()
    finished(qtbot, page.installs, 'deno')
    assert page.install_buttons['deno'].text() == texts.BUTTON_UPDATE       # installed: only Update is left
    setup = page.open_setup()
    assert setup.isVisible() and page.open_setup() is setup            # one window, shown again
    assert setup.rows['deno'].status.text() == texts.STATUS_INSTALLED


@pytest.mark.gui
def test_after_an_install_a_settings_path_that_is_gone_is_cleared(qtbot, empty_path, windows_recipes, fake_install,
                                                                  isolated_settings, tmp_path):
    gone = str(tmp_path / 'old' / programs.file_name('ffmpeg'))
    isolated_settings.set('tool_paths', {'ffmpeg': gone, 'ffprobe': '', 'yt-dlp': ''})
    window = window_with(qtbot, 'yt-dlp', 'deno')
    setup = window.offer_setup()
    assert 'ffmpeg' in programs.missing()
    setup.rows['ffmpeg'].action.click()
    finished(qtbot, setup.installs, 'ffmpeg')
    assert isolated_settings.get('tool_paths')['ffmpeg'] == ''
    assert Path(proc.exe('ffmpeg')) == own('ffmpeg')
    assert window.settings_page.paths['ffmpeg'].text() == ''
    qtbot.waitUntil(lambda: any('no longer exists' in line for line in window.log_view.toPlainText().splitlines()),
                    timeout=5000)


@pytest.mark.gui
def test_settings_notices_an_install_that_ends_at_once(qtbot, empty_path, windows_recipes, fake_install,
                                                       isolated_settings, tmp_path, monkeypatch):
    """The install may be over before ``Installs.start`` returns: Settings still reads the cleared path again."""
    from core.jobs import Job
    gone = str(tmp_path / 'old' / programs.file_name('ffmpeg'))
    isolated_settings.set('tool_paths', {'ffmpeg': gone, 'ffprobe': '', 'yt-dlp': ''})
    window = window_with(qtbot, 'yt-dlp', 'deno')
    page = window.settings_page
    assert page.paths['ffmpeg'].text() == gone
    monkeypatch.setattr(Job, 'start', Job._run)             # the whole job runs inside start()
    page.installs.start('ffmpeg')
    assert isolated_settings.get('tool_paths')['ffmpeg'] == '' and page.paths['ffmpeg'].text() == ''


@pytest.mark.gui
def test_where_nothing_can_be_downloaded_the_window_says_how_to_install_by_hand(qtbot, empty_path, monkeypatch):
    monkeypatch.setattr(sources, '_recipes', lambda: {})
    window = window_with(qtbot, 'ffmpeg', 'ffprobe', 'yt-dlp')
    setup = window.offer_setup()
    row = setup.rows['deno']
    assert sources.manual('deno') in row.status.text() and not row.action.isVisible()
    assert not setup.install_all.isVisible()
    page = window.settings_page
    page.show_programs(page._check_number, {name: (True, '1') for name in ('ffmpeg', 'ffprobe', 'yt-dlp')}
                       | {'deno': (False, '')})
    assert system.DENO_INSTALL in page.deno.text() and page.install_buttons['deno'].isHidden()


# ---------- real downloads (only with --online) ----------

@pytest.mark.online
@pytest.mark.parametrize('unit', list(sources.UNITS))
def test_real_install_from_the_publisher(unit, empty_path):
    if sources.recipe(unit) is None:
        pytest.skip('no downloads for this computer')
    lines = []
    placed = install.install(unit, log=lines.append)
    whole = {program for d in sources.recipe(unit).downloads if d.whole for program, _ in d.files}
    assert [path.name for path in placed] == [name if name in whole else programs.file_name(name)
                                              for name in sources.UNITS[unit]]
    assert programs.missing(sources.UNITS[unit]) == []
    for name in sources.UNITS[unit]:
        assert proc.version(name)
    print('\n'.join(lines))
    if unit == 'yt-dlp':
        from tools.downloader import logic
        assert logic.update_ytdlp()           # the app's own copy updates itself (yt-dlp -U)
    assert not [p for p in programs.folder().iterdir() if p.name.startswith(install.WORK_PREFIX)]


@pytest.mark.online
def test_real_install_from_the_mirror(empty_path):
    recipe = sources.recipe('ffmpeg')
    if recipe is None or not recipe.mirror:
        pytest.skip('no mirror for this computer')
    web = install.Web()
    real_pin, real_text = web.pin, web.text

    def refusing(real):                         # the first site turns this computer away
        def ask(url, cancel=None):
            if url == recipe.downloads[0].url:
                raise install.SetupFailed('pretend the first site refuses', unreachable=True)
            return real(url, cancel)
        return ask
    web.pin, web.text = refusing(real_pin), refusing(real_text)
    lines = []
    try:
        install.install('ffmpeg', web=web, log=lines.append)
    except install.SetupFailed as error:
        if error.unreachable:                   # gyan.dev turns GitHub's machines away ("503"): nothing to test there
            pytest.skip(f'the backup site turned this computer away: {error.reason}')
        raise
    print('\n'.join(lines))
    assert programs.missing(['ffmpeg', 'ffprobe']) == [] and proc.version('ffmpeg')
    assert any('could not be reached' in line for line in lines)


def test_a_row_grows_with_its_progress_bar(qtbot, monkeypatch, isolated_settings):
    """v.8.42.0: the line under yt-dlp was cut off while it was being installed."""
    from app.setup.window import SetupWindow
    from core.bus import Bus
    from core.jobs import RUNNING, JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    monkeypatch.setattr(runner, 'missing_programs', lambda unit: ['yt-dlp'] if unit == 'yt-dlp' else [])
    monkeypatch.setattr(runner, 'can_install', lambda unit: True)
    ctx = Context(isolated_settings, JobManager(), Bus(), print, current_guard)
    window = SetupWindow(runner.Installs(ctx))
    qtbot.addWidget(window)
    window.resize(560, 300)
    window.begin(language_step=False)
    window.show()
    qtbot.waitExposed(window)
    job = ctx.jobs.submit('Install', 'Setup', lambda job: None, start=False, ask_before_close=False)
    job.state, job.progress, job.message = RUNNING, 37, 'Downloading yt-dlp: 6.1 of 16.4 MB'
    monkeypatch.setattr(window.installs, 'job', lambda unit: job if unit == 'yt-dlp' else None)
    window.show_progress()
    qtbot.wait(20)
    row = window.rows['yt-dlp']
    assert row.bar.isVisible()
    for line in (row.name, row.detail, row.status):
        assert line.height() >= line.heightForWidth(line.width()), line.text()
