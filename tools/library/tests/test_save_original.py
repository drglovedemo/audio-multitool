"""Library & Tags: "Save to original" (v.8.8.0) writes the edits into the owner's files themselves, after a question,
with the old version going to the Recycle Bin. A stand-in Recycle Bin is used, so no test puts files in the real one."""
import os
from pathlib import Path

import pytest
from mutagen import id3
from PySide6.QtWidgets import QMessageBox

from conftest import FORMATS, snapshot
from core import media, safety, tags
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.settings import ASK_ORIGINALS, SAVE_TO_ORIGINALS
from core.toolkit import Context
from core.widgets import shortcut_text
from tools.library import logic, texts, ui


@pytest.fixture
def bin_(tmp_path, monkeypatch):
    """A stand-in Recycle Bin: a folder; every file "trashed" lands there."""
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


def edited(path, **fields):
    track = logic.load_track(path)
    track.current.update(fields)
    return track


@pytest.mark.parametrize('fmt', list(FORMATS))
def test_save_to_original_writes_into_the_file_itself(sources, guard, bin_, fmt):
    source = sources / f'tone.{fmt}'
    old_bytes = source.read_bytes()
    audio = media.audio_fingerprint(source)
    track = edited(source, title='Fixed Title')
    saved = logic.save_track(track, guard, to_original=True)
    assert saved.path == safety.resolve(source) and saved.in_place and saved.replaced.in_recycle_bin
    assert tags.read_tags(source).fields['title'] == 'Fixed Title'
    assert media.audio_fingerprint(source) == audio                     # the sound is untouched
    assert [p.read_bytes() for p in bin_] == [old_bytes]                # the old version is in the bin
    assert not (guard.root / safety.TAGGED).exists() or not any((guard.root / safety.TAGGED).glob(f'*.{fmt}'))
    logic.apply_saved(track, saved)
    assert track.status == texts.STATUS_SAVED_ORIGINAL and not track.changed and track.path == saved.path


def test_a_failed_check_leaves_the_original_alone(sources, guard, bin_, monkeypatch):
    before = snapshot(sources)
    real = media.audio_fingerprint
    calls = []

    def changes_on_second_look(path, cancel=None):           # the edited copy "sounds different"
        calls.append(path)
        return real(path, cancel) + ('x' if len(calls) == 2 else '')

    monkeypatch.setattr(media, 'audio_fingerprint', changes_on_second_look)
    with pytest.raises(Exception):
        logic.save_track(edited(sources / 'tone.mp3', title='X'), guard, to_original=True)
    assert snapshot(sources) == before and bin_ == []


def test_an_app_made_file_also_keeps_its_old_version_in_the_bin(sources, guard, bin_):
    track = edited(sources / 'tone.flac', title='First')
    first = logic.save_track(track, guard)                          # a copy in Tagged, made by the app
    logic.apply_saved(track, first)
    old_bytes = first.path.read_bytes()
    track.current['title'] = 'Second'
    saved = logic.save_track(track, guard, to_original=True)
    assert saved.replaced is not None and saved.path == first.path and [p.read_bytes() for p in bin_] == [old_bytes]
    assert tags.read_tags(saved.path).fields['title'] == 'Second'
    assert guard.is_own(saved.path) and guard.unchanged_since_recorded(saved.path)    # still listed as the app's


def test_save_many_passes_the_choice_on(sources, guard, bin_):
    tracks = [edited(sources / 'tone.mp3', title='A'), edited(sources / 'tone.flac', title='B')]
    results = logic.save_many(tracks, guard, to_original=True)
    assert all(r.replaced is not None for r in results) and len(bin_) == 2


# ---------- the page ----------
@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    widget = ui.LibraryTab(ctx)
    qtbot.addWidget(widget)
    widget.resize(1300, 800)
    return widget


def loaded(qtbot, tab, paths):
    tab.load(paths)
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    tab.view.selectAll()



@pytest.mark.gui
def test_the_button_asks_first_and_no_changes_nothing(qtbot, tab, sources, bin_, monkeypatch):
    asked = []
    monkeypatch.setattr(ui, 'confirm', lambda parent, title, text, **k: asked.append((title, text)) or False)
    before = snapshot(sources)
    loaded(qtbot, tab, [sources / 'tone.mp3'])
    assert not tab.save_original_button.isEnabled()                    # nothing edited yet
    tab.model.tracks[0].current['title'] = 'Changed'
    tab.update_editor()
    assert tab.save_original_button.isEnabled()
    tab.save_original_button.click()
    assert asked and asked[0][0] == texts.SAVE_ORIGINAL_TITLE and 'into your own file, not into a copy' in asked[0][1]
    assert snapshot(sources) == before and bin_ == [] and tab.model.tracks[0].changed


@pytest.mark.gui
def test_yes_saves_into_the_originals_and_says_where_the_old_ones_are(qtbot, tab, sources, bin_, monkeypatch):
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    loaded(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    for track in tab.model.tracks:
        track.current['album'] = 'Right Album'
    tab.update_editor()
    tab.save_original_button.click()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    assert tags.read_tags(sources / 'tone.mp3').fields['album'] == 'Right Album'
    assert tags.read_tags(sources / 'tone.flac').fields['album'] == 'Right Album'
    assert len(bin_) == 2 and tab.status.text().startswith('Saved 2 of 2 original')
    assert texts.SAVE_ORIGINAL_IN_BIN.format(count=2) in tab.status.text()
    assert all(t.status == texts.STATUS_SAVED_ORIGINAL and not t.changed for t in tab.model.tracks)
    assert texts.SAVE_ORIGINAL_KEPT.format(count=1, folder=safety.ORIGINALS)[:10] not in tab.status.text()


@pytest.mark.gui
def test_after_an_ordinary_save_it_says_that_the_copy_is_written(qtbot, tab, sources, bin_, monkeypatch, in_language):
    """The row stands for the copy in Tagged then: neither the question nor the result may speak of the original."""
    asked = []
    monkeypatch.setattr(ui, 'confirm', lambda parent, title, text, **k: asked.append((title, text)) or True)
    before = snapshot(sources)
    loaded(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    copied, untouched = tab.model.tracks
    copied.current['title'] = 'One'
    tab.save([copied])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)

    def save_to_original():
        tab.view.selectAll()
        tab.update_editor()
        tab.save_original_button.click()
        qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)

    copied.current['title'] = 'Two'
    save_to_original()
    assert asked == [(texts.SAVE_ORIGINAL_OWN_TITLE, texts.SAVE_ORIGINAL_OWN.format(count=1, folder=safety.TAGGED)
                      + texts.SAVE_ORIGINAL_OWN_CONFIRM.format(count=1))]
    assert snapshot(sources) == before and tags.read_tags(copied.path).fields['title'] == 'Two'
    assert copied.status == texts.STATUS_SAVED_TAGGED
    assert tab.status.text() == (texts.SAVE_ORIGINAL_SONGS.format(count=1, done=1, failed=0)
                                 + texts.SAVE_ORIGINAL_OWN_SAVED.format(count=1, folder=safety.TAGGED)
                                 + texts.SAVE_ORIGINAL_IN_BIN.format(count=1))
    copied.current['title'] = untouched.current['title'] = 'Three'          # both kinds at once
    save_to_original()
    assert asked[1] == (texts.SAVE_ORIGINAL_TITLE, texts.SAVE_ORIGINAL_OWN.format(count=1, folder=safety.TAGGED)
                        + '\n\n' + texts.SAVE_ORIGINAL_CONFIRM.format(count=1))
    assert untouched.status == texts.STATUS_SAVED_ORIGINAL and copied.status == texts.STATUS_SAVED_TAGGED
    assert tags.read_tags(sources / 'tone.flac').fields['title'] == 'Three' and len(bin_) == 3
    assert tab.status.text().startswith(texts.SAVE_ORIGINAL_SONGS.format(count=2, done=2, failed=0)
                                        + texts.SAVE_ORIGINAL_OWN_SAVED.format(count=1, folder=safety.TAGGED))


@pytest.mark.gui
def test_a_cancelled_save_to_original_does_not_claim_a_copy_was_an_original(qtbot, tab, sources, guard, bin_):
    loaded(qtbot, tab, [sources / 'tone.mp3'])
    track = tab.model.tracks[0]
    track.current['title'] = 'One'
    logic.apply_saved(track, logic.save_track(track, guard))
    track.current['title'] = 'Two'
    saved = logic.save_track(track, guard, to_original=True)
    tab._saved([(track, track.snapshot())], None, [saved], to_original=True)
    assert tab.status.text() == (texts.SAVE_STOPPED.format(count=1)
                                 + texts.SAVE_ORIGINAL_OWN_SAVED.format(count=1, folder=safety.TAGGED))


@pytest.mark.gui
def test_the_normal_saves_never_touch_the_originals(qtbot, tab, sources, bin_, monkeypatch):
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: pytest.fail('the normal saves never ask this'))
    before = snapshot(sources)
    loaded(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    tab.model.tracks[0].current['title'] = 'One'
    tab.update_editor()
    tab.save_selected_button.click()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    tab.model.tracks[1].current['title'] = 'Two'
    tab.update_editor()
    tab.save_all_button.click()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    assert snapshot(sources) == before and bin_ == []
    assert all(t.status == texts.STATUS_SAVED_TAGGED for t in tab.model.tracks)


# ---------- the main button into the originals, and "Don't ask again" (v.8.22.0) ----------

def edit(tab, title):
    for track in tab.model.tracks:
        track.current['title'] = title
    tab.update_editor()


@pytest.mark.gui
def test_the_main_button_can_save_into_the_originals(in_language, qtbot, tab, sources, bin_, monkeypatch):
    asked = []
    monkeypatch.setattr(ui, 'confirm', lambda parent, title, text, **k: asked.append(title) or True)
    loaded(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.flac'])
    assert tab.save_all_button.text() == texts.SAVE_ALL and tab.save_selected_button.text() == texts.SAVE_SELECTED
    tab.ctx.settings.set(SAVE_TO_ORIGINALS, True)
    assert tab.save_all_button.text() == texts.SAVE_ALL_ORIGINALS
    assert tab.save_selected_button.text() == texts.SAVE_SELECTED_TAGGED        # the one that still makes copies says so
    assert texts.SAVE_ALL_ORIGINALS_TIP in tab.save_all_button.toolTip() and shortcut_text('Ctrl+S') in tab.save_all_button.toolTip()
    edit(tab, 'Mine')
    tab.view.clearSelection()                                                   # all of them, selected or not
    tab.save_all_button.click()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    assert asked == [texts.SAVE_ORIGINAL_TITLE] and len(bin_) == 2
    assert [tags.read_tags(sources / name).fields['title'] for name in ('tone.mp3', 'tone.flac')] == ['Mine', 'Mine']
    tab.ctx.settings.set(SAVE_TO_ORIGINALS, False)
    assert tab.save_all_button.text() == texts.SAVE_ALL and tab.save_selected_button.text() == texts.SAVE_SELECTED


@pytest.mark.gui
def test_no_to_the_question_saves_nothing_and_stops_what_was_to_follow(qtbot, tab, sources, bin_, monkeypatch):
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: False)
    before = snapshot(sources)
    loaded(qtbot, tab, [sources / 'tone.mp3'])
    tab.ctx.settings.set(SAVE_TO_ORIGINALS, True)
    edit(tab, 'Mine')
    after = []
    tab.save_as_chosen(tab.model.tracks, then=lambda: after.append(1), all_saved=lambda: after.append(2))
    assert not tab.busy() and after == [] and bin_ == [] and snapshot(sources) == before and tab.model.tracks[0].changed


@pytest.mark.gui
@pytest.mark.parametrize('tick, answer, asks_later', [(True, 'Yes', False), (True, 'No', True), (False, 'Yes', True)])
def test_dont_ask_again_counts_only_with_yes(qtbot, tab, sources, bin_, monkeypatch, tick, answer, asks_later):
    shown = []

    def answered(box):
        shown.append(box.text())
        box.checkBox().setChecked(tick)
        return QMessageBox.StandardButton[answer]

    monkeypatch.setattr(QMessageBox, 'exec', answered)
    loaded(qtbot, tab, [sources / 'tone.mp3'])
    edit(tab, 'One')
    tab.save_original_button.click()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    assert tab.ctx.settings.get(ASK_ORIGINALS) is asks_later and len(bin_) == (answer == 'Yes')
    edit(tab, 'Two')
    tab.save_original_button.click()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
    assert len(shown) == 1 + asks_later


@pytest.mark.gui
def test_closing_says_where_it_saves_and_closes_after(qtbot, tab, sources, bin_, monkeypatch):
    tab.ctx.settings.set(SAVE_TO_ORIGINALS, True)
    tab.ctx.settings.set(ASK_ORIGINALS, False)
    loaded(qtbot, tab, [sources / 'tone.mp3'])
    edit(tab, 'Mine')
    said, closed = [], []
    monkeypatch.setattr(tab, 'ask_unsaved', lambda title, text, drop: said.append(text) or 'save')
    monkeypatch.setattr(tab.window(), 'close_again', lambda: closed.append(1), raising=False)
    assert tab.can_close() is False
    qtbot.waitUntil(lambda: closed == [1], timeout=30000)
    assert said == [texts.CLOSE_CONFIRM_ORIGINALS.format(count=1)] and len(bin_) == 1
    assert tags.read_tags(sources / 'tone.mp3').fields['title'] == 'Mine'


# ---------- odd files through the whole save (v.8.10.0) ----------

@pytest.mark.parametrize('to_original', [False, True])
def test_unusual_files_are_saved_with_everything_in_them(sources, guard, bin_, to_original):
    """An M4A named .mp3 and an ID3v2.3 MP3 with two artists and a sort order pass every check of save_track."""
    misnamed = sources / 'really m4a.mp3'
    misnamed.write_bytes((sources / 'tone.m4a').read_bytes())
    tag = id3.ID3()
    for frame in (id3.TPE1(encoding=1, text=['A', 'B']), id3.TSOP(encoding=1, text=['sorted']),
                  id3.TIT2(encoding=1, text=['Old'])):
        tag.add(frame)
    tag.save(sources / 'tone.mp3', v2_version=3, v23_sep=None)
    for path in (misnamed, sources / 'tone.mp3'):
        audio = media.audio_fingerprint(path)
        track = logic.load_track(path)
        artist = track.current['artist']
        track.current['title'] = 'New'
        saved = logic.save_track(track, guard, to_original=to_original)
        assert (saved.fields['title'], saved.fields['artist']) == ('New', artist)
        assert media.audio_fingerprint(saved.path) == audio
    written = id3.ID3(saved.path, translate=False)
    assert written['TPE1'].text == ['A', 'B'] and written['TSOP'].text == ['sorted'] and written.version[1] == 3
