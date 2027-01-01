"""The app moves itself to Programs (app/moving): the work, without a window. Everything happens in folders of the test's own (``conftest.stand_ins``), with a
small made-up app of the Windows kind on every system."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app import autostart, fileassoc, launch, rightclick, startmenu
from app.moving import arrive, entries, files, note, place, texts, work
from app.update import prepare as updating
from app.update import swap
from app.update.where import Copy, program_in
from core import __version__, system
from app.update.where import NAME
from core.proc import CancelToken
from tests.windowless import PYTHON

windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')
ROOT = Path(__file__).resolve().parent.parent


def make_app(folder: Path, version: str = __version__, listed: bool = True, **more: str) -> Copy:
    """A made-up copy of the app, with the list the build writes."""
    (folder / '_internal' / 'parts').mkdir(parents=True)
    for name, words in {f'{NAME}.exe': f'program {version}', '_internal/base.zip': f'parts {version}', '_internal/parts/ñ 日本.txt': 'a part', **more}.items():
        (folder / name).write_text(words, 'utf-8')
    if listed:
        files.write_list(folder, version)
    return Copy(folder, program_in(folder))


@pytest.fixture(autouse=True)
def tried(monkeypatch):
    """The start check of the new copy: which one was started, and of what version."""
    seen = []
    monkeypatch.setattr(updating, 'start_check', lambda command, version, folder, own, cancel: seen.append((Path(command[0]), version, own)))
    monkeypatch.setattr(work, 'RENAME_S', 0.3)
    monkeypatch.setattr(arrive, 'BETWEEN_S', 0.01)
    return seen


@pytest.fixture
def downloaded(stand_ins) -> Copy:
    return make_app(stand_ins / 'Downloads' / 'Audio-Multitool-0.14.0-windows' / NAME)


def programs() -> Path:
    return place.programs_folder()


def there() -> Copy:
    return Copy(programs() / NAME, program_in(programs() / NAME))


def leftovers() -> list[str]:
    return sorted(path.name for path in programs().iterdir() if path.name != NAME) if programs().exists() else []


class Running:
    """What ``launch.on_its_own`` gives back."""

    def __init__(self, ended):
        self.ended = ended

    def poll(self):
        return self.ended


def starts(monkeypatch, says=True, ended=None):
    """The copy in its place is "started": it says that it runs, or ends without a word."""
    begun = []

    def start(args, **options):
        begun.append((Path(args[0]), options))
        if says:
            arrive.confirm(note.read())
        return Running(ended)
    monkeypatch.setattr(launch, 'on_its_own', start)
    return begun


def move(copy: Copy, **then) -> note.Note:
    ready = work.prepare(copy, cancel=CancelToken())
    said = work.put_in_place(ready, then)
    assert work.start_there(ready, said, seconds=2)
    return said


def arrived(said: note.Note):
    said.pid = 0                                    # the old copy has ended
    return arrive.settle(said, there())


# ----- where it belongs -----

def test_downloads_the_desktop_and_a_temporary_folder_are_no_place_to_stay(stand_ins, downloaded):
    assert place.standing(downloaded) == place.LOOSE
    assert place.standing(make_app(stand_ins / 'Desktop' / NAME)) == place.LOOSE
    assert place.standing(make_app(programs() / NAME)) == place.THERE
    assert place.target(downloaded).folder == programs() / NAME
    mac = Copy(stand_ins / 'Downloads' / f'{NAME}.app', stand_ins)
    assert place.target(mac).folder == programs() / f'{NAME}.app'


def test_a_stick_or_another_drive_is_somebodys_choice(stand_ins, downloaded, monkeypatch):
    other = make_app(stand_ins / 'E' / NAME)
    monkeypatch.setattr(place, '_own_drive', lambda folder: False)
    assert place.standing(other) == place.ON_PURPOSE
    assert place.standing(downloaded) == place.LOOSE        # Downloads can lie on another drive of the computer's
    monkeypatch.setattr(place, '_fixed', lambda folder: False)
    assert place.standing(downloaded) == place.ON_PURPOSE


@windows
def test_the_real_place_on_windows(monkeypatch):
    monkeypatch.delenv('AUDIO_MULTITOOL_TRIAL')
    monkeypatch.setenv('LOCALAPPDATA', r'C:\Somebody\AppData\Local')
    assert place.programs_folder() == Path(r'C:\Somebody\AppData\Local\Programs')
    assert place.standing(Copy(Path(os.environ['ProgramFiles']) / NAME, Path())) == place.THERE         # put there for everyone


def test_a_mac_app_that_runs_from_a_random_place_is_to_be_moved():
    folder = Path('/private/var/folders/x/T/AppTranslocation/1234/d') / f'{NAME}.app'
    assert place.standing(Copy(folder, folder)) == place.LOOSE and place.shown(folder) == ''


def test_a_folder_is_named_in_one_word(stand_ins, downloaded):
    assert place.shown(downloaded.folder) == 'Downloads' and place.shown(stand_ins / 'Desktop' / NAME) == 'Desktop'


# ----- moving -----

def test_it_is_copied_compared_tried_out_and_then_put_in_place(downloaded, monkeypatch, tried):
    begun = starts(monkeypatch)
    (downloaded.folder / 'my film.mp4').write_text('mine')
    ready = work.prepare(downloaded, cancel=CancelToken())
    assert tried == [(program_in(ready.new), __version__, downloaded.folder)] and not there().folder.exists()
    said = work.put_in_place(ready, {'setup': True})
    assert files.whole(there().folder) and not (there().folder / 'my film.mp4').exists()          # only the app's own files go along
    assert note.read().step == note.STARTING and note.read().then == {'setup': True}
    assert work.start_there(ready, said)
    assert begun[0][0] == there().program and begun[0][1]['cwd'] == str(there().folder)
    assert begun[0][1]['env']['PYINSTALLER_RESET_ENVIRONMENT'] == '1'
    assert leftovers() == [] and files.others(downloaded.folder) == ['my film.mp4']


def test_the_old_folder_goes_to_the_bin_with_the_empty_one_around_it(stand_ins, downloaded, monkeypatch):
    starts(monkeypatch)
    archive = stand_ins / 'Downloads' / 'Audio-Multitool-0.14.0-windows.zip'
    archive.write_text('the download')
    (downloaded.folder / 'desktop.ini').write_text('Explorer made this')
    result = arrived(move(downloaded))
    assert result.old == arrive.GONE and note.read() is None
    assert [path.name for path in (stand_ins / 'Downloads').iterdir()] == [archive.name]        # the zip is never touched
    [gone] = (stand_ins / 'Recycle Bin').iterdir()
    assert (gone / f'{NAME}.exe').read_text() == f'program {__version__}' and files.whole(there().folder)


@pytest.mark.parametrize('what', ['a film', 'a changed part', 'an empty folder', 'deep inside'])
def test_a_folder_with_anything_else_in_it_stays_as_it_is(stand_ins, downloaded, monkeypatch, what):
    starts(monkeypatch)
    said = move(downloaded)
    name = {'a film': 'film.mp4', 'a changed part': '_internal/base.zip', 'an empty folder': 'Holiday', 'deep inside': '_internal/parts/notes.txt'}[what]
    (downloaded.folder / name).mkdir() if what == 'an empty folder' else (downloaded.folder / name).write_text('mine')
    before = sorted(downloaded.folder.rglob('*'))
    result = arrived(said)
    assert (result.old, result.why, result.names) == (arrive.KEPT, 'others', (name,))
    assert sorted(downloaded.folder.rglob('*')) == before and not (stand_ins / 'Recycle Bin').exists()


@windows
def test_a_link_in_the_old_folder_leads_nowhere(stand_ins, downloaded, monkeypatch):
    import _winapi
    starts(monkeypatch)
    said = move(downloaded)
    films = stand_ins / 'Films'
    films.mkdir()
    (films / 'film.mp4').write_text('mine')
    _winapi.CreateJunction(str(films), str(downloaded.folder / 'link'))
    assert arrived(said).why == 'others' and (films / 'film.mp4').read_text() == 'mine'


@windows
def test_a_file_in_use_keeps_the_old_folder(downloaded, monkeypatch):
    starts(monkeypatch)
    said = move(downloaded)
    monkeypatch.setattr(arrive, 'TRIES', 2)
    monkeypatch.setattr(arrive.remove, '__defaults__', (2,))
    with open(downloaded.folder / '_internal' / 'base.zip', 'rb'):
        result = arrived(said)
    assert (result.old, result.why) == (arrive.KEPT, 'in use') and files.whole(downloaded.folder)


def test_a_bin_that_refuses_keeps_the_old_folder(downloaded, monkeypatch):
    starts(monkeypatch)
    said = move(downloaded)
    monkeypatch.setattr(arrive, 'to_the_bin', lambda folder: False)
    result = arrived(said)
    assert (result.old, result.why) == (arrive.KEPT, 'bin') and files.whole(downloaded.folder)


def test_the_old_folder_stays_while_the_old_copy_runs_or_the_new_one_is_not_whole(downloaded, monkeypatch):
    starts(monkeypatch)
    said = move(downloaded)
    monkeypatch.setattr(arrive, 'ENDS_S', 0.2)
    said.pid = os.getpid()
    assert arrive.settle(said, there()).why == 'in use' and files.whole(downloaded.folder)
    (there().folder / '_internal' / 'base.zip').write_text('damaged later')
    assert arrive.remove(downloaded.folder, there()).old == arrive.KEPT and files.whole(downloaded.folder)


@pytest.mark.parametrize('source', ['', 'no such folder', 'itself', 'around it', 'no app'])
def test_a_note_cannot_send_anything_else_away(stand_ins, monkeypatch, source):
    """The note is a file anybody could have changed."""
    copy = make_app(programs() / NAME)
    (stand_ins / 'Films').mkdir()
    folder = {'': '', 'no such folder': str(stand_ins / 'nothing'), 'itself': str(copy.folder), 'around it': str(programs()), 'no app': str(stand_ins / 'Films')}[source]
    said = note.Note(note.STARTING, folder, str(copy.folder), version=__version__)
    assert arrive.settle(said, copy).old in (arrive.NOTHING, arrive.UNKNOWN)
    assert files.whole(copy.folder) and (stand_ins / 'Films').is_dir()


@pytest.mark.parametrize('name', ['a b & c', "it's ’n", 'Ñandú', '動画 映画', '100% [1] `x` $HOME'])
def test_folders_in_any_letters(stand_ins, monkeypatch, name):
    monkeypatch.setenv('AUDIO_MULTITOOL_TRIAL', str(stand_ins / name))
    copy = make_app(place._landing()[0] / name / NAME)
    starts(monkeypatch)
    assert place.shown(copy.folder) == name and arrived(move(copy)).old == arrive.GONE and files.whole(there().folder)


def test_a_full_drive_is_said_before_anything_is_copied(downloaded, monkeypatch):
    monkeypatch.setattr(work.shutil, 'disk_usage', lambda folder: shutil._ntuple_diskusage(10, 10, 1000))
    with pytest.raises(work.CannotMove, match='free space'):
        work.prepare(downloaded, cancel=CancelToken())
    assert leftovers() == [] and files.whole(downloaded.folder)


def test_a_drive_that_fills_up_meanwhile(downloaded, monkeypatch):
    def full(source, target):
        raise OSError(28, 'No space left on device')
    monkeypatch.setattr(files.shutil, 'copy2', full)
    with pytest.raises(work.CannotMove, match=texts.DRIVE_FULL):
        work.prepare(downloaded, cancel=CancelToken())
    assert leftovers() == [] and files.whole(downloaded.folder)


def test_a_copy_that_is_not_the_same_is_thrown_away(downloaded, monkeypatch):
    real = shutil.copy2

    def bad(source, target):
        real(source, target)
        if Path(source).name == 'base.zip':
            Path(target).write_text('something else')
    monkeypatch.setattr(files.shutil, 'copy2', bad)
    with pytest.raises(work.CannotMove, match='damaged'):
        work.prepare(downloaded, cancel=CancelToken())
    assert leftovers() == [] and not there().folder.exists()


def test_a_damaged_download_does_not_move(downloaded):
    (downloaded.folder / '_internal' / 'base.zip').unlink()
    with pytest.raises(work.CannotMove):
        work.prepare(downloaded, cancel=CancelToken())
    assert leftovers() == []


def test_one_that_does_not_start_is_not_put_in_place(downloaded, monkeypatch):
    def refuses(*_):
        raise updating.UpdateFailed('it said nothing')
    monkeypatch.setattr(updating, 'start_check', refuses)
    with pytest.raises(work.CannotMove, match=texts.DID_NOT_START):
        work.prepare(downloaded, cancel=CancelToken())
    assert leftovers() == [] and not there().folder.exists()


@pytest.mark.parametrize('older', [False, True])
def test_one_that_does_not_run_in_its_place_is_taken_back(downloaded, monkeypatch, older):
    if older:
        make_app(there().folder, '0.2.0')
    starts(monkeypatch, says=False, ended=1)
    ready = work.prepare(downloaded, cancel=CancelToken())
    assert not work.start_there(ready, work.put_in_place(ready, {}))
    assert files.version_of(there().folder) == ('0.2.0' if older else None) and leftovers() == [] and note.read() is None
    assert files.whole(downloaded.folder)


def test_one_that_runs_but_says_nothing_is_left_alone(downloaded, monkeypatch):
    make_app(there().folder, '0.2.0')
    starts(monkeypatch, says=False)
    ready = work.prepare(downloaded, cancel=CancelToken())
    assert work.start_there(ready, work.put_in_place(ready, {}), seconds=0.3)
    assert files.whole(there().folder) and files.version_of(ready.work / work.OLD) == '0.2.0' and note.for_copy(there().folder, __version__) is not None


@windows
def test_what_windows_marks_as_downloaded_stays_marked(downloaded, monkeypatch):
    mark = '[ZoneTransfer]\nZoneId=3\n'
    with open(f'{downloaded.program}:Zone.Identifier', 'w') as stream:
        stream.write(mark)
    starts(monkeypatch)
    move(downloaded)
    assert Path(f'{there().program}:Zone.Identifier').read_text() == mark


# ----- a copy is there already -----

@pytest.mark.parametrize('listed', [True, pytest.param(False, marks=windows)])
def test_an_older_one_is_replaced(downloaded, monkeypatch, listed, stand_ins):
    make_app(there().folder, '0.2.0', listed)
    if not listed:
        monkeypatch.setattr('app.moving.files.program_version', lambda program: '0.2.0')      # from its Properties, as Windows shows them
    assert work.look(downloaded) == work.There(work.OLDER, '0.2.0')
    starts(monkeypatch)
    said = move(downloaded)
    assert (Path(said.work) / work.OLD).is_dir()                # until the new one has settled, the older one is only set aside
    arrived(said)
    assert files.version_of(there().folder) == __version__ and leftovers() == []
    assert any(path.name.startswith(f'{NAME} 0.2.0') for path in (stand_ins / 'Recycle Bin').iterdir())


@pytest.mark.parametrize('when', ['before', 'while a question is open'])
def test_somebodys_file_deep_inside_an_older_copy_keeps_it(downloaded, when):
    old = make_app(there().folder, '0.2.0')
    film = old.folder / '_internal' / 'my holiday.mp4'
    if when == 'before':
        film.write_text('mine')
    ready = work.prepare(downloaded, cancel=CancelToken())
    film.write_text('mine')
    with pytest.raises(work.CannotMove, match='could not be replaced'):
        work.put_in_place(ready, {}, 0.3)
    assert film.read_text() == 'mine' and files.version_of(old.folder) == '0.2.0' and leftovers() == [] and note.read() is None


def test_a_newer_copy_that_came_meanwhile_is_not_replaced(downloaded):
    ready = work.prepare(downloaded, cancel=CancelToken())
    make_app(there().folder, '99.0.0')
    with pytest.raises(work.CannotMove):
        work.put_in_place(ready, {}, 0.3)
    assert files.version_of(there().folder) == '99.0.0'


def test_an_older_copy_the_bin_refuses_stays_in_sight(downloaded, monkeypatch):
    make_app(there().folder, '0.2.0')
    starts(monkeypatch)
    said = move(downloaded)
    monkeypatch.setattr(arrive, 'to_the_bin', lambda folder: False)
    arrived(said)
    assert leftovers() == [f'{NAME} 0.2.0'] and files.version_of(programs() / leftovers()[0]) == '0.2.0'


def test_what_cannot_be_put_back_now_is_put_back_at_the_next_start(downloaded, monkeypatch):
    """Something holds both folders just then: the note must stay, and no sweep may take the older copy."""
    make_app(there().folder, '0.2.0')
    ready = work.prepare(downloaded, cancel=CancelToken())
    real = work._rename

    def held(source, target, seconds=0):
        if Path(target) == there().folder:
            raise PermissionError('held')
        real(source, target, 0)
    monkeypatch.setattr(work, '_rename', held)
    with pytest.raises(work.CannotMove):
        work.put_in_place(ready, {}, 0.1)
    assert not there().folder.exists() and note.read().step == note.PLACING
    os.utime(ready.work, (1, 1))
    assert updating.sweep(there()) == [] and (ready.work / work.OLD).is_dir()
    monkeypatch.setattr(work, '_rename', real)
    said = note.read()
    said.pid = 0
    note.write(said)
    (ready.work / work.MARK).write_text('0')
    assert work.recover(downloaded.folder) == texts.NOT_FINISHED
    assert files.version_of(there().folder) == '0.2.0' and leftovers() == [] and note.read() is None


def test_the_older_copy_does_not_take_a_note_of_the_newer_one_for_its_own(downloaded):
    """The power went before anything was renamed, and the person starts the copy in Programs."""
    make_app(there().folder, '0.2.0')
    ready = work.prepare(downloaded, cancel=CancelToken())
    said = note.write(note.Note(note.PLACING, str(downloaded.folder), str(there().folder), str(ready.work), __version__, 0))
    assert note.for_copy(there().folder, '0.2.0') is None and note.for_copy(there().folder, __version__) is None
    work.recover(there().folder)
    assert files.whole(downloaded.folder) and note.read() is None and said.pid == 0


def test_a_number_of_a_program_that_cannot_be_one():
    assert not note.alive(2 ** 70) and not note.alive(-1)


def test_an_older_one_with_somebodys_files_in_its_folder_stays(downloaded):
    old = make_app(there().folder, '0.2.0')
    (old.folder / 'my film.mp4').write_text('mine')
    with pytest.raises(work.CannotMove, match='could not be replaced'):
        work.prepare(downloaded, cancel=CancelToken())
    assert (old.folder / 'my film.mp4').read_text() == 'mine' and files.version_of(old.folder) == '0.2.0' and leftovers() == []


@pytest.mark.parametrize('version', [__version__, '99.0.0'])
def test_one_as_new_is_opened_instead(downloaded, monkeypatch, version, tried):
    make_app(there().folder, version)
    begun = starts(monkeypatch)
    ready = work.prepare(downloaded, cancel=CancelToken())
    assert ready.work is None and ready.there == work.There(work.AS_NEW, version) and tried == []
    said = work.put_in_place(ready, {})
    assert said.step == note.OPENED and work.start_there(ready, said) and begun[0][0] == there().program
    assert arrived(said).old == arrive.NOTHING and files.whole(downloaded.folder)               # only once somebody says so
    assert arrive.remove(downloaded.folder, there()).old == arrive.GONE


def test_one_of_the_same_version_that_is_damaged_is_replaced_and_a_newer_one_is_not(downloaded, monkeypatch):
    broken = make_app(there().folder)
    (broken.folder / '_internal' / 'base.zip').unlink()
    starts(monkeypatch)
    move(downloaded)
    assert files.whole(there().folder)
    note.clear()
    shutil.rmtree(there().folder)
    make_app(there().folder, '99.0.0')
    (there().folder / '_internal' / 'base.zip').unlink()
    with pytest.raises(work.CannotMove, match='99.0.0'):
        work.prepare(downloaded, cancel=CancelToken())


@pytest.mark.parametrize('kind', ['a file', 'another program', 'no version'])
def test_something_else_of_that_name_is_never_touched(downloaded, kind):
    there().folder.parent.mkdir(parents=True)
    if kind == 'a file':
        there().folder.write_text('mine')
    else:
        there().folder.mkdir()
        (there().folder / (f'{NAME}.exe' if kind == 'no version' else 'other.exe')).write_text('mine')
    before = sorted(programs().rglob('*'))
    with pytest.raises(work.CannotMove, match='another folder'):
        work.prepare(downloaded, cancel=CancelToken())
    assert sorted(programs().rglob('*')) == before


@windows
def test_one_that_is_in_use_stays(downloaded, monkeypatch):
    old = make_app(there().folder, '0.2.0')
    ready = work.prepare(downloaded, cancel=CancelToken())
    with open(old.program, 'rb'), pytest.raises(work.CannotMove, match='using'):
        work.put_in_place(ready, {}, 0.3)
    assert files.version_of(old.folder) == '0.2.0' and files.whole(old.folder) and leftovers() == [] and note.read() is None


def test_not_while_an_update_is_being_finished(downloaded, monkeypatch):
    monkeypatch.setattr(swap, 'busy', lambda: True)
    with pytest.raises(work.CannotMove, match='update'):
        work.prepare(downloaded, cancel=CancelToken())


def test_a_waiting_copy_that_is_gone_or_changed_costs_the_older_one_nothing(downloaded):
    old = make_app(there().folder, '0.2.0')
    ready = work.prepare(downloaded, cancel=CancelToken())
    shutil.rmtree(ready.new)                            # somebody tidied up while a question was open
    with pytest.raises(work.CannotMove):
        work.put_in_place(ready, {}, 0.3)
    assert files.whole(old.folder) and files.version_of(old.folder) == '0.2.0'


# ----- a power cut -----

class Dead(BaseException):
    """The computer is off: from here on nothing is done any more, no clean-up either."""


STEPS = [(os, 'rename'), (os, 'replace'), (os, 'rmdir'), (os, 'mkdir'), (os, 'unlink'), (shutil, 'copy2'), (shutil, 'rmtree')]


def cut_after(monkeypatch, number: int) -> list:
    """The power goes just before step ``number`` that changes anything on the disk."""
    done = []

    def counted(name, real):
        def step(*args, **options):
            if len(done) >= number:
                raise Dead(name)
            done.append(name)
            return real(*args, **options)
        return step
    for module, name in STEPS:
        monkeypatch.setattr(module, name, counted(name, getattr(module, name)))
    return done


@pytest.mark.parametrize('older, then_starts', [(False, 'downloads'), ('with a list', 'downloads'), (False, 'programs'), ('with a list', 'programs'),
                                                 *(pytest.param('without a list', starts, marks=windows) for starts in ('downloads', 'programs'))])
def test_a_power_cut_at_any_step_leaves_a_working_copy(tmp_path, monkeypatch, older, then_starts):
    number, ways = 0, set()
    while True:
        base = tmp_path / f'cut {number}'
        monkeypatch.setenv('AUDIO_MULTITOOL_TRIAL', str(base))
        monkeypatch.setenv('AUDIO_MULTITOOL_CONFIG', str(base / 'settings' / 'settings.json'))
        copy = make_app(base / 'Downloads' / NAME)
        if older:                                       # one that has no list yet, with somebody's file deep in it: nobody can tell
            make_app(there().folder, '0.2.0', listed=older != 'without a list')
            if older == 'without a list':
                monkeypatch.setattr('app.moving.files.program_version', lambda program: Path(program).read_text().split()[-1])
                (there().folder / '_internal' / 'mine.txt').write_text('mine')

        def nothing_lost():
            assert older != 'without a list' or len(list(base.rglob('mine.txt'))) == 1, (number, done)
        with monkeypatch.context() as power:
            starts(power)
            done = cut_after(power, number)
            try:
                result = arrived(move(copy))
                finished = True
            except Dead:
                finished = False
        whole = [folder for folder in (copy.folder, there().folder) if folder.exists() and files.whole(folder)]
        assert whole or (older == 'without a list' and there().folder.exists()), (number, done)
        nothing_lost()
        if finished:
            nothing_lost()
            assert result.old == arrive.GONE
            break
        # The person starts what is there: the one in Downloads as long as it exists, else the new one.
        said = note.read()
        if said is not None:
            said.pid = 0                                # the number of a program that has ended
            note.write(said)
        for mark in programs().glob('.*/moving') if programs().exists() else ():
            mark.write_text('0')
        if then_starts == 'programs' and there().folder.exists():       # what this copy does at its start (Mover.startup)
            version = files.version_of(there().folder)
            said = note.for_copy(there().folder, version)
            if said is not None:
                assert version == __version__
                arrive.settle(said, there())
            else:
                work.recover(there().folder)
                assert version == __version__ or files.whole(copy.folder), (number, done)       # an older one never takes the newer one away
            nothing_lost()
        if copy.folder.exists():
            words = work.recover(copy.folder)
            ways.add(words)
            assert files.whole(copy.folder)
            if older:
                assert files.version_of(there().folder) in ('0.2.0', __version__), (number, done)       # the older one is back, or the new one is there
            assert note.read() is None
            with monkeypatch.context() as again:        # and the next try works
                starts(again)
                said = move(copy)
                arrived(said)
                if said.step == note.OPENED:
                    arrive.remove(copy.folder, there())
        else:
            said = note.for_copy(there().folder, __version__)
            if said is not None:
                arrive.settle(said, there())
        assert files.whole(there().folder) and files.version_of(there().folder) == __version__ and not copy.folder.exists(), (number, done)
        nothing_lost()
        number += 1
        assert number < 200
    assert number > 15 and '' in ways


def test_a_crash_after_the_start_is_finished_by_the_next_start(downloaded, monkeypatch):
    starts(monkeypatch)
    move(downloaded)
    said = note.for_copy(there().folder, __version__)                # the new copy crashed before it did anything; it is started again
    assert said is not None
    assert arrived(said).old == arrive.GONE


def test_a_failed_move_is_told_once_and_only_by_the_copy_it_is_about(downloaded, stand_ins):
    note.write(note.Note(note.FAILED, str(downloaded.folder), why='the reason'))
    assert work.recover(downloaded.folder) == 'the reason' and work.recover(downloaded.folder) == ''
    note.write(note.Note(note.FAILED, str(downloaded.folder), why='the reason'))
    assert work.recover(stand_ins / 'Desktop' / NAME) == ''


@pytest.mark.parametrize('content', ['', '[]', '{"step": 3}', '{"step": "starting", "pid": true}', '{"step": "starting", "then": []}', '\x00'])
def test_a_damaged_note_is_no_note(content):
    note._path().parent.mkdir(parents=True, exist_ok=True)
    note._path().write_text(content)
    assert note.read() is None and work.recover() == ''


def test_a_note_does_not_make_the_app_delete_or_rename_other_folders(stand_ins):
    films = stand_ins / 'Films'
    (films / 'old').mkdir(parents=True)
    note.write(note.Note(note.PLACING, '', str(programs() / NAME), str(films)))
    work.recover()
    assert (films / 'old').is_dir()


# ----- two starts at once -----

def test_a_second_start_knows_that_the_app_is_moving(downloaded):
    other = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        said = note.Note(note.STARTING, str(downloaded.folder), str(there().folder), pid=other.pid)
        note.write(said)
        assert note.under_way(downloaded.folder) and not note.under_way(there().folder)         # the new copy itself does not wait
        assert work.recover(downloaded.folder) == '' and note.read() is not None               # and nobody "puts right" what is under way
        assert note.alive(other.pid)
    finally:
        other.kill()
        other.wait()
    assert not note.under_way(downloaded.folder) and not note.alive(other.pid)


# ----- for real: another program is started in the new place -----

STAND_IN = '''
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from app.moving import arrive, note
here = Path(__file__).resolve().parent
said = note.for_copy(here, sys.argv[3])
assert said is not None
if sys.argv[2] == 'crash':
    sys.exit(3)
arrive.confirm(said)
'''


@pytest.mark.parametrize('ending', ['runs', 'crash'])
def test_with_a_real_program(downloaded, monkeypatch, ending):
    (downloaded.folder / 'stand_in.py').write_text(STAND_IN)
    files.write_list(downloaded.folder, __version__)
    make_app(there().folder, '0.2.0')
    ready = work.prepare(downloaded, cancel=CancelToken())
    said = work.put_in_place(ready, {})
    begun = time.monotonic()
    runs = work.start_there(ready, said, seconds=60, command=lambda folder: [PYTHON, folder / 'stand_in.py', ROOT, ending, __version__])
    assert runs == (ending == 'runs') and time.monotonic() - begun < 50
    assert files.version_of(there().folder) == (__version__ if runs else '0.2.0')


# ----- what leads to the app from outside -----

@pytest.fixture
def entries_of(monkeypatch, stand_ins):
    """``set_up(program)`` makes every entry, as the copy ``program`` belongs to would have."""
    monkeypatch.setattr(launch, 'packaged', lambda: True)

    def as_copy(program: Path):
        monkeypatch.setattr(launch, 'program', lambda: (program, None))
        monkeypatch.setattr(fileassoc, 'windows_paths', lambda: (program, None, program))

    def set_up(program: Path):
        as_copy(program)
        startmenu.turn_on()
        rightclick.turn_on()
        fileassoc.set_up_windows()
        autostart.turn_on()
    set_up.as_copy = as_copy
    return set_up


def states() -> list[str]:
    return [startmenu.state(), rightclick.state(), fileassoc.windows_state(), autostart.state()]


@windows
def test_every_entry_follows_and_nothing_new_is_made(downloaded, entries_of):
    entries_of(downloaded.program)
    make_app(there().folder)
    entries_of.as_copy(there().program)
    assert states() == ['moved'] * 4
    assert sorted(entries.follow(str(downloaded.program))) == ['open with', 'right click', 'start', 'start menu'] and states() == ['on'] * 4
    startmenu.turn_off(), rightclick.turn_off(), fileassoc.remove_windows(), autostart.turn_off()
    assert entries.follow(str(downloaded.program)) == [] and states() == ['off'] * 4


@windows
def test_what_windows_wrote_down_for_a_program_picked_by_hand_follows(downloaded, entries_of):
    """Explorer's "Choose another app", then the program's file: else those songs would open nothing any more."""
    key = rf'{fileassoc.CLASSES}Applications\{NAME}.exe\shell\open\command'
    make_app(there().folder)
    entries_of.as_copy(there().program)
    assert entries.follow(str(downloaded.program)) == []                        # nothing new is made
    fileassoc.default_registry().set(fileassoc.Value(key, '', f'"{downloaded.program}" "%1"'))
    assert entries.follow(str(downloaded.program)) == ['chosen by hand']
    assert fileassoc.default_registry().get(key, '') == f'"{there().program}" "%1"'


@windows
def test_the_entries_of_a_third_copy_stay_and_those_that_lead_nowhere_follow(downloaded, stand_ins, entries_of):
    third = make_app(stand_ins / 'Third' / NAME)
    entries_of(third.program)
    make_app(there().folder)
    entries_of.as_copy(there().program)
    assert entries.follow(str(downloaded.program)) == [] and states() == ['moved'] * 4
    shutil.rmtree(third.folder)
    assert len(entries.follow(str(downloaded.program))) == 4 and states() == ['on'] * 4


@windows
def test_without_a_start_menu_folder_the_others_still_follow(downloaded, entries_of, monkeypatch):
    entries_of(downloaded.program)
    make_app(there().folder)
    entries_of.as_copy(there().program)
    monkeypatch.setattr(startmenu, 'folder', lambda: Path(r'Z:\nothing here'))
    assert sorted(entries.follow(str(downloaded.program))) == ['open with', 'right click', 'start']


@windows
def test_the_apps_own_shortcut_on_the_desktop_follows_and_none_is_made(downloaded, stand_ins, entries_of):
    entries_of.as_copy(downloaded.program)
    desktop = stand_ins / 'Desktop'
    desktop.mkdir(parents=True)
    startmenu.put(desktop)
    make_app(there().folder)
    entries_of.as_copy(there().program)
    assert entries.follow(str(downloaded.program)) == ['desktop']
    (desktop / startmenu.NAME).unlink()
    assert entries.follow(str(downloaded.program)) == [] and not (desktop / startmenu.NAME).exists()


# ----- the list -----

def test_the_list_says_what_is_the_apps_own(stand_ins):
    app = make_app(stand_ins / 'x' / NAME)
    assert files.others(app.folder) == [] and files.version_of(app.folder) == __version__
    assert set(files.listed(app.folder)) == {f'{NAME}.exe', '_internal/base.zip', '_internal/parts/ñ 日本.txt'}
    for bad in ('../x', '/x', 'C:/x', 'a\\b', ''):
        data = json.loads((app.folder / files.LIST).read_bytes())
        data['files'][bad] = 'x'
        (app.folder / files.LIST).write_text(json.dumps(data))
        assert files.listed(app.folder) is None
        del data['files'][bad]
        (app.folder / files.LIST).write_text(json.dumps(data))
    assert files.others(app.folder) == []
    old = make_app(stand_ins / 'y' / NAME, '0.13.0', listed=False)
    assert files.others(old.folder) == [NAME]                   # before v.8.42 there was none: then nothing is known, and it stays
