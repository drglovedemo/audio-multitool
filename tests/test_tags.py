from pathlib import Path

import pytest

from conftest import FORMATS, snapshot
from core import media, tags
from core.errors import TagError, UnsafePath

ALL = list(FORMATS)


def tagged_copy(guard, source: Path) -> Path:
    """Copy a source into the output folder the same way the Library does."""
    folder = guard.folder('Tagged')
    target = folder / source.name
    target.write_bytes(source.read_bytes())
    guard.record(target)
    return target


@pytest.mark.parametrize('fmt', ALL)
def test_reads_fixture_tags(sources, fmt):
    info = tags.read_tags(sources / f'tone.{fmt}')
    if fmt in ('aac',):
        pytest.skip('ffmpeg writes no tags into raw ADTS')
    assert info.fields['title'] == 'Fixture Title'
    if fmt != 'aiff':   # ffmpeg's AIFF muxer only writes title/author/comment chunks
        assert info.fields['artist'] == 'Fixture Artist'


@pytest.mark.parametrize('fmt', ALL)
def test_round_trip_every_field_without_touching_audio(sources, guard, fmt):
    before = snapshot(sources)
    copy = tagged_copy(guard, sources / f'tone.{fmt}')
    audio_before = media.audio_fingerprint(copy)
    cover = (sources / 'red.jpg').read_bytes()
    info = tags.read_tags(copy)
    changes = {'title': 'Título 日本', 'artist': 'A$AP & Co', 'album': 'Album', 'album_artist': 'Various',
               'track': '2/12', 'disc': '1/2', 'date': '2024', 'genre': 'Hip-Hop/Rap', 'comment': 'note'}
    if info.can_explicit:
        changes['explicit'] = 'Explicit'
    result = tags.write_tags(copy, guard, changes, cover=cover)
    assert tags.same_fields(tags.expected_fields(info.fields, changes, False, info.can_explicit), result.fields) == []
    assert result.cover_count == 1
    data, mime = tags.read_cover(copy)
    assert data == cover and mime == 'image/jpeg'
    assert media.audio_fingerprint(copy) == audio_before, 'audio packets changed'
    # clearing a single field removes it
    result = tags.write_tags(copy, guard, {'comment': '', 'genre': ''})
    assert result.fields['comment'] == '' and result.fields['genre'] == ''
    assert media.audio_fingerprint(copy) == audio_before
    assert snapshot(sources) == before, 'a source file changed'


@pytest.mark.parametrize('fmt', ALL)
def test_clear_all_metadata(sources, guard, fmt):
    copy = tagged_copy(guard, sources / f'tone.{fmt}')
    tags.write_tags(copy, guard, {'title': 'x', 'genre': 'y'}, cover=(sources / 'blue.png').read_bytes())
    audio_before = media.audio_fingerprint(copy)
    result = tags.write_tags(copy, guard, clear_all=True)
    assert all(value == '' for value in result.fields.values()), result.fields
    assert result.cover_count == 0 and tags.read_cover(copy) is None
    assert media.audio_fingerprint(copy) == audio_before


def test_clear_all_then_new_tags_and_cover(sources, guard):
    copy = tagged_copy(guard, sources / 'tone.mp3')
    result = tags.write_tags(copy, guard, {'title': 'New'}, clear_all=True, cover=(sources / 'blue.png').read_bytes())
    assert result.fields['title'] == 'New' and result.fields['artist'] == ''
    assert result.cover_count == 1 and tags.read_cover(copy)[1] == 'image/png'


def test_explicit_values(sources, guard):
    for fmt, expected_kind in (('m4a', 'mp4'), ('mp3', 'id3'), ('flac', 'vorbis')):
        copy = tagged_copy(guard, sources / f'tone.{fmt}')
        assert tags.write_tags(copy, guard, {'explicit': 'Clean'}).fields['explicit'] == 'Clean'
        assert tags.write_tags(copy, guard, {'explicit': 'Explicit'}).fields['explicit'] == 'Explicit'
        assert tags.write_tags(copy, guard, {'explicit': ''}).fields['explicit'] == ''
        assert tags.read_tags(copy).kind == expected_kind
    with pytest.raises(TagError):
        tags.write_tags(tagged_copy(guard, sources / 'tone.ogg'), guard, {'explicit': 'yes'})


def test_mp4_rtng_atom(sources, guard):
    from mutagen.mp4 import MP4
    copy = tagged_copy(guard, sources / 'tone.m4a')
    tags.write_tags(copy, guard, {'explicit': 'Explicit'})
    assert MP4(copy).tags['rtng'] == [1]


def test_id3_version_kept_or_forced(sources, guard):
    from mutagen.id3 import ID3
    copy = tagged_copy(guard, sources / 'tone.mp3')
    original = ID3(copy).version
    tags.write_tags(copy, guard, {'title': 'v'})
    assert ID3(copy).version[:2] == original[:2]
    tags.write_tags(copy, guard, {'title': 'v3'}, id3_version=3)
    assert ID3(copy).version[:2] == (2, 3)
    assert tags.read_tags(copy).fields['title'] == 'v3'


def test_wav_and_aiff_text_chunks_fold_into_id3(sources, guard):
    copy = tagged_copy(guard, sources / 'tone.wav')
    assert tags.read_legacy_text(copy).get('title') == 'Fixture Title'
    result = tags.write_tags(copy, guard, {'album_artist': 'AA'})
    assert result.fields['title'] == 'Fixture Title' and result.fields['album_artist'] == 'AA'
    assert tags.read_legacy_text(copy) == {}


def test_refuses_to_write_outside_output(sources, guard):
    original = sources / 'tone.mp3'
    before = original.read_bytes()
    with pytest.raises(UnsafePath):
        tags.write_tags(original, guard, {'title': 'nope'})
    assert original.read_bytes() == before


def test_bad_track_and_cover_rejected(sources, guard):
    copy = tagged_copy(guard, sources / 'tone.mp3')
    with pytest.raises(TagError):
        tags.write_tags(copy, guard, {'track': 'two'})
    with pytest.raises(TagError):
        tags.write_tags(copy, guard, cover=b'GIF89a....')


def test_split_number():
    assert tags.split_number('2/12') == (2, 12)
    assert tags.split_number(' 03 ') == (3, 0)
    assert tags.split_number('') == (0, 0)
    assert tags.join_number(2, 0) == '2'


def test_aiff_text_chunks(sources, guard):
    copy = tagged_copy(guard, sources / 'tone.aiff')
    assert tags.read_legacy_text(copy).get('title') == 'Fixture Title'
    audio_before = media.audio_fingerprint(copy)
    result = tags.write_tags(copy, guard, {'genre': 'Rock'})
    assert result.fields['title'] == 'Fixture Title' and result.fields['genre'] == 'Rock'
    assert tags.read_legacy_text(copy) == {}
    assert media.audio_fingerprint(copy) == audio_before


def test_real_samples_round_trip(samples, guard, fixture_dir):
    """The user's own sample files (copies): tag + cover edits never change their audio."""
    before = snapshot(samples)
    cover = (fixture_dir / 'red.jpg').read_bytes()
    checked = 0
    for source in sorted(samples.iterdir()):
        if source.suffix.lower() not in tags.SUPPORTED_EXTENSIONS:
            continue
        copy = tagged_copy(guard, source)
        info = tags.read_tags(copy)
        audio_before = media.audio_fingerprint(copy)
        changes = {'title': info.fields['title'] or 'Sample', 'genre': 'Hip-Hop/Rap', 'track': '1/9'}
        result = tags.write_tags(copy, guard, changes, cover=cover)
        assert tags.same_fields(tags.expected_fields(info.fields, changes, False, info.can_explicit),
                                result.fields) == [], source.name
        assert result.cover_count == 1, source.name
        assert media.audio_fingerprint(copy) == audio_before, source.name
        checked += 1
    assert checked >= 5
    assert snapshot(samples) == before
