"""Settings → Advanced → Run tests: building the pytest command and reading its output.

These never start pytest themselves (that would run the tests inside the tests).
"""
import pytest

from app import selftest
from core.errors import MultitoolError


def test_command_per_suite():
    args = selftest.command('Library & Tags')
    assert args[1:4] == ['-m', 'pytest', 'tools/library/tests'] and '--online' not in args
    assert '--online' in selftest.command('All tools', online=True)
    for suite, folders in selftest.SUITES.items():
        for folder in folders:
            assert (selftest.ROOT / folder).is_dir(), (suite, folder)
    with pytest.raises(MultitoolError):
        selftest.command('Nope')


def test_parse_result_lines():
    assert selftest.parse_line('tools/library/tests/test_library.py::test_save PASSED            [ 42%]') == \
        ('tools/library/tests/test_library.py::test_save', 'PASSED', 42)
    assert selftest.parse_line('tests/test_tags.py::test_x[mp3] FAILED [100%]') == \
        ('tests/test_tags.py::test_x[mp3]', 'FAILED', 100)
    assert selftest.parse_line('tests/test_a.py::test_b SKIPPED (needs --online)  [  3%]') == \
        ('tests/test_a.py::test_b', 'SKIPPED', 3)
    assert selftest.parse_line('collecting ... collected 168 items') is None


def test_parse_summary():
    assert selftest.parse_summary('===== 2 failed, 150 passed, 3 skipped in 95.12s (0:01:35) =====') == \
        '2 failed, 150 passed, 3 skipped in 95.12s (0:01:35)'
    assert selftest.parse_summary('============ FAILURES ============') is None
