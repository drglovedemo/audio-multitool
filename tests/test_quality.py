"""packager/quality.py: what it finds, what it leaves alone, and that "could not be checked" never counts as fine. Needs no internet and none of its programs."""
import json
import re
import zipfile

import pytest

from packager import quality
from packager.quality import A_HOME, A_MAIL, AN_ADDRESS, FOUND, NOT_CHECKED, OK, SECRET, THIS, WRITTEN

# Put together here, so that this file itself holds nothing that looks private.
TOKEN = 'ghp' + '_' + 'a1B2' * 9
KEY = '-----BEGIN ' + 'PRIVATE KEY'


@pytest.mark.parametrize('line, kind', [
    (f'x = {TOKEN}', SECRET), (KEY + '-----', SECRET), ('key: ' + 'sk-' + 'ant-api03-' + 'x' * 30, SECRET),
    ('https://' + 'joe:s3cret' + '@localhost/a', WRITTEN), ('pass' + 'word = "correct-horse-battery"', WRITTEN),
    ('write to joe.bloggs' + '@' + 'gmail.com', A_MAIL), ('C:' + r'\Users\joe\Music', A_HOME), ('/Users' + '/joe/Music', A_HOME),
    ('"C:' + r'\\Users\\joe\\x"', A_HOME), ('http://192.168.' + '0.17/', AN_ADDRESS), ('10.0.' + '0.5', AN_ADDRESS),
    (r'D:\old\JoePC\x', THIS), ('/mnt/joepc/', THIS)])
def test_private_things_are_found_and_not_repeated(line, kind):
    assert quality.private_in('first\n' + line, ['joepc']) == [(2, kind)]


@pytest.mark.parametrize('line', [
    'Co-Authored-By: Somebody <noreply@anthropic.com>', '12345+name@users.noreply.github.com', 'git@github.com:a/b.git', 'me@example.com',
    '@pytest.mark.parametrize', '+@pytest.fixture', '/Users/somebody/Music', r'C:\Users\<name>\Music', '%USERPROFILE%', 'version 10.0.22621.1',
    '127.0.0.1', 'https://site.net/a:b', "token = ''", 'password = os.environ["SOMETHING_LONG"]', 'joepcs and ajoepc', 'task-list-with-many-words-in-it'])
def test_ordinary_lines_are_left_alone(line):
    assert quality.private_in(line, ['joepc']) == []


def test_this_projects_files_hold_nothing_private():
    """The real ones, as git has them now: a slip shows in the tests even if nobody ran quality.py. The place is said, never the thing itself."""
    done = quality.run('git', 'ls-files', '-z')
    if done.returncode:
        pytest.skip('not a git folder')
    assert quality.private_files(done.stdout.split('\0')[:-1], []) == []


def test_every_accepted_place_is_still_there():
    """An exception that is no longer needed would hide the next mistake in that file."""
    for path, kind in quality.ACCEPTED:
        assert kind in {found for _line, found in quality.private_in((quality.ROOT / path).read_text('utf-8'), [])}, path


def test_what_goes_out_is_looked_through_also_inside_a_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(quality.getpass, 'getuser', lambda: 'joebloggs')
    app = tmp_path / 'App'
    (app / 'lib').mkdir(parents=True)
    (app / 'lib' / 'qt.dll').write_bytes(b'\0\1' + KEY.encode() + b'-----\0 not a key, only how one begins; help@qt.example.org, D:\\Users' + b'\\build\\')
    assert quality.look(app).state == OK
    (app / 'lib' / 'told.pyc').write_bytes(b'\0c:\\users\\' + b'\\joebloggs\\x')
    (app / 'token.bin').write_bytes(b'\0' + TOKEN.encode())
    (app / 'key.pem').write_bytes(KEY.encode() + b'-----\n' + b'Ab3/' * 16)
    with zipfile.ZipFile(tmp_path / 'App.zip', 'w') as packed:
        for file in app.rglob('*'):
            packed.write(file, file.relative_to(tmp_path))
    for path in (app, tmp_path / 'App.zip'):
        said = quality.look(path)
        assert said.state == FOUND
        assert {re.split(r'[\\/]', line)[-1] for line in said.lines} == {f'key.pem: {SECRET}', f'told.pyc: {THIS}', f'token.bin: {SECRET}'}
    assert quality.look(app / 'token.bin').state == FOUND


@pytest.mark.parametrize('message, wanted', [
    ('"eq" is unknown import symbol', True), ('"save_optionz" is not a known attribute of module "tools.player.logic"', True),
    ('Import "tools.gone" could not be resolved', True), ('Import "PySide6.QtCore" could not be resolved', False),
    ('Expected 1 positional argument', True), ('No parameter named "wrong"', True), ('Cannot access attribute "typo" for class "OutputGuard"', True),
    ('Cannot access attribute "setText" for class "object"', False), ('Cannot assign to attribute "job" for class "Thread"', False),
    ('No overloads for "__init__" match the provided arguments\n  Argument types: (str)', False)])
def test_what_pyright_says(message, wanted):
    assert quality.real(message) is wanted


def answer(name, *holes):
    return {'name': name, 'version': '1.0', 'vulns': [{'id': hole, 'aliases': ['CVE-1'], 'fix_versions': ['1.1']} for hole in holes]}


def test_the_audit_says_what_it_has_no_answer_for():
    said = json.dumps({'dependencies': [answer('some-package', 'PYSEC-1', 'PYSEC-1'), {'name': 'other', 'skip_reason': 'not on PyPI'}, answer('fine')]})
    found, unsure = quality.read_audit(said, {'Some_Package': '1.0', 'other': '1.0', 'fine': '1.0', 'forgotten': '2.0'})
    assert found == ['Some_Package 1.0: PYSEC-1 CVE-1; put right in: 1.1']
    assert unsure == ['other 1.0: no answer', 'forgotten 2.0: no answer']


def test_without_internet_nothing_is_called_fine(monkeypatch):
    asked = []

    def no_internet(*args, **_more):
        asked.append([line for line in args[args.index('-r') + 1].read_text('utf-8').splitlines()])
        return quality.subprocess.CompletedProcess(args, 1, '', 'ConnectionError: no route')
    monkeypatch.setattr(quality, 'run', no_internet)
    assert quality.holes('python').state == NOT_CHECKED
    assert all(re.fullmatch(r'[\w.-]+==[\w.]+', line) for line in asked[0])         # names and versions: nothing else goes out


def test_a_check_that_breaks_off_is_not_fine(capsys):
    def broken():
        raise OSError('gone')
    assert quality.report([quality.Result('a', OK), quality.carefully(broken, 'b')]) == 1
    assert 'NOT CHECKED  b' in capsys.readouterr().out
    assert quality.report([quality.Result('a', OK)]) == 0


def test_programs_start_without_a_window_and_their_versions_are_pinned():
    if quality.os.name == 'nt':
        assert quality.HIDDEN & quality.subprocess.CREATE_NO_WINDOW
    lines = [line.split('#')[0].strip() for line in quality.PINS.read_text('utf-8').splitlines()]
    assert all(re.fullmatch(r'[\w.-]+==[\w.]+', line) for line in lines if line)
    mac_only = quality.pinned((quality.ROOT / 'packager/requirements-build.txt').read_text('utf-8'))
    assert 'macholib' in mac_only and 'pefile' in mac_only          # both systems' packages are asked about on either one
