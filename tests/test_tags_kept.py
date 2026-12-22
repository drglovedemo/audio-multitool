"""Editing one tag never loses anything else in the file, and odd or damaged files are handled (v.8.10.0)."""
import shutil

import pytest

from core import media, tags
from core.errors import MultitoolError, TagError


def in_output(guard, source, name=None):
    """A copy of ``source`` in the output folder, where tags may be written."""
    target = guard.folder('Tagged') / (name or source.name)
    shutil.copyfile(source, target)
    guard.record(target)
    return target


# ---------- damaged files (core-9) ----------

@pytest.mark.parametrize('failure', [KeyError('14'), IndexError('x'), ValueError('y')])
def test_a_damaged_file_is_a_tag_error_that_names_it(sources, monkeypatch, failure):
    """mutagen raises plain Python errors on some damaged files; they used to end the whole folder's loading."""
    def broken(*_args, **_kwargs):
        raise failure
    monkeypatch.setattr(tags.mutagen, 'File', broken)
    monkeypatch.setattr(tags.asf, 'ASF', broken)
    for read in (tags.read_tags, tags.read_cover, tags.other_tags):
        with pytest.raises(TagError, match='tone.wma'):
            read(sources / 'tone.wma')


def test_damaged_details_and_missing_files_are_explained_too(sources, monkeypatch):
    def broken(*_args):
        raise IndexError('empty value')
    monkeypatch.setattr(tags, '_read_mp4', broken)
    with pytest.raises(TagError, match='tone.m4a'):
        tags.read_tags(sources / 'tone.m4a')
    with pytest.raises(MultitoolError, match='nowhere.mp3'):
        tags.read_tags(sources / 'nowhere.mp3')


# ---------- the contents decide, not the name (core-10) ----------

@pytest.mark.parametrize('real, name', [
    ('m4a', 'mp3'), ('wav', 'mp3'), ('flac', 'mp3'), ('opus', 'mp3'), ('wma', 'mp3'), ('aac', 'mp3'), ('aiff', 'mp3'),
    ('mp3', 'm4a'), ('mp3', 'flac'), ('mp3', 'aac'), ('mp3', 'wav'), ('opus', 'ogg'), ('ogg', 'aac'), ('flac', 'm4a'), ('m4a', 'aac')])
def test_a_file_with_the_wrong_ending_can_be_tagged(sources, guard, real, name):
    path = in_output(guard, sources / f'tone.{real}', f'really {real}.{name}')
    right = tags.read_tags(sources / f'tone.{real}')
    before = media.audio_fingerprint(path)
    info = tags.read_tags(path)
    assert (info.format, info.fields) == (right.format, right.fields)
    after = tags.write_tags(path, guard, {'artist': 'New'}, cover=(sources / 'red.jpg').read_bytes())
    assert after.fields == {**right.fields, 'artist': 'New'} and after.cover_count == 1
    assert media.audio_fingerprint(path) == before


@pytest.mark.parametrize('fmt', ['mp3', 'm4a', 'flac', 'wav', 'aiff', 'wma', 'aac', 'ogg', 'opus'])
def test_container_reads_the_contents(sources, tmp_path, fmt):
    path = tmp_path / 'no ending'
    shutil.copyfile(sources / f'tone.{fmt}', path)
    assert media.container(path) == {'m4a': 'mp4', 'opus': 'ogg'}.get(fmt, fmt)
    path.write_bytes(b'just some text')
    assert media.container(path) is None
