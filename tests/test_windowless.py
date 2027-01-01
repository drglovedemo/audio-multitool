"""Nothing in this project may open a console window on the screen: not the app, and no test, build or measuring script either (1 January 2027).

On Windows a console program (python.exe, ffmpeg, git, powershell) gets a console window of its own when it is started without CREATE_NO_WINDOW by
something that has no console, when it is started with DETACHED_PROCESS, and by PowerShell's Start-Process. Windows Terminal then shows it over whatever
the person is doing. So these rules hold for every Python file here:
- every ``subprocess`` call has ``creationflags`` (or hands on ``**options`` that hold them);
- DETACHED_PROCESS, CREATE_NEW_CONSOLE and, in a script for PowerShell, Start-Process are not used;
- what stands in for the app, which is started as the app is, runs with ``tests.windowless.PYTHON``.
"""
from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app import launch
from tests.windowless import PYTHON

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ('app', 'core', 'design', 'packager', 'perf', 'tests', 'tools')
STARTS = {'run', 'Popen', 'call', 'check_call', 'check_output'}
NEVER = {'DETACHED_PROCESS', 'CREATE_NEW_CONSOLE'}
ONLY_MAC = {'packager/mac_build.py', 'packager/mac_icon.py', 'tests/test_moving_mac.py'}
MAC_PROGRAMS = ('/', 'osascript', 'ditto', 'system.LSREGISTER')
# Places that start a program given to them without a window; ``sys.executable`` may be handed to these.
WITHOUT_WINDOW = {'start_check', 'check_runs'}
STAND_INS = ('test_update.py', 'test_setup.py', 'test_moving.py', 'test_moving_window.py')


def python_files():
    found = [path for folder in FOLDERS for path in sorted((ROOT / folder).rglob('*.py'))] + [ROOT / 'conftest.py', ROOT / 'run.pyw']
    return [path for path in found if path != Path(__file__).resolve()]         # (the examples of what is not allowed are in here)


def window_starts(source: str) -> list[str]:
    """What in this source could open a console window, as 'line: what'."""
    found = []
    for node in ast.walk(ast.parse(source)):
        name = getattr(node, 'attr', getattr(node, 'id', None))
        if name in NEVER:
            found.append(f'{node.lineno}: {name}')
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.search(r'^[^#\n]*Start-Process\s+-', node.value, re.MULTILINE):
            found.append(f'{node.lineno}: Start-Process (use ProcessStartInfo with CreateNoWindow)')
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in STARTS or ast.unparse(node.func.value) != 'subprocess' or not node.args:
            continue
        first = node.args[0].elts[0] if isinstance(node.args[0], ast.List) and node.args[0].elts else node.args[0]
        program = first.value if isinstance(first, ast.Constant) else ast.unparse(first)
        if str(program).startswith(MAC_PROGRAMS) or any(word.arg in ('creationflags', 'start_new_session', None) for word in node.keywords):
            continue
        found.append(f'{node.lineno}: subprocess.{node.func.attr} without creationflags')
    return found


def console_stand_ins(source: str) -> list[int]:
    """The lines that use ``sys.executable`` other than in a call with ``creationflags`` or in one of ``WITHOUT_WINDOW``."""
    found = []

    def look(node, safe: bool):
        if isinstance(node, ast.Call):
            name = getattr(node.func, 'attr', getattr(node.func, 'id', ''))
            safe = safe or name in WITHOUT_WINDOW or any(word.arg == 'creationflags' for word in node.keywords)
        if isinstance(node, ast.Attribute) and ast.unparse(node) == 'sys.executable' and not safe:
            found.append(node.lineno)
        for child in ast.iter_child_nodes(node):
            look(child, safe)
    look(ast.parse(source), False)
    return found


def test_nothing_here_starts_a_program_that_could_open_a_console_window():
    found = {path.relative_to(ROOT).as_posix(): window_starts(path.read_text('utf-8')) for path in python_files()}
    assert {name: where for name, where in found.items() if where and name not in ONLY_MAC} == {}, \
        "add creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)"


@pytest.mark.parametrize('file', STAND_INS)
def test_no_stand_in_runs_with_the_console_python(file):
    assert console_stand_ins((ROOT / 'tests' / file).read_text('utf-8')) == [], 'start it with tests.windowless.PYTHON'


def test_the_checks_see_what_they_look_for():
    assert window_starts('subprocess.run(["git"])\nflags = subprocess.DETACHED_PROCESS') == ['1: subprocess.run without creationflags', '2: DETACHED_PROCESS']
    assert window_starts('subprocess.run(["git"], creationflags=1)\nsubprocess.Popen(args, **options)\nsubprocess.run(["/bin/ps"])') == []
    assert window_starts('SCRIPT = "if (1) {\\n  $p = Start-Process -FilePath $app"') == ['1: Start-Process (use ProcessStartInfo with CreateNoWindow)']
    assert console_stand_ins('Plan(start=(sys.executable, "a.py"))\nstart_there(command=lambda f: [sys.executable, f])') == [1, 2]
    assert console_stand_ins('Popen([sys.executable], creationflags=1)\nstart_check([sys.executable])') == []


def test_the_windowless_python_is_there():
    assert Path(PYTHON).is_file()


@pytest.mark.skipif(os.name != 'nt', reason='console windows are a Windows matter')
def test_a_console_program_the_app_starts_on_its_own_shows_no_window(tmp_path):
    """The real thing: ``launch.on_its_own`` with the console python, which says itself whether its console can be seen."""
    told = tmp_path / 'told.txt'
    code = ('import ctypes, os, sys; window = ctypes.windll.kernel32.GetConsoleWindow(); '
            'open(sys.argv[1] + ".new", "w").write(str(bool(ctypes.windll.user32.IsWindowVisible(window)))); os.replace(sys.argv[1] + ".new", sys.argv[1])')
    started = launch.on_its_own([sys.executable, '-c', code, str(told)])
    assert started.wait(timeout=60) == 0
    end = time.monotonic() + 10
    while not told.exists() and time.monotonic() < end:
        time.sleep(0.05)
    assert told.read_text() == 'False'
    assert subprocess.CREATE_NO_WINDOW          # (what makes it so)
