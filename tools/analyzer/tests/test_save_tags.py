""""Save to tags" in BPM & Key (v.8.10.0): what is written, what is left alone, and the owner's files. A stand-in Recycle
Bin is used, so no test puts files in the real one."""
import os
import subprocess
from pathlib import Path

import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

from conftest import FORMATS, NO_WINDOW, snapshot
from core import media, proc, safety, tags
from core import texts as core_texts
from core.bus import Bus
from core.errors import MultitoolError
from core.jobs import CancelToken, JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.analyzer import logic, memory, tag_window, tagging, texts, ui


@pytest.fixture
def bin_(tmp_path, monkeypatch):
    folder = tmp_path / 'Bin'
    folder.mkdir()
    moved = []

    def trash(path):
        where = folder / f'{len(moved)}-{Path(path).name}'
        os.replace(path, where)
        moved.append(where)
        return where

    monkeypatch.setattr(safety, 'move_to_trash', trash)
    return moved


def result(path, bpm=128.0, key='A minor', code='8A', bpm_sure=True, key_sure=True):
    return logic.Result(Path(path), bpm=bpm, beat_strength=0.9 if bpm_sure else 0.1, key=key, camelot=code,
                        key_score=0.9, key_margin=0.9 if key_sure else 0.0)


def song(path, **values):
    found = result(path, **values)
    return tagging.look(tagging.Song(Path(path), found, found, memory.stamp(path)))


def tagged(guard, path, **fields):
    """A copy of ``path`` in the output folder with these tags, as a song of the owner's."""
    folder = path.parent / 'Tagged before'
    folder.mkdir(exist_ok=True)
    with guard.workspace('Made') as workspace:
        temp = guard.copy_in(path, workspace)
        tags.write_tags(temp, guard, fields)
        (folder / path.name).write_bytes(temp.read_bytes())
    return folder / path.name


def saved(changes, guard, **more):
    outcomes = {}
    tagging.save_many(changes, guard, on_result=lambda index, outcome, count: outcomes.update({index: outcome}), **more)
    return outcomes


def values(path):
    fields = tags.read_tags(path).fields
    return fields['bpm'], fields['key']


# ---------- what is written ----------

@pytest.mark.parametrize('key, code, name', [('A minor', '8A', 'Am'), ('F# minor', '11A', 'F#m'), ('Db major', '3B', 'Db')])
def test_a_key_is_written_as_dj_programs_do(key, code, name):
    found = logic.Result(Path('x'), key=key, camelot=code)
    assert tagging.key_text(found, tagging.NAME) == name and tagging.key_text(found, tagging.CAMELOT) == code
    assert tagging.key_text(logic.Result(Path('x')), tagging.NAME) == ''


def test_what_is_in_the_tags_already_stays_unless_the_owner_says_so(sources, guard):
    other = song(tagged(guard, sources / 'tone.mp3', bpm='120', key='C'))
    same = song(tagged(guard, sources / 'tone.flac', bpm='128', key='Am'))
    half = song(tagged(guard, sources / 'tone.ogg', bpm='120'))
    new = song(sources / 'tone.wav')
    plan = tagging.plan([other, same, half, new], tagging.NAME)
    assert [(s, w) for s, w in plan.changes] == [(half, {'key': 'Am'}), (new, {'bpm': '128', 'key': 'Am'})]
    assert plan.differs == ['BPM 120 → 128, key C → Am  ·  tone.mp3', 'BPM 120 → 128  ·  tone.ogg'] and plan.same == 1
    plan = tagging.plan([other, same, half, new], tagging.NAME, replace_old=True)
    assert [w for _s, w in plan.changes] == [{'bpm': '128', 'key': 'Am'}] * 3 and len(plan.differs) == 2
    plan = tagging.plan([same], tagging.CAMELOT)                # the other way of writing the same key replaces it too
    assert plan.changes == [] and plan.differs == ['key Am → 8A  ·  tone.flac'] and plan.same == 0


def test_unsure_values_are_left_out_one_by_one(sources, guard):
    songs = [song(sources / 'tone.mp3', key_sure=False), song(sources / 'tone.flac', bpm_sure=False, key_sure=False),
             song(sources / 'tone.wav', bpm=None), song(sources / 'tone.ogg', bpm=None, key='', code='')]
    plan = tagging.plan(songs, tagging.NAME)
    assert [w for _s, w in plan.changes] == [{'bpm': '128'}, {'key': 'Am'}] and plan.unsure == 2 and plan.differs == []
    plan = tagging.plan(songs, tagging.NAME, unsure=True)
    assert [w for _s, w in plan.changes] == [{'bpm': '128', 'key': 'Am'}] * 2 + [{'key': 'Am'}]


def test_an_m4a_with_the_same_whole_tempo_is_not_written_again(sources, guard):
    m4a = song(tagged(guard, sources / 'tone.m4a', bpm='128', key='Am'), bpm=127.6)
    assert tagging.plan([m4a], tagging.NAME).same == 1
    plan = tagging.plan([song(sources / 'tone.m4a', bpm=127.6)], tagging.NAME)
    assert plan.rounded and values(saved(plan.changes, guard)[0].saved.path) == ('128', 'Am')


def test_files_without_a_place_for_tags_and_changed_or_missing_ones_are_named(sources, guard):
    video = sources / 'clip.mkv'
    video.write_bytes(b'x')
    unread = tagging.look(tagging.Song(sources / 'tone.mp3', result('a'), result('a'), None))
    gone = tagging.look(tagging.Song(sources / 'no.mp3', result('a'), result('a'), (1, 1)))
    plan = tagging.plan([song(video), unread, gone], tagging.NAME)
    assert plan.changes == [] and plan.problems[0] == 'clip.mkv: the app cannot write tags in .mkv files'
    assert plan.problems[1].endswith(texts.TAGS_CHANGED) and plan.problems[2].startswith('no.mp3: ')


# ---------- the files ----------

@pytest.mark.parametrize('fmt', [*FORMATS, 'wv'])
@pytest.mark.parametrize('to_original', [False, True])
def test_every_kind_of_file(sources, guard, bin_, fmt, to_original):
    path = sources / f'tone.{fmt}'
    if fmt == 'wv':
        subprocess.run([proc.exe('ffmpeg'), '-v', 'error', '-i', str(sources / 'tone.wav'), str(path)], check=True,
                       creationflags=NO_WINDOW)
    old, audio, before = path.read_bytes(), media.audio_fingerprint(path), tags.read_tags(path)
    others = snapshot(sources)
    changes = tagging.plan([song(path, bpm=127.5)], tagging.NAME).changes
    done = saved(changes, guard, to_original=to_original)[0]
    assert isinstance(done, tagging.Done), done
    bpm = '128' if before.kind == 'mp4' else '127.5'
    assert values(done.saved.path) == (bpm, 'Am') and media.audio_fingerprint(done.saved.path) == audio
    after = tags.read_tags(done.saved.path)
    assert {**after.fields, 'bpm': '', 'key': ''} == before.fields and after.cover_count == before.cover_count
    if to_original:
        assert done.saved.path == path and [p.read_bytes() for p in bin_] == [old] and done.saved.replaced.in_recycle_bin
        assert {k: v for k, v in snapshot(sources).items() if fmt not in str(k)} == {
            k: v for k, v in others.items() if fmt not in str(k)}
    else:
        assert snapshot(sources) == others and bin_ == [] and done.saved.path.parent == guard.root / safety.TAGGED


def test_the_result_is_remembered_for_the_saved_file(sources, guard, bin_):
    one, two = song(sources / 'tone.mp3', bpm=127.5), song(sources / 'tone.flac')
    copy = saved(tagging.plan([one], tagging.NAME).changes, guard)[0]
    saved(tagging.plan([two], tagging.NAME).changes, guard, to_original=True)
    store = memory.Remembered()
    assert store.find(copy.saved.path) == logic.Result(**{**vars(one.found), 'path': copy.saved.path})
    assert store.find(sources / 'tone.flac').bpm == 128 and store.find(sources / 'tone.mp3') is None


def test_the_apps_own_file_is_updated_and_two_songs_of_one_name_both_stay(sources, guard):
    twin = sources / 'CD2'
    twin.mkdir()
    (twin / 'tone.mp3').write_bytes((sources / 'tone.mp3').read_bytes())
    done = saved(tagging.plan([song(sources / 'tone.mp3'), song(twin / 'tone.mp3', bpm=90.0)], tagging.NAME).changes, guard)
    assert [done[n].saved.path.name for n in (0, 1)] == ['tone.mp3', 'tone (1).mp3']
    assert [values(done[n].saved.path)[0] for n in (0, 1)] == ['128', '90']
    again = saved(tagging.plan([song(done[0].saved.path)], tagging.CAMELOT, replace_old=True).changes, guard)[0]
    assert again.saved.in_place and again.saved.path == done[0].saved.path and values(again.saved.path) == ('128', '8A')


@pytest.mark.parametrize('to_original', [False, True])
def test_a_file_changed_after_the_window_was_shown_is_refused(sources, guard, bin_, to_original):
    """Also when the other program kept the file's time and size, as tag editors can: the tags themselves are compared."""
    path = tagged(guard, sources / 'tone.mp3', bpm='100')
    quiet = tagged(guard, sources / 'tone.flac', bpm='100')
    songs = [song(path), song(quiet)]
    changes = tagging.plan(songs, tagging.NAME, replace_old=True).changes
    path.write_bytes(path.read_bytes() + b'\0' * 200)
    old = quiet.stat()
    quiet.write_bytes(quiet.read_bytes().replace(b'BPM=100', b'BPM=111').replace(b'bpm=100', b'bpm=111'))
    os.utime(quiet, ns=(old.st_atime_ns, old.st_mtime_ns))
    assert memory.stamp(quiet) == songs[1].stamp and values(quiet)[0] == '111'
    before = snapshot(path.parent)
    done = saved(changes, guard, to_original=to_original)
    assert [str(done[n]) for n in (0, 1)] == [texts.TAGS_CHANGED] * 2
    assert snapshot(path.parent) == before and bin_ == [] and not list((guard.root / safety.TAGGED).iterdir())


def test_a_song_that_is_open_elsewhere_stays_as_it_was(sources, guard, monkeypatch):
    """The Recycle Bin refuses (the file is in use): the original stays, the other songs are saved."""
    monkeypatch.setattr(safety, 'move_to_trash', lambda path: None if path.suffix == '.mp3' else os.replace(
        path, path.with_suffix('.old')))
    before = (sources / 'tone.mp3').read_bytes()
    changes = tagging.plan([song(sources / 'tone.mp3'), song(sources / 'tone.flac')], tagging.NAME).changes
    done = saved(changes, guard, to_original=True)
    assert isinstance(done[0], MultitoolError) and 'Recycle Bin' in str(done[0]) and isinstance(done[1], tagging.Done)
    assert (sources / 'tone.mp3').read_bytes() == before and values(sources / 'tone.flac') == ('128', 'Am')
    assert not [p for p in sources.iterdir() if p.name.startswith('.')]


@pytest.mark.skipif(os.name != 'nt', reason='only Windows locks open files')
def test_a_locked_file_gets_a_plain_reason(sources, guard, bin_):
    import ctypes
    path = sources / 'tone.mp3'
    changes = tagging.plan([song(path)], tagging.NAME).changes
    handle = ctypes.windll.kernel32.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)     # shared with nobody
    try:
        done = [saved(changes, guard, to_original=which)[0] for which in (False, True)]
        plain = [core_texts.ACCESS.format(name='tone.mp3'), core_texts.IN_USE.format(name='tone.mp3')]
        assert all(isinstance(outcome, MultitoolError) and str(outcome) in plain for outcome in done), done
    finally:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
    assert values(path) == ('', '') and bin_ == []


def test_cancel_keeps_what_is_saved_and_leaves_the_rest(sources, guard, bin_):
    token = CancelToken()
    songs = [song(sources / f'tone.{fmt}') for fmt in ('mp3', 'flac', 'wav')]
    before, outcomes = snapshot(sources), {}

    def ended(index, outcome, count):
        outcomes[index] = outcome
        token.cancel()

    tagging.save_many(tagging.plan(songs, tagging.NAME).changes, guard, to_original=True, cancel=token, workers=1,
                      on_result=ended)
    assert list(outcomes) == [0] and len(bin_) == 1 and values(sources / 'tone.mp3') == ('128', 'Am')
    after = snapshot(sources)
    assert [name for name in before if before[name] != after[name]] == [name for name in before if 'tone.mp3' in str(name)]
    assert memory.Remembered().find(sources / 'tone.mp3') is not None


# ---------- the page ----------

@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(memory.logic, 'analyze', lambda path, **k: result(path, bpm=170.0))
    widget = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    return widget


def ready(qtbot, tab):
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)


@pytest.fixture
def answer(monkeypatch):
    """What the owner does in the window: a function that gets it and returns True for Save."""
    asked = []

    def set_answer(act):
        def shown(window):
            asked.append(window.summary.text())
            return QDialog.DialogCode.Accepted if act(window) else QDialog.DialogCode.Rejected
        monkeypatch.setattr(tag_window.TagWindow, 'exec', shown)
        return asked
    return set_answer


@pytest.mark.gui
def test_save_to_tags_from_the_page(qtbot, tab, sources, answer):
    before = snapshot(sources)
    assert not tab.tags_button.isEnabled()
    tab.load([sources / 'tone.mp3', sources / 'tone.flac'])
    ready(qtbot, tab)
    tab.range_box.setCurrentIndex(tab.range_box.findData('70–140'))         # the BPM is written as it is shown
    assert tab.tags_button.text() == 'Save to tags (2)'
    asked = answer(lambda window: False)
    tab.tags_button.click()
    ready(qtbot, tab)
    assert asked == ['The BPM and key are written into the tags of 2 songs.'] and tab.status.text() == texts.TAGS_NOT_SAVED
    assert snapshot(sources) == before and not (current_guard().root / safety.TAGGED).exists()

    def camelot(window):
        window.style_box.buttons['camelot'].click()
        return True

    answer(camelot)
    tab.tags_button.click()
    ready(qtbot, tab)
    tagged_folder = current_guard().root / safety.TAGGED
    assert values(tagged_folder / 'tone.mp3') == values(tagged_folder / 'tone.flac') == ('85', '8A')
    assert snapshot(sources) == before and logic.options()['key_style'] == 'camelot'
    assert tab.status.text().startswith('Saved 2 of 2 songs to “Tagged”')
    first = tab.table.songs()[0]
    assert first.payload.path == tagged_folder / 'tone.mp3' == Path(first.toolTip(ui.FILE))
    assert first.text(ui.NOTES) == 'Saved in “Tagged”' and tab.last_saved.parent == tagged_folder

    # again, with another range: the copies are updated, not copied once more; and the originals are still known
    tab.range_box.setCurrentIndex(0)

    def replace(window):
        assert not window.save_button.isEnabled() and window.summary.text() == texts.TAGS_NOTHING
        window.replace.click()
        assert 'BPM 85 → 170  ·  tone.mp3' in window.differs.toPlainText()
        return window.save_button.isEnabled()

    tab.table.setCurrentItem(first)
    answer(replace)
    tab.save_tags()
    ready(qtbot, tab)
    assert values(tagged_folder / 'tone.mp3') == ('170', '8A') and values(tagged_folder / 'tone.flac') == ('85', '8A')
    assert len(list(tagged_folder.glob('tone*'))) == 2 and first.text(ui.NOTES) == texts.NOTE_UPDATED
    tab.load([sources / 'tone.mp3', tagged_folder])
    ready(qtbot, tab)
    assert len(tab.entries) == 2


@pytest.mark.gui
def test_save_to_original_asks_and_no_goes_back_to_the_window(qtbot, tab, sources, bin_, answer, monkeypatch):
    questions = []
    tab.load([sources / 'tone.mp3'])
    ready(qtbot, tab)
    before = snapshot(sources)

    def no_then_cancel(window):
        monkeypatch.setattr(tag_window, 'confirm', lambda parent, title, text, **k: questions.append(text) or False)
        window.original_button.click()
        assert not window.to_original and window.result() != QDialog.DialogCode.Accepted
        return False

    answer(no_then_cancel)
    tab.save_tags()
    ready(qtbot, tab)
    assert '1 of your own files' in questions[0] and snapshot(sources) == before and bin_ == []

    def yes(window):
        monkeypatch.setattr(tag_window, 'confirm', lambda *a, **k: True)
        window.original_button.click()
        return True

    answer(yes)
    tab.save_tags()
    ready(qtbot, tab)
    assert values(sources / 'tone.mp3') == ('170', 'Am') and len(bin_) == 1
    assert tab.status.text() == ('Saved 1 of 1 original file. 1 old version is in the Recycle Bin (Trash on a Mac).')
    assert tab.table.songs()[0].text(ui.NOTES) == texts.NOTE_SAVED_ORIGINAL


@pytest.mark.gui
def test_save_to_original_after_a_normal_save_says_that_the_copy_is_written(qtbot, tab, sources, bin_, answer, monkeypatch,
                                                                            in_language):
    questions = []
    monkeypatch.setattr(tag_window, 'confirm', lambda parent, title, text, **k: questions.append((title, text)) or True)
    tab.load([sources / 'tone.mp3'])
    ready(qtbot, tab)
    before = snapshot(sources)
    answer(lambda window: True)
    tab.save_tags()
    ready(qtbot, tab)
    tab.load([sources / 'tone.flac'])
    ready(qtbot, tab)

    def yes(window):
        window.style_box.set_value(tagging.CAMELOT)
        window._style_chosen(tagging.CAMELOT)
        if not window.replace.isChecked():
            window.replace.click()
        window.original_button.click()
        return True

    answer(yes)
    copy = next(s for s in tab.table.songs() if s.payload.path.suffix == '.mp3')
    tab.table.setCurrentItem(copy)
    tab.save_tags()
    ready(qtbot, tab)
    assert questions == [(texts.TAGS_OWN_TITLE, texts.TAGS_OWN.format(count=1, folder=safety.TAGGED)
                          + texts.TAGS_OWN_CONFIRM.format(count=1))]
    assert snapshot(sources) == before and values(copy.payload.path) == ('170', '8A')
    assert copy.text(ui.NOTES) == texts.NOTE_SAVED_OWN
    assert tab.status.text() == (texts.TAGS_SAVED_SONGS.format(count=1, done=1)
                                 + texts.TAGS_OWN_SAVED.format(count=1, folder=safety.TAGGED)
                                 + texts.TAGS_IN_BIN.format(count=1))


@pytest.mark.gui
def test_a_song_that_fails_says_why_in_its_row(qtbot, tab, sources, answer, monkeypatch):
    tab.load([sources / 'tone.mp3', sources / 'tone.flac'])
    ready(qtbot, tab)

    def meanwhile(window):
        (sources / 'tone.mp3').write_bytes((sources / 'tone.mp3').read_bytes() + b'\0' * 9)
        return True

    answer(meanwhile)
    tab.save_tags()
    ready(qtbot, tab)
    assert tab.status.text().startswith('Saved 1 of 2 songs') and '1 failed' in tab.status.text()
    bad = tab.table.songs()[0]
    assert bad.text(ui.NOTES).startswith('Not saved: ') and bad.payload.path == sources / 'tone.mp3'


@pytest.mark.gui
def test_cancel_on_the_page_keeps_the_songs_that_were_saved(qtbot, tab, sources, answer, monkeypatch):
    tab.load([sources / 'tone.mp3', sources / 'tone.flac'])
    ready(qtbot, tab)
    real = tagging.save_one

    def then_cancel(song_, *args, **more):
        done = real(song_, *args, **more)
        tab.cancel()
        return done

    monkeypatch.setattr(tagging, 'save_one', then_cancel)
    monkeypatch.setattr(tagging.parallel, 'file_workers', lambda: 1)
    answer(lambda window: True)
    tab.save_tags()
    ready(qtbot, tab)
    first, second = tab.table.songs()
    assert first.payload.path.parent.name == safety.TAGGED and second.payload.path == sources / 'tone.flac'
    assert tab.status.text().startswith(texts.TAGS_STOPPED + 'Saved 1 of 2 songs') and second.text(ui.NOTES) == ''


@pytest.mark.gui
def test_the_window_fits_and_only_shows_choices_that_matter(qtbot, in_language, sources, guard):
    plain = tag_window.TagWindow(None, [song(sources / 'tone.mp3')])
    full = tag_window.TagWindow(None, [song(sources / 'tone.wav', key_sure=False), song(sources / 'tone.m4a', bpm=127.5),
                                       song(tagged(guard, sources / 'tone.flac', bpm='90')), song(sources / 'red.jpg')])
    for window in (plain, full):
        qtbot.addWidget(window)
        window.show()
        assert window.height() <= 600 and window.width() <= 960
    assert not plain.unsure.isVisible() and not plain.replace.isVisible() and not plain.differs.isVisible()
    assert full.unsure.isVisible() and full.replace.isVisible() and full.differs.isVisible() and full.problems.isVisible()
    assert texts.TAGS_ROUNDED in full.notes.text() and '.jpg' in full.problems.text()


# ---------- the same last-moment checks as Library & Tags (v.8.10.0) ----------

def test_what_somebody_else_saves_at_that_moment_is_never_lost(sources, guard, monkeypatch, bin_):
    made = saved([(song(sources / 'tone.mp3'), {'bpm': '120'})], guard)[0].saved.path
    real = tags.write_tags

    def meanwhile(*args, **more):
        monkeypatch.setattr(tags, 'write_tags', real)
        with guard.workspace('Made') as workspace:
            copy = guard.copy_in(target, workspace)
            real(copy, guard, {'title': 'Corrected'})
            target.write_bytes(copy.read_bytes())
        return real(*args, **more)

    target = made                                       # a file the app made: the edit becomes a new copy
    monkeypatch.setattr(tags, 'write_tags', meanwhile)
    [done] = saved([(song(made), {'bpm': '128'})], guard).values()
    assert done.saved.path != made and tags.read_tags(made).fields['title'] == 'Corrected'
    assert values(done.saved.path)[0] == '128'

    target = sources / 'tone.flac'                      # the owner's own file: refused, with the reason
    monkeypatch.setattr(tags, 'write_tags', meanwhile)
    [problem] = saved([(song(target), {'bpm': '128'})], guard, to_original=True).values()
    assert isinstance(problem, MultitoolError) and 'changed by another program' in str(problem)
    assert tags.read_tags(target).fields['title'] == 'Corrected' and values(target)[0] != '128' and bin_ == []


def test_a_song_whose_tag_may_hold_sound_is_left_alone(sources, guard, bin_):
    path = sources / 'odd.mp3'
    data = bytearray((sources / 'tone.mp3').read_bytes())
    data[8] += 60
    path.write_bytes(data)
    [problem] = saved([(song(path), {'bpm': '128'})], guard, to_original=True).values()
    assert isinstance(problem, MultitoolError) and 'part of the song may be in there' in str(problem)
    assert path.read_bytes() == data and bin_ == []


def test_a_tag_that_cannot_be_read_survives_the_bpm(sources, guard):
    path = sources / 'tone.wav'
    entry = b'IART' + (8).to_bytes(4, 'little') + b'\x83X\x81[\x83p\x81['       # Japanese, in the old encoding
    data = path.read_bytes() + b'LIST' + (len(entry) + 4).to_bytes(4, 'little') + b'INFO' + entry
    path.write_bytes(data[:4] + (len(data) - 8).to_bytes(4, 'little') + data[8:])
    [done] = saved([(song(path), {'bpm': '128'})], guard).values()
    assert values(done.saved.path)[0] == '128' and entry in done.saved.path.read_bytes()
