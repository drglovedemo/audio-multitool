"""Shared test fixtures.

Audio fixtures are generated with ffmpeg in a temporary folder. The user's own
sample songs (a folder audio-multitool-samples beside the project) are only ever *copied* into a
temporary folder. Tests never touch the real settings, library or output folder.
"""
from __future__ import annotations

import gc
import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

# Tests never show windows or take over the mouse/keyboard.
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
# No animations in tests (core.motion): layout and timing tests stay exact. Animation tests switch them on.
os.environ.setdefault('AUDIO_MULTITOOL_MOTION', 'off')

ROOT = Path(__file__).resolve().parent
# Stand-in programs (a few bytes named ffprobe.exe) are started by the pages' own checks: Windows must hand that error
# back instead of opening a box on the screen and holding the test (v.8.10.0). Importing core.proc does it.
sys.path.insert(0, str(ROOT))
import core.proc  # noqa: E402,F401
from core import tidying  # noqa: E402

# As in the app: unused circles of objects are only freed on the main thread, here after each test. On a job's thread it could end the whole run.
gc.disable()
SAMPLES = ROOT.parent / 'audio-multitool-samples'
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0

FORMATS = {
    'mp3': ['-c:a', 'libmp3lame', '-q:a', '4'],
    'm4a': ['-c:a', 'aac', '-b:a', '128k'],
    'flac': ['-c:a', 'flac'],
    'wav': ['-c:a', 'pcm_s16le'],
    'ogg': ['-c:a', 'libvorbis'],      # see _ogg_fallback: some ffmpeg builds (Homebrew) lack libvorbis
    'opus': ['-c:a', 'libopus'],
    'wma': ['-c:a', 'wmav2'],
    'aiff': ['-c:a', 'pcm_s16be'],
    'aac': ['-c:a', 'aac', '-f', 'adts'],
}


def _ogg_fallback():
    """Homebrew's ffmpeg has no libvorbis; ffmpeg's own (experimental) Vorbis encoder makes the test file."""
    ffmpeg_path = shutil.which('ffmpeg')
    if not ffmpeg_path:
        return
    listing = subprocess.run([ffmpeg_path, '-hide_banner', '-encoders'], capture_output=True, text=True,
                             creationflags=NO_WINDOW).stdout
    if 'libvorbis' not in listing:
        FORMATS['ogg'] = ['-c:a', 'vorbis', '-strict', '-2']


_ogg_fallback()


def pytest_addoption(parser):
    parser.addoption('--online', action='store_true', help='also run tests that use the internet')


def pytest_collection_modifyitems(config, items):
    if config.getoption('--online'):
        return
    skip = pytest.mark.skip(reason='needs --online')
    for item in items:
        if 'online' in item.keywords:
            item.add_marker(skip)


WINDOW_THREADS = ('job:', 'check-programs', 'sweep-temp-folders', 'save-settings',      # these send signals to a window
                  'player-list')


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_teardown(item):
    """Wait for the background threads before pytest-qt deletes the test's windows (v.8.9.0). A job counts as ended a
    moment before its last signals are sent; deleting its window in that moment can crash the whole run without a message
    (docs/lessons.md)."""
    threads = [thread for thread in threading.enumerate() if thread.name.startswith(WINDOW_THREADS)]
    for thread in threads:
        job = getattr(thread, 'job', None)
        if job is not None and job.active:
            job.token.cancel()                  # closing the window would do the same
    for thread in threads:
        thread.join(2)
    result = yield
    _delete_closed_windows()
    let_go()
    tidying.tidy()
    return result


def _delete_closed_windows():
    """pytest-qt closes a test's windows and asks Qt to delete them, but Qt waits for the next event loop. Until then each
    one is styled again with every theme switch, which made later tests several times slower (v.8.10.0)."""
    widgets = sys.modules.get('PySide6.QtWidgets')
    if widgets is not None and widgets.QApplication.instance() is not None:
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def let_go():
    """After a test's Ctrl+V or double-click Qt takes Ctrl or the mouse button for held until it hears of another, also in the next tests: choosing
    a row in a list then took it out of the selection instead (tests/test_sendto.py failed after the Library's cover tests), and the time beside
    the mouse stayed (tests/test_timetip.py after the Player's tests)."""
    widgets = sys.modules.get('PySide6.QtWidgets')
    if widgets is None or widgets.QApplication.instance() is None:
        return
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QWindow
    from PySide6.QtTest import QTest
    if widgets.QApplication.keyboardModifiers() != Qt.KeyboardModifier.NoModifier:
        QTest.keyRelease(QWindow(), Qt.Key.Key_Control)         # a window nobody ever sees: Qt only has to be told
    for button in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
        if widgets.QApplication.mouseButtons() & button:
            QTest.mouseRelease(QWindow(), button, Qt.KeyboardModifier.NoModifier, QPoint(0, 0))


def remove_when_free(path, seconds=10):
    """Delete a test file. On Windows, a scanner or indexer can hold a new file for a moment ("in use by another
    process"), which failed tests now and then. Wait for it to let go; if it never does, still fail."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            path.unlink()
            return
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


class FakeRegistry:
    """A registry in a dict ({(key, name): data}), so no test writes the real one (V7.05: Start with Windows)."""

    def __init__(self):
        self.values = {}

    def set(self, value):
        self.values[(value.key, value.name)] = value.data

    def get(self, key, name):
        return self.values.get((key, name))

    def delete_value(self, key, name):
        self.values.pop((key, name), None)

    def delete_if_empty(self, key):
        pass                    # (a dict has no keys without values)

    def delete_tree(self, key):
        for found in [k for k in self.values if k[0] == key or k[0].startswith(key + '\\')]:
            del self.values[found]


@pytest.fixture(params=['en', 'es-MX'])
def in_language(request):
    """The window built in English and in Spanish (v.8.4.0: Spanish text runs ~30% longer; both must fit)."""
    from core import language
    language.use(request.param)
    yield request.param
    language.use(language.ENGLISH)


@pytest.fixture(autouse=True)
def fake_run_registry(monkeypatch):
    """Start with Windows uses a fake registry in every test."""
    from app import autostart
    fake = FakeRegistry()
    monkeypatch.setattr(autostart, 'default_registry', lambda: fake)
    from app import rightclick                   # right-click → Add to queue (v.8.7.0): the same fake registry
    monkeypatch.setattr(rightclick, 'default_registry', lambda: fake)
    from app import fileassoc                    # Open audio files (v.8.42.0): the same one, and Windows' own page stays closed
    monkeypatch.setattr(fileassoc, 'default_registry', lambda: fake)
    monkeypatch.setattr(fileassoc, 'open_default_apps', lambda: None)
    monkeypatch.setattr(fileassoc, 'notify_shell', lambda: None)
    return fake


@pytest.fixture(autouse=True)
def stand_ins(tmp_path, monkeypatch):
    """Programs, Downloads, the desktop and the Recycle Bin of every test are folders of its own (app/trial.py), also for a program it starts."""
    monkeypatch.setenv('AUDIO_MULTITOOL_TRIAL', str(tmp_path / 'trial'))
    return tmp_path / 'trial'


@pytest.fixture(autouse=True)
def fake_start_menu(tmp_path, monkeypatch):
    """No test puts a shortcut in the real Start menu (v.8.18.0)."""
    from app import startmenu
    place = tmp_path / 'Start menu'
    monkeypatch.setattr(startmenu, 'folder', lambda: place)
    return place


@pytest.fixture(autouse=True)
def plain_look():
    """No test leaves its skin or its dark look to the next ones (v.8.29.0: one did, and a test an hour later failed at GitHub)."""
    yield
    theme = sys.modules.get('core.theme')
    if theme is not None and (theme.is_dark() or theme.skin().key != 'silver'):
        theme.apply('light', skin='silver')
        theme.plain()


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Every test gets its own settings file and output folder, with English chosen as the language (as after the
    first start; tests of the language step clear it) and in use."""
    from core import language, settings
    monkeypatch.setenv('AUDIO_MULTITOOL_CONFIG', str(tmp_path / 'settings' / 'settings.json'))
    settings.reset()
    settings.current().set('output_root', str(tmp_path / 'Output'))
    settings.current().set(language.SETTING, language.ENGLISH)
    yield settings.current()
    settings.reset()
    if language.current() != language.ENGLISH:
        language.use(language.ENGLISH)


def two_look_alikes(folder: Path, content: bytes, suffix='.mp3') -> list[Path]:
    """Masse and Maße as two files. A Mac's usual drive takes these names for one and the same file: then there is
    nothing to tell apart, and the test is skipped."""
    folder.mkdir(exist_ok=True)
    pair = [folder / f'Masse{suffix}', folder / f'Maße{suffix}']
    for path in pair:
        path.write_bytes(content)
    if pair[0].samefile(pair[1]):
        pytest.skip('this drive takes both names for the same file')
    return pair


def ffmpeg(*args):
    subprocess.run([shutil.which('ffmpeg'), '-hide_banner', '-v', 'error', '-nostdin', '-y', *map(str, args)],
                   check=True, capture_output=True, creationflags=NO_WINDOW)


def make_tone(path: Path, *, seconds=2.0, rate=44100, channels=2, frequency=440, extra=(), metadata=None):
    fmt = path.suffix.lstrip('.')
    meta = []
    for key, value in (metadata or {}).items():
        meta += ['-metadata', f'{key}={value}']
    ffmpeg('-f', 'lavfi', '-i', f'sine=frequency={frequency}:sample_rate={rate}:duration={seconds}',
           '-ac', channels, *meta, *FORMATS.get(fmt, []), *extra, path)
    return path


@pytest.fixture(scope='session')
def fixture_dir(tmp_path_factory):
    folder = tmp_path_factory.mktemp('fixtures')
    meta = {'title': 'Fixture Title', 'artist': 'Fixture Artist', 'album': 'Fixture Album', 'track': '3/12'}
    for fmt in FORMATS:
        make_tone(folder / f'tone.{fmt}', metadata=meta)
    ffmpeg('-f', 'lavfi', '-i', 'color=c=red:s=64x64', '-frames:v', 1, folder / 'red.jpg')
    ffmpeg('-f', 'lavfi', '-i', 'color=c=blue:s=48x32', '-frames:v', 1, folder / 'blue.png')
    return folder


@pytest.fixture
def sources(fixture_dir, tmp_path):
    """A private copy of every fixture for one test (the test's 'library')."""
    target = tmp_path / 'Library'
    shutil.copytree(fixture_dir, target)
    return target


@pytest.fixture
def samples(tmp_path):
    """Copies of the user's real test samples, if they exist on this machine."""
    if not SAMPLES.is_dir():
        pytest.skip('no audio-multitool-samples folder beside the project')
    target = tmp_path / 'Samples'
    shutil.copytree(SAMPLES, target)
    return target


def snapshot(folder: Path) -> dict[str, str]:
    result = {}
    for path in sorted(Path(folder).rglob('*')):
        if path.is_file():
            result[str(path.relative_to(folder))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


@pytest.fixture
def guard(isolated_settings):
    from core.safety import current_guard
    return current_guard()
