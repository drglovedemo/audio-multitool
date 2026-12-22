"""The app cannot start (v.8.10.0): the owner gets a message and a file with the details, instead of nothing."""
import json
import os
import subprocess
import sys

import pytest

from app import launch, startfail, texts
from app import main as app_main
from core import language, settings
from core.settings import DEFAULTS, Settings


@pytest.fixture
def boxes(monkeypatch):
    """What the system's message box would show (it is never opened in a test)."""
    shown = []
    monkeypatch.setattr(startfail, '_hidden', lambda: False)
    monkeypatch.setattr(startfail, '_box', lambda title, text: shown.append((title, text)))
    yield shown
    language.use(language.ENGLISH)


def raising(error):
    def start():
        raise error
    return start


def test_a_start_that_works_changes_nothing(boxes):
    assert startfail.run(lambda: 3) == 3 and boxes == []


def test_a_missing_package_says_what_to_run(boxes):
    assert startfail.run(raising(ModuleNotFoundError("No module named 'PySide6'", name='PySide6'))) == 1
    [(title, text)] = boxes
    log = settings.config_path().with_name(startfail.LOG)
    assert title == 'Audio Multitool could not start'
    assert "No module named 'PySide6'" in text and 'pip install -r requirements-lock.txt' in text
    assert str(launch.ROOT) in text and str(log) in text
    assert 'Traceback' in log.read_text('utf-8') and 'PySide6' in log.read_text('utf-8')


def test_a_packaged_copy_says_where_to_download(boxes, monkeypatch):
    monkeypatch.setattr(launch, 'packaged', lambda: True)
    startfail.run(raising(ImportError('DLL load failed')))
    assert 'https://github.com/' in boxes[0][1] and 'pip install' not in boxes[0][1]


def test_another_error_names_the_settings_file_in_the_owners_language(boxes):
    path = settings.config_path()
    path.write_text(json.dumps({'language': 'es-MX', 'output_root': 5}), 'utf-8')
    startfail.run(raising(TypeError('x')))
    assert boxes[0][0] == 'Audio Multitool no pudo iniciar' and str(path) in boxes[0][1]


def test_it_is_said_even_when_no_file_can_be_written_and_no_text_loaded(boxes, monkeypatch):
    monkeypatch.setattr(startfail, '_settings_file', raising(OSError('no')))
    startfail.run(raising(ValueError('odd')))
    assert 'ValueError: odd' in boxes[0][1]


def test_no_box_in_the_start_up_check_or_off_screen(monkeypatch):
    monkeypatch.setattr(startfail, '_box', lambda *a: pytest.fail('a box nobody can close'))
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    startfail.run(raising(ValueError('x')))
    monkeypatch.delenv('QT_QPA_PLATFORM')
    monkeypatch.setenv('AUDIO_MULTITOOL_CHECK', 'report.json')
    startfail.run(raising(ValueError('x')))


def test_a_copy_that_failed_takes_no_songs_from_the_next_start(monkeypatch, qapp):
    from app import handover, single
    stopped = []
    monkeypatch.setattr(handover, 'send', lambda *a, **k: False)
    monkeypatch.setattr(single, 'claim', lambda *a, **k: (False, None))
    monkeypatch.setattr(single.Incoming, 'stop_listening', lambda self: stopped.append(True))
    monkeypatch.setattr(app_main, 'open_window', raising_any(RuntimeError('no window')))
    with pytest.raises(RuntimeError):
        app_main.main(['run.pyw'])
    assert stopped == [True]


def raising_any(error):
    def start(*args, **kwargs):
        raise error
    return start


def test_run_pyw_itself_reports_a_failed_start(tmp_path):
    """The real file, in a copy of the project without its code: 'app.main' cannot be loaded."""
    root = tmp_path / 'copy'
    for name in ('run.pyw', 'app/__init__.py', 'app/startfail.py'):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((launch.ROOT / name).read_bytes())
    done = subprocess.run([sys.executable, str(root / 'run.pyw')], capture_output=True, text=True, timeout=60,
                          env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'},
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    assert done.returncode == 1 and 'Audio Multitool could not start' in done.stderr and 'app.main' in done.stderr


# ----- wrong values in settings.json no longer stop the start -----
@pytest.mark.parametrize('name', [name for name, value in DEFAULTS.items() if value is not None])
def test_a_value_of_the_wrong_kind_gives_the_standard_one(tmp_path, name):
    path = tmp_path / 'settings.json'
    wrong = 'x' if not isinstance(DEFAULTS[name], str) else 5
    path.write_text(json.dumps({name: wrong, 'language': 'es-MX', 'player': {'volume': 5}}), 'utf-8')
    store = Settings(path)
    assert store.get(name) == DEFAULTS[name]
    assert store.get('language') == 'es-MX' and store.get('player') == {'volume': 5}
    assert store.problem == ('values', None, name)


def test_usable_and_empty_values_are_no_problem(tmp_path):
    path = tmp_path / 'settings.json'
    saved = {'update_checked': 12.5, 'cookies_browser': None, 'update_found': {'version': '9'}, 'tool_paths': {'ffmpeg': 'f'}}
    path.write_text(json.dumps(saved), 'utf-8')
    store = Settings(path)
    assert store.problem is None and store.get('update_checked') == 12.5 and store.get('cookies_browser') == ''
    assert store.get('tool_paths') == {'ffmpeg': 'f', 'ffprobe': '', 'yt-dlp': ''}


@pytest.mark.gui
def test_the_window_opens_with_wrong_values_and_says_so_once(qtbot):
    from app.window import MainWindow
    path = settings.config_path()
    path.write_text(json.dumps({'parallel_files': 'x', 'output_root': 5, 'language': 'en'}), 'utf-8')
    settings.reset()
    settings.current().set('output_root', str(path.parent / 'Output'))      # (never the real Music folder)
    window = MainWindow()
    qtbot.addWidget(window)
    window.report_settings_problem()
    assert window.bottom_bar._message == texts.SETTINGS_WRONG_VALUES.format(names='parallel_files, output_root')
    assert Settings(path).problem is None
