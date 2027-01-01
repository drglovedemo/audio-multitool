"""No test of the updates, the setup or the move may open a console window on the screen."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.windowless import PYTHON

HERE = Path(__file__).resolve().parent
WITHOUT_WINDOW = {'start_check', 'check_runs'}        # the app's own, which start a program without a window


def console_starts(source: str) -> list[int]:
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


@pytest.mark.parametrize('file', ['test_update.py', 'test_setup.py', 'test_moving.py', 'test_moving_window.py', 'test_moving_mac.py'])
def test_no_stand_in_runs_with_the_console_python(file):
    assert console_starts((HERE / file).read_text('utf-8')) == [], 'start it with tests.windowless.PYTHON'


def test_the_check_sees_a_console_start():
    assert console_starts('Plan(start=(sys.executable, "a.py"))\nstart_there(command=lambda f: [sys.executable, f])') == [1, 2]
    assert console_starts('Popen([sys.executable], creationflags=1)\nstart_check([sys.executable])') == []


def test_the_windowless_python_is_there():
    assert Path(PYTHON).is_file()
