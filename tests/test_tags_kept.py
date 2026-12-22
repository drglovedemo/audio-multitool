"""Editing one tag never loses anything else in the file, and odd or damaged files are handled (v.8.10.0)."""
import shutil

import mutagen
import pytest
from mutagen import id3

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


# ---------- several artists in one ID3v2.3 tag (core-8, LIBRARY-3) ----------

def id3_tag(path, *frames, version=4):
    """Give the file at ``path`` exactly these ID3 frames."""
    tag = id3.ID3()
    for frame in frames:
        tag.add(frame)
    if path.suffix == '.mp3':
        tag.save(path, v2_version=version, v23_sep=None)
    else:
        audio = mutagen.File(path)
        if audio.tags is None:
            audio.add_tags()
        audio.tags.clear()
        for frame in frames:
            audio.tags.add(frame)
        audio.save(v2_version=version, v23_sep=None)


@pytest.mark.parametrize('version', [3, 4])
@pytest.mark.parametrize('fmt', ['mp3', 'wav', 'aiff'])
def test_several_artists_stay_separate_when_the_title_is_edited(sources, guard, fmt, version):
    path = in_output(guard, sources / f'tone.{fmt}')
    id3_tag(path, id3.TPE1(encoding=1, text=['Drake', 'Rihanna']), id3.TCON(encoding=1, text=['Rap', 'Pop']),
            id3.TPE2(encoding=1, text=['AC/DC']), id3.TIT2(encoding=1, text=['Old']), version=version)
    audio = media.audio_fingerprint(path)
    after = tags.write_tags(path, guard, {'title': 'New'})
    assert after.fields['title'] == 'New' and after.fields['artist'] == 'Drake; Rihanna'
    assert after.fields['album_artist'] == 'AC/DC' and after.id3_version == version
    written = mutagen.File(path).tags
    assert written['TPE1'].text == ['Drake', 'Rihanna'] and written['TCON'].text == ['Rap', 'Pop']
    assert media.audio_fingerprint(path) == audio
