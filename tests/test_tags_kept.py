"""Editing one tag never loses anything else in the file, and odd or damaged files are handled (v.8.10.0)."""
import io
import re
import shutil

import conftest
import mutagen
import pytest
from mutagen import apev2, asf, flac, id3, mp4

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


# ---------- nothing the owner didn't edit may disappear (core-2) ----------

def rich_frames(jpg):
    """One of every kind of ID3 frame that players, DJ programs and taggers really write."""
    def text(name, *values):
        return id3.Frames[name](encoding=1, text=list(values))
    return [
        text('TIT2', 'Old'), text('TPE1', 'A', 'B'), text('TSOP', 'sort artist'), text('TSO2', 'sort album artist'),
        text('TSOA', 'sort album'), text('TSOT', 'sort title'), text('TSOC', 'sort composer'), text('TMOO', 'happy'),
        text('TDRL', '2020-02-03'), text('TDOR', '1999-04-05'), text('TDEN', '2001'), text('TDTG', '2002'),
        text('TSST', 'Set 1'), text('TPRO', '(P) me'), text('TCMP', '1'), text('TBPM', '128'), text('TKEY', 'Am'),
        text('TCOM', 'c1', 'c2'), text('TSRC', 'USRC17607839'), text('TCON', '(17)'), text('TLEN', '1000'),
        id3.RVA2(desc='track', channel=1, gain=-3.5, peak=0.5),
        id3.EQU2(method=1, desc='eq', adjustments=[(100.0, 2.0)]),
        id3.POPM(email='a@b', rating=200, count=3), id3.PCNT(count=7),
        id3.GEOB(encoding=1, mime='application/octet-stream', filename='Serato', desc='Serato Markers2', data=b'\1\0\2'),
        id3.PRIV(owner='TRAKTOR4', data=b'\0\xff\0'), id3.UFID(owner='http://musicbrainz.org', data=b'id'),
        id3.TXXX(encoding=1, desc='REPLAYGAIN_TRACK_GAIN', text=['-3 dB']),
        id3.TXXX(encoding=1, desc='MOOD', text=['x', 'y']),
        id3.SYLT(encoding=1, lang='eng', format=2, type=1, desc='', text=[('la', 10), ('li', 20)]),
        id3.USLT(encoding=1, lang='eng', desc='', text='words'),
        id3.COMM(encoding=1, lang='eng', desc='iTunNORM', text=['0000']),
        id3.COMM(encoding=1, lang='deu', desc='', text=['Notiz']), id3.WXXX(encoding=1, desc='', url='http://x'),
        id3.WOAR(url='http://y'), id3.MCDI(data=b'\1\2'), id3.USER(encoding=1, lang='eng', text='terms'),
        id3.TIPL(encoding=1, people=[['producer', 'z']]), id3.TMCL(encoding=1, people=[['drums', 'q']]),
        id3.APIC(encoding=1, mime='image/jpeg', type=3, desc='front', data=jpg),
        id3.APIC(encoding=1, mime='image/jpeg', type=4, desc='back', data=jpg),
        id3.APIC(encoding=1, mime='image/png', type=8, desc='', data=b'\x89PNG\r\n\x1a\nartist'),
        id3.CHAP(element_id='ch1', start_time=0, end_time=500, start_offset=0xffffffff, end_offset=0xffffffff,
                 sub_frames=[text('TIT2', 'Chapter'), text('TSOT', 'sorted')]),
    ]


def raw_frames(path):
    """Every frame in the file as (name, contents), read without any translation; text encodings left out."""
    audio = type(mutagen.File(path))(path, translate=False)
    found = {}
    for key, frame in audio.tags.items():
        found[key] = re.sub(r'encoding=<[^>]*>, ', '', repr(frame))
    for raw in audio.tags.unknown_frames:
        found[raw[:4]] = bytes(raw[10:])
    return found


@pytest.mark.parametrize('version', [3, 4])
@pytest.mark.parametrize('fmt', ['mp3', 'wav', 'aiff', 'aac'])
def test_every_id3_frame_survives_an_edit(sources, guard, fmt, version):
    path = in_output(guard, sources / f'tone.{fmt}')
    frames = rich_frames((sources / 'red.jpg').read_bytes())
    if fmt == 'aac':
        tag = id3.ID3()
        for frame in frames:
            tag.add(frame)
        tag.save(path, v2_version=version, v23_sep=None)
    else:
        id3_tag(path, *frames, version=version)
    before, audio = raw_frames_of(path, fmt), media.audio_fingerprint(path)
    assert len(before) == len(frames)
    after = tags.write_tags(path, guard, {'title': 'New', 'album': 'Album'})
    kept = raw_frames_of(path, fmt)
    assert {key for key in before if kept.get(key) != before[key]} == {'TIT2'}
    assert {'TALB'} <= set(kept) - set(before) <= {'TALB', 'TRCK'}     # the WAV's own old text chunk has a track
    assert after.id3_version == version and after.cover_count == 3 and after.fields['title'] == 'New'
    assert media.audio_fingerprint(path) == audio


def raw_frames_of(path, fmt):
    if fmt != 'aac':
        return raw_frames(path)
    return {key: re.sub(r'encoding=<[^>]*>, ', '', repr(frame))
            for key, frame in id3.ID3(path, translate=False).items()}


def test_frames_nobody_knows_survive_and_clear_all_removes_them(sources, guard):
    path = in_output(guard, sources / 'tone.mp3')
    id3_tag(path, id3.TIT2(encoding=1, text=['Old']), version=3)
    data = path.read_bytes()
    size = tag_size(data)
    path.write_bytes(data[:10] + b'XYZW' + (4).to_bytes(4, 'big') + b'\0\0' + b'keep' + data[24:])
    assert tag_size(path.read_bytes()) == size and raw_frames(path) == {b'XYZW': b'keep'}
    tags.write_tags(path, guard, {'title': 'New'})
    assert raw_frames(path)[b'XYZW'] == b'keep'
    tags.write_tags(path, guard, clear_all=True)
    assert b'keep' not in path.read_bytes()[:size]


def tag_size(data):
    return (data[6] << 21) + (data[7] << 14) + (data[8] << 7) + data[9]


def test_an_id3v22_tag_moves_to_v23_with_everything_in_it(sources, guard):
    """mutagen cannot write v2.2: what v2.3 has no name for is kept as private data."""
    path = in_output(guard, sources / 'tone.mp3')
    def frame(name, body):
        return name + len(body).to_bytes(3, 'big') + body
    body = (frame(b'TT2', b'\0Old') + frame(b'TP1', b'\0Artist') + frame(b'TSA', b'\0sort') + frame(b'TYE', b'\x001999')
            + frame(b'TCP', b'\x001') + frame(b'TDS', b'\0podcast') + frame(b'ZZZ', b'mystery')
            + frame(b'PIC', b'\0JPG\x03\0' + (sources / 'red.jpg').read_bytes()))
    audio_bytes = path.read_bytes()[10 + tag_size(path.read_bytes()):]
    size = len(body)
    path.write_bytes(b'ID3\2\0\0' + bytes([size >> 21 & 127, size >> 14 & 127, size >> 7 & 127, size & 127]) + body
                     + audio_bytes)
    before = tags.read_tags(path)
    assert before.fields['artist'] == 'Artist' and before.cover_count == 1
    audio = media.audio_fingerprint(path)
    after = tags.write_tags(path, guard, {'title': 'New'})
    assert after.id3_version == 3 and after.fields == {**before.fields, 'title': 'New'} and after.cover_count == 1
    written = id3.ID3(path, translate=False)
    assert written['TSOA'].text == ['sort'] and written['TCMP'].text == ['1'] and written['TDES'].text == ['podcast']
    assert [f.data for f in written.getall('PRIV')] == [b'mystery'] and written['TYER'].text == ['1999']
    assert media.audio_fingerprint(path) == audio


def test_a_loss_is_noticed_and_refused(sources, guard, monkeypatch):
    path = in_output(guard, sources / 'tone.mp3')
    id3_tag(path, id3.TMOO(encoding=1, text=['happy']), version=3)
    real = mutagen.mp3.MP3.save
    def forgetful(self, *args, **kwargs):
        self.tags.delall('TMOO')
        return real(self, *args, **kwargs)
    monkeypatch.setattr(mutagen.mp3.MP3, 'save', forgetful)
    with pytest.raises(TagError, match='TMOO'):
        tags.write_tags(path, guard, {'title': 'New'})


def test_new_dates_are_written_the_way_the_version_wants(sources, guard):
    path = in_output(guard, sources / 'tone.mp3')
    id3_tag(path, id3.TDRC(encoding=1, text=['2001-02-03T04:05']), version=4)
    tags.write_tags(path, guard, {'date': '2024-05-31'})
    assert set(raw_frames(path)) == {'TDRC'}
    old = id3.ID3()
    for frame in (id3.TYER(encoding=1, text=['2001']), id3.TDAT(encoding=1, text=['0302']),
                  id3.TIME(encoding=1, text=['0405'])):
        old.add(frame)
    old.save(path, v2_version=3)
    tags.write_tags(path, guard, {'title': 'x'})
    assert {'TYER', 'TDAT', 'TIME'} <= set(raw_frames(path)) and 'TDRC' not in raw_frames(path)
    after = tags.write_tags(path, guard, {'date': '2024-05-31'})
    written = id3.ID3(path, translate=False)
    assert written['TYER'].text == ['2024'] and written['TDAT'].text == ['3105'] and 'TIME' not in written
    assert after.fields['date'] == '2024-05-31'
    tags.write_tags(path, guard, {'date': ''})
    assert not {'TYER', 'TDAT', 'TDRC'} & set(raw_frames(path))


@pytest.mark.parametrize('fmt', ['m4a', 'flac', 'ogg', 'opus', 'wma'])
def test_unknown_tags_survive_in_the_other_formats(sources, guard, fmt):
    path = in_output(guard, sources / f'tone.{fmt}')
    jpg = (sources / 'red.jpg').read_bytes()
    audio = mutagen.File(path)
    if fmt == 'm4a':
        audio['cpil'], audio['tmpo'], audio['soar'] = True, [120], ['sort']
        audio['----:com.apple.iTunes:LABEL'] = [mp4.MP4FreeForm(b'L'), mp4.MP4FreeForm(b'M')]
        audio['covr'] = [mp4.MP4Cover(jpg, 13), mp4.MP4Cover(jpg + b'2', 13)]
        audio['\xa9ART'] = ['A', 'B']
    elif fmt == 'wma':
        audio['WM/IsCompilation'], audio['WM/Composer'], audio['Author'] = True, ['c', 'd'], ['A', 'B']
        audio['Something'] = [asf.ASFByteArrayAttribute(b'\0\1')]
    else:
        audio['ARTIST'], audio['ARTISTSORT'], audio['ODD KEY'] = ['A', 'B'], 'sort', ['1', '2']
    if fmt == 'flac':
        for kind in (3, 4):
            picture = flac.Picture()
            picture.type, picture.mime, picture.data = kind, 'image/jpeg', jpg
            audio.add_picture(picture)
        block = flac.MetadataBlock(b'riffSOME')
        block.code = 2
        audio.metadata_blocks.append(block)
    audio.save()
    before, prints, info = contents(path), media.audio_fingerprint(path), tags.read_tags(path)
    after = tags.write_tags(path, guard, {'album': 'New'})
    assert after.fields == {**info.fields, 'album': 'New'} and after.cover_count == info.cover_count
    now = contents(path)
    assert {key for key in before if now.get(key) != before[key]} <= {'album', '\xa9alb', 'WM/AlbumTitle'}
    assert len(before) > 4 and media.audio_fingerprint(path) == prints


def contents(path):
    audio = mutagen.File(path)
    found = {key: str(value) for key, value in dict(audio.tags).items()}
    for number, picture in enumerate(getattr(audio, 'pictures', [])):
        found[f'picture {number}'] = (picture.type, picture.data)
    for block in getattr(audio, 'metadata_blocks', []):
        if block.code == 2:
            found['application'] = block.write()
    return found


# ---------- editing a field with several values (core-22) ----------

def stored_values(path, key):
    audio = mutagen.File(path)
    names = {'artist': ('TPE1', '\xa9ART', 'ARTIST', 'Author'), 'genre': ('TCON', '\xa9gen', 'GENRE', 'WM/Genre')}[key]
    present = dict(audio.tags) if not isinstance(audio.tags, list) else {k.upper(): v for k, v in audio.tags.as_dict().items()}
    found = next(value for name in names for key, value in present.items() if key.upper() == name.upper())
    return [str(value) for value in (found.text if hasattr(found, 'text') else found)]


@pytest.mark.parametrize('fmt', ['mp3', 'wav', 'aiff', 'm4a', 'flac', 'ogg', 'opus', 'wma'])
def test_several_artists_stay_separate_when_the_artist_is_edited(sources, guard, fmt):
    path = in_output(guard, sources / f'tone.{fmt}')
    prints = media.audio_fingerprint(path)
    # One artist stays one text, whatever it contains.
    after = tags.write_tags(path, guard, {'artist': 'A; B', 'genre': 'Rock; Pop'})
    assert after.fields['artist'] == 'A; B' and stored_values(path, 'artist') == ['A; B']
    audio = mutagen.File(path)
    if isinstance(audio.tags, id3.ID3):
        audio.tags['TPE1'].text, audio.tags['TCON'].text = ['A', 'B'], ['Rock', 'Pop']
    else:
        for name in list(audio.tags.keys()):
            if name.lower() in ('\xa9art', 'artist', 'author'):
                audio.tags[name] = ['A', 'B']
            elif name.lower() in ('\xa9gen', 'genre', 'wm/genre'):
                audio.tags[name] = ['Rock', 'Pop']
    audio.save()
    changes = {'artist': 'A;B ; C;', 'genre': 'Rock; Dance'}
    before = tags.read_tags(path).fields
    assert (before['artist'], before['genre']) == ('A; B', 'Rock; Pop')
    after = tags.write_tags(path, guard, changes)
    assert tags.same_fields(tags.expected_fields(before, changes, False, True), {**after.fields}) == []
    assert after.fields['artist'] == 'A; B; C' and stored_values(path, 'artist') == ['A', 'B', 'C']
    assert stored_values(path, 'genre') == ['Rock', 'Dance']
    tags.write_tags(path, guard, {'artist': 'Only One'})
    assert stored_values(path, 'artist') == ['Only One']
    assert tags.write_tags(path, guard, {'artist': '', 'genre': ''}).fields['artist'] == ''
    assert media.audio_fingerprint(path) == prints


def test_same_fields_still_sees_a_different_artist():
    assert tags.same_fields({'artist': 'A; B'}, {'artist': 'A/B'}) and tags.same_fields({'title': 'A;B'}, {'title': 'A; B'})
    assert tags.same_fields({'artist': 'A; B'}, {'artist': 'A'})


# ---------- comments (LIBRARY-9, core-15) ----------

@pytest.mark.parametrize('frame', [id3.TXXX(encoding=3, desc='comment', text=['https://yt']),       # FFmpeg until 2025
                                   id3.COMM(encoding=3, lang='und', desc='', text=['https://yt'])], ids=['old', 'new'])
def test_a_comment_written_by_ffmpeg_is_shown_edited_and_removed(sources, guard, tmp_path, frame):
    made = tmp_path / 'made.mp3'
    conftest.ffmpeg('-i', sources / 'tone.mp3', '-c', 'copy', '-metadata', 'description=about it', made)
    written = id3.ID3(made)
    written.add(frame)
    written.save(made)
    path = in_output(guard, made)
    assert tags.read_tags(path).fields['comment'] == 'https://yt' and 'comment' not in tags.other_tags(path)
    assert tags.write_tags(path, guard, {'title': 'x'}).fields['comment'] == 'https://yt'
    assert tags.write_tags(path, guard, {'comment': 'mine'}).fields['comment'] == 'mine'
    assert 'TXXX:comment' not in id3.ID3(path) and id3.ID3(path)['TXXX:description'].text == ['about it']
    path = in_output(guard, made, 'again.mp3')
    assert tags.write_tags(path, guard, {'comment': ''}).fields['comment'] == ''
    assert b'https' not in path.read_bytes()


def test_a_comment_in_another_language_stays(sources, guard):
    path = in_output(guard, sources / 'tone.mp3')
    id3_tag(path, id3.COMM(encoding=1, lang='deu', desc='', text=['Notiz']),
            id3.COMM(encoding=1, lang='eng', desc='', text=['note']), version=3)
    assert tags.write_tags(path, guard, {'comment': 'new'}).fields['comment'] == 'new'
    assert id3.ID3(path)['COMM::deu'].text == ['Notiz']
    assert tags.write_tags(path, guard, {'comment': ''}).fields['comment'] == ''


@pytest.mark.parametrize('fmt', ['flac', 'ogg', 'opus'])
def test_the_description_stays_when_the_comment_is_edited(sources, guard, fmt):
    path = in_output(guard, sources / f'tone.{fmt}')
    prints = media.audio_fingerprint(path)
    audio = mutagen.File(path)
    audio['COMMENT'], audio['DESCRIPTION'] = 'https://url', 'a long description'
    audio.save()
    assert 'description' in tags.other_tags(path)
    for comment in ('mine', '', 'back'):
        assert tags.write_tags(path, guard, {'comment': comment}).fields['comment'] == comment
        assert mutagen.File(path)['DESCRIPTION'] == ['a long description']
    # On its own the description is what the app shows as the comment, so there an edit replaces it.
    audio = mutagen.File(path)
    del audio['COMMENT']
    audio.save()
    assert tags.read_tags(path).fields['comment'] == 'a long description'
    assert 'description' not in tags.other_tags(path)
    assert tags.write_tags(path, guard, {'comment': ''}).fields['comment'] == ''
    assert 'DESCRIPTION' not in mutagen.File(path) and media.audio_fingerprint(path) == prints


# ---------- old text chunks in WAV and AIFF (core-16) ----------

def with_info(source, target, *entries):
    """A copy of a WAV whose LIST/INFO chunk (before the sound) holds exactly these (id, text) entries."""
    data = source.read_bytes()
    start = data.index(b'fmt ')
    end = start + 8 + int.from_bytes(data[start + 4:start + 8], 'little')
    sound = data[data.index(b'data'):]
    body = b'INFO'
    for name, text in entries:
        raw = (text if isinstance(text, bytes) else text.encode()) + b'\0'
        body += name + len(raw).to_bytes(4, 'little') + raw + b'\0' * (len(raw) & 1)
    rest = b'WAVE' + data[start:end] + b'LIST' + len(body).to_bytes(4, 'little') + body + sound
    target.write_bytes(b'RIFF' + len(rest).to_bytes(4, 'little') + rest)
    return target


@pytest.mark.parametrize('extra', [0, 1, 2, 3])
@pytest.mark.parametrize('entries', [(), ((b'INAM', 'Old'), (b'ICOP', '(c) me'))])
def test_a_cut_off_recording_can_be_tagged(sources, guard, tmp_path, entries, extra):
    whole = with_info(sources / 'tone.wav', tmp_path / 'cut.wav', *entries) if entries else sources / 'tone.wav'
    data = whole.read_bytes()
    if not entries:
        data = with_info(whole, tmp_path / 'x.wav').read_bytes()
    (tmp_path / 'cut.wav').write_bytes(data[:len(data) // 2 // 4 * 4 + extra])
    path = in_output(guard, tmp_path / 'cut.wav')
    prints = media.audio_fingerprint(path)
    after = tags.write_tags(path, guard, {'artist': 'New'})
    assert after.fields['artist'] == 'New' and after.fields['title'] == ('Old' if entries else '')
    assert media.audio_fingerprint(path) == prints
    assert tags.write_tags(path, guard, {'artist': ''}).fields['artist'] == ''
    assert media.audio_fingerprint(path) == prints


def test_old_wav_text_the_app_cannot_move_stays(sources, guard, tmp_path):
    made = with_info(sources / 'tone.wav', tmp_path / 'old.wav', (b'ICRD', 'unknown'), (b'INAM', 'Song'),
                     (b'ICOP', '(c) me'), (b'IENG', 'engineer'), (b'IGNR', '12'), (b'ICMT', 'odd'))
    path = in_output(guard, made)
    prints, before = media.audio_fingerprint(path), tags.read_tags(path).fields
    assert (before['date'], before['genre'], before['title']) == ('unknown', '12', 'Song')
    after = tags.write_tags(path, guard, {'artist': 'New'})
    assert after.fields == {**before, 'artist': 'New'}
    data = path.read_bytes()
    assert b'(c) me' in data and b'engineer' in data and tags.read_legacy_text(path) == {'date': 'unknown', 'genre': '12'}
    assert mutagen.File(path).tags['TIT2'].text == ['Song']
    after = tags.write_tags(path, guard, {'date': '2024', 'genre': ''})
    assert (after.fields['date'], after.fields['genre']) == ('2024', '') and tags.read_legacy_text(path) == {}
    assert b'(c) me' in path.read_bytes() and media.audio_fingerprint(path) == prints
    assert int.from_bytes(path.read_bytes()[4:8], 'little') == path.stat().st_size - 8
    tags.write_tags(path, guard, clear_all=True)
    assert b'(c) me' not in path.read_bytes() and media.audio_fingerprint(path) == prints


def test_a_second_aiff_note_stays(sources, guard):
    path = in_output(guard, sources / 'tone.aiff')
    data = path.read_bytes()
    notes = b''.join(b'ANNO' + len(text).to_bytes(4, 'big') + text for text in (b'first ', b'second'))
    data = data[:4] + (len(data) - 8 + len(notes)).to_bytes(4, 'big') + data[8:12] + notes + data[12:]
    path.write_bytes(data)
    prints, before = media.audio_fingerprint(path), tags.read_tags(path).fields
    assert before['comment'] == 'first'
    for title in ('a', 'b'):
        assert tags.write_tags(path, guard, {'title': title}).fields == {**before, 'title': title}
    assert path.read_bytes().count(b'second') == 1 and media.audio_fingerprint(path) == prints
    assert tags.write_tags(path, guard, {'comment': ''}).fields['comment'] == ''


# Old programs wrote these chunks in the computer's own language. What cannot be read for sure is never removed.
JAPANESE = 'スーパースター'.encode('shift_jis')           # not cp1252 either: shown as nothing
RUSSIAN = 'Привет'.encode('cp1251')                     # read as cp1252, it is shown garbled


@pytest.mark.parametrize('raw, shown', [(JAPANESE, ''), (RUSSIAN, 'Ïðèâåò'), ('Łódź ťuk'.encode('cp1250'), '')])
@pytest.mark.parametrize('fmt', ['wav', 'aiff'])
def test_old_text_in_another_alphabet_stays_when_something_else_is_edited(sources, guard, tmp_path, fmt, raw, shown):
    if fmt == 'wav':
        path = in_output(guard, with_info(sources / 'tone.wav', tmp_path / 'old.wav', (b'INAM', raw), (b'IART', 'Band')))
    else:
        path = in_output(guard, sources / 'tone.aiff')
        chunk = b'NAME' + len(raw).to_bytes(4, 'big') + raw + b'\0' * (len(raw) & 1)
        data = path.read_bytes()
        data = data[:12] + chunk + data[12:]
        path.write_bytes(data[:4] + (len(data) - 8).to_bytes(4, 'big') + data[8:])
    prints = media.audio_fingerprint(path)
    assert tags.read_tags(path).fields['title'] == shown
    for artist in ('One', 'Two'):
        after = tags.write_tags(path, guard, {'artist': artist})
        assert (after.fields['title'], after.fields['artist']) == (shown, artist)
        assert raw in path.read_bytes()
    assert tags.write_tags(path, guard, {'title': 'Typed'}).fields['title'] == 'Typed'
    assert (raw in path.read_bytes()) == (not shown)            # the owner never saw it: not removed either
    tags.write_tags(path, guard, clear_all=True)
    assert raw not in path.read_bytes() and media.audio_fingerprint(path) == prints


def test_a_second_note_the_owner_never_saw_stays_when_the_first_is_edited(sources, guard):
    path = in_output(guard, sources / 'tone.aiff')
    data = path.read_bytes()
    notes = b''.join(b'ANNO' + len(text).to_bytes(4, 'big') + text for text in (b'first ', b'second'))
    path.write_bytes(data[:4] + (len(data) - 8 + len(notes)).to_bytes(4, 'big') + data[8:12] + notes + data[12:])
    assert tags.write_tags(path, guard, {'comment': 'mine'}).fields['comment'] == 'mine'
    assert b'second' in path.read_bytes() and b'first ' not in path.read_bytes()


def test_a_damaged_old_text_chunk_loses_nothing(sources, guard, tmp_path):
    """An entry whose size is too large covers the ones behind it."""
    made = with_info(sources / 'tone.wav', tmp_path / 'old.wav', (b'INAM', 'Song'), (b'ICOP', '(c) me'), (b'IENG', 'engineer'))
    data = made.read_bytes()
    at = data.index(b'INAM') + 4
    made.write_bytes(data[:at] + (len('Song') + 1 + 20).to_bytes(4, 'little') + data[at + 4:])
    path = in_output(guard, made)
    assert tags.write_tags(path, guard, {'artist': 'New'}).fields['title'] == 'Song'
    assert b'(c) me' in path.read_bytes() and b'engineer' in path.read_bytes()


@pytest.mark.parametrize('version', [3, 4])
def test_an_id3_frame_that_cannot_be_read_stays(sources, guard, version):
    """The title says it is Unicode and is not: it is shown as nothing, and was gone after any edit."""
    old, odd = (('12345678'.encode('utf-16-le'), b'\0\xd8' * 8) if version == 3 else (b'12345678', b'M\xfcller\xfc!'))
    path = in_output(guard, sources / 'tone.mp3')
    id3_tag(path, id3.TPE1(encoding=3, text=['Band']), id3.TIT2(encoding=3, text=['12345678']), version=version)
    path.write_bytes(path.read_bytes().replace(old, odd))
    prints = media.audio_fingerprint(path)
    assert tags.read_tags(path).fields['title'] == ''
    for album in ('One', 'Two'):
        assert tags.write_tags(path, guard, {'album': album}).fields['album'] == album
        assert odd in path.read_bytes()
    assert tags.write_tags(path, guard, {'title': 'Typed'}).fields['title'] == 'Typed'
    assert odd not in path.read_bytes() and media.audio_fingerprint(path) == prints


@pytest.mark.parametrize('fmt', ['flac', 'ogg', 'opus'])
def test_vorbis_text_that_is_not_unicode_is_never_overwritten(sources, guard, fmt):
    path = in_output(guard, sources / f'tone.{fmt}')
    file = mutagen.File(path)
    file.tags['COMPOSER'], file.tags['TITLE'] = 'Already \ufffd', '12345678'
    file.save()
    assert tags.write_tags(path, guard, {'album': 'Fine'}).fields['album'] == 'Fine'    # that sign was really in there
    data = path.read_bytes()
    page = data.rindex(b'OggS', 0, data.index(b'12345678')) if fmt != 'flac' else None
    data = data.replace(b'12345678', b'M\xfcller\xfc!')
    if page is not None:                                        # an Ogg page has a checksum over itself
        size = 27 + data[page + 26] + sum(data[page + 27:page + 27 + data[page + 26]])
        block = data[page:page + 22] + b'\0' * 4 + data[page + 26:page + size]
        check = 0
        for byte in block:
            check ^= byte << 24
            for _ in range(8):
                check = (check << 1 ^ (0x04C11DB7 if check & 0x80000000 else 0)) & 0xFFFFFFFF
        data = data[:page] + block[:22] + check.to_bytes(4, 'little') + block[26:] + data[page + size:]
    path.write_bytes(data)
    with pytest.raises(TagError, match='title'):
        tags.write_tags(path, guard, {'album': 'New'})
    assert path.read_bytes() == data
    assert tags.write_tags(path, guard, {'title': 'Müller'}).fields['title'] == 'Müller'


# ---------- APEv2 tags in MP3 (core-12, LIBRARY-11) ----------

def with_ape(source, target, items, *, lyrics=False, id3v1=False, header=True):
    """An MP3 with no ID3v2 tag and an APEv2 tag at its end (before Lyrics3 and ID3v1, if asked for)."""
    data = source.read_bytes()
    sound = data[10 + tag_size(data):]
    ape = apev2.APEv2()
    for name, value in items.items():
        ape[name] = value
    block = io.BytesIO()
    ape.save(block)
    block = block.getvalue()
    if not header:                          # as mp3gain and older tools write it
        block = block[32:-12] + b'\0\0\0\0' + block[-8:]
    if lyrics:
        text = b'LYRICSBEGININD0000200LYR00005words'
        block += text + b'%06dLYRICS200' % len(text)
    if id3v1:
        block += b'TAG' + b'v1 title'.ljust(30, b'\0') + b'\0' * 94 + b'\xff'
    target.write_bytes(sound + block)
    return target


@pytest.mark.parametrize('options', [{}, {'id3v1': True}, {'lyrics': True, 'id3v1': True}, {'header': False}])
def test_ape_tags_are_shown_edited_and_cleared(sources, guard, tmp_path, options):
    items = {'Title': 'Ape title', 'Artist': ['A', 'B'], 'Year': '1999', 'Album Artist': 'Band', 'Track': '3/9',
             'MP3GAIN_MINMAX': '1,2', 'REPLAYGAIN_TRACK_GAIN': '-3 dB', 'Cover Art (Front)': b'c.jpg\0\xff\xd8'}
    path = in_output(guard, with_ape(sources / 'tone.mp3', tmp_path / 'ape.mp3', items, **options))
    sound, before = media.audio_fingerprint(path), tags.read_tags(path).fields
    if not options.get('id3v1'):
        assert before['title'] == 'Ape title'
    assert (before['artist'], before['date'], before['album_artist'], before['track']) == ('A; B', '1999', 'Band', '3/9')
    after = tags.write_tags(path, guard, {'title': 'New'})
    assert after.fields == {**before, 'title': 'New'}
    ape = tags._read_ape(tags._open(path), path)
    assert ape['Title'] == 'New' and list(ape['Artist']) == ['A', 'B'] and ape['MP3GAIN_MINMAX'] == '1,2'
    assert ape['Cover Art (Front)'].value == b'c.jpg\0\xff\xd8'
    assert id3.ID3(path)['TPE1'].text == ['A; B']            # players that look at ID3 first see it all too
    after = tags.write_tags(path, guard, {'artist': '', 'album': 'Album'})
    assert after.fields['artist'] == '' and after.fields['album'] == 'Album'
    ape = tags._read_ape(tags._open(path), path)
    assert 'Artist' not in ape and 'Album' not in ape
    assert media.audio_fingerprint(path) == sound
    data = path.read_bytes()
    assert (b'LYRICS200' in data) == bool(options.get('lyrics')) and (data[-128:-125] == b'TAG') == bool(options.get('id3v1'))
    after = tags.write_tags(path, guard, clear_all=True)
    assert not any(after.fields.values()) and b'APETAGEX' not in path.read_bytes()
    assert media.audio_fingerprint(path) == sound


def test_a_damaged_ape_tag_is_left_alone(sources, guard, tmp_path):
    made = with_ape(sources / 'tone.mp3', tmp_path / 'ape.mp3', {'Title': 'Ape title'})
    made.write_bytes(made.read_bytes().replace(b'Title\0', b'\x01\x02tle\0'))
    path = in_output(guard, made)
    sound = media.audio_fingerprint(path)
    assert tags.write_tags(path, guard, {'title': 'New'}).fields['title'] == 'New'
    assert b'Ape title' in path.read_bytes() and media.audio_fingerprint(path) == sound


def test_the_fingerprint_still_sees_changed_sound_beside_an_ape_tag(sources, tmp_path):
    made = with_ape(sources / 'tone.mp3', tmp_path / 'ape.mp3', {'Title': 'Ape title'}, id3v1=True)
    sound, data = media.audio_fingerprint(made), bytearray(made.read_bytes())
    for place in (100, data.index(b'APETAGEX') - 1):
        changed = bytearray(data)
        changed[place] ^= 1
        made.write_bytes(changed)
        assert media.audio_fingerprint(made) != sound


# ---------- limits, in plain words (core-21, LIBRARY-19) ----------

@pytest.mark.parametrize('fmt', ['mp3', 'wav', 'aiff'])
@pytest.mark.parametrize('genre, shown', [('80', 'Folk'), ('12', 'Other'), ('(17)', 'Rock'), ('RX', 'Remix')])
def test_a_genre_players_read_as_a_code_is_explained(sources, guard, fmt, genre, shown):
    path = in_output(guard, sources / f'tone.{fmt}')
    with pytest.raises(TagError) as error:
        tags.write_tags(path, guard, {'genre': genre})
    assert genre in str(error.value) and shown in str(error.value) and 'in words' in str(error.value)


def test_other_genres_with_digits_are_fine(sources, guard):
    for fmt, genres in (('mp3', ('80s', '1984', '(Live) Rock', 'Rock; 80')), ('flac', ('80', '(17)'))):
        for genre in genres:
            path = in_output(guard, sources / f'tone.{fmt}')
            assert tags.write_tags(path, guard, {'genre': genre}).fields['genre'] == genre


def test_numbers_and_covers_that_do_not_fit_are_explained(sources, guard):
    m4a, mp3_file = in_output(guard, sources / 'tone.m4a'), in_output(guard, sources / 'tone.mp3')
    for path, track in ((m4a, '70000'), (m4a, '3/70000'), (m4a, '-1'), (mp3_file, '-1')):
        with pytest.raises(TagError, match='65535'):
            tags.write_tags(path, guard, {'track': track})
    assert tags.write_tags(mp3_file, guard, {'track': '70000'}).fields['track'] == '70000'
    big = (sources / 'red.jpg').read_bytes() + bytes((1 << 24) + 5)
    with pytest.raises(TagError, match='17 MB.*16 MB'):
        tags.write_tags(in_output(guard, sources / 'tone.flac'), guard, cover=big)
    assert tags.write_tags(mp3_file, guard, cover=big).cover_count == 1


def test_spaces_around_a_value_are_not_written(sources, guard):
    path = in_output(guard, sources / 'tone.flac')
    assert tags.write_tags(path, guard, {'title': '  Pasted \n'}).fields['title'] == 'Pasted'


def test_the_messages_speak_spanish(sources, guard):
    from core import language
    language.use('es-MX')
    with pytest.raises(TagError, match='El año'):
        tags.write_tags(in_output(guard, sources / 'tone.mp3'), guard, {'date': 'ayer'})
    assert tags.same_fields({'title': 'a'}, {'title': 'b'}) == ["Título quedó como 'b' en vez de 'a'"]
