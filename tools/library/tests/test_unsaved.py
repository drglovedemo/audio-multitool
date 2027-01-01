"""Unsaved edits when the app closes, and after a crash (v.8.10.0)."""
import json

import pytest
from mutagen.easyid3 import EasyID3
from PySide6.QtWidgets import QMessageBox, QWidget

from conftest import snapshot, two_look_alikes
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
    return two_look_alikes(sources.with_name('Alike'), (sources / 'tone.mp3').read_bytes())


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


# ---------- odd names, Clear all and songs that were saved already ----------

def test_a_name_that_is_not_plain_text_does_not_stop_the_recovery_file(tmp_path):
    kept = recovery.RecoveryFile(tmp_path)
    entry = {'path': 'C:/Music/odd \ud800.mp3', 'source': 'C:/Music/odd \ud800.mp3', 'folder': '', 'clear_all': False,
             'original': {'title': ''}, 'current': {'title': 'Été'}, 'cover': ''}
    kept.write([entry])
    assert kept.read() == [entry]


def test_the_recovery_file_is_on_the_drive_before_it_replaces_the_old_one(tmp_path, monkeypatch):
    steps = []
    monkeypatch.setattr(recovery.os, 'fsync', lambda number, real=recovery.os.fsync: steps.append('flushed') or real(number))
    monkeypatch.setattr(recovery.os, 'replace', lambda a, b, real=recovery.os.replace: steps.append('replaced') or real(a, b))
    recovery.RecoveryFile(tmp_path).write([{'path': 'x'}])
    assert steps == ['flushed', 'replaced']


@pytest.mark.parametrize('step', ['read', 'replace', 'remove'])
def test_a_recovery_file_in_use_for_a_moment_is_tried_again(tmp_path, monkeypatch, step):
    """A virus scanner, or the app reading it in the same instant: Windows refuses then."""
    kept, refused = recovery.RecoveryFile(tmp_path), []
    entry = {'path': 'a', 'source': 'a', 'folder': '', 'original': {}, 'current': {'title': 'New'}, 'cover': ''}
    kept.write([entry])
    where, name = {'read': (recovery.Path, 'read_text'), 'replace': (recovery.os, 'replace'),
                   'remove': (recovery.Path, 'unlink')}[step]
    real = getattr(where, name)

    def busy(*args, **kwargs):
        if len(refused) < 3:
            refused.append(1)
            raise PermissionError(13, 'in use')
        return real(*args, **kwargs)
    monkeypatch.setattr(where, name, busy)
    monkeypatch.setattr(recovery.RecoveryFile, 'READ_WAIT', 10)          # (a slow computer may need longer for the three tries)
    if step == 'remove':
        kept.write([])
        assert not kept.path.exists()
    else:
        kept.write([entry, entry])
        assert len(kept.read()) == 2
    assert len(refused) == 3


def test_clear_all_with_a_new_cover_comes_back_as_no_cover(sources):
    track = logic.load_track(sources / 'tone.mp3')
    logic.set_cover([track], b'\xff\xd8\xff')
    track.clear_all = True
    track.current = dict.fromkeys(track.current, '')
    entry = recovery.entry_of(track, None)
    back, why = recovery.find(entry, {})
    assert not why
    recovery.bring_back(entry, back)
    assert back.clear_all and back.cover is None                    # the new picture was not kept: the save has none


def crash_after_saving(sources, change):
    """The app saved this song and ended before the recovery file followed. Returns what that file still says."""
    track = logic.load_track(sources / 'tone.mp3')
    change(track)
    entry = recovery.entry_of(track, None)
    saved = logic.save_track(track, current_guard())
    return entry, saved


def cover(track, picture):
    logic.set_cover([track], picture.read_bytes())


@pytest.mark.parametrize('kind', ['text', 'cover too', 'no cover', 'clear all'])
def test_a_song_that_was_saved_already_is_not_offered_again(sources, isolated_settings, fixture_dir, kind):
    def change(track):
        track.current['title'] = 'Evening work'
        if kind == 'cover too':
            cover(track, fixture_dir / 'red.jpg')
        elif kind == 'no cover':
            track.cover = None
        elif kind == 'clear all':
            logic.clear_metadata([track])
    entry, saved = crash_after_saving(sources, change)
    assert not saved.in_place
    assert recovery.find(entry, recovery.saved_copies(current_guard())) == (None, recovery.SAVED)
    # another edit made after that save is still offered
    later = {**entry, 'current': {**entry['current'], 'genre': 'Something else'}}
    assert recovery.find(later, recovery.saved_copies(current_guard()))[0] is not None
    saved.path.unlink()                                             # the copy is gone: the edits are needed again
    assert recovery.find(entry, recovery.saved_copies(current_guard()))[0] is not None


def test_a_cover_that_was_not_saved_is_not_called_saved(sources, isolated_settings, fixture_dir):
    file = EasyID3(sources / 'tone.mp3')
    file['date'], file['composer'] = '2020', 'Someone'                                    # still in the copy: nothing was cleared there
    file.save()
    entry, _saved = crash_after_saving(sources, lambda track: track.current.update(title='Evening work'))
    fuller = {**entry['current'], 'date': entry['current']['date'] + '-05-31'}       # not the same as only the year
    for change in ({'cover': 'new'}, {'clear_all': True}, {'current': fuller}):
        assert recovery.find({**entry, **change}, recovery.saved_copies(current_guard()))[0] is not None


def test_a_song_saved_in_its_own_place_is_not_offered_again(qtbot, page, sources):
    _crashed, track = edited(qtbot, page, sources)
    file = EasyID3(track.path)                              # as "Save to original" does, just before the crash
    file['title'] = 'Evening work'
    file.save()
    tab = page()
    tab.bring_back_edits()
    ready(qtbot, tab)
    assert tab.model.tracks == [] and tab.status.text() == texts.SAVED_ALREADY.format(count=1)
    assert tab.recovery_strip.isHidden()
    qtbot.waitUntil(lambda: not tab.recovery.path.exists(), timeout=5000)


def crash_again(qtbot, page, sources, key, text):
    """After a crash the offer is overlooked, the same song gets another edit, and the app crashes once more."""
    tab = page()
    tab.load([sources])
    ready(qtbot, tab)
    track = next(t for t in tab.model.tracks if t.path.name == 'tone.mp3')
    tab.view.select_nodes([track])
    with tab.editing([track], key):
        track.current[key] = text
    qtbot.waitUntil(lambda: any(e['current'][key] == text for e in tab.recovery.read()), timeout=5000)


def test_a_second_crash_keeps_the_edits_of_the_first(qtbot, page, sources):
    edited(qtbot, page, sources)
    crash_again(qtbot, page, sources, 'genre', 'House')
    tab = page()
    assert len(tab._left_behind) == 2 and tab.recovery_text.text() == texts.LEFT_BEHIND.format(count=1)     # one song
    tab.bring_back_edits()
    ready(qtbot, tab)
    [back] = tab.model.tracks                                                           # once in the list, both edits
    assert (back.current['title'], back.current['genre']) == ('Evening work', 'House') and tab.recovery_strip.isHidden()
    assert tab.status.text() == texts.BROUGHT_BACK.format(count=1)
    tab.undo()
    assert not back.changed


def test_the_same_field_typed_twice_brings_the_newer_and_keeps_the_older(qtbot, page, sources):
    edited(qtbot, page, sources)
    crash_again(qtbot, page, sources, 'title', 'Late work')
    tab = page()
    tab.load([sources])                                                                 # also when the song is listed
    ready(qtbot, tab)
    count = len(tab.model.tracks)
    tab.bring_back_edits()
    ready(qtbot, tab)
    assert len(tab.model.tracks) == count
    assert [t.current['title'] for t in tab.model.tracks if t.changed] == ['Late work']
    assert [e['current']['title'] for e in tab._left_behind] == ['Evening work'] and not tab.recovery_strip.isHidden()
    assert texts.OLDER_EDITS.format(count=1) in tab.status.text()
    qtbot.waitUntil(lambda: len(tab.recovery.read()) == 2, timeout=5000)                # and neither is lost on disk


def test_edits_that_can_be_joined():
    def entry(cover='', clear=False, **fields):
        return {'path': 'a', 'original': {'title': 'T', 'genre': ''}, 'cover': cover, 'clear_all': clear,
                'current': {'title': 'T', 'genre': '', **fields}}
    joined = recovery.joined(entry(title='A', cover='removed'), entry(genre='B'))
    assert joined['current'] == {'title': 'A', 'genre': 'B'} and joined['cover'] == 'removed'
    assert recovery.joined(entry(title='A'), entry(title='A', genre='B'))['current'] == {'title': 'A', 'genre': 'B'}
    assert recovery.joined(entry(title='A'), entry(title='B')) is None
    assert recovery.joined(entry(title=''), entry(title='B')) is None                   # emptied is an edit too
    assert recovery.joined(entry(cover='removed'), entry(cover='new')) is None
    assert recovery.joined(entry(clear=True, title=''), entry(genre='B')) is None


def test_a_renamed_file_takes_its_waiting_edits_along(qtbot, page, sources, isolated_settings, monkeypatch):
    guard = current_guard()
    copy = guard.folder('Tagged') / 'Old name.mp3'
    copy.write_bytes((sources / 'tone.mp3').read_bytes())
    entry = recovery.entry_of(logic.load_track(copy), None)
    entry['current']['title'] = 'Evening work'
    recovery.RecoveryFile(isolated_settings.path.parent).write([entry])
    tab = page()
    tab.load([copy])
    ready(qtbot, tab)
    [track] = tab.model.tracks
    new = copy.with_name('New name.mp3')
    copy.rename(new)
    tab._renamed([(track, new.name)], [(copy, new.name)], [new])
    assert [e['path'] for e in tab._left_behind] == [str(new)]
    qtbot.waitUntil(lambda: [e['path'] for e in tab.recovery.read()] == [str(new)], timeout=5000)
    tab.bring_back_edits()
    ready(qtbot, tab)
    assert [t.current['title'] for t in tab.model.tracks] == ['Evening work'] and tab.recovery_strip.isHidden()
