"""Keep folders in Tagged: saved copies keep the album folders they came with (v.8.10.0)."""
import os
import shutil
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from conftest import snapshot
from core import safety, tags
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, ui


def song(path: Path) -> logic.Track:
    return logic.Track(path=path, format='MP3', kind='id3', can_explicit=True, original={}, current={}, source=path)


def test_which_folders_a_song_keeps(guard, tmp_path):
    music = tmp_path / 'Music'
    tagged = guard.root / safety.TAGGED

    def parts(path, added):
        return logic.tagged_parts(song(path), added, guard)
    assert parts(music / 'a.mp3', None) == []                                   # added on its own
    assert parts(music / 'a.mp3', music) == ['Music']
    assert parts(music / 'Album' / 'CD 1' / 'a.mp3', music) == ['Music', 'Album', 'CD 1']
    assert parts(tmp_path / 'Other' / 'a.mp3', music) == []                     # not from that folder
    assert parts(music / '.multitool-x' / 'a.mp3', music) == ['Music', '_.multitool-x']      # never taken for a leftover
    assert parts(tagged / 'Album' / 'a.mp3', tagged) == ['Album']               # Tagged itself: not Tagged\Tagged
    assert parts(tagged / 'a.mp3', tagged) == []
    root = Path(tmp_path.anchor)
    assert parts(root / 'Album' / 'a.mp3', root)[-1] == 'Album'
    deep = music.joinpath(*['x' * 60] * 5)
    kept = parts(deep / 'a.mp3', music)
    assert len(str(tagged.joinpath(*kept, 'a.mp3'))) <= logic.PATH_MAX and kept == ['Music', *['x' * 60] * (len(kept) - 1)]


def test_a_song_whose_source_is_elsewhere_after_saving_still_knows_its_folder(guard, tmp_path):
    track = song(tmp_path / 'Music' / 'Album' / 'a.mp3')
    track.path = guard.root / safety.TAGGED / 'a.mp3'                           # saved, then edited by another program
    assert logic.tagged_parts(track, tmp_path / 'Music', guard) == ['Music', 'Album']


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    return widget


@pytest.mark.gui
@pytest.mark.parametrize('keep', [False, True])
def test_same_named_songs_of_two_albums(qtbot, tab, sources, tmp_path, isolated_settings, keep):
    music = tmp_path / 'Music'
    for album in ('One', 'Two'):
        (music / album).mkdir(parents=True)
        shutil.copy(sources / 'tone.mp3', music / album / '01.mp3')
    before = snapshot(music)
    assert not tab.keep_folders_box.isChecked()                                 # off until the owner chooses it
    tab.keep_folders_box.setChecked(keep)
    assert isolated_settings.section('library', {}).get('keep_folders', False) is keep
    tab.load([music, sources / 'tone.flac'])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    tagged = current_guard().root / safety.TAGGED

    def save(title):
        tab.view.selectAll()
        tab.boxes['title'].setText(title)
        tab._set_field('title', title)
        tab.save(tab.model.tracks)
        qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)
        return sorted(p.relative_to(tagged).as_posix() for p in tagged.rglob('*') if p.is_file())
    wanted = ['Music/One/01.mp3', 'Music/Two/01.mp3', 'tone.flac'] if keep else ['01 (1).mp3', '01.mp3', 'tone.flac']
    assert save('First') == wanted
    tab.keep_folders_box.setChecked(not keep)                                   # a saved copy is updated where it is
    assert save('Second') == wanted and snapshot(music) == before
    assert {tags.read_tags(tagged / p).fields['title'] for p in wanted} == {'Second'}
    assert os.listdir(tagged) and not [p for p in tagged.rglob('.multitool-*') if p.is_dir()]
