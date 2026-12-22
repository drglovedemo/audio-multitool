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
