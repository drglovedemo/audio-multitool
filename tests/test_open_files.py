"""V5.1: opening audio files with Audio Multitool from Explorer/Finder. One running copy (other copies hand their files
over and quit), files gathered in a sensible order, audio to the Player and anything else to Library & Tags, the Windows
registration (a fake registry everywhere; the real one, under test-only names, only on Windows), the Mac app's audio
types, and the Settings group. No default app is ever changed: tests use test-only names and made-up extensions."""
from __future__ import annotations

import json
import os
import plistlib
import subprocess
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from app import fileassoc, handover, launch, single
from core import media, system
from core.errors import MultitoolError

pytestmark = pytest.mark.gui
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def name(monkeypatch):
    """A socket name of this test's own, so no real running copy of the app is ever reached."""
    value = f'amt-test-{uuid.uuid4().hex[:10]}'
    monkeypatch.setenv(single.NAME_ENV, value)
    return value


# ----- order -----

def test_a_selection_is_put_in_folder_then_natural_name_order_without_repeats():
    given = ['/m/b/10 c.wav', '/m/b/02 b.wav', '/m/a/Z.mp3', '/m/b/1 a.wav', '/m/b/02 b.wav', '/m/a/y.mp3']
    assert single.in_order(given) == ['/m/a/y.mp3', '/m/a/Z.mp3', '/m/b/1 a.wav', '/m/b/02 b.wav', '/m/b/10 c.wav']


def test_the_socket_name_is_per_user_and_can_be_changed_for_tests(monkeypatch):
    monkeypatch.delenv(single.NAME_ENV, raising=False)
    assert single.server_name().startswith('AudioMultitool-')
    monkeypatch.setenv(single.NAME_ENV, 'a b/c')
    assert single.server_name() == 'a_b_c'


# ----- one running copy -----

# As app.main does: first the hand-over without Qt (V5.95), then the Qt way under the lock. Prints which one worked.
HAND_OVER = ('import sys\nfrom app import handover\nif handover.send(sys.argv[1:]):\n    print("SENT"); sys.exit()\n'
             'assert "PySide6" not in sys.modules\n'
             'from PySide6.QtCore import QCoreApplication\napp = QCoreApplication([])\n'
             'from app import single\nhanded, server = single.claim(sys.argv[1:])\nprint("HANDED" if handed else "MINE")\n')


def start_copy(*files):
    """Another start of the app, as Explorer makes one per selected file (only the hand-over part)."""
    return subprocess.Popen([sys.executable, '-c', HAND_OVER, *files], cwd=ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, env=dict(os.environ),
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def test_copies_started_together_hand_their_files_to_the_running_one_in_order(qtbot, name):
    handed, server = single.claim([], name)
    assert not handed and server is not None
    incoming = single.Incoming(server)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    files = [f'/music/{n} song.mp3' for n in (7, 3, 12, 1, 5)]
    copies = [start_copy(file) for file in files]                 # all at once, like Explorer with five songs
    qtbot.waitUntil(lambda: all(c.poll() is not None for c in copies), timeout=30000)
    # None became a second window. Normally all go the fast way; a Windows pipe busy for over a second uses Qt's.
    assert all(c.stdout.read().strip() in ('SENT', 'HANDED') for c in copies)
    qtbot.waitUntil(lambda: sum(len(paths) for paths, _ in batches) == 5, timeout=10000)
    # Usually one batch in name order. On a slow computer (GitHub's Windows machine) the copies can arrive in parts:
    # then each part is in order and every part after the first says it belongs to the same selection.
    assert sorted(p for paths, _ in batches for p in paths) == sorted(files)
    assert all(paths == single.in_order(paths) for paths, _ in batches)
    assert [more for _, more in batches] == [False] + [True] * (len(batches) - 1)
    server.close()


def test_a_copy_delayed_before_handover_queues_its_file(qtbot, name, tmp_path):
    _, server = single.claim([], name)
    incoming = single.Incoming(server)
    incoming._timer.setInterval(0)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    marker = tmp_path / 'ready'
    code = ('import sys; from pathlib import Path; from PySide6.QtCore import QCoreApplication; '
            'app = QCoreApplication([]); from app import single; Path(sys.argv[1]).touch(); '
            'input(); sys.exit(0 if single.claim(["late.mp3"])[0] else 1)')
    clicked = time.time()                       # both songs were opened now, however long this copy takes to load
    with subprocess.Popen([sys.executable, '-c', code, str(marker)], cwd=ROOT, stdin=subprocess.PIPE,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as copy:
        try:
            qtbot.waitUntil(marker.exists, timeout=15000)
            incoming.add(['first.mp3'], started=clicked)
            qtbot.waitUntil(lambda: len(batches) == 1)
            copy.stdin.write(b'go\n')
            copy.stdin.flush()
            qtbot.waitUntil(lambda: copy.poll() is not None, timeout=15000)
            assert copy.returncode == 0
            qtbot.waitUntil(lambda: len(batches) == 2)
            assert batches == [(['first.mp3'], False), (['late.mp3'], True)]
        finally:
            if copy.poll() is None:
                copy.terminate()


def test_a_start_without_files_only_brings_the_window_forward(qtbot, name):
    handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    woken = []
    incoming.wake.connect(lambda: woken.append(True))
    copy = start_copy()
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(woken), timeout=30000)
    assert copy.stdout.read().strip() == 'SENT'
    server.close()


def test_a_copy_hands_over_without_loading_qt(qtbot, name):
    """V5.95: Python's own socket (Mac) or named pipe (Windows) reaches Qt's server."""
    handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    copy = start_copy('/music/x song.mp3')
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(batches), timeout=30000)
    assert copy.stdout.read().strip() == 'SENT'
    assert batches == [(['/music/x song.mp3'], False)]
    server.close()


# The packaged Windows program's first step (v.8.13.4): the script PyInstaller runs before its own preparations.
FIRST_STEP = ('import sys\nsys.path.insert(0, ".")\n'
              'exec(compile(open("packager/hooks/first_hand_over.py", encoding="utf-8").read(), "first", "exec"))\n'
              'slow = {"json", "re", "logging", "pathlib", "getpass", "socket", "inspect", "PySide6"} & set(sys.modules)\n'
              'print("WENT ON", sorted(slow))\n')


def first_step(*args, code=FIRST_STEP):
    return subprocess.Popen([sys.executable, '-I', '-c', code, *args], cwd=ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, env=dict(os.environ),
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def test_the_packaged_programs_first_step_hands_the_songs_over_and_quits(qtbot, name, tmp_path):
    song = tmp_path / "Süß 'é' 日本.mp3"
    song.write_bytes(b'')
    handed, server = single.claim([], name)
    incoming = single.Incoming(server)
    batches, queued = [], []
    incoming.ready.connect(lambda paths, more: batches.append(paths))
    incoming.queued.connect(queued.append)
    copy = first_step(str(song), '--background')
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(batches), timeout=30000)
    assert (copy.returncode, copy.stdout.read(), batches) == (0, '', [[str(song)]])      # it quit before going on
    copy = first_step('--queue', str(song))
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(queued), timeout=30000)
    assert (copy.returncode, copy.stdout.read(), queued) == (0, '', [[str(song)]])
    server.close()


@pytest.mark.skipif(not system.IS_WINDOWS, reason='only the Windows program has this step')
def test_the_first_step_goes_on_without_a_running_copy_and_loads_nothing_slow(name):
    copy = first_step(str(ROOT / 'README.md'))
    assert copy.communicate(timeout=60)[0].strip() == 'WENT ON []' and copy.returncode == 0


def test_an_error_in_the_first_step_leaves_the_normal_start_alone(name):
    broken = 'import sys\nsys.path.insert(0, ".")\nfrom app import handover\nhandover.send = None\n' + FIRST_STEP
    copy = first_step(code=broken)
    assert copy.communicate(timeout=60)[0].startswith('WENT ON') and copy.returncode == 0


def test_the_message_is_what_json_would_write(monkeypatch):
    monkeypatch.setattr(system, 'process_started', lambda: 1766900000.1234567)
    files = ['C:\\Musik\\Süß "live".mp3', '/m/日本 🎵.flac', '/m/odd \udce9 \n.wav', '']
    data = {'files': files, 'started': 1766900000.1234567}
    assert handover.message(files) == json.dumps(data).encode() + b'\n'
    assert handover.message([], queue=True) == json.dumps({**data, 'files': [], 'queue': True}).encode() + b'\n'


def test_the_user_in_the_name_is_pythons_own_answer(monkeypatch):
    import getpass
    monkeypatch.delenv(single.NAME_ENV, raising=False)
    monkeypatch.setenv('LOGNAME', '')
    monkeypatch.setenv('USER', 'Jörg M.²')
    assert getpass.getuser() == 'Jörg M.²' and single.server_name() == 'AudioMultitool-J_rg_M._'
    monkeypatch.delenv('USER')
    monkeypatch.delenv('LOGNAME')
    assert handover._user() == getpass.getuser()


def test_the_fast_hand_over_gives_up_when_no_copy_runs(name):
    t = time.perf_counter()
    assert handover.send(['/music/a.mp3'], name) is False
    assert time.perf_counter() - t < 0.5                          # a failed attempt costs a cold start nothing


@pytest.mark.skipif(system.IS_WINDOWS, reason='a crashed copy leaves a socket file only on a Mac')
def test_the_fast_hand_over_gives_up_on_a_crashed_copys_socket(name):
    import socket
    path = handover.socket_path(name)
    left = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    left.bind(path)
    left.close()                                                  # the file stays, nobody answers
    try:
        assert handover.send(['/music/a.mp3'], name) is False
    finally:
        os.unlink(path)


def test_the_fast_hand_over_finds_qts_socket(qtbot, name):
    if system.IS_WINDOWS:
        pytest.skip('Windows pipes have fixed names')
    handed, server = single.claim([], name)
    assert Path(server.fullServerName()) == Path(handover.socket_path(name))
    server.close()


# V7.2: GitHub's Mac tests crashed when a test's Incoming was gone but one of its connections was still being deleted.
# Run in its own Python, so the bug coming back fails this test instead of crashing the whole run.
OUTLIVE = '''
import gc, sys
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication
from app import single
app = QApplication([])
server = QLocalServer()
assert server.listen(sys.argv[1])
incoming = single.Incoming(server)
del server
client = QLocalSocket()
client.connectToServer(sys.argv[1])
assert client.waitForConnected(2000)
client.write(b'{"files": []}\\n')
client.flush()
client.waitForBytesWritten(2000)
for _ in range(200):
    app.processEvents()
    if client.waitForReadyRead(10):
        break
assert bytes(client.readAll()) == b'ok\\n'
del incoming                       # only the open connection is left: deleting it must not free anything twice
gc.collect()
client.disconnectFromServer()
for _ in range(200):
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
print('done')
'''


def test_a_connection_closing_after_its_receiver_is_gone_does_not_crash(name):
    done = subprocess.run([sys.executable, '-c', OUTLIVE, name], cwd=ROOT, capture_output=True, text=True, timeout=60,
                          env=dict(os.environ, QT_QPA_PLATFORM='offscreen'), creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert done.returncode == 0 and done.stdout.strip() == 'done', (done.returncode, done.stderr[-2000:])


def test_connection_handlers_do_not_keep_their_receiver_alive(qtbot):
    import gc
    import weakref
    calls = []
    incoming = single.Incoming()
    incoming.wake.connect(lambda: calls.append('woken'))
    handler = single.weakly(incoming._closed)
    gone = weakref.ref(incoming)
    handler(SimpleNamespace(deleteLater=lambda: calls.append('deleted')))
    assert calls == ['deleted']                          # works while the receiver exists
    del incoming
    gc.collect()
    assert gone() is None                                # the handler did not keep it alive
    handler(SimpleNamespace(deleteLater=lambda: calls.append('again')))
    assert calls == ['deleted']                          # and does nothing once it is gone


def test_a_copy_that_crashed_does_not_block_the_next_start(qtbot, name):
    handed, server = single.claim([], name)
    server.close()                                                # nobody answers any more
    handed, again = single.claim(['/music/a.mp3'], name)
    assert not handed and again is not None and again.isListening()
    again.close()


def test_the_macs_open_file_events_are_gathered_too(qtbot):
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    for path in ('/m/2.mp3', '/m/1.mp3'):                         # Finder sends one event per file
        assert incoming.eventFilter(QApplication.instance(), QFileOpenEvent(path))
    qtbot.waitUntil(lambda: len(batches) == 2, timeout=3000)
    assert batches == [(['/m/2.mp3'], False), (['/m/1.mp3'], True)]     # the first plays at once, the second queues
    assert not incoming.eventFilter(QApplication.instance(), QEvent(QEvent.Type.Show))


# ----- what opened files do -----

@pytest.fixture
def window(qtbot, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.played, win.sent = [], []
    monkeypatch.setattr(win.tool_widgets['player'], 'open_files', lambda paths, more: win.played.append((paths, more)))
    win.bus.files.connect(lambda target, paths: win.sent.append((target, paths)))
    return win


def test_audio_files_play_in_the_player_and_others_go_to_library(qtbot, window, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)     # Library's "Skipped files" (not a song)
    songs = [tmp_path / '1 a.mp3', tmp_path / '2 b.flac']
    video, folder = tmp_path / 'clip.mp4', tmp_path / 'Album'
    for path in (*songs, video):
        path.write_bytes(b'x')
    folder.mkdir()
    window.show_tool('library')
    window.open_paths([str(p) for p in songs])
    assert window.played == [([str(p) for p in songs], False)]         # a new selection: the first plays, the rest queue
    assert window.tabs.currentWidget() is window.tool_widgets['player'] and window.sent == []
    window.played.clear()
    lists = [tmp_path / 'Mix.m3u8', tmp_path / 'old.M3U']               # playlists play too (v.8.10.0)
    for path in lists:
        path.write_bytes(b'x')
    window.open_paths([str(p) for p in lists])
    assert window.played == [([str(p) for p in lists], False)] and window.sent == []
    window.played.clear()
    window.open_paths([str(video), str(folder)])
    assert window.played == [] and window.sent == [('library', [str(video), str(folder)])]
    qtbot.waitUntil(lambda: not window.tool_widgets['library'].busy(), timeout=20000)   # let its reading finish


def test_opening_songs_brings_a_minimized_window_back_unless_the_setting_is_off(qtbot, window, tmp_path, monkeypatch):
    """v.8.7.1: Settings → "Bring the window forward when I open songs" (on by default)."""
    from app import focus
    song = tmp_path / 'a.mp3'
    song.write_bytes(b'x')
    window.show()
    window.showMinimized()
    assert window.isMinimized() and focus.enabled(window.ctx.settings)         # on without ever being switched
    window.open_paths([str(song)])
    assert not window.isMinimized() and window.played[-1] == ([str(song)], False)
    window.settings_page.bring_forward.setChecked(False)                        # the Settings switch
    assert window.ctx.settings.get(focus.SETTING) is False
    window.showMinimized()
    window.open_paths([str(song)])                                              # still plays, but the window stays put
    assert window.isMinimized() and window.played[-1] == ([str(song)], False)
    window.settings_page.bring_forward.setChecked(True)                         # the Settings switch writes the setting
    assert window.ctx.settings.get(focus.SETTING) is True
    window.open_paths([str(song)])
    assert not window.isMinimized()


def test_a_copy_started_by_explorer_lets_the_running_one_take_the_front(monkeypatch):
    from app import focus, handover
    calls = []
    monkeypatch.setattr(focus, 'allow_foreground', lambda: calls.append(True))
    handover.send(['a.mp3'], name='no-such-copy-running')       # nobody listens: only the permission matters here
    handover.send(['a.mp3'], name='no-such-copy-running', queue=True)           # Add to queue never brings it forward
    assert calls == [True]


def test_delayed_copies_queue_and_a_new_open_later_plays(qtbot, monkeypatch):
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    incoming._timer.setInterval(0)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))

    incoming.add(['/m/3.mp3'], started=99)
    qtbot.waitUntil(lambda: not incoming._timer.isActive())
    now += 10  # much later than V5.3's two-second window
    incoming.add(['/m/12.mp3'], started=99)                     # started with the selection: queues
    qtbot.waitUntil(lambda: len(batches) == 2)
    now += 1
    incoming.add(['/m/new.mp3'], started=now)                   # a later, separate open: plays
    qtbot.waitUntil(lambda: len(batches) == 3 and not incoming._timer.isActive())
    incoming.add(['/m/finder.mp3'])  # Finder events have no sender process
    qtbot.waitUntil(lambda: batches[-1][0] == ['/m/finder.mp3'])
    assert batches == [(['/m/3.mp3'], False), (['/m/12.mp3'], True), (['/m/new.mp3'], False),
                       (['/m/finder.mp3'], False)]


@pytest.mark.parametrize('seconds_later', [1.0, 1.5, 2.0])
def test_a_second_double_click_soon_after_the_first_plays_at_once(qtbot, monkeypatch, seconds_later):
    """v.8.7.1: another double-click in Explorer a second or two later is a new selection, even when its copy started
    before the first song reached the running app (the first copy is slow to start) or within a second of it."""
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    incoming.add(['/m/one.mp3'], started=98.0)                  # its copy took 2 s to reach the running app
    incoming.add(['/m/two.mp3'], started=98.0 + seconds_later)  # clicked a moment later, before that (or just after)
    assert batches[0] == (['/m/one.mp3'], False)
    assert batches[1] == (['/m/two.mp3'], False)                # plays, not queued


def test_a_selection_whose_copies_start_close_together_still_queues(qtbot, monkeypatch):
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    for number in range(40):                                    # 40 copies, 50 ms apart: 2 s from first to last
        incoming.add([f'/m/{number:02}.mp3'], started=98.0 + number * 0.05)
    qtbot.waitUntil(lambda: len(batches) == 2, timeout=3000)
    assert batches[0] == (['/m/00.mp3'], False)
    assert batches[1][1] is True and len(batches[1][0]) == 39   # all the others only queue


def test_windows_creation_time_conversion_and_fallback(monkeypatch):
    import ctypes

    ticks = (11644473600 + 1234) * 10_000_000
    available = True

    def get_process_times(handle, creation, *unused):
        assert handle == 42
        creation._obj.dwHighDateTime = ticks >> 32
        creation._obj.dwLowDateTime = ticks & 0xffffffff
        return available

    kernel = SimpleNamespace(GetCurrentProcess=lambda: 42, GetProcessTimes=get_process_times)
    monkeypatch.setattr(ctypes, 'windll', SimpleNamespace(kernel32=kernel), raising=False)
    monkeypatch.setattr(system, 'IS_WINDOWS', True)
    assert system.process_started() == 1234
    available = False
    assert system.process_started() == system._FIRST_IMPORTED


@pytest.mark.skipif(os.name != 'nt', reason='Explorer uses the Windows process creation time')
def test_windows_reports_the_creation_time_even_when_python_starts_late():
    before = time.time()
    code = ('import time; observed = time.time(); time.sleep(0.05); from core import system; '
            'print(system.process_started(), observed)')
    started, observed = map(float, subprocess.check_output([sys.executable, '-c', code], cwd=ROOT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).split())
    assert before <= started <= observed


def test_only_audio_types_are_offered_never_video():
    assert {'.mp3', '.flac', '.wav', '.m4a', '.ogg', '.opus', '.aiff'} <= media.AUDIO_EXTENSIONS
    assert not media.AUDIO_EXTENSIONS & {'.mp4', '.mkv', '.webm', '.mov', '.avi', '.flv', '.3gp'}
    assert fileassoc.audio_extensions() == sorted(media.AUDIO_EXTENSIONS)


# ----- Windows: the registry, as values (checked everywhere) -----

class FakeRegistry:
    """A registry in a dict: {key: {name: (data, kind)}}."""

    def __init__(self, seed=None):
        self.keys = {key: dict(values) for key, values in (seed or {}).items()}

    def set(self, value):
        self.keys.setdefault(value.key, {})[value.name] = (value.data, value.kind)

    def get(self, key, name):
        return self.keys.get(key, {}).get(name, (None,))[0]

    def delete_value(self, key, name):
        self.keys.get(key, {}).pop(name, None)

    def delete_if_empty(self, key):
        if key in self.keys and not self.keys[key] and not any(other.startswith(key + '\\') for other in self.keys):
            del self.keys[key]

    def delete_tree(self, key):
        for other in [k for k in self.keys if k == key or k.startswith(key + '\\')]:
            del self.keys[other]


PATHS = (Path(r'C:\Music Tools\audio-multitool\.venv\Scripts\pythonw.exe'),
         Path(r'C:\Music Tools\audio-multitool\run.pyw'), Path(r'C:\Music Tools\audio-multitool\assets\a.ico'))


def test_the_windows_registration_is_per_user_and_never_sets_a_default():
    values = fileassoc.windows_values(*PATHS)
    by = {(v.key, v.name): v for v in values}
    prog = r'Software\Classes\AudioMultitool.AudioFile.1'
    command = by[(prog + r'\shell\open\command', '')].data
    assert command == rf'"{PATHS[0]}" "{PATHS[1]}" "%1"'                       # quoted: the folder has a space
    assert by[(prog + r'\shell\open', 'MultiSelectModel')].data == 'Player'      # a selection of up to 100 songs
    assert by[(prog, 'AllowSilentDefaultTakeOver')].kind == fileassoc.NONE      # Windows never makes it default itself
    assert by[(prog + r'\Application', 'ApplicationName')].data == 'Audio Multitool'
    assert by[(r'Software\RegisteredApplications', 'Audio Multitool')].data == r'Software\AudioMultitool\Capabilities'
    for extension in fileassoc.audio_extensions():
        assert by[(rf'Software\Classes\{extension}\OpenWithProgids', 'AudioMultitool.AudioFile.1')].kind == 'none'
        assert by[(r'Software\AudioMultitool\Capabilities\FileAssociations', extension)].data == fileassoc.PROG_ID
    assert not any('.mp4' in v.key or '.mkv' in v.key or v.name in ('.mp4', '.mkv') for v in values)
    for value in values:              # nothing that decides a default: an extension key itself, UserChoice, the machine
        key = value.key.lower()
        if key.startswith('software\\classes\\.'):
            assert key.endswith('\\openwithprogids'), value
        assert 'userchoice' not in key and not key.startswith(('hkey_local', 'software\\microsoft'))


def test_setting_up_and_removing_leaves_other_apps_alone():
    other = {r'Software\Classes\.mp3\OpenWithProgids': {'VLC.mp3': ('', 'none')},
             r'Software\RegisteredApplications': {'VLC': ('Software\\VideoLAN\\Capabilities', 'sz')},
             r'Software\Classes\.mp3': {'': ('VLC.mp3', 'sz')}}
    registry = FakeRegistry(other)
    fileassoc.set_up_windows(registry, paths=PATHS)
    assert fileassoc.windows_state(registry, pythonw=Path(r'C:\elsewhere\pythonw.exe')) == 'moved'
    assert registry.get(r'Software\Classes\.mp3', '') == 'VLC.mp3'                      # the default is untouched
    fileassoc.remove_windows(registry)
    assert all(registry.keys.get(key) == values for key, values in other.items())     # other apps exactly as before
    assert not any('AudioMultitool' in key or any('AudioMultitool' in n or 'Audio Multitool' in n for n in values)
                   for key, values in registry.keys.items())
    assert fileassoc.windows_state(registry) == 'off'


def test_the_state_says_when_it_is_set_up_for_this_folder():
    registry = FakeRegistry()
    fileassoc.set_up_windows(registry, paths=(PATHS[0], fileassoc.ROOT / 'run.pyw', PATHS[2]))
    assert fileassoc.windows_state(registry, pythonw=PATHS[0]) == 'on'


def test_the_default_apps_link():
    assert fileassoc.default_apps_link() == 'ms-settings:defaultapps?registeredAppUser=Audio%20Multitool'


@pytest.mark.skipif(not system.IS_WINDOWS, reason='the real registry exists only on Windows')
def test_the_real_registry_under_test_only_names_is_written_and_removed():
    names = fileassoc.test_names(f'Pytest{uuid.uuid4().hex[:6]}')
    extensions = ['.amtestaudio']                                   # a made-up type: no real file type is touched
    real = fileassoc.WindowsRegistry()
    try:
        fileassoc.set_up_windows(real, names, extensions, PATHS)
        prog = fileassoc.CLASSES + names.prog_id
        assert real.get(prog + r'\shell\open\command', '') == fileassoc.open_command(PATHS[0], PATHS[1])
        assert real.get(prog + r'\shell\open', 'MultiSelectModel') == 'Player'
        assert real.get(fileassoc.REGISTERED, names.app_name) == names.app_key + r'\Capabilities'
        assert real.get(r'Software\Classes\.amtestaudio\OpenWithProgids', names.prog_id) in ('', None, b'')
        assert fileassoc.windows_state(real, names, PATHS[0]) == 'moved'
    finally:
        fileassoc.remove_windows(real, names, extensions)
        real.delete_tree(r'Software\Classes\.amtestaudio')
    assert real.get(fileassoc.CLASSES + names.prog_id + r'\shell\open\command', '') is None
    assert real.get(fileassoc.REGISTERED, names.app_name) is None


# ----- macOS -----

def test_the_mac_app_declares_audio_as_a_viewer_that_takes_no_default():
    types = fileassoc.document_types()
    assert all(t['CFBundleTypeRole'] == 'Viewer' and t['LSHandlerRank'] == 'Alternate' for t in types)
    assert types[0]['LSItemContentTypes'] == ['public.audio']
    extensions = types[1]['CFBundleTypeExtensions']
    assert 'mp3' in extensions and 'flac' in extensions and not {'mp4', 'mkv', 'mov'} & set(extensions)
    bundle = Path('/x/A.app')
    assert fileassoc.lsregister_command(bundle) == [system.LSREGISTER, '-f', str(bundle)]


@pytest.mark.skipif(not system.IS_MAC, reason='the .app is made only on a Mac (iconutil)')
def test_the_made_mac_app_has_the_audio_types(tmp_path):
    from app.shortcut import create_mac
    bundle = create_mac(tmp_path)
    info = plistlib.loads((bundle / 'Contents' / 'Info.plist').read_bytes())
    assert info['CFBundleDocumentTypes'] == fileassoc.document_types()


def test_registering_with_launch_services_is_checked(tmp_path):
    ran = []
    good = fileassoc.set_up_mac(tmp_path / 'A.app', run=lambda args, **k: ran.append(args) or
                                subprocess.CompletedProcess(args, 0, '', ''))
    assert good == tmp_path / 'A.app' and ran == [fileassoc.lsregister_command(tmp_path / 'A.app')]
    with pytest.raises(MultitoolError) as problem:
        fileassoc.set_up_mac(tmp_path / 'A.app', run=lambda args, **k: subprocess.CompletedProcess(args, 1, '', 'nope'))
    assert 'did not accept' in str(problem.value) and 'nope' in str(problem.value)


# ----- the Settings group -----

@pytest.fixture
def settings_page(qtbot, isolated_settings):
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    page = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    return page


def test_settings_makes_the_app_the_one_for_every_type_on_a_mac(qtbot, settings_page, monkeypatch):
    from app import settings_page as module
    from app.openwith import standard
    monkeypatch.setattr(module.system, 'IS_MAC', True)
    monkeypatch.setattr(module.system, 'IS_WINDOWS', False)
    done, every = [], tuple(standard.types())
    monkeypatch.setattr(module.fileassoc, 'make_standard_mac', lambda stop: done.append(stop()))
    monkeypatch.setattr(standard, 'now', lambda: standard.Now(every, ()))
    settings_page.open_with_setup.click()
    qtbot.waitUntil(lambda: settings_page.open_with_note.text() == 'All audio types open with Audio Multitool.', timeout=5000)
    assert done == [False]


@pytest.fixture
def on_windows(settings_page, monkeypatch):
    """Windows with a made-up registry; ``said['ours']``: the types that open with the app."""
    from app import settings_page as module
    from app.openwith import beside, standard
    said = {'ours': (), 'pages': 0}
    monkeypatch.setattr(module.system, 'IS_MAC', False)
    monkeypatch.setattr(module.system, 'IS_WINDOWS', True)
    monkeypatch.setattr(module.fileassoc, 'windows_paths', lambda: (*launch.program(), PATHS[2]))
    monkeypatch.setattr(standard, 'now', lambda: standard.Now(said['ours'], tuple(e for e in standard.types() if e not in said['ours'])))
    monkeypatch.setattr(beside.Beside.__init__, '__kwdefaults__', {'ask': standard.now, 'page': lambda: None, 'open_page': None})
    monkeypatch.setattr(module.fileassoc, 'open_default_apps', lambda: said.update(pages=said['pages'] + 1))
    yield said
    if beside._open is not None:
        beside._open.close()


def test_settings_registers_opens_windows_own_page_and_counts_along(qtbot, settings_page, on_windows, fake_run_registry):
    from app.openwith import beside
    settings_page.open_with_setup.click()
    qtbot.waitUntil(lambda: beside._open is not None, timeout=5000)
    assert on_windows['pages'] == 1 and fileassoc.windows_state() == 'on'
    assert settings_page.open_with_note.text() == 'No audio type opens with Audio Multitool yet.'
    on_windows['ours'] = ('.mp3', '.flac')
    beside._open.refresh()
    assert beside._open.types['.mp3'].done
    beside._open.close()
    assert settings_page.open_with_note.text() == 'MP3 and FLAC open with Audio Multitool.'
    settings_page.open_with_remove.click()
    assert 'Removed' in settings_page.open_with_note.text() and fileassoc.windows_state() == 'off'
    assert not any('AudioMultitool' in key + name for key, name in fake_run_registry.values)


def test_with_nothing_left_to_choose_windows_page_stays_closed(qtbot, settings_page, on_windows):
    from app.openwith import beside, standard
    on_windows['ours'] = tuple(standard.types())
    settings_page.open_with_setup.click()
    qtbot.waitUntil(lambda: settings_page.open_with_note.text() == 'All audio types open with Audio Multitool.', timeout=5000)
    assert on_windows['pages'] == 0 and beside._open is None


def test_settings_says_plainly_when_setting_up_fails(qtbot, settings_page, monkeypatch):
    from app import settings_page as module
    monkeypatch.setattr(module.system, 'IS_MAC', True)

    def refuse():
        raise MultitoolError('macOS did not accept the app as a choice for audio files.')
    monkeypatch.setattr(module.fileassoc, 'make_standard_mac', lambda stop: refuse())
    settings_page.open_with_setup.click()
    qtbot.waitUntil(lambda: settings_page.open_with_note.text().startswith('That did not work'), timeout=5000)
    assert settings_page.open_with_note.property('role') == 'error' and settings_page.open_with_setup.isEnabled()


def test_the_first_song_is_handed_on_at_once_and_the_rest_of_the_selection_follows(qtbot, monkeypatch):
    """V5.75: no waiting before the first song; copies started together (even arriving much later) only queue."""
    now = 100.0
    monkeypatch.setattr(single, 'time', SimpleNamespace(time=lambda: now))
    incoming = single.Incoming()
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    incoming.add(['/m/3.mp3'], started=99.6)
    assert batches == [(['/m/3.mp3'], False)]                  # at once, before any timer
    incoming.add(['/m/12.mp3'], started=99.7)
    incoming.add(['/m/1.mp3'], started=100.4)                  # started after the handover, but with the selection
    qtbot.waitUntil(lambda: len(batches) == 2, timeout=3000)
    assert batches[1] == (['/m/1.mp3', '/m/12.mp3'], True)
    now = 130.0
    incoming.add(['/m/later.mp3'], started=129.9)              # a new open much later plays
    assert batches[2] == (['/m/later.mp3'], False)


def test_files_wait_while_held_and_go_together_on_release(qtbot):
    incoming = single.Incoming(held=True)
    batches = []
    incoming.ready.connect(lambda paths, more: batches.append((paths, more)))
    incoming.add(['/m/2.mp3'])
    incoming.add(['/m/1.mp3'])
    assert batches == []
    incoming.release()
    assert batches == [(['/m/1.mp3', '/m/2.mp3'], False)]
