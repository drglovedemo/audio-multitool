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
from core.toolkit import Context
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
