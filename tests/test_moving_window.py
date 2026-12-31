"""The app moves itself to Programs (app/moving): what is seen of it, and how the window and setup take part. The work itself: test_moving.py. The copy
that "runs" here is a made-up folder of the test's own."""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel

from app import fileassoc, handover, launch, startmenu
from app.moving import arrive, files, mover, note, panel, place, texts, work
from app.moving.mover import SAID_KEY
from app.setup import texts as setup_texts
from app.update import where
from app.update.where import NAME
from core import __version__, programs, system
from tests.test_moving import make_app, there, tried  # noqa: F401 (a fixture)
from tests.test_skins import app_look  # noqa: F401 (a fixture)

pytestmark = pytest.mark.gui
windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')


def window_with(qtbot):
    from app.window import MainWindow
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(960, 600)
    window.show()
    return window


class NoStrip:
    line = None


def strip(window):
    return window.move_strip or NoStrip


@pytest.fixture
def running(stand_ins, monkeypatch, tried):  # noqa: F811
    """This copy is the packaged app in Downloads. ``running(folder)``: it is somewhere else."""
    def runs(folder: Path):
        copy = make_app(folder) if not folder.exists() else where.Copy(folder, where.program_in(folder))
        monkeypatch.setattr(where, 'this_copy', lambda: copy)
        monkeypatch.setattr(launch, 'packaged', lambda: True)
        monkeypatch.setattr(launch, 'program', lambda: (copy.program, None))
        return copy
    monkeypatch.setattr(programs, 'missing', lambda *names: [])
    monkeypatch.setattr(startmenu, 'turn_on', lambda: None)
    monkeypatch.setattr(startmenu, 'state', lambda: 'off')
    runs.copy = runs(stand_ins / 'Downloads' / NAME)
    return runs


@pytest.fixture
def closes(monkeypatch):
    """What the window does once a copy waits: the app itself is not ended here."""
    from app.window import MainWindow
    seen = []
    monkeypatch.setattr(MainWindow, '_quit_application', lambda self: seen.append('quit'))
    monkeypatch.setattr(launch, 'start_new_copy', lambda *_args: seen.append('again'))
    monkeypatch.setattr(mover.Mover, 'go', lambda self, **_: seen.append(('go', self.ready.version, self.then)) or True)
    return seen


def options_of(qtbot, new=True):
    window = window_with(qtbot)
    window.settings.set(startmenu.OFFERED, None if new else True)
    setup = window.settings_page.open_setup()
    setup.show_options()
    return window, setup, setup.options_step


def test_setup_offers_it_first_and_switched_on_only_for_a_new_installation(qtbot, running, monkeypatch):
    _window, setup, step = options_of(qtbot)
    assert step.move.isChecked() and step.move.accessibleName() == mover.named(setup_texts.MOVE)
    assert step.move.mapTo(step, step.move.rect().topLeft()).y() < step.start_menu.mapTo(step, step.start_menu.rect().topLeft()).y() \
        if system.IS_WINDOWS else True
    setup.close()
    _window, setup, step = options_of(qtbot, new=False)
    assert not step.move.isChecked()
    setup.close()
    monkeypatch.setattr(place, 'standing', lambda copy: place.ON_PURPOSE)       # a stick
    _window, setup, step = options_of(qtbot)
    assert not step.move.isChecked()
    setup.close()
    monkeypatch.setattr(place, 'standing', lambda copy: place.THERE)
    _window, _setup, step = options_of(qtbot)
    assert step.move is None


def test_from_source_nothing_of_it_is_seen(qtbot):
    window, _setup, step = options_of(qtbot)
    assert step.move is None and not window.settings_page.mover.offered
    window.settings_page.mover.startup()
    assert strip(window).line is None


@windows
def test_continue_moves_it_and_the_new_copy_goes_on(qtbot, running, closes, fake_run_registry):
    window, _setup, step = options_of(qtbot)
    step.right_click.click()
    step.open_with.click()
    step.continue_button.click()
    assert not step.continue_button.isEnabled() and step.move_said.isVisible()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    assert closes == [('go', __version__, {'setup': True, 'open_with': True}), 'quit']
    assert fileassoc.windows_state() == 'off'                   # the new copy does that; the other entries follow it (``entries.py``)
    assert window.settings.get(SAID_KEY) is True and files.whole(window.settings_page.mover.ready.new)


def test_one_that_cannot_move_says_so_once_and_the_next_continue_goes_on(qtbot, running, closes, monkeypatch):
    monkeypatch.setattr(work, 'look', lambda *_: (_ for _ in ()).throw(work.CannotMove('The drive is full.')))
    _window, setup, step = options_of(qtbot)
    step.continue_button.click()
    qtbot.waitUntil(step.continue_button.isEnabled, timeout=20000)
    assert setup.options_step is step and step.move_said.text() == 'The app was not moved. The drive is full.' and not step.move.isChecked()
    assert closes == []
    step.continue_button.click()
    qtbot.waitUntil(lambda: setup.options_step is None, timeout=20000)


def test_not_while_something_is_being_made(qtbot, running, closes):
    import threading
    window, _setup, step = options_of(qtbot)
    held = threading.Event()
    window.jobs.submit('a job', 'converter', lambda job: held.wait(20))
    try:
        step.continue_button.click()
        assert step.move_said.text() == texts.STAYS.format(reason=texts.AT_WORK) and closes == []
    finally:
        held.set()


def test_when_somebody_says_no_to_closing_the_app_stays(qtbot, running, closes, monkeypatch):
    window, _setup, step = options_of(qtbot)
    monkeypatch.setattr(type(window), 'quit_app', lambda self, again=None: False)
    step.continue_button.click()
    qtbot.waitUntil(step.continue_button.isEnabled, timeout=20000)
    assert closes == [] and window.settings_page.mover.ready is None and not there().folder.exists()
    qtbot.waitUntil(lambda: not [p for p in place.programs_folder().iterdir()], timeout=5000)


def test_no_to_closing_gives_the_move_up_though_another_job_runs(qtbot, running, closes, monkeypatch):
    """A download of hours is no page that saves first."""
    import threading
    window, held = window_with(qtbot), threading.Event()
    monkeypatch.setattr(type(window), 'quit_app', lambda self, again=None: False)
    monkeypatch.setattr('app.window.STAYS_MS', 50)
    moves = window.settings_page.mover
    moves.close_wanted.disconnect()
    moves.start()
    qtbot.waitUntil(lambda: moves.ready is not None, timeout=20000)
    window.jobs.submit('a download', 'downloader', lambda job: held.wait(20))
    try:
        assert not window.restart_for_move()
        qtbot.waitUntil(lambda: moves.ready is None, timeout=5000)
        assert not window.restart_for_move() and closes == []                   # given up: nothing to restart for
    finally:
        held.set()


@windows
def test_open_audio_files_switched_off_together_with_the_move(qtbot, running, closes, monkeypatch):
    fileassoc.set_up_windows()
    window, _setup, step = options_of(qtbot)
    window.settings_page._show_open_with_state()
    _window, _setup, step = options_of(qtbot)
    assert step.open_with.isChecked()
    step.open_with.click()
    step.continue_button.click()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    assert fileassoc.windows_state() == 'off' and closes[0][2]['open_with'] is False


def test_a_failed_change_brings_this_copy_back_with_the_reason(qtbot, running, monkeypatch):
    window = window_with(qtbot)
    moves_ = window.settings_page.mover
    moves_.ready, moves_.then = object(), {'setup': True, 'open_with': True}

    def refuses(ready, then):
        raise work.CannotMove('Something is using this folder: X')
    monkeypatch.setattr(work, 'put_in_place', refuses)
    assert not moves_.go()
    said = mover.setup_waits()
    assert said is not None and said.step == note.FAILED
    setup = window.settings_page.open_setup(goes_on=said)
    assert setup.options_step.move_said.text() == 'The app was not moved. Something is using this folder: X'
    assert not setup.options_step.move.isChecked()
    assert not system.IS_WINDOWS or setup.options_step.open_with.isChecked()    # chosen before, and not forgotten


def test_after_the_move_setup_goes_on_with_the_downloads(qtbot, running, stand_ins, monkeypatch):
    running(place.programs_folder() / NAME)
    note.write(note.Note(note.STARTING, str(running.copy.folder), str(there().folder), version=__version__,
                         then={'setup': True, 'open_with': system.IS_WINDOWS}))
    window = window_with(qtbot)
    confirmed, confirm = [], arrive.confirm
    monkeypatch.setattr(arrive, 'confirm', lambda note_: confirm(note_) or confirmed.append(note_.marker.exists()))
    said = []
    window.settings_page.mover.said.connect(said.append)
    window.start_updates()
    window.offer_setup_when_checked()
    setup = window.settings_page.setup_window
    assert setup.isVisible() and setup.programs_step.isVisible() and setup.options_step is None
    assert confirmed == [True]                                  # at once: the old copy waits for it
    qtbot.waitUntil(lambda: note.read() is None, timeout=20000)
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert said == [mover.named(texts.MOVED)] and not running.copy.folder.exists() and len(list((stand_ins / 'Recycle Bin').iterdir())) == 1
    if system.IS_WINDOWS:
        qtbot.waitUntil(lambda: fileassoc.windows_state() == 'on', timeout=5000)
        assert setup.opens_audio                                # Windows' page waits for the end of setup


def test_a_folder_that_stayed_is_told_in_a_line_with_the_way_there(qtbot, running, monkeypatch):
    (running.copy.folder / 'film.mp4').write_text('mine')
    running(place.programs_folder() / NAME)
    note.write(note.Note(note.STARTING, str(running.copy.folder), str(there().folder), version=__version__))
    window = window_with(qtbot)
    window.settings_page.mover.startup()
    qtbot.waitUntil(lambda: strip(window).line is not None, timeout=20000)
    line, opened = strip(window).line, []
    assert line.words.text() == mover.named(texts.KEPT_OTHERS, folder='Downloads')
    monkeypatch.setattr(panel, 'open_folder', lambda folder, parent: opened.append(folder))
    line.buttons[0].click()
    assert opened == [running.copy.folder] and strip(window).line is None and (running.copy.folder / 'film.mp4').exists()


def line_at_start(qtbot, window):
    window.settings_page.mover.startup()
    qtbot.wait(300)
    return strip(window).line


def test_who_uses_it_from_downloads_is_told_once(qtbot, running, closes):
    window = window_with(qtbot)
    line = line_at_start(qtbot, window)
    assert line.words.text() == mover.named(texts.LINE_OFFER, folder='Downloads') and [key.text() for key in line.buttons] == ['Move', 'Not now']
    line.buttons[1].click()
    assert strip(window).line is None and closes == []
    assert line_at_start(qtbot, window) is None                 # not again


def test_the_line_moves_it(qtbot, running, closes):
    window = window_with(qtbot)
    line_at_start(qtbot, window).buttons[0].click()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    assert closes == [('go', __version__, {}), 'quit']


def test_why_the_line_could_not_move_it_is_said(qtbot, running, closes, monkeypatch):
    window, said = window_with(qtbot), []
    monkeypatch.setattr(window.bottom_bar, 'show_message', lambda words, **more: said.append((words, more.get('error'))))
    line = line_at_start(qtbot, window)
    monkeypatch.setattr(work, 'prepare', lambda *_args, **_more: (_ for _ in ()).throw(work.CannotMove(texts.DRIVE_FULL)))
    line.buttons[0].click()
    qtbot.waitUntil(lambda: (texts.STAYS.format(reason=texts.DRIVE_FULL), True) in said, timeout=20000)
    assert closes == []


def test_a_stick_gets_no_line_but_the_row_in_settings(qtbot, running, monkeypatch):
    monkeypatch.setattr(place, 'standing', lambda copy: place.ON_PURPOSE)
    window = window_with(qtbot)
    assert line_at_start(qtbot, window) is None
    window.show_tool('settings')
    window.settings_page.overview.open('computer')
    assert window.settings_page.move_row.isVisible()


def test_the_row_in_settings(qtbot, running, closes):
    window = window_with(qtbot)
    row = window.settings_page.move_row
    window.show_tool('settings')
    window.settings_page.overview.open('computer')
    assert row.isVisible() and row.note.text() == mover.named(texts.ROW_NOTE, folder='Downloads') and row.go.text() == texts.BUTTON_MOVE
    make_app(there().folder)
    row.shown()
    assert row.note.text() == mover.named(texts.ROW_NOTE_THERE, version=__version__) and row.go.text() == texts.BUTTON_OPEN
    row.go.click()
    qtbot.waitUntil(lambda: bool(closes), timeout=20000)
    assert closes[0] == ('go', __version__, {})
    window.settings_page.mover.stay()
    window.settings_page.mover.failed.emit('The drive is full.')
    assert row.note.text() == 'The app was not moved. The drive is full.' and row.note.property('role') == 'error'


def test_a_copy_in_its_place_has_no_row(qtbot, running):
    running(place.programs_folder() / NAME)
    window = window_with(qtbot)
    window.show_tool('settings')
    window.settings_page.overview.open('computer')
    assert window.settings_page.move_row is None


def test_a_copy_that_was_opened_instead_offers_to_take_this_one_away(qtbot, running):
    running(place.programs_folder() / NAME)
    window = window_with(qtbot)
    moves = window.settings_page.mover
    moves.tell.emit('opened', running.copy.folder)
    line = strip(window).line
    assert line.words.text() == texts.NOT_NEEDED.format(folder='Downloads')
    line.buttons[1].click()                                     # Keep it
    moves.tell.emit('opened', running.copy.folder)
    assert strip(window).line is None and running.copy.folder.exists()
    window.settings.set(mover.KEEP_KEY, None)
    moves.tell.emit('opened', running.copy.folder)
    strip(window).line.buttons[0].click()
    qtbot.waitUntil(lambda: not running.copy.folder.exists(), timeout=20000)


def test_a_newer_copy_or_anything_else_is_not_spoken_of(qtbot, running, stand_ins):
    this = running(place.programs_folder() / NAME)
    window = window_with(qtbot)
    (stand_ins / 'Films').mkdir(parents=True)
    for folder in (make_app(stand_ins / 'Desktop' / NAME, '99.0.0').folder, this.folder, stand_ins / 'Films'):
        window.settings_page.mover.tell.emit('opened', folder)
        assert strip(window).line is None, folder


def cut_off(line) -> list[str]:
    return [each.text() for each in line.findChildren(QLabel) if each.isVisible() and each.height() < each.heightForWidth(each.width())] \
        + [key.text() for key in line.buttons if key.width() < key.sizeHint().width()]


@pytest.mark.parametrize('kind', ['offer', 'arrived', 'opened', 'stays'])
def test_no_line_is_cut_off(qtbot, running, in_language, app_look, kind):  # noqa: F811
    if kind == 'opened':
        running(place.programs_folder() / NAME)
    window = window_with(qtbot)
    what = {'offer': work.There(work.NOTHING), 'arrived': arrive.Result(arrive.KEPT, str(running.copy.folder), 'in use'), 'opened': running.copy.folder,
            'stays': texts.CANNOT_REPLACE.format(folder=r'D:\A folder with quite a long name\Programs\Audio Multitool')}[kind]
    window.settings_page.mover.tell.emit(kind, what)
    qtbot.wait(20)
    line = strip(window).line
    assert line is not None and cut_off(line) == [] and line.height() <= 64


# ----- the start -----

def test_a_second_start_waits_for_the_new_copy_and_hands_its_files_over(running, monkeypatch):
    from app import main
    answers, sent = iter([True, True, True, False]), []
    monkeypatch.setattr(note, 'under_way', lambda folder: next(answers))
    monkeypatch.setattr(handover, 'send', lambda files, queue=False, to='': sent.append((files, queue)) or len(sent) == 2)
    assert main.wait_while_moving(['a.mp3'], False) and sent == [(['a.mp3'], False)] * 2
    sent.clear()
    monkeypatch.setattr(note, 'under_way', lambda folder: False)
    assert not main.wait_while_moving([], False) and sent == []
