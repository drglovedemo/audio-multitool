"""packager/mac_build.py and the part of release.py that takes its app. (Nothing here builds, uploads or asks GitHub.)"""
import hashlib

from packager import mac_build, release, run_tests


def test_only_a_python_for_older_macs_too_may_build():
    good = mac_build.python_problem('3.15.1', '3.15', '10.15', 'arm64')
    assert good == '' and mac_build.python_problem('3.15.1', '3.15', '14.0', 'arm64') == ''
    assert 'Homebrew' in mac_build.python_problem('3.15.1', '3.15', '26.0', 'arm64')
    assert 'Homebrew' in mac_build.python_problem('3.15.1', '3.15', None, 'arm64')
    assert 'built with 3.15' in mac_build.python_problem('3.14.2', '3.15', '10.15', 'arm64')
    assert 'Apple silicon' in mac_build.python_problem('3.15.1', '3.15', '10.15', 'x86_64')


def test_only_the_files_on_main_are_built():
    assert mac_build.tree_problem('', 'a', 'a') == ''
    assert 'changes' in mac_build.tree_problem(' M app/window.py', 'a', 'a')
    assert 'git pull' in mac_build.tree_problem('', 'a', 'b')


def test_names_of_this_computer_in_the_app_are_found(tmp_path):
    (tmp_path / 'lib').mkdir()
    (tmp_path / 'lib' / 'clean.bin').write_bytes(b'\x00/usr/lib\x00')
    assert mac_build.names_in(tmp_path, ['/Users/somebody', '']) == []
    (tmp_path / 'lib' / 'told.bin').write_bytes(b'\x00/Users/somebody/project/a.py\x00')
    assert [name.replace('\\', '/') for name in mac_build.names_in(tmp_path, ['/Users/somebody'])] == ['lib/told.bin']


def test_the_release_takes_only_the_same_files_and_a_whole_download(tmp_path):
    archive = tmp_path / 'Audio-Multitool-9.1.0-mac.zip'
    archive.write_bytes(b'the app')
    paper = mac_build.label('9.1.0', 'tree1', archive, '3.15.1')
    assert paper['sha256'] == hashlib.sha256(b'the app').hexdigest()
    assert release.macbook_problem(paper, '9.1.0', 'tree1', archive) == ''
    assert 'version' in release.macbook_problem(paper, '9.2.0', 'tree1', archive)
    assert 'different files' in release.macbook_problem(paper, '9.1.0', 'tree2', archive)
    archive.write_bytes(b'half')
    assert 'whole' in release.macbook_problem(paper, '9.1.0', 'tree1', archive)
    archive.unlink()
    assert 'whole' in release.macbook_problem(paper, '9.1.0', 'tree1', archive)


def test_the_windows_half_is_enough():
    jobs = [{'name': 'Build (windows-latest)', 'conclusion': 'success'}, {'name': 'Build (macos-latest)', 'conclusion': ''}]
    assert release.windows_ready({'jobs': jobs})
    jobs[0]['conclusion'] = 'failure'
    assert not release.windows_ready({'jobs': jobs})
    assert mac_build.draft_tag('9.1.0') == 'mac-build-9.1.0'


def test_every_test_file_is_in_exactly_one_part():
    names = run_tests.files()
    parts = run_tests.split(names, 5)
    assert len(parts) == 5 and sorted(name for part in parts for name in part) == names and len(names) > 100
    assert next(part for part in parts if run_tests.FIRST in part)[0] == run_tests.FIRST
    assert run_tests.split(['a', 'b'], 5) == [['a'], ['b']]


def test_the_result_is_read_from_pytests_own_words():
    said = """..F.
FAILED tests/test_a.py::test_b[one - two] - assert 1 == 2
ERROR tests/test_c.py::test_d
1 failed, 12 passed, 1 error in 3.21s"""
    assert run_tests.passed_in(said) == 12 and run_tests.passed_in('no tests ran') == 0
    assert run_tests.failed_in(said) == ['tests/test_a.py::test_b[one - two]', 'tests/test_c.py::test_d']


def test_github_tests_only_on_request_and_for_others():
    text = (run_tests.ROOT / '.github' / 'workflows' / 'tests.yml').read_text('utf-8')
    head = text[text.index('\non:'):text.index('permissions:')]
    assert 'pull_request:' in head and 'workflow_dispatch:' in head and 'push:' not in head
