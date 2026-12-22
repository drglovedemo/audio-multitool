"""Tags survive a conversion between any two file types (core/tagcopy.py, v.8.10.0): every source family written with the
names other programs use, copied into every preset's file type and read back; what cannot be kept is named."""
import base64
import shutil

import mutagen
import pytest
from mutagen import apev2, flac, id3, mp4

from conftest import ffmpeg, make_tone
from core import media, tagcopy, tags
from core.encode import PRESETS, EncodeSettings, Engine

SOURCES = ('mp3', 'aiff', 'wav', 'flac', 'ogg', 'opus', 'm4a', 'wv', 'wma')
MUXERS = {'mp3': 'mp3', 'aiff': 'aiff', 'wav': 'wav', 'flac': 'flac', 'ogg': 'ogg', 'opus': 'opus', 'm4a': 'ipod',
          'wv': 'wv', 'wma': 'asf'}
FIELDS = {'title': 'Título ñ 日本', 'artist': 'Artist', 'album': 'Album', 'album_artist': 'Various', 'track': '3/12',
          'disc': '1/2', 'date': '2020', 'genre': 'House', 'comment': 'a comment', 'bpm': '128', 'key': 'F#m',
          'explicit': 'Clean'}
MORE = {'composer': 'Comp', 'label': 'LabelX', 'ISRC': 'USABC1234567', 'remixer': 'RemixerX', 'lyrics': 'la\nla',
        'copyright': '2020 X', 'grouping': 'Set 1', 'artist sort': 'Artist, The', 'compilation': '1'}
CUSTOM = {'replaygain_track_gain': '-7.10 dB', 'MYTAG': 'mine'}


def tag_id3(audio, picture):
    if audio.tags is None:
        audio.add_tags()
    t = audio.tags
    for frame, text in (('TIT2', FIELDS['title']), ('TPE1', 'Artist'), ('TALB', 'Album'), ('TPE2', 'Various'),
                        ('TRCK', '3/12'), ('TPOS', '1/2'), ('TDRC', '2020'), ('TCON', 'House'), ('TBPM', '128'),
                        ('TKEY', 'F#m'), ('TCOM', 'Comp'), ('TPUB', 'LabelX'), ('TSRC', 'USABC1234567'),
                        ('TPE4', 'RemixerX'), ('TCOP', '2020 X'), ('TIT1', 'Set 1'), ('TSOP', 'Artist, The'),
                        ('TCMP', '1')):
        t.add(getattr(id3, frame)(encoding=3, text=[text]))
    t.add(id3.COMM(encoding=3, lang='eng', desc='', text=['a comment']))
    t.add(id3.USLT(encoding=3, lang='eng', desc='', text='la\nla'))
    t.add(id3.TXXX(encoding=3, desc='ITUNESADVISORY', text=['2']))
    for name, text in CUSTOM.items():
        t.add(id3.TXXX(encoding=3, desc=name, text=[text]))
    t.add(id3.APIC(encoding=3, mime='image/jpeg', type=3, desc='', data=picture))
    t.add(id3.POPM(email='no@email', rating=255, count=5))
    t.add(id3.GEOB(encoding=0, mime='application/octet-stream', filename='', desc='Serato Markers2', data=b'\1\1abcd'))
    t.add(id3.COMM(encoding=3, lang='eng', desc='iTunSMPB', text=['00000000 00000840']))   # the old encoding's own facts
    audio.save()


def tag_names(audio, picture):
    """Vorbis comments, and WavPack's tags (their names in any letter case)."""
    if audio.tags is None:
        audio.add_tags()
    ape = isinstance(audio.tags, apev2.APEv2)
    names = {'TITLE': FIELDS['title'], 'ARTIST': 'Artist', 'ALBUM': 'Album', 'GENRE': 'House', 'COMMENT': 'a comment',
             'BPM': '128', 'INITIALKEY': 'F#m', 'ITUNESADVISORY': '2', 'COMPOSER': 'Comp', 'LABEL': 'LabelX',
             'ISRC': 'USABC1234567', 'REMIXER': 'RemixerX', 'LYRICS': 'la\nla', 'COPYRIGHT': '2020 X',
             'GROUPING': 'Set 1', 'ARTISTSORT': 'Artist, The', 'COMPILATION': '1', **CUSTOM}
    names.update({'Album Artist': 'Various', 'Track': '3/12', 'Disc': '1/2', 'Year': '2020'} if ape else
                 {'ALBUMARTIST': 'Various', 'TRACKNUMBER': '3', 'TRACKTOTAL': '12', 'DISCNUMBER': '1', 'DISCTOTAL': '2',
                  'DATE': '2020'})
    for name, value in names.items():
        audio.tags[name] = value
    if ape:
        audio.tags['Cover Art (Front)'] = apev2.APEValue(b'cover.jpg\0' + picture, apev2.BINARY)
    else:
        block = flac.Picture()
        block.type, block.mime, block.data = 3, 'image/jpeg', picture
        if isinstance(audio, flac.FLAC):
            audio.add_picture(block)
        else:
            audio.tags['METADATA_BLOCK_PICTURE'] = base64.b64encode(block.write()).decode()
    audio.save()


def tag_mp4(audio, picture):
    t = audio.tags
    for atom, value in (('\xa9nam', FIELDS['title']), ('\xa9ART', 'Artist'), ('\xa9alb', 'Album'), ('aART', 'Various'),
                        ('\xa9day', '2020'), ('\xa9gen', 'House'), ('\xa9cmt', 'a comment'), ('\xa9wrt', 'Comp'),
                        ('\xa9lyr', 'la\nla'), ('cprt', '2020 X'), ('\xa9grp', 'Set 1'), ('soar', 'Artist, The')):
        t[atom] = [value]
    t['trkn'], t['disk'], t['tmpo'], t['rtng'], t['cpil'] = [(3, 12)], [(1, 2)], [128], [2], True
    for name, value in {'initialkey': 'F#m', 'LABEL': 'LabelX', 'ISRC': 'USABC1234567', 'REMIXER': 'RemixerX', **CUSTOM,
                        'iTunSMPB': '00000000 00000840'}.items():
        t['----:com.apple.iTunes:' + name] = [value.encode()]
    t['covr'] = [mp4.MP4Cover(picture, imageformat=mp4.MP4Cover.FORMAT_JPEG)]
    audio.save()


def tag_asf(audio, picture):
    for name, value in {'Title': FIELDS['title'], 'Author': 'Artist', 'WM/AlbumTitle': 'Album', 'WM/AlbumArtist': 'Various',
                        'WM/TrackNumber': '3/12', 'WM/PartOfSet': '1/2', 'WM/Year': '2020', 'WM/Genre': 'House',
                        'Description': 'a comment', 'WM/BeatsPerMinute': '128', 'WM/InitialKey': 'F#m',
                        'WM/Composer': 'Comp', 'WM/Publisher': 'LabelX', 'WM/ISRC': 'USABC1234567',
                        'WM/ModifiedBy': 'RemixerX', 'WM/Lyrics': 'la\nla', 'Copyright': '2020 X',
                        'WM/ContentGroupDescription': 'Set 1', 'WM/ArtistSortOrder': 'Artist, The',
                        'WM/IsCompilation': '1', **CUSTOM}.items():
        audio.tags[name] = [value]
    audio.tags['WM/Picture'] = [mutagen.asf.ASFByteArrayAttribute(tags._asf_picture_pack(picture, 'image/jpeg'))]
    audio.save()


TAGGERS = {'mp3': tag_id3, 'aiff': tag_id3, 'wav': tag_id3, 'flac': tag_names, 'ogg': tag_names, 'opus': tag_names,
           'wv': tag_names, 'm4a': tag_mp4, 'wma': tag_asf}


@pytest.fixture(scope='module')
def songs(tmp_path_factory, fixture_dir):
    """A fully tagged song and a bare one (as FFmpeg leaves it) of every file type."""
    folder = tmp_path_factory.mktemp('tagcopy')
    picture = (fixture_dir / 'red.jpg').read_bytes()
    for fmt in SOURCES:
        extra = ['-c:a', 'wavpack'] if fmt == 'wv' else []
        bare = make_tone(folder / f'bare.{fmt}', seconds=0.5, extra=extra)
        full = folder / f'full.{fmt}'
        shutil.copyfile(bare, full)
        TAGGERS[fmt](mutagen.File(full), picture)
    return folder


@pytest.mark.parametrize('target', SOURCES)
@pytest.mark.parametrize('fmt', SOURCES)
def test_every_tag_survives_every_change_of_file_type(songs, tmp_path, fmt, target):
    source = tagcopy.read(songs / f'full.{fmt}')
    want = dict(FIELDS, explicit='' if fmt == 'wma' else 'Clean')
    assert source.fields == want and source.more == MORE and len(source.pictures) == 1
    assert {k.lower(): v for k, v in source.custom.items()} == {k.lower(): v for k, v in CUSTOM.items()}
    made = tmp_path / f'made.{target}'
    shutil.copyfile(songs / f'bare.{target}', made)
    audio = media.audio_fingerprint(made)
    lost = tagcopy.write(made, source, MUXERS[target])
    assert media.audio_fingerprint(made) == audio, 'the audio changed'

    expected = []
    if target == 'wma' and fmt != 'wma':
        expected.append('explicit')                      # WMA has no such tag (as in the Library)
    if fmt in ('mp3', 'aiff', 'wav') and target not in ('mp3', 'aiff', 'wav'):
        expected += ['rating', 'Serato data']            # ID3 only
    assert sorted(lost) == sorted(expected)
    result = tagcopy.read(made)
    assert tags.same_fields(dict(want, explicit='' if target == 'wma' else want['explicit']), result.fields) == []
    assert result.more == MORE and result.pictures[0].data == source.pictures[0].data and len(result.pictures) == 1
    assert {k.lower(): v for k, v in result.custom.items()} == {k.lower(): v for k, v in CUSTOM.items()}
    assert tags.read_tags(made).fields['bpm'] == '128' and tags.read_tags(made).cover_count == 1    # as the Library sees it


def test_the_names_dj_programs_look_for(songs, tmp_path):
    def copy(fmt, target):
        made = tmp_path / f'{fmt}.{target}'
        shutil.copyfile(songs / f'bare.{target}', made)
        tagcopy.write(made, tagcopy.read(songs / f'full.{fmt}'), MUXERS[target])
        return mutagen.File(made).tags

    frames = copy('flac', 'mp3')
    assert {name: str(frames[name]) for name in ('TBPM', 'TKEY', 'TSRC', 'TPUB', 'TPE4', 'TRCK', 'COMM::eng')} == {
        'TBPM': '128', 'TKEY': 'F#m', 'TSRC': 'USABC1234567', 'TPUB': 'LabelX', 'TPE4': 'RemixerX', 'TRCK': '3/12',
        'COMM::eng': 'a comment'}
    comments = copy('mp3', 'flac')
    assert [comments[name][0] for name in ('BPM', 'INITIALKEY', 'ISRC', 'LABEL', 'REMIXER', 'TRACKNUMBER', 'TRACKTOTAL')] \
        == ['128', 'F#m', 'USABC1234567', 'LabelX', 'RemixerX', '3', '12']
    atoms = copy('flac', 'm4a')
    assert atoms['tmpo'] == [128] and bytes(atoms['----:com.apple.iTunes:initialkey'][0]) == b'F#m'


def test_the_same_family_keeps_ratings_and_cue_points_but_not_the_old_encodings_facts(songs, tmp_path):
    for target in ('mp3', 'aiff'):
        made = tmp_path / f'again.{target}'
        shutil.copyfile(songs / f'bare.{target}', made)
        assert tagcopy.write(made, tagcopy.read(songs / 'full.mp3'), MUXERS[target]) == []
        frames = mutagen.File(made).tags
        assert frames.getall('POPM')[0].rating == 255 and frames.getall('GEOB')[0].data == b'\1\1abcd'
        assert not [f for f in frames.getall('COMM') if f.desc == 'iTunSMPB']
        assert str(frames['TSOP']) == 'Artist, The'
    made = tmp_path / 'again.m4a'
    shutil.copyfile(songs / 'bare.m4a', made)
    tagcopy.write(made, tagcopy.read(songs / 'full.m4a'), 'ipod')
    assert not [atom for atom in mutagen.File(made).tags if 'iTunSMPB' in atom]


def test_the_same_family_keeps_frames_nobody_knows_and_the_id3_version(songs, tmp_path):
    song, made = tmp_path / 'old.mp3', tmp_path / 'made.aiff'
    for version in (3, 4):
        shutil.copyfile(songs / 'bare.mp3', song)
        frames = id3.ID3()
        frames.add(id3.TIT2(encoding=1, text=['T']))
        frames.add(id3.TPE1(encoding=1, text=['A', 'B']))
        frames.add(id3.TSOP(encoding=1, text=['Sorted']))
        frames.add(id3.RVA2(desc='track', channel=1, gain=-3.5, peak=0.5))
        frames.add(id3.TYER(encoding=1, text=['2020']) if version == 3 else id3.TDRL(encoding=1, text=['2020-05']))
        frames.unknown_frames = [b'XYZQ' + bytes([0, 0, 0, 5, 0, 0]) + b'hello']
        frames._unknown_v2_version = version
        frames.save(song, v2_version=version, v23_sep=None)
        shutil.copyfile(songs / 'bare.aiff', made)
        source = tagcopy.read(song)
        assert tagcopy.write(made, source, 'aiff') == []
        stored = mutagen.aiff.AIFF(made, translate=False, v2_version=version).tags
        assert stored.version[1] == version and stored['TPE1'].text == ['A', 'B'] and str(stored['TSOP']) == 'Sorted'
        assert stored.getall('RVA2') and ('TYER' if version == 3 else 'TDRL') in stored
        assert [bytes(raw[10:]) for raw in stored.unknown_frames] == [b'hello']


def test_an_mp3s_second_tag_is_carried_over(songs, tmp_path):
    song = tmp_path / 'ape.mp3'
    shutil.copyfile(songs / 'bare.mp3', song)
    id3.ID3(song).delete(song)
    ape = apev2.APEv2()
    ape['Title'], ape['Artist'], ape['MP3GAIN_UNDO'] = 'From APE', 'Someone', '+003,+003,N'
    ape['REPLAYGAIN_TRACK_GAIN'] = '-5 dB'
    ape.save(song)
    for target in ('flac', 'mp3'):
        made = tmp_path / f'made.{target}'
        shutil.copyfile(songs / f'bare.{target}', made)
        assert tagcopy.write(made, tagcopy.read(song), MUXERS[target]) == []
        result = tagcopy.read(made)
        assert (result.fields['title'], result.fields['artist']) == ('From APE', 'Someone')
        assert {name.lower() for name in result.custom} == {'replaygain_track_gain'}    # not how to undo mp3gain


def test_the_contents_decide_which_tags_are_read(songs, tmp_path):
    misnamed = tmp_path / 'really_m4a.mp3'
    shutil.copyfile(songs / 'full.m4a', misnamed)
    assert tagcopy.read(misnamed).kind == 'mp4'


def test_values_a_file_type_cannot_hold_are_named_and_cost_only_themselves(songs, tmp_path):
    song = tmp_path / 'vinyl.flac'
    shutil.copyfile(songs / 'bare.flac', song)
    audio = flac.FLAC(song)
    audio['TITLE'], audio['TRACKNUMBER'], audio['BPM'] = 'T', 'A1', '127.5'
    picture = flac.Picture()
    picture.type, picture.mime, picture.data = 3, 'image/webp', b'RIFF1234WEBPVP8 '
    audio.add_picture(picture)
    audio.save()
    made = tmp_path / 'made.m4a'
    shutil.copyfile(songs / 'bare.m4a', made)
    assert tagcopy.write(made, tagcopy.read(song), 'ipod') == ['track', 'cover art']
    fields = tags.read_tags(made).fields
    assert fields['title'] == 'T' and fields['bpm'] == '128'


def test_a_damaged_tag_falls_back_to_what_ffmpeg_reads(songs, tmp_path, monkeypatch):
    def broken(path):
        raise mutagen.MutagenError('damaged')
    monkeypatch.setattr(tagcopy, '_read_file', broken)
    info = {'format': {'format_name': 'mp3', 'tags': {'title': 'T', 'album_artist': 'AA', 'TBPM': '128', 'encoder': 'Lavf'}}}
    found = tagcopy.read(songs / 'full.mp3', info, {})
    assert found.fields['title'] == 'T' and found.fields['album_artist'] == 'AA' and found.fields['bpm'] == '128'
    assert found.kind == '' and not found.custom


# ---------- through the converter ----------

@pytest.fixture(scope='module')
def engine():
    return Engine().discover()


def convert(engine, guard, source, name, **more):
    notices, warnings = [], []
    encoder, muxer, extension = PRESETS[name]
    out = engine.convert(source, guard, 'Converted', EncodeSettings(encoder, muxer, extension), notice=notices.append,
                         warning=warnings.append, **more)
    return out, notices, warnings


def test_a_conversion_keeps_the_tags_and_says_what_it_could_not_keep(engine, songs, guard):
    before = (songs / 'full.mp3').read_bytes()
    for name in ('MP3', 'WAV / PCM', 'Opus', 'AAC / M4A', 'WavPack'):
        out, notices, warnings = convert(engine, guard, songs / 'full.mp3', name)
        info = tags.read_tags(out)
        assert tags.same_fields(FIELDS, info.fields) == [] and info.cover_count == 1, name
        assert warnings == [] and not any('Cover art' in n for n in notices), name      # not even in WAV and Opus
        lost = [n for n in notices if n.startswith('Not kept')]
        assert lost == ([] if name in ('MP3', 'WAV / PCM') else ['Not kept: rating, Serato data (cue points, loops).']), name
    assert (songs / 'full.mp3').read_bytes() == before


def test_an_m4a_leaves_no_facts_about_itself_behind(engine, songs, guard):
    out, _notices, _warnings = convert(engine, guard, songs / 'full.m4a', 'FLAC')
    assert not {'major_brand', 'minor_version', 'compatible_brands'} & {k.lower() for k in flac.FLAC(out).tags.keys()}


def test_a_type_without_a_place_for_tags_is_reported(engine, songs, guard):
    notices = []
    out = engine.convert(songs / 'full.flac', guard, 'Converted', EncodeSettings('ac3', 'ac3', 'ac3', bitrate=192),
                         notice=notices.append)
    assert out.is_file() and any(n.startswith('Not kept: title, artist') for n in notices)


def test_a_video_keeps_the_tags_ffmpeg_reads(engine, tmp_path, guard):
    video = tmp_path / 'clip.mkv'
    ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1', '-metadata', 'title=Clip', '-metadata', 'comment=C', '-c:a', 'flac', video)
    out, notices, _warnings = convert(engine, guard, video, 'MP3')
    fields = tags.read_tags(out).fields
    assert (fields['title'], fields['comment']) == ('Clip', 'C') and not any(n.startswith('Not kept') for n in notices)


def test_tags_that_would_change_the_audio_are_refused(engine, songs, guard, monkeypatch):
    from core.errors import ConversionError
    real = media.audio_fingerprint
    calls = []
    monkeypatch.setattr(media, 'audio_fingerprint', lambda path, cancel=None: calls.append(1) or real(path) + str(len(calls)))
    with pytest.raises(ConversionError, match='changed the audio'):
        convert(engine, guard, songs / 'full.flac', 'MP3')
    assert list(guard.folder('Converted').iterdir()) == []
