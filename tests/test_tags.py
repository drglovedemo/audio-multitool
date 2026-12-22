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
               'track': '2/12', 'disc': '1/2', 'date': '2024', 'genre': 'Hip-Hop/Rap', 'comment': 'note',
               'bpm': '127.5', 'key': 'F#m'}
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


# ---------- BPM and key (v.8.10.0) ----------

@pytest.mark.parametrize('fmt', ALL)
def test_bpm_and_key_use_the_names_other_programs_read(sources, guard, fmt):
    import mutagen
    copy = tagged_copy(guard, sources / f'tone.{fmt}')
    result = tags.write_tags(copy, guard, {'bpm': '127.50', 'key': 'F#m'})
    raw = mutagen.File(copy).tags if fmt != 'aac' else mutagen.id3.ID3(copy)
    if result.kind == 'id3':
        assert (str(raw['TBPM']), str(raw['TKEY'])) == ('127.5', 'F#m')
    elif result.kind == 'mp4':          # whole numbers only
        assert raw['tmpo'] == [128] and bytes(raw['----:com.apple.iTunes:initialkey'][0]) == b'F#m'
    elif result.kind == 'vorbis':
        assert (raw['BPM'], raw['INITIALKEY']) == (['127.5'], ['F#m'])
    else:
        assert (str(raw['WM/BeatsPerMinute'][0]), str(raw['WM/InitialKey'][0])) == ('127.5', 'F#m')
    assert result.fields['bpm'] == ('128' if result.kind == 'mp4' else '127.5') and result.fields['key'] == 'F#m'
    assert not {'BPM', 'key'} & set(tags.other_tags(copy))
    cleared = tags.write_tags(copy, guard, {'bpm': '', 'key': ''})
    assert cleared.fields['bpm'] == cleared.fields['key'] == ''


def test_bpm_and_key_are_read_from_the_names_an_older_conversion_left(sources, guard):
    """FFmpeg turned FLAC's BPM into a text frame, and MP3's TBPM into a Vorbis comment of that name. Writing cleans up."""
    from mutagen import id3
    from mutagen.flac import FLAC
    mp3_copy = tagged_copy(guard, sources / 'tone.mp3')
    audio = id3.ID3(mp3_copy)
    audio.add(id3.TXXX(encoding=3, desc='BPM', text=['128']))
    audio.add(id3.TXXX(encoding=3, desc='INITIALKEY', text=['8A']))
    audio.save()
    flac_copy = tagged_copy(guard, sources / 'tone.flac')
    audio = FLAC(flac_copy)
    audio['tbpm'], audio['tkey'] = '128', '8A'
    audio.save()
    for copy in (mp3_copy, flac_copy):
        fields = tags.read_tags(copy).fields
        assert (fields['bpm'], fields['key']) == ('128', '8A')
        assert not {'BPM', 'key'} & set(tags.other_tags(copy))
        assert tags.write_tags(copy, guard, {'bpm': '', 'key': ''}).fields['bpm'] == ''


def test_bpm_values():
    assert [tags.bpm_text(v) for v in ('128', '128.00', '127,5', '87.5 BPM', '0', '', 'fast', '99999')] == \
        ['128', '128', '127.5', '87.5', '', '', '', '']
    want = {'bpm': '127.5'}
    assert tags.same_fields(want, {'bpm': '128'}) == [] == tags.same_fields(want, {'bpm': '127.50'})
    assert tags.same_fields(want, {'bpm': '127'}) and tags.same_fields(want, {'bpm': ''})
    assert tags.same_fields({'bpm': ''}, {'bpm': '1'})


def test_a_bpm_that_is_no_number_is_refused(sources, guard):
    with pytest.raises(TagError, match='128'):
        tags.write_tags(tagged_copy(guard, sources / 'tone.mp3'), guard, {'bpm': 'fast'})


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


@pytest.mark.parametrize('fmt', ['ogg', 'opus'])
def test_a_comment_of_several_lines_does_not_look_like_changed_audio(sources, guard, fmt):
    """ffprobe repeats an Ogg file's tags among its packets: their lines were counted as audio, so saving was refused."""
    copy = tagged_copy(guard, sources / f'tone.{fmt}')
    audio, samples = media.audio_fingerprint(copy), media.decoded_samples(copy)
    tags.write_tags(copy, guard, {'comment': 'first\n4096\nthird'})
    assert media.audio_fingerprint(copy) == audio and media.decoded_samples(copy) == samples


def test_wavpack_files_can_be_tagged(tmp_path, guard):
    """v.8.10.0: Convert makes them and offers "Send to Library", which refused them."""
    from conftest import make_tone
    source = make_tone(tmp_path / 'tone.wv', extra=['-c:a', 'wavpack'], metadata={'title': 'T'})
    copy = tagged_copy(guard, source)
    audio_before = media.audio_fingerprint(copy)
    changes = {'album_artist': 'Various', 'track': '2/12', 'bpm': '127.5', 'key': '8A', 'explicit': 'Explicit', 'date': '2020'}
    cover = b'\x89PNG\r\n\x1a\n' + b'0' * 20
    result = tags.write_tags(copy, guard, changes, cover=cover)
    assert tags.same_fields({**{k: '' for k in tags.FIELD_KEYS}, 'title': 'T', **changes}, result.fields) == []
    assert tags.read_cover(copy) == (cover, 'image/png') and tags.other_tags(copy) == []
    assert media.audio_fingerprint(copy) == audio_before
    cleared = tags.write_tags(copy, guard, clear_all=True)
    assert not any(cleared.fields.values()) and cleared.cover_count == 0


def test_saving_an_id3v23_file_keeps_its_sort_names(sources, guard):
    from mutagen import id3
    copy = tagged_copy(guard, sources / 'tone.mp3')
    frames = id3.ID3(copy)
    frames.add(id3.TSOP(encoding=1, text=['Fixture, The']))
    frames.save(v2_version=3)
    tags.write_tags(copy, guard, {'title': 'New'})
    assert str(id3.ID3(copy)['TSOP']) == 'Fixture, The'


def test_every_field_can_be_named_when_it_came_out_wrong():
    for key in tags.FIELD_KEYS:
        assert len(tags.same_fields({key: '5'}, {})) == 1, key
