"""core/tagsave.py: one song's edited tags saved with every check, for Library & Tags and BPM & Key (v.8.10.0). What
the pages do with it is tested in their own folders. A stand-in Recycle Bin is used."""
import os
from pathlib import Path

import pytest

from conftest import FORMATS, snapshot
from core import media, safety, tags, tagsave
from core.errors import TagError


@pytest.fixture
def bin_(tmp_path, monkeypatch):
    folder = tmp_path / 'Bin'
    folder.mkdir()
    moved = []

    def trash(path):
        moved.append(folder / f'{len(moved)}-{Path(path).name}')
        os.replace(path, moved[-1])
        return moved[-1]

    monkeypatch.setattr(safety, 'move_to_trash', trash)
    return moved


@pytest.mark.parametrize('fmt', list(FORMATS))
def test_a_song_becomes_a_tagged_copy_and_then_that_copy_is_updated(sources, guard, fmt):
    before, audio = snapshot(sources), media.audio_fingerprint(sources / f'tone.{fmt}')
    first = tagsave.save_song(sources / f'tone.{fmt}', {'bpm': '128', 'key': 'Am'}, guard)
    assert first.path.parent == guard.root / safety.TAGGED and not first.in_place
    again = tagsave.save_song(first.path, {'key': '8A'}, guard)
    assert again.path == first.path and again.in_place
    found = tags.read_tags(again.path).fields
    assert (found['bpm'], found['key']) == ('128', '8A') and media.audio_fingerprint(again.path) == audio
    assert snapshot(sources) == before and len(list(first.path.parent.glob('*'))) == 1


def test_the_check_sees_the_tags_and_can_refuse(sources, guard, bin_):
    seen, before = [], snapshot(sources)

    def refuse(info):
        seen.append(info.fields['title'])
        raise TagError('changed')

    for to_original in (False, True):
        with pytest.raises(TagError, match='changed'):
            tagsave.save_song(sources / 'tone.mp3', {'bpm': '128'}, guard, to_original=to_original, check=refuse)
    assert len(seen) == 2 and snapshot(sources) == before and bin_ == []
    assert not list((guard.root / safety.TAGGED).iterdir())


def test_an_app_file_changed_by_another_program_during_the_save_is_not_replaced(sources, guard, monkeypatch):
    """The checks take a while: what another program wrote meanwhile stays, and the edit becomes a new copy."""
    made = tagsave.save_song(sources / 'tone.flac', {'title': 'First'}, guard).path
    theirs = made.read_bytes() + b'theirs'
    real = tags.write_tags

    def meanwhile(*args, **more):
        made.write_bytes(theirs)
        return real(*args, **more)

    monkeypatch.setattr(tags, 'write_tags', meanwhile)
    log = []
    saved = tagsave.save_song(made, {'title': 'Second'}, guard, log=log.append)
    assert made.read_bytes() == theirs and saved.path != made and not saved.in_place
    assert tags.read_tags(saved.path).fields['title'] == 'Second' and 'changed by another program' in log[0]


def test_a_second_copy_of_the_app_that_saved_the_same_song_is_not_undone(sources, guard, monkeypatch):
    """It also wrote its version on the list, so the list alone does not show that this one is out of date."""
    made = tagsave.save_song(sources / 'tone.mp3', {'title': 'First'}, guard).path
    real = tags.write_tags

    def meanwhile(*args, **more):
        monkeypatch.setattr(tags, 'write_tags', real)
        tagsave.save_song(made, {'artist': 'From the other window'}, safety.OutputGuard(guard.root))
        return real(*args, **more)

    monkeypatch.setattr(tags, 'write_tags', meanwhile)
    saved = tagsave.save_song(made, {'title': 'Second'}, guard)
    assert saved.path != made and tags.read_tags(made).fields['artist'] == 'From the other window'
    assert tags.read_tags(saved.path).fields['title'] == 'Second'


def test_a_song_whose_tag_may_hold_sound_is_refused(sources, guard, bin_):
    data = bytearray((sources / 'tone.mp3').read_bytes())
    data[8] += 60                                       # the tag says it is 7680 bytes longer than it is
    (sources / 'odd.mp3').write_bytes(data)
    for to_original in (False, True):
        with pytest.raises(TagError, match='part of the song may be in there'):
            tagsave.save_song(sources / 'odd.mp3', {'bpm': '128'}, guard, to_original=to_original)
    assert (sources / 'odd.mp3').read_bytes() == data and bin_ == []
