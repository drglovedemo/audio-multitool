"""packager/release.py: when it refuses, and what the release notes hold. (Nothing here asks GitHub.)"""
import hashlib
import json
import plistlib
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import __version__
from packager import recipe, release, run_tests, windows_build

LOG = """# Changelog

## v.9.1.0 — 2 January 2030
- New.

## v.9.0.1 — 1 January 2030
- Never published.

## v.9.0.0 — 31 December 2029
- Published.

---
Older.
"""


def test_a_tag_on_the_target_is_no_reason_to_refuse():
    assert release.refusal('9.1.0', '', 'abc1234', {'9.0.0'}) == ''
    assert release.refusal('9.1.0', 'abc1234', 'abc1234', {'9.0.0'}) == ''
    assert 'not on the target' in release.refusal('9.1.0', 'def5678', 'abc1234', {'9.0.0'})
    assert 'already released' in release.refusal('9.1.0', 'abc1234', 'abc1234', {'9.1.0'})


def test_the_notes_end_at_the_last_published_version():
    notes = release.notes('9.1.0', {'9.0.0'}, LOG)
    assert notes.startswith('- New.') and 'v.9.0.1' in notes and 'Never published.' in notes
    assert 'v.9.0.0' not in notes and '- Published.' not in notes
    assert release.notes('9.1.0', {'9.0.1'}, LOG) == '- New.\n'
    assert 'Older' not in release.notes('9.1.0', set(), LOG)


# ---------- the whole way, with git and GitHub played ----------

@pytest.fixture
def shop(tmp_path, monkeypatch):
    """Everything in order for a release of this version: ``state`` says what git, GitHub and the records answer, ``state.asked`` what was asked."""
    from app.update import releases
    state = SimpleNamespace(asked=[], untested='', steps={'Run all tests': 'success', 'Build and check': 'success'}, inside=__version__, damaged=False, sent={}, draft=None, listed=[], unknown=[])
    app = tmp_path / 'dist' / release.TOP
    app.mkdir(parents=True)
    (app / f'{release.TOP}.exe').write_bytes(b'program')

    def run(*args, retries=1):
        state.asked.append(args)
        match args:
            case ('git', 'rev-parse', *_): return 'abc1234'
            case ('gh', 'release', 'list', *_): return json.dumps(state.listed)
            case ('gh', 'run', 'view', *_):
                return json.dumps({'workflowName': 'Mac', 'conclusion': 'success', 'headSha': 'abc1234',
                                   'jobs': [{'steps': [{'name': name, 'conclusion': end} for name, end in state.steps.items()]}]})
            case ('gh', 'run', 'download', *_):
                folder = Path(args[args.index('-D') + 1])
                folder.mkdir()
                with zipfile.ZipFile(folder / releases.asset_name(__version__, 'mac'), 'w') as bundle:
                    bundle.writestr(f'{release.TOP}.app/Contents/Info.plist', plistlib.dumps({'CFBundleShortVersionString': state.inside}))
            case ('gh', 'release', 'create', *_):
                state.draft = '--draft' in args
                state.sent = {Path(arg).name: Path(arg).read_bytes() for arg in args if arg.endswith('.zip')}
            case ('gh', 'api', *_):
                return json.dumps([{'tag_name': f'V{__version__}', 'draft': state.draft, 'assets': [
                    {'name': name, 'digest': 'sha256:' + hashlib.sha256(data + b'!' * (state.damaged and 'mac' in name)).hexdigest()}
                    for name, data in state.sent.items()]}])
            case ('gh', 'release', 'edit', _, '--draft=false', *_): state.draft = False
            case ('gh', 'release', 'delete', *_): state.sent = {}
        return ''
    monkeypatch.setattr(release, 'run', run)
    monkeypatch.setattr(release.time, 'sleep', lambda _seconds: None)
    monkeypatch.setattr(release, 'notes', lambda *_args: 'New.\n')
    monkeypatch.setattr(recipe, 'DIST', tmp_path / 'dist')
    monkeypatch.setattr(windows_build, 'problem', lambda *_args: '')
    monkeypatch.setattr(run_tests, 'untested', lambda *_args: state.untested)
    monkeypatch.setattr(run_tests, 'unknown_files', lambda: state.unknown)
    monkeypatch.setattr(release.sys, 'argv', ['release.py', '7'])
    return state


def published(state) -> bool:
    return state.draft is False and bool(state.sent)


def test_a_release_with_everything_in_order_goes_out(shop, capsys):
    release.main()
    assert published(shop) and len(shop.sent) == 2 and 'Released V' in capsys.readouterr().out


def test_nothing_goes_out_when_the_tests_did_not_pass_on_windows(shop, monkeypatch, capsys):
    shop.untested = 'There is no complete test run of these files on Windows.'
    with pytest.raises(SystemExit, match='no complete test run'):
        release.main()
    assert not published(shop)
    monkeypatch.setattr(release.sys, 'argv', ['release.py', '7', '--untested'])        # the owner's choice, and it is said
    shop.steps['Run all tests'] = 'skipped'
    release.main()
    said = capsys.readouterr().out
    assert published(shop) and '--untested' in said and 'no complete test run' in said


def test_a_mac_app_of_another_version_does_not_go_out(shop):
    shop.inside = '1.0.0'
    with pytest.raises(SystemExit, match=r'is version 1\.0\.0, not'):
        release.main()
    assert not published(shop)


def test_other_bytes_at_github_than_were_sent_are_never_public(shop):
    shop.damaged = True
    with pytest.raises(SystemExit, match=r'Nothing was published.*other bytes than were sent: Audio-Multitool-\S+-mac\.zip'):
        release.main()
    assert not published(shop) and not any(args[:3] == ('gh', 'release', 'edit') for args in shop.asked) and not shop.sent      # (the draft is gone)


def test_it_is_a_draft_until_github_has_the_right_bytes(shop):
    release.main()
    steps = [args[1:3] for args in shop.asked if args[:2] in (('gh', 'release'), ('gh', 'api'))]
    created, looked, public = steps.index(('release', 'create')), steps.index(('api', shop_listing(shop))), steps.index(('release', 'edit'))
    assert created < looked < public


def shop_listing(shop):
    return next(args[2] for args in shop.asked if args[:2] == ('gh', 'api'))


def test_a_draft_left_by_an_interrupted_try_makes_room(shop):
    shop.listed = [{'tagName': f'V{__version__}', 'isDraft': True}]
    release.main()
    steps = [args[1:3] for args in shop.asked]
    assert published(shop) and steps.index(('release', 'delete')) < steps.index(('release', 'create'))
    shop.listed = [{'tagName': f'V{__version__}', 'isDraft': False}]
    with pytest.raises(SystemExit, match='already released'):
        release.main()


def test_half_a_mac_download_is_refused(tmp_path):
    archive = tmp_path / 'a.zip'
    archive.write_bytes(b'half')
    assert 'not a whole app' in release.mac_zip_problem(archive, '9.1.0')
    with zipfile.ZipFile(archive, 'w') as bundle:
        bundle.writestr('something else.txt', b'')
    assert 'not a whole app' in release.mac_zip_problem(archive, '9.1.0')


def test_a_file_that_git_ignores_beside_the_code_is_not_built_in(shop):
    shop.unknown = ['assets/skins/stray.jpg']
    with pytest.raises(SystemExit, match=r'git ignores these files.*assets/skins/stray\.jpg'):
        release.main()
    assert not shop.sent
