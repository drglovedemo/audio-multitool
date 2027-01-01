"""v.8.10.0: the app's own programs can be repaired and updated from Settings → Programs and the setup window, and
yt-dlp's age is shown in words.

Built on ``tests/test_setup.py``: downloads come from its fake ``Web`` and the stand-in programs live in the test's own
settings folder. Nothing here uses the internet or starts a real program.
"""
import datetime
import os
import shutil
from pathlib import Path

import pytest

from app.setup import install, texts
from core import programs, proc, settings, system
from core.errors import Cancelled, ProcessFailed, TooSlow
from core.jobs import DONE
# (fixtures and helpers of the setup tests; the fixtures are used by name)
from tests.test_setup import (FFMPEG_ZIP, LATEST, PINNED, FakeWeb, a_zip, empty_path, ffmpeg_web,  # noqa: F401
                              fake_install, finished, folder_web, leftovers, make_program, own, recipes, sha,
                              window_with, windows_recipes)

EXE = programs.file_name('yt-dlp')


def new_folder_web(monkeypatch):
    return folder_web(a_zip({EXE: b'new yt-dlp', '_internal/base.zip': b'new base'}), monkeypatch)


def old_folder(files=(EXE, '_internal/old.zip')) -> Path:
    home = programs.home('yt-dlp')
    for name in files:
        make_program(home / name, 'old')
    return home


# ---------- replacing the app's own copy ----------

def test_a_folder_without_its_program_is_replaced(recipes, empty_path, monkeypatch):    # noqa: F811
    """The dead end: programs/yt-dlp exists, yt-dlp.exe was taken out of it by a virus scanner."""
    home = old_folder(files=['_internal/old.zip'])
    assert programs.installed('yt-dlp') is None
    with pytest.raises(install.SetupFailed, match='already in the app'):
        install.install('yt-dlp', web=new_folder_web(monkeypatch))          # without ``replace`` nothing changed
    assert install.install('yt-dlp', web=new_folder_web(monkeypatch), replace=True) == [home]
    assert (home / EXE).read_bytes() == b'new yt-dlp' and not (home / '_internal' / 'old.zip').exists()
    assert leftovers() == ['yt-dlp']


def test_the_old_copy_is_untouched_until_the_new_one_is_checked(recipes, empty_path, monkeypatch):  # noqa: F811
    home, seen = old_folder(), []

    def runs(path, program, cancel=None):
        seen.append(((home / EXE).read_bytes(), sorted(p.name for p in home.iterdir())))
        raise install.SetupFailed('does not start')
    monkeypatch.setattr(install, 'check_runs', runs)
    with pytest.raises(install.SetupFailed, match='does not start'):
        install.install('yt-dlp', web=new_folder_web(monkeypatch), replace=True)
    assert seen == [(b'old', [n for n in sorted(['_internal', EXE])])]
    assert (home / EXE).read_bytes() == b'old' and leftovers() == ['yt-dlp']


@pytest.mark.parametrize('trouble', ['checksum', 'cancel'])
def test_a_failed_or_cancelled_download_leaves_the_old_copy(recipes, empty_path, trouble):    # noqa: F811
    for name in ('ffmpeg', 'ffprobe'):
        make_program(own(name), 'old')
    token = proc.CancelToken()
    web = ffmpeg_web(**({PINNED + '.sha256': ('0' * 64).encode()} if trouble == 'checksum' else {}))
    if trouble == 'cancel':
        web.on_piece = token.cancel
    with pytest.raises(Cancelled if trouble == 'cancel' else install.SetupFailed):
        install.install('ffmpeg', web=web, replace=True, cancel=token)
    assert [own(name).read_bytes() for name in ('ffmpeg', 'ffprobe')] == [b'old', b'old']
    assert leftovers() == sorted([own('ffmpeg').name, own('ffprobe').name])


def test_a_failure_while_moving_in_puts_every_old_copy_back(recipes, empty_path, monkeypatch):    # noqa: F811
    for name in ('ffmpeg', 'ffprobe'):
        make_program(own(name), 'old')
    real_place, calls = install._place, []

    def place(source, target, program):
        calls.append(program)
        if len(calls) == 2:
            raise OSError(28, 'No space left on device', str(target))
        real_place(source, target, program)
    monkeypatch.setattr(install, '_place', place)
    with pytest.raises(OSError):
        install.install('ffmpeg', web=ffmpeg_web(), replace=True)
    assert calls == ['ffmpeg', 'ffprobe']                       # the first new one was in place already
    assert [own(name).read_bytes() for name in ('ffmpeg', 'ffprobe')] == [b'old', b'old']
    assert leftovers() == sorted([own('ffmpeg').name, own('ffprobe').name])


@pytest.mark.skipif(not system.IS_WINDOWS, reason='only Windows refuses to move a program that is running')
def test_a_program_in_use_is_left_as_it_is(recipes, empty_path, monkeypatch):    # noqa: F811
    monkeypatch.setattr(install.time, 'sleep', lambda _s: None)
    home = old_folder()
    with open(home / '_internal' / 'old.zip', 'rb'):            # a download is using that folder
        with pytest.raises(install.SetupFailed, match='being used right now'):
            install.install('yt-dlp', web=new_folder_web(monkeypatch), replace=True)
    assert (home / EXE).read_bytes() == b'old' and leftovers() == ['yt-dlp']


def test_an_old_copy_that_cannot_go_back_is_kept_and_named_in_the_log(recipes, empty_path, monkeypatch):  # noqa: F811
    home, lines = old_folder(), []
    real_move = install._move

    def move(source, target):
        if target == home:
            raise PermissionError(13, 'Access is denied', str(target))
        real_move(source, target)

    def no_place(*_args):
        raise PermissionError(13, 'Access is denied')
    monkeypatch.setattr(install, '_move', move)
    monkeypatch.setattr(install, '_place', no_place)
    with pytest.raises(PermissionError):
        install.install('yt-dlp', web=new_folder_web(monkeypatch), replace=True, log=lines.append)
    kept, = programs.folder().glob(install.OLD_PREFIX + '*')
    assert (kept / 'yt-dlp' / EXE).read_bytes() == b'old' and str(kept) in lines[-1]


# ---------- the newest version ----------

@pytest.mark.parametrize('answer, address, same', [
    ('2026.12.01', 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.01/yt-dlp_win.zip', True),
    ('2026.11.01', 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.01/yt-dlp_win.zip', False),
    ('deno 2.5.4 (stable, release, x86_64-pc-windows-msvc)',
     'https://github.com/denoland/deno/releases/download/v2.5.4/deno-x86_64-pc-windows-msvc.zip', True),
    ('deno 2.5.4 (stable)', 'https://github.com/denoland/deno/releases/download/v2.5.41/deno.zip', False),
    ('ffmpeg version 9.1-essentials_build-www.gyan.dev Copyright (c) 2000-2026',
     'https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip', True),
    ('ffmpeg version 9.1-essentials_build', 'https://x.test/9.1.2/ffmpeg-9.1.2-essentials_build.zip', False),
    ('ffprobe version 9.1', 'https://x.test/19.1/ffprobe.zip', False),
    (None, 'https://x.test/9.1/ffprobe.zip', False),
])
def test_a_programs_answer_is_compared_with_the_offered_version(answer, address, same):
    assert install._is_version(answer, address) is same


def test_the_newest_version_is_not_downloaded_again(recipes, empty_path, monkeypatch):    # noqa: F811
    for name in ('ffmpeg', 'ffprobe'):
        make_program(own(name), 'old')
    pinned = 'https://example.test/9.1/tools-9.1.zip'
    web = FakeWeb({pinned: FFMPEG_ZIP, pinned + '.sha256': sha(FFMPEG_ZIP).encode()}, {LATEST: pinned})
    monkeypatch.setattr(install, 'check_runs', lambda path, program, cancel=None: f'{program} version 9.1-build')
    reports = []
    assert install.install('ffmpeg', web=web, replace=True, newest=True,
                           report=lambda p, m=None: reports.append(m)) == []
    assert web.asked == [('pin', LATEST)] and own('ffmpeg').read_bytes() == b'old'
    assert reports[-1] == 'The newest ffmpeg and ffprobe is already installed.'
    # an older copy is replaced, and so is one that does not start
    monkeypatch.setattr(install, 'check_runs', lambda path, program, cancel=None: f'{program} version 9.0-build')
    assert install.install('ffmpeg', web=web, replace=True, newest=True) == [own('ffmpeg'), own('ffprobe')]
    assert own('ffmpeg').read_bytes() == b'the ffmpeg program'


# ---------- what is offered, in Settings and the setup window ----------

@pytest.fixture
def page(qtbot, isolated_settings, windows_recipes, empty_path):    # noqa: F811
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    made = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda _line: None, current_guard))
    qtbot.addWidget(made)                       # not shown: showing it would start the stand-in programs
    made.check_programs = lambda: None
    return made


def report(**changes) -> dict:
    made = {'ffmpeg': (True, '9.1'), 'ffprobe': (True, '9.1'), 'yt-dlp': (True, '2026.12.01'), 'deno': (True, '2.5.4')}
    made.update({name.replace('_', '-'): value for name, value in changes.items()})
    return made


def offered(page) -> dict:
    return {name: b.text() for name, b in page.install_buttons.items() if not b.isHidden()}


@pytest.mark.gui
def test_a_copy_that_does_not_start_gets_reinstall_and_the_setup_window_says_so(qtbot, page, fake_install):  # noqa: F811
    _behaviour, calls = fake_install
    for name in programs.NEEDED:
        make_program(own(name))
    page.show_programs(page._check_number, report(yt_dlp=(False, 'Cannot start yt-dlp.exe: it is damaged')))
    assert offered(page) == {'ffmpeg': 'Update', 'yt-dlp': 'Reinstall', 'deno': 'Update'}
    button = page.install_buttons['yt-dlp']
    assert button.accessibleName() == 'Reinstall yt-dlp' and 'again' in button.toolTip()
    setup = page.open_setup(language_step=False)
    row = setup.rows['yt-dlp']
    assert row.status.text() == texts.STATUS_BROKEN and row.status.property('role') == 'error'
    assert row.action.text() == 'Reinstall' and not setup.summary.isVisible()
    row.action.click()
    finished(qtbot, page.installs, 'yt-dlp')
    assert calls == [('yt-dlp', ['yt-dlp'])] and page.installs.broken == set()
    assert row.status.text() == texts.STATUS_INSTALLED and setup.summary.isVisible()


@pytest.mark.gui
def test_update_gets_the_newest_of_the_apps_own_copies_only(qtbot, page, monkeypatch, empty_path):    # noqa: F811
    asked = []

    def fake(unit, *, only, replace, newest, report, **_kw):
        asked.append((unit, only, replace, newest))
        report(100, texts.ALREADY_NEWEST.format(unit=texts.UNIT_NAMES[unit]))
        return []
    monkeypatch.setattr(install, 'install', fake)
    make_program(own('deno'))
    for name in ('ffmpeg', 'ffprobe', 'yt-dlp'):
        make_program(empty_path / programs.file_name(name))     # installed by the owner, found through PATH
    page.show_programs(page._check_number, report())
    assert offered(page) == {'yt-dlp': 'Update', 'deno': 'Update'}      # theirs are left alone, yt-dlp ages fast
    assert 'is not changed' in page.install_buttons['yt-dlp'].toolTip()
    for name in ('deno', 'yt-dlp'):
        page.install_buttons[name].click()
        finished(qtbot, page.installs, name)
        assert page.installs.job(name).state == DONE
    assert asked == [('deno', ['deno'], True, True), ('yt-dlp', ['yt-dlp'], True, True)]
    # a path the owner set in Settings wins over any copy, so there is nothing to offer for it
    settings.current().set('tool_paths', {'yt-dlp': str(empty_path / EXE)})
    page.show_programs(page._check_number, report())
    assert offered(page) == {'deno': 'Update'}


# ---------- yt-dlp's age ----------

TODAY = datetime.date(2026, 12, 22)


@pytest.mark.parametrize('version, days', [('2026.12.22', 0), ('2026.12.1', 21), ('2026.08.01', 143),
                                           ('2026.12.01.232838', 21), ('2027.01.01', 0), ('9.1', None),
                                           ('2026.13.40', None), ('', None), (None, None)])
def test_a_version_named_after_its_date_has_an_age(version, days):
    assert programs.age_days(version, TODAY) == days


def test_the_age_in_words():
    said = {0: 'new today', 1: '1 day old', 13: '13 days old', 14: '2 weeks old', 59: '8 weeks old', 60: '2 months old',
            143: '5 months old', 729: '24 months old', 800: '2 years old'}
    assert {days: programs.age_text(days) for days in said} == said


def test_the_last_seen_version_is_forgotten_when_the_program_changes(empty_path, monkeypatch):    # noqa: F811
    assert programs.seen_version('yt-dlp') is None
    path = make_program(own('yt-dlp'), 'one')
    programs.note_version('yt-dlp', '2026.08.01')
    assert programs.seen_version('yt-dlp') == '2026.08.01'
    settings.reset()                                            # the next start of the app still knows it
    assert programs.seen_version('yt-dlp') == '2026.08.01'
    monkeypatch.setattr(settings.Settings, 'save', lambda self: pytest.fail('written although nothing changed'))
    programs.note_version('yt-dlp', '2026.08.01')
    make_program(path, 'updated')                               # yt-dlp -U, or an update from Settings
    os.utime(path, (1, 1))
    assert programs.seen_version('yt-dlp') is None


@pytest.mark.gui
def test_an_old_yt_dlp_says_so_with_an_update_button(qtbot, page):
    for name in programs.NEEDED:
        make_program(own(name))
    day = datetime.date.today()

    def version(days):
        return (day - datetime.timedelta(days=days)).strftime('%Y.%m.%d')
    status = page.status['yt-dlp']
    page.show_programs(page._check_number, report(yt_dlp=(True, version(3))))
    assert status.text() == f'{version(3)} · 3 days old' and status.property('role') == 'ok'
    assert page.programs_summary.text() == 'All four found'
    page.show_programs(page._check_number, report(yt_dlp=(True, version(122))))
    assert status.text() == f'{version(122)} · 4 months old' and status.property('role') == 'warning'
    assert page.programs_summary.property('role') == 'warning' and '4 months old' in page.programs_summary.text()
    assert not page.programs_row.is_open() and offered(page)['yt-dlp'] == 'Update'
    assert programs.seen_version('yt-dlp') == version(122)          # the Download page may use it
    # it turned out to be the newest there is: no nagging about its age
    page.installs.newest.add('yt-dlp')
    page.show_programs(page._check_number, report(yt_dlp=(True, version(122))))
    assert status.text() == f'{version(122)} · newest version' and status.property('role') == 'ok'
    # a path set in Settings: the app does not replace that file, so it says where it can be updated
    page.installs.newest.clear()
    settings.current().set('tool_paths', {'yt-dlp': str(own('yt-dlp'))})
    page.show_programs(page._check_number, report(yt_dlp=(True, version(122))))
    assert 'Download page' in status.text() and 'yt-dlp' not in offered(page)


def test_the_program_check_asks_deno_for_its_version_too(monkeypatch):
    from app import settings_page
    monkeypatch.setattr(programs, 'find', lambda name: name)
    monkeypatch.setattr(proc, 'version', lambda name: {'deno': 'deno 2.5.4 (stable, release, x86_64)'}.get(name, '9.1'))
    assert settings_page.program_report()['deno'] == (True, '2.5.4')
    monkeypatch.setattr(programs, 'find', lambda name: None)
    assert settings_page.program_report()['deno'] == (False, '')


# ---------- an update cut off at any step ----------

@pytest.mark.parametrize('step', ['testing', 'placing', 'dropping', 'deleting'])
def test_after_a_crash_at_any_step_a_whole_copy_is_there_at_the_next_start(recipes, empty_path, monkeypatch, tmp_path, step):  # noqa: F811
    """The programs folder is copied as it is at that step: what a crash right there leaves behind."""
    old_folder()
    left = tmp_path / 'after the crash' / programs.FOLDER_NAME

    def look_first(owner, name):
        real = getattr(owner, name)

        def looking(*args, **kwargs):
            if not left.exists():
                shutil.copytree(programs.folder(), left)
            return real(*args, **kwargs)
        monkeypatch.setattr(owner, name, looking)
    if step == 'deleting':                  # half of the old copy is gone already
        def half(folder):
            if (folder / 'yt-dlp' / EXE).exists() and not left.exists():
                (folder / 'yt-dlp' / EXE).unlink()
                shutil.copytree(programs.folder(), left)
        monkeypatch.setattr(install, '_remove_tree', half)
    else:
        look_first(*{'testing': (install, 'check_runs'), 'placing': (install, '_place'),
                     'dropping': (install._Aside, 'drop')}[step])
    install.install('yt-dlp', web=new_folder_web(monkeypatch), replace=True)
    monkeypatch.setattr(programs, 'folder', lambda: left)
    assert (left / 'yt-dlp').exists() is (step != 'placing')        # between the two renames there is none
    lines = []
    programs.put_back_unfinished(lines.append)
    new = step in ('dropping', 'deleting')
    assert (left / 'yt-dlp' / EXE).read_bytes() == (b'new yt-dlp' if new else b'old')
    assert [p.name for p in (left / 'yt-dlp' / '_internal').iterdir()] == ['base.zip' if new else 'old.zip']
    assert len(lines) == (step == 'placing')


def test_a_half_deleted_old_copy_never_goes_back(recipes, empty_path, monkeypatch):    # noqa: F811
    old_folder()
    monkeypatch.setattr(install, '_remove_tree', lambda folder: None)       # nothing is deleted: only its new name counts
    home, = install.install('yt-dlp', web=new_folder_web(monkeypatch), replace=True)
    home.rename(home.with_name('gone'))
    programs.put_back_unfinished()
    assert not home.exists()


def test_a_leftover_old_copy_goes_back_before_leftovers_are_swept(empty_path):    # noqa: F811
    kept = make_program(programs.folder() / f'{install.OLD_PREFIX}x' / EXE, 'old')
    long_ago = 1_600_000_000
    os.utime(kept.parent, (long_ago, long_ago))
    install._sweep(programs.folder())
    assert leftovers() == [EXE] and own('yt-dlp').read_bytes() == b'old'


# ---------- there, but it does not start: noticed after start-up ----------

@pytest.fixture
def window(qtbot, empty_path, windows_recipes, monkeypatch):    # noqa: F811
    """A window with stand-in programs; ``started`` lists the ones asked for their version, ``bad`` says how one fails."""
    window = window_with(qtbot, *programs.NEEDED)
    window.started, window.bad = [], {}

    def version(name):
        window.started.append(name)
        if name in window.bad:
            raise window.bad[name]
        return '1.0'
    monkeypatch.setattr(proc, 'version', version)
    window.show()
    return window


def tried(qtbot, window) -> list[str]:
    window.started.clear()
    with qtbot.waitSignal(window.programs_tried, timeout=5000):
        window.try_programs()
    return list(window.started)


@pytest.mark.gui
def test_only_a_program_whose_file_changed_is_started(qtbot, window):
    assert tried(qtbot, window) == list(programs.NEEDED)
    assert tried(qtbot, window) == []                           # all of them worked, and nothing changed since
    make_program(own('yt-dlp'), 'another one')
    assert tried(qtbot, window) == ['yt-dlp']
    assert window.settings_page.setup_window is None and not window.settings_page.installs.broken


@pytest.mark.gui
def test_a_program_that_does_not_start_is_offered_again(qtbot, window, fake_install, monkeypatch):    # noqa: F811
    bad = {'yt-dlp': ProcessFailed('exit code 1')}

    def version(name):
        if name in bad:
            raise bad[name]
        return '1.0'
    monkeypatch.setattr(proc, 'version', version)       # (fake_install has an answer of its own)
    with qtbot.waitSignal(window.programs_tried, timeout=5000):
        window.try_programs()
    assert 'yt-dlp does not start' in window.bottom_bar.text.text()
    row = window.settings_page.setup_window.rows['yt-dlp']
    assert row.status.text() == texts.STATUS_BROKEN and row.action.text() == texts.BUTTON_REINSTALL
    bad.clear()
    row.action.click()
    finished(qtbot, window.settings_page.installs, 'yt-dlp')
    window.check_programs()
    assert 'does not start' not in window.bottom_bar.text.text()


@pytest.mark.gui
def test_a_slow_program_is_not_called_broken(qtbot, window):
    window.bad['ffmpeg'] = TooSlow('no answer')
    assert 'ffmpeg' in tried(qtbot, window)
    assert not window.settings_page.installs.broken and window.settings_page.setup_window is None
    assert tried(qtbot, window) == ['ffmpeg']                   # asked again at the next start


# ---------- Update from the Download page ----------

@pytest.mark.gui
def test_the_download_pages_update_is_the_settings_one(qtbot, window, fake_install):    # noqa: F811
    behaviour, calls = fake_install
    said = []
    assert window.ctx.update_program('yt-dlp', lambda *answer: said.append(answer))
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert calls == [('yt-dlp', ['yt-dlp'])] and said == [(texts.UPDATED.format(unit='yt-dlp'), False)]
    behaviour['yt-dlp'] = 'fail'
    window.ctx.update_program('yt-dlp', lambda *answer: said.append(answer))
    qtbot.waitUntil(lambda: len(said) == 2, timeout=5000)
    assert said[1][1] is True and 'example.test' in said[1][0]
    behaviour['yt-dlp'] = 'wait'
    window.ctx.update_program('yt-dlp', lambda *answer: said.append(answer))
    window.settings_page.installs.cancel('yt-dlp')
    qtbot.waitUntil(lambda: len(said) == 3, timeout=5000)
    assert said[2] == ('', False)
    settings.current().set('tool_paths', {'yt-dlp': str(own('yt-dlp'))})
    assert not window.ctx.update_program('yt-dlp', said.append)         # a path the owner set: his own copy


def test_a_program_that_cannot_be_started_for_a_strange_reason_gets_words_too(monkeypatch):
    """Before, one unexpected error of Windows or macOS ended the whole check, and every row said "Checking…" for good."""
    from app import settings_page

    def version(name):
        if name == 'ffprobe':
            raise OSError(1450, 'Insufficient system resources exist')
        return '9.1'
    monkeypatch.setattr(programs, 'find', lambda name: name)
    monkeypatch.setattr(proc, 'version', version)
    report = settings_page.program_report()
    assert report['ffmpeg'] == (True, '9.1') and report['yt-dlp'][0]
    assert not report['ffprobe'][0] and 'Insufficient system resources' in report['ffprobe'][1]
