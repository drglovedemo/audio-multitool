"""The app moves itself to Applications (app/moving), with a real little ``.app``, a real signature and macOS' own programs. Mac only; what starts something
through macOS or puts something into its Trash runs on the rented Mac alone."""
from __future__ import annotations

import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app import launch
from app.moving import arrive, files, mover, note, place, work
from app.update import prepare as updating
from app.update.where import Copy, program_in
from core import __version__
from app.update.where import NAME
from core.proc import CancelToken

pytestmark = pytest.mark.skipif(sys.platform != 'darwin', reason='Mac only')
rented = pytest.mark.skipif(not os.environ.get('GITHUB_ACTIONS'), reason='only on the rented Mac')
SCRIPT = '#!/bin/sh\necho "$0" >> "{log}"\n[ -e "{note}" ] && : > "{marker}"\nsleep 1\n'


def little_app(folder: Path, log: Path, version: str = __version__) -> Copy:
    app = folder / f'{NAME}.app'
    program = program_in(app)
    program.parent.mkdir(parents=True)
    (app / 'Contents' / 'Resources').mkdir()
    (app / 'Contents' / 'Resources' / 'ñ.txt').write_text('a part')
    (app / 'Contents' / 'Info.plist').write_bytes(plistlib.dumps({
        'CFBundleIdentifier': 'local.audio-multitool.trial', 'CFBundleExecutable': NAME, 'CFBundleName': NAME, 'CFBundlePackageType': 'APPL',
        'CFBundleShortVersionString': version, 'LSUIElement': True}))
    program.write_text(SCRIPT.format(log=log, note=note._path(), marker=note._path().with_name(note.MARKER)))
    program.chmod(0o755)
    subprocess.run(['/usr/bin/codesign', '-s', '-', '--force', '--deep', str(app)], check=True, capture_output=True)
    return Copy(app, program)


@pytest.fixture(autouse=True)
def no_start_check(monkeypatch):
    monkeypatch.setattr(updating, 'start_check', lambda *_: {})


def test_an_app_moves_with_its_signature_whole(stand_ins, tmp_path):
    copy = little_app(stand_ins / 'Downloads', tmp_path / 'log')
    older = little_app(place.programs_folder(), tmp_path / 'log', '0.2.0')
    assert files.version_of(older.folder) == '0.2.0' and files.others(copy.folder) == []
    ready = work.prepare(copy, cancel=CancelToken())
    said = work.put_in_place(ready, {})
    assert work.start_there(ready, said, seconds=30)
    there = place.target(copy)
    assert files.version_of(there.folder) == __version__ and files.signed(there.folder)
    assert (tmp_path / 'log').read_text().splitlines() == [str(there.program)]
    said.pid = 0
    result = arrive.settle(said, there)
    assert result.old == arrive.GONE and not copy.folder.exists() and [p.name for p in place.programs_folder().iterdir()] == [f'{NAME}.app']


@pytest.mark.parametrize('where', ['Contents/Resources/film.mp4', 'film.mp4', 'Contents/film.mp4'])
def test_a_file_put_into_the_old_app_keeps_it(stand_ins, tmp_path, where):
    copy = little_app(stand_ins / 'Downloads', tmp_path / 'log')
    there = little_app(place.programs_folder(), tmp_path / 'log')
    (copy.folder / where).write_text('mine')
    assert arrive.remove(copy.folder, there, tries=1).why == 'others' and (copy.folder / where).exists()


@rented
def test_an_app_that_macos_runs_from_a_random_place_is_known_by_its_real_one(tmp_path, monkeypatch):
    """As after the person has allowed it: macOS still runs it from elsewhere, also a copy of it in Applications. The mark stays on both."""
    log = tmp_path / 'log'
    copy = little_app(Path.home() / f'am-trial-{os.getpid()}', log)
    source = tmp_path / 'main.c'                        # macOS wants a real program here, not a script
    source.write_text('#include <stdio.h>\n#include <mach-o/dyld.h>\nint main(void) { char p[4096]; unsigned n = 4096; _NSGetExecutablePath(p, &n); '
                      f'FILE *f = fopen("{log}", "a"); fprintf(f, "%s\\n", p); fclose(f); return 0; }}\n')
    copy.program.unlink()
    subprocess.run(['cc', '-o', str(copy.program), str(source)], check=True, capture_output=True)
    subprocess.run(['/usr/bin/codesign', '-s', '-', '--force', '--deep', str(copy.folder)], check=True, capture_output=True)
    for path in (copy.folder, copy.program):
        subprocess.run(['/usr/bin/xattr', '-w', 'com.apple.quarantine', '00c3;66000000;Safari;', str(path)], check=True)
    subprocess.run(['/usr/bin/open', '-g', str(copy.folder)], timeout=30)
    end = time.monotonic() + 20
    while not log.exists() and time.monotonic() < end:
        time.sleep(0.1)
    ran = Path(log.read_text().splitlines()[0])
    assert '/AppTranslocation/' in str(ran)
    monkeypatch.setattr(launch, 'packaged', lambda: True)
    monkeypatch.setattr(sys, 'executable', str(ran))
    launch.original_bundle.cache_clear()
    assert launch.mac_bundle() == ran.parents[2] and place.same(mover.this_copy().folder, copy.folder)
    files.copy(launch.mac_bundle(), tmp_path / 'new' / f'{NAME}.app', CancelToken())
    mark = subprocess.run(['/usr/bin/xattr', '-p', 'com.apple.quarantine', str(tmp_path / 'new' / f'{NAME}.app')], capture_output=True, text=True).stdout
    assert mark.startswith('00c3')
    launch.original_bundle.cache_clear()


@rented
def test_the_real_trash(tmp_path, monkeypatch):
    copy = little_app(tmp_path / 'Audio-Multitool-0.14.0-mac', tmp_path / 'log')
    monkeypatch.delenv('AUDIO_MULTITOOL_TRIAL')
    assert arrive.to_the_bin(copy.folder) and not copy.folder.exists()
