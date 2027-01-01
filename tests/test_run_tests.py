"""packager/run_tests.py: what it says about a run, and the record release.py asks for. Small projects of their own; git is played."""
import json
import subprocess
from collections import Counter

import pytest

from packager import covered, run_tests

GOOD = 'def test_a():\n    pass\n'
TREE = 'tree1'


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A project with one test, whose files are all committed."""
    root = tmp_path / 'project'
    (root / 'tests').mkdir(parents=True)
    (root / 'tools').mkdir()
    (root / 'tests' / 'test_one.py').write_text(GOOD)
    (root / 'requirements-lock.txt').write_text('')
    (root / 'pytest.ini').write_text('[pytest]\naddopts = -p no:cacheprovider\n')
    said = {'ls-files': lambda args: '' if '--others' in args else 'tests/test_one.py\0', 'rev-parse': lambda args: TREE + '\n',
            'status': lambda args: '', 'worktree': lambda args: f'worktree {root.as_posix()}\nHEAD abc\n'}
    monkeypatch.setattr(run_tests, 'ROOT', root)
    monkeypatch.setattr(run_tests, 'PAPER', root / 'dist' / 'tests.json')
    monkeypatch.setattr(run_tests, 'git', lambda *args: said[args[0]](args))
    return root


@pytest.fixture
def git(project, monkeypatch):
    """What git answers from now on: {command: answer}."""
    answers, before = {}, run_tests.git
    monkeypatch.setattr(run_tests, 'git', lambda *args: answers[args[0]](args) if args[0] in answers else before(*args))
    return answers


def paper():
    return run_tests.read(run_tests.PAPER)


def test_a_complete_run_leaves_a_record_of_what_was_tested(project, capsys):
    (project / 'tests' / 'test_two.py').write_text("import pytest\ndef test_b():\n    pytest.skip('not here')\n")
    assert run_tests.main([]) == 0
    found = paper()
    assert (found['passed'], found['skipped'], found['retried'], found['files'], found['deselected']) == (1, 1, [], 2, 0)
    assert run_tests.problem(found, found['version'], TREE, found['platform'], found['python']) == ''
    said = capsys.readouterr().out
    assert 'All 1 tests passed' in said and 'each on the first try' in said and '1  not here' in said and 'does not count' not in said


def test_a_pass_on_the_second_try_is_said_and_written_down(project, capsys):
    (project / 'tests' / 'test_one.py').write_text(
        "from pathlib import Path\ndef test_a():\n    been = Path(__file__).with_name('been')\n    first = not been.exists()\n"
        "    been.touch()\n    assert not first, 'the first time'\n")
    assert run_tests.main([]) == 0
    said = capsys.readouterr().out
    assert 'only on the second try' in said and 'the first time' in said and '1 of them' in said
    assert paper()['retried'] == ['tests/test_one.py::test_a'] and paper()['passed'] == 1


def test_a_failure_leaves_no_record_also_not_the_last_ones(project):
    assert run_tests.main([]) == 0 and paper()
    (project / 'tests' / 'test_one.py').write_text('def test_a():\n    assert False\n')
    assert run_tests.main([]) == 1 and not run_tests.PAPER.exists()


def test_what_is_left_out_on_the_second_try_did_not_pass(project):
    (project / 'tests' / 'test_one.py').write_text(
        "from pathlib import Path\nimport pytest\ndef test_a():\n    been = Path(__file__).with_name('been')\n    if been.exists():\n"
        "        pytest.skip('now')\n    been.touch()\n    assert False\n")
    assert run_tests.main([]) == 1 and not run_tests.PAPER.exists()


def test_settings_of_pytest_from_outside_do_not_make_all_tests_fewer(project, monkeypatch):
    (project / 'tests' / 'test_one.py').write_text(GOOD + 'def test_b():\n    pass\n')
    monkeypatch.setenv('PYTEST_ADDOPTS', '-k test_a')
    assert run_tests.main([]) == 0 and paper()['passed'] == 2


def test_changes_that_are_not_committed_do_not_count(git, capsys):
    git['status'] = lambda args: ' M app/window.py'
    assert run_tests.main([]) == 0 and not run_tests.PAPER.exists()
    assert 'does not count for a release: there are changes here that are not committed' in capsys.readouterr().out


def test_a_file_written_during_the_run_does_not_count_even_with_the_same_words(project, capsys):
    (project / 'tests' / 'test_one.py').write_text(
        'import os\ndef test_a():\n    os.utime(__file__, (4_000_000_000, 4_000_000_000))\n')
    assert run_tests.main([]) == 0 and not run_tests.PAPER.exists()
    assert 'changed while the tests ran' in capsys.readouterr().out


def test_a_picture_that_git_ignores_does_not_count(git, capsys):
    git['ls-files'] = lambda args: ('assets/new.jpg\0app/a.pyc\0assets/Audio Multitool.ico\0' if '--others' in args else '')
    assert run_tests.main([]) == 0 and not run_tests.PAPER.exists()
    said = capsys.readouterr().out
    assert 'assets/new.jpg' in said and '.pyc' not in said and '.ico' not in said


def test_a_copy_without_git_runs_the_tests_all_the_same(project, monkeypatch, capsys):
    def none(*_args):
        raise subprocess.CalledProcessError(128, 'git')
    monkeypatch.setattr(run_tests, 'git', none)
    assert run_tests.main([]) == 0 and not run_tests.PAPER.exists() and 'has no git' in capsys.readouterr().out


def test_the_parts_open_no_window_and_go_behind_other_programs(project, monkeypatch):
    real, flags = subprocess.Popen, []
    monkeypatch.setattr(run_tests.subprocess, 'Popen', lambda *a, **k: flags.append(k['creationflags']) or real(*a, **k))
    (project / 'tests' / 'test_one.py').write_text('def test_a():\n    assert False\n')
    assert run_tests.main([]) == 1
    assert flags == [run_tests.BEHIND, run_tests.BEHIND]                    # the parts, and the second try
    if hasattr(subprocess, 'CREATE_NO_WINDOW'):
        assert run_tests.BEHIND == subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS


def test_the_real_recycle_bin_only_on_request(project, monkeypatch):
    (project / 'tests' / 'test_one.py').write_text(
        f"import os, pytest\ndef test_a():\n    if {run_tests.REAL_BIN!r} not in os.environ:\n        pytest.skip('no bin')\n")
    monkeypatch.setenv(run_tests.REAL_BIN, '1')             # left over from before: does not count
    assert run_tests.main([]) == 0 and paper()['skipped'] == 1
    assert run_tests.main(['--recycle-bin']) == 0 and paper()['skipped'] == 0


def test_which_record_counts():
    good = {'version': '9.1.0', 'tree': TREE, 'platform': 'win32', 'python': '3.15.1', 'passed': 9, 'files': len(run_tests.files()), 'deselected': 0}

    def problem(**other):
        return run_tests.problem(good | other, '9.1.0', TREE, 'win32', '3.15')
    assert problem() == ''
    for other, word in [({'version': '9.0.0'}, 'other files'), ({'tree': 'tree2'}, 'other files'), ({'platform': 'darwin'}, 'did not run on Windows'),
                        ({'python': '3.14.2'}, 'Python 3.14.2'), ({'deselected': 3}, 'not of all'), ({'passed': 0}, 'not of all'), ({'files': 2}, 'not of all')]:
        assert word in problem(**other) and 'python packager/run_tests.py' in problem(**other), other
    assert 'no complete test run' in run_tests.problem({}, '9.1.0', TREE, 'win32')
    assert 'on the Mac' in run_tests.problem({}, '9.1.0', TREE, 'darwin')
    # the branch was tested in a work folder of its own, something older here: one that fits is enough
    assert run_tests.untested('9.1.0', TREE, 'win32', '3.15', [good | {'tree': 'old'}, good]) == ''
    assert 'other files' in run_tests.untested('9.1.0', TREE, 'win32', '3.15', [good | {'tree': 'old'}])
    assert 'no complete test run' in run_tests.untested('9.1.0', TREE, 'win32', '3.15', [])


def test_records_of_gits_other_work_folders_are_found(project, git, tmp_path):
    other = tmp_path / 'branch'
    (other / 'dist').mkdir(parents=True)
    (other / 'dist' / 'tests.json').write_text(json.dumps({'tree': 'there'}))
    (project / 'dist').mkdir()
    (project / 'dist' / 'tests.json').write_text('half a fil')               # damaged: as if it were not there
    git['worktree'] = lambda args: f'worktree {project.as_posix()}\nHEAD a\n\nworktree {other.as_posix()}\nHEAD b\nbranch refs/heads/x\n'
    assert run_tests.papers() == [{'tree': 'there'}]


def test_other_packages_than_the_app_is_built_with_are_named():
    have = {'one': '1.0', 'two': '2.1'}

    def installed(name):
        if name not in have:
            raise run_tests.metadata.PackageNotFoundError(name)
        return have[name]
    lock = '# Packages\none==1.0\ntwo==2.0      # why\nthree==3.0\nfour==4.0 ; sys_platform == "nowhere"\n'
    assert run_tests.other_packages(lock, installed) == ['two 2.1 instead of 2.0', 'three missing instead of 3.0']


def test_reasons_are_counted_over_all_parts():
    said = r"""SKIPPED [6] tests\test_a.py:12: Windows only
SKIPPED [1] tools\x y\test_b.py:3: needs: a colon
SKIPPED [2] tests\test_c.py:9: Windows only
1 passed, 9 skipped, 4 deselected in 1.0s"""
    assert run_tests.skipped_in(said) == Counter({'Windows only': 8, 'needs: a colon': 1})
    assert run_tests.number_in(said, 'deselected') == 4 and run_tests.number_in('1 passed', 'deselected') == 0
    assert run_tests.failed_in('FAILED a.py::b - x\nERROR a.py::b - y\n') == ['a.py::b']


def test_coverage_names_the_lines_no_test_went_through(project, monkeypatch, capsys):
    packages = covered.packages()
    if packages is None:
        pytest.skip('coverage.py is not here (python packager/quality.py makes its environment)')
    (project / 'core').mkdir()
    (project / 'core' / 'safety.py').write_text('def used():\n    return 1\n\n\ndef unused():\n    return 2\n')
    (project / 'tests' / 'test_one.py').write_text('from core.safety import used\ndef test_a():\n    assert used() == 1\n')
    (project / 'pytest.ini').write_text('[pytest]\npythonpath = .\naddopts = -p no:cacheprovider\n')
    monkeypatch.setattr(covered, 'ROOT', project)
    monkeypatch.setattr(covered, 'packages', lambda: packages)
    assert run_tests.main(['--coverage']) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if 'safety.py' in line)
    assert line.split() == ['core\\safety.py' if '\\' in line else 'core/safety.py', '4', '1', '75%', '6']
    assert not run_tests.PAPER.exists()                                     # (slower: a release asks for a plain run)


def test_without_coverage_py_nothing_runs_and_it_is_said(project, monkeypatch, capsys):
    monkeypatch.setattr(covered, 'packages', lambda: None)
    assert run_tests.main(['--coverage']) == 2 and 'python packager/quality.py' in capsys.readouterr().out


@pytest.mark.parametrize('stop', ['raise KeyboardInterrupt', "pytest.exit('enough')"])
def test_a_part_that_stops_after_a_failure_is_not_all_tests(project, capsys, stop):
    """It named a failure, which then passed on its own; the tests after the stop, one of them always red, were never heard of."""
    (project / 'tests' / 'test_one.py').write_text(
        "import pytest\nfrom pathlib import Path\ndef test_flaky():\n    been = Path(__file__).with_name('been')\n    first = not been.exists()\n"
        f"    been.touch()\n    assert not first\ndef test_stops():\n    {stop}\ndef test_red():\n    assert False\n")
    assert run_tests.main([]) == 1
    assert 'stopped before its end' in capsys.readouterr().out and paper() == {}


def test_what_counts_as_stopped_early():
    failed = 'FAILED tests/test_one.py::test_a - assert 0\n1 failed in 0.1s'
    assert not run_tests.stopped_early(0, '3 passed') and not run_tests.stopped_early(1, failed)
    assert run_tests.stopped_early(1, 'no name of a test') and run_tests.stopped_early(2, failed) and run_tests.stopped_early(3221225477, failed)
    assert run_tests.stopped_early(1, failed + '\n!!!!!!!!!! stopping after 1 failures !!!!!!!!!!')


def test_after_a_crash_it_says_where_that_was():
    said = ('.' * 400 + 'Fatal Python error: Segmentation fault\n\nCurrent thread 0x1 (most recent call first):\n  File "tests/test_one.py", line 7 in test_a\n'
            + '  File "x.py", line 1 in y\n' * 90 + '\nExtension modules: ' + 'numpy.core, ' * 500)
    told = run_tests.last_words(-11, said)
    assert told.startswith('(code -11)') and 'line 7 in test_a' in told and 'numpy.core' not in told
    assert run_tests.last_words(3, 'x' * 5000).endswith('x' * 1500) and len(run_tests.last_words(3, 'x' * 5000)) < 1600
