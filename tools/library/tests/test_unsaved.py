"""Unsaved edits when the app closes, and after a crash (v.8.10.0)."""
import json

import pytest
from mutagen.easyid3 import EasyID3
from PySide6.QtWidgets import QMessageBox, QWidget

from conftest import snapshot
from core import safety, tags
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, recovery, texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def page(qtbot, isolated_settings, monkeypatch):
    """Makes Library pages, as a new start of the app would."""
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    monkeypatch.setattr(ui, 'KEEP_EDITS_MS', 20)

    def make():
        tab = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
        qtbot.addWidget(tab)
        tab.show()
        qtbot.waitExposed(tab)
        return tab
    return make


def ready(qtbot, tab):
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)


def edited(qtbot, page, sources):
    """A page with a folder of two songs, one of them edited, whose edit has reached the recovery file."""
    tab = page()
    tab.load([sources])
    ready(qtbot, tab)
    track = next(t for t in tab.model.tracks if t.path.name == 'tone.mp3')
    tab.view.select_nodes([track])
    tab.boxes['title'].selectAll()
    qtbot.keyClicks(tab.boxes['title'], 'Evening work')
    qtbot.waitUntil(lambda: [e['current']['title'] for e in tab.recovery.read()] == ['Evening work'], timeout=5000)
    return tab, track


def test_edits_come_back_after_a_crash(qtbot, page, sources):
    before = snapshot(sources)
    _crashed, track = edited(qtbot, page, sources)          # it never closes: a crash
    tab = page()
    assert not tab.recovery_strip.isHidden() and tab.model.tracks == []
    assert tab.recovery_text.text() == '1 song had unsaved edits when the app closed unexpectedly.'
    tab.bring_back_button.click()
    ready(qtbot, tab)
    [back] = tab.model.tracks
    assert back.path == track.path and back.current == track.current and back.changed
    assert tab.model.groups()[0].folder == sources.resolve() and tab.recovery_strip.isHidden()
    assert snapshot(sources) == before
    tab.undo()
    assert not back.changed


def test_a_file_that_changed_since_keeps_its_own_tags(qtbot, page, sources):
    _crashed, track = edited(qtbot, page, sources)
    file = EasyID3(track.path)                              # another program, on the test's own copy
    file['artist'] = 'Someone'
    file.save()
    tab = page()
    tab.bring_back_edits()
    ready(qtbot, tab)
    assert tab.model.tracks == [] and texts.NOT_BROUGHT_BACK.format(count=1) in tab.status.text()


def test_edits_of_a_drive_that_is_not_there_wait_for_it(qtbot, page, sources):
    _crashed, track = edited(qtbot, page, sources)
    away = sources.with_name('unplugged')
    sources.rename(away)
    tab = page()
    tab.bring_back_edits()
    ready(qtbot, tab)
    assert tab.model.tracks == [] and tab.status.text() == texts.NOT_REACHED.format(count=1)
    assert not tab.recovery_strip.isHidden()
    qtbot.wait(100)                                         # longer than KEEP_EDITS_MS: the file is not removed
    tab.shutdown()
    away.rename(sources)
    later = page()
    later.bring_back_edits()
    ready(qtbot, later)
    assert [t.current['title'] for t in later.model.tracks] == ['Evening work'] and later.recovery_strip.isHidden()


def test_only_the_edits_that_came_back_leave_the_offer(qtbot, page, sources, monkeypatch):
    first, _track = edited(qtbot, page, sources)
    first.view.selectAll()
    first.genre_preset('Rock')
    qtbot.waitUntil(lambda: len(first.recovery.read()) > 1, timeout=5000)
    count = len(first.recovery.read())
    (sources / 'tone.flac').unlink()
    tab = page()
    tab.bring_back_edits()
    ready(qtbot, tab)
    assert len(tab.model.tracks) == count - 1 and [e['path'][-9:] for e in tab._left_behind] == ['tone.flac']
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    tab.forget_button.click()
    qtbot.waitUntil(lambda: len(tab.recovery.read()) == count - 1, timeout=5000)
    assert tab.recovery_strip.isHidden()


def test_a_recovery_file_that_is_busy_is_never_written_over(qtbot, page, sources, monkeypatch):
    edited(qtbot, page, sources)
    real, busy = recovery.Path.read_text, [True]

    def read_text(self, *args, **kwargs):
        if self.name == recovery.NAME and busy[0]:
            raise PermissionError(13, 'in use', str(self))
        return real(self, *args, **kwargs)
    monkeypatch.setattr(recovery.Path, 'read_text', read_text)
    tab = page()
    tab.load([sources / 'tone.flac'])
    ready(qtbot, tab)
    tab.view.selectAll()
    tab.genre_preset('Rock')
    qtbot.wait(150)
    kept = json.loads(tab.recovery.path.read_bytes())
    assert [e['current']['title'] for e in kept] == ['Evening work']
    closing = page()
    closing.shutdown()
    assert tab.recovery.path.exists()
    busy[0] = False                                         # a moment later: both are kept, and the offer appears
    qtbot.waitUntil(lambda: len(tab.recovery.read()) == 2, timeout=5000)
    assert not tab.recovery_strip.isHidden()


def test_an_offer_nobody_answered_stays_and_forget_removes_it(qtbot, page, sources, monkeypatch):
    edited(qtbot, page, sources)
    second = page()
    second.load([sources / 'tone.flac'])
    ready(qtbot, second)
    second.view.selectAll()
    second.genre_preset('Rock')
    qtbot.waitUntil(lambda: len(second.recovery.read()) == 2, timeout=5000)
    second.shutdown()                                       # closed normally, its own edit was given up
    third = page()
    assert len(third.recovery.read()) == 1 and not third.recovery_strip.isHidden()
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    third.forget_button.click()
    assert third.recovery_strip.isHidden()
    qtbot.waitUntil(lambda: not third.recovery.path.exists(), timeout=5000)


def test_nothing_stays_after_saving_or_closing_normally(qtbot, page, sources):
    tab, _track = edited(qtbot, page, sources)
    tab.save(tab.model.tracks)
    ready(qtbot, tab)
    qtbot.waitUntil(lambda: not tab.recovery.path.exists(), timeout=5000)
    tab.genre_preset('Rock')
    qtbot.waitUntil(tab.recovery.path.exists, timeout=5000)
    tab.shutdown()
    assert not tab.recovery.path.exists()


def test_a_damaged_recovery_file_is_no_problem(tmp_path):
    kept = recovery.RecoveryFile(tmp_path)
    for text in ('{', '[1, {"path": 3}]', json.dumps([{'path': 'a', 'source': 'a', 'folder': '', 'original': {},
                                                      'current': {'nonsense': 'x'}}])):
        kept.path.write_text(text, 'utf-8')
        assert kept.read() == []


def test_closing_can_save_first_and_then_closes(qtbot, page, sources, monkeypatch):
    tab, _track = edited(qtbot, page, sources)
    closed = []
    monkeypatch.setattr(QWidget, 'close', lambda self: closed.append(self) or True)
    for answer, may_close in ((None, False), ('drop', True)):
        monkeypatch.setattr(tab, 'ask_unsaved', lambda *a, answer=answer: answer)
        assert tab.can_close() is may_close and not tab.busy()
    monkeypatch.setattr(tab, 'ask_unsaved', lambda *a: 'save')
    assert not tab.can_close() and closed == []             # not before it is saved
    ready(qtbot, tab)
    assert closed == [tab.window()] and tab.can_close()
    assert tags.read_tags(current_guard().root / safety.TAGGED / 'tone.mp3').fields['title'] == 'Evening work'


def test_a_failed_save_does_not_close_the_app(qtbot, page, sources, monkeypatch):
    tab, track = edited(qtbot, page, sources)
    closed = []
    monkeypatch.setattr(QWidget, 'close', lambda self: closed.append(self) or True)
    monkeypatch.setattr(tab, 'ask_unsaved', lambda *a: 'save')
    monkeypatch.setattr(logic, 'save_many', lambda tracks, *a, **k: [OSError('disk full') for _ in tracks])
    tab.can_close()
    ready(qtbot, tab)
    assert closed == [] and track.changed and track.status == texts.STATUS_FAILED


def test_the_list_can_be_saved_before_it_is_cleared(qtbot, page, sources, monkeypatch):
    tab, _track = edited(qtbot, page, sources)
    monkeypatch.setattr(tab, 'ask_unsaved', lambda *a: None)
    tab.clear_list()
    assert tab.model.tracks
    monkeypatch.setattr(tab, 'ask_unsaved', lambda *a: 'save')
    tab.clear_list()
    ready(qtbot, tab)
    assert tab.model.tracks == [] and (current_guard().root / safety.TAGGED / 'tone.mp3').is_file()


# ---------- "Maße" and "Masse" are two songs ----------

def look_alikes(sources):
    folder = sources.with_name('Alike')
    folder.mkdir()
    pair = [folder / 'Masse.mp3', folder / 'Maße.mp3']
    for path in pair:
        path.write_bytes((sources / 'tone.mp3').read_bytes())
    return pair


def test_songs_with_names_that_only_look_alike_are_both_listed(qtbot, page, sources):
    tab = page()
    for path in look_alikes(sources):
        tab.load([path])
        ready(qtbot, tab)
    assert [t.path.name for t in tab.model.tracks] == ['Masse.mp3', 'Maße.mp3']


def test_brought_back_edits_go_to_their_own_song(qtbot, page, sources):
    masse, maße = look_alikes(sources)
    first = page()
    first.load([maße])
    ready(qtbot, first)
    first.view.selectAll()
    first.genre_preset('Rock')
    qtbot.waitUntil(lambda: len(first.recovery.read()) == 1, timeout=5000)
    tab = page()
    tab.load([masse])
    ready(qtbot, tab)
    tab.bring_back_edits()
    ready(qtbot, tab)
    assert {t.path.name: t.changed for t in tab.model.tracks} == {'Masse.mp3': False, 'Maße.mp3': True}
