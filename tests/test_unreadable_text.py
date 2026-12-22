"""Convert and text the app cannot read (v.8.10.0): titles in an old letter set, or that name the wrong one. Their bytes
stay as they are where the new file has the same kind of tags; elsewhere the note names them, and such a file never takes
its original's place. A stand-in Recycle Bin is used."""
import os
import struct
from pathlib import Path

import mutagen
import pytest
from mutagen import apev2, flac, id3, mp4

from conftest import make_tone, snapshot
from core import media, safety, tagcopy, tags, texts
from core.encode import EncodeSettings, Engine
from core.errors import TagError

SJIS = 'スーパースター'.encode('shift_jis')
LATIN = b'Ni\xf1o'
TO = {'mp3': EncodeSettings('libmp3lame', 'mp3', 'mp3', bitrate=192), 'flac': EncodeSettings('flac', 'flac', 'flac'),
      'm4a': EncodeSettings('aac', 'ipod', 'm4a', bitrate=192), 'opus': EncodeSettings('libopus', 'opus', 'opus', bitrate=96),
      'wav': EncodeSettings('pcm_s16le', 'wav', 'wav'), 'aiff': EncodeSettings('pcm_s16be', 'aiff', 'aiff'),
      'wv': EncodeSettings('wavpack', 'wv', 'wv'), 'ogg': EncodeSettings('libvorbis', 'ogg', 'ogg')}
SIGN = '\ufffd'


@pytest.fixture(scope='module')
def engine():
    return Engine().discover()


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


def odd_vorbis(path, title=LATIN) -> Path:
    """A FLAC, Ogg or Opus file whose title is in an old letter set, beside an artist that can be read."""
    audio = mutagen.File(path)
    audio['title'], audio['artist'] = [tags.StoredText(title)], ['Band']
    audio.save()
    assert title in path.read_bytes() and SIGN in mutagen.File(path)['title'][0]
    return path


def odd_mp3(path, *frames) -> Path:
    """An MP3 with exactly these ID3v2.3 frames, as (name, data)."""
    id3.delete(path)
    body = b''.join(name + struct.pack('>IH', len(data), 0) + data for name, data in frames)
    size = bytes(len(body) >> 7 * n & 0x7F for n in (3, 2, 1, 0))
    path.write_bytes(b'ID3\3\0\0' + size + body + path.read_bytes())
    return path


def odd_wav(path, title=SJIS, name=b'INAM') -> Path:
    make_tone(path, extra=['-c:a', 'pcm_s16le', '-fflags', '+bitexact', '-map_metadata', '-1'])
    data = title + b'\0' * (2 - len(title) % 2)
    body = b'INFO' + b'IART' + struct.pack('<I', 4) + b'Band' + name + struct.pack('<I', len(title) + 1) + data
    made = path.read_bytes() + b'LIST' + struct.pack('<I', len(body)) + body
    path.write_bytes(made[:4] + struct.pack('<I', len(made) - 8) + made[8:])
    return path


def convert(engine, guard, path, to, **more):
    notes, warnings = [], []
    made = engine.convert(path, guard, 'Converted', TO[to], notice=notes.append, warning=warnings.append, **more)
    return made, ' '.join(notes), ' '.join(warnings)


def shown(path) -> str:
    info = media.probe(path)
    return ' '.join(str(value) for part in (info['format'], *info['streams']) for value in (part.get('tags') or {}).values()
                    ) + ' '.join(tags.read_tags(path).fields.values())


@pytest.mark.parametrize('fmt, to', [('flac', 'flac'), ('flac', 'opus'), ('opus', 'flac'), ('ogg', 'opus')])
def test_the_bytes_stay_where_the_tags_are_of_the_same_kind(engine, sources, guard, fmt, to):
    made, notes, warnings = convert(engine, guard, odd_vorbis(sources / f'tone.{fmt}'), to)
    assert LATIN in made.read_bytes() and SIGN.encode() not in made.read_bytes()
    assert tags.read_tags(made).fields['artist'] == 'Band' and 'Not kept' not in notes and warnings == ''


def test_a_flac_next_to_its_original_keeps_the_bytes(engine, sources, guard, bin_):
    path = odd_vorbis(sources / 'tone.flac')
    made, notes, warnings = convert(engine, guard, path, 'flac', beside=True)
    assert made == path and len(bin_) == 1 and LATIN in path.read_bytes() and 'Not kept' not in notes + warnings


@pytest.mark.parametrize('fmt', ['flac', 'ogg', 'opus'])
@pytest.mark.parametrize('to', ['mp3', 'm4a', 'wv'])
def test_elsewhere_the_title_is_named_and_no_signs_are_written(engine, sources, guard, fmt, to):
    made, notes, _warnings = convert(engine, guard, odd_vorbis(sources / f'tone.{fmt}'), to)
    assert texts.ENCODE_TAGS_LOST.format(names='title') in notes
    fields = tags.read_tags(made).fields
    assert SIGN not in shown(made) and (fields['title'], fields['artist']) == ('', 'Band')


@pytest.mark.parametrize('to', ['wav', 'aiff'])
def test_the_old_text_part_of_a_wav_or_aiff_holds_any_letters(engine, sources, guard, to):
    path = odd_vorbis(sources / 'tone.flac')
    made, notes, _warnings = convert(engine, guard, path, to)
    assert LATIN in made.read_bytes() and 'Not kept' not in notes and tags.read_tags(made).fields['title'] == 'Niño'
    audio = flac.FLAC(path)
    audio['MIXER'] = [tags.StoredText(LATIN + b'x')]                # no place for this one there
    audio.save()
    made, notes, _warnings = convert(engine, guard, path, to)
    assert 'MIXER' in notes


def test_only_the_artist_that_cannot_be_read_is_left_out(engine, sources, guard):
    path = sources / 'tone.flac'
    audio = flac.FLAC(path)
    audio['artist'] = ['One', tags.StoredText(LATIN), 'Two']
    audio['MIXER'] = [tags.StoredText(LATIN)]
    audio['mood'] = [tags.StoredText(LATIN)]
    audio['note'] = ['a real ' + SIGN + ' sign']                    # really in the file: that is readable text
    audio.save()
    made, notes, _warnings = convert(engine, guard, path, 'mp3')
    assert tags.read_tags(made).fields['artist'] == 'One; Two'
    assert texts.ENCODE_TAGS_LOST.format(names='artist, MIXER, mood') in notes
    assert id3.ID3(made)['TXXX:note'].text == ['a real ' + SIGN + ' sign']
    made, notes, _warnings = convert(engine, guard, path, 'flac')
    assert made.read_bytes().count(LATIN) == 3 and 'Not kept' not in notes


def test_a_field_name_that_cannot_be_read_stays_too(engine, sources, guard):
    """Vorbis names are plain letters by the rules; mutagen reads others with a question mark, and would write that."""
    path = sources / 'tone.flac'
    audio = flac.FLAC(path)
    audio['GRXXE'] = 'big'
    audio.save()
    path.write_bytes(path.read_bytes().replace(b'GRXXE', 'GRÖE'.encode()))
    made, notes, _warnings = convert(engine, guard, path, 'flac')
    assert 'GRÖE=big'.encode() in made.read_bytes() and b'GR?' not in made.read_bytes() and 'Not kept' not in notes
    copy = guard.folder('Tagged') / 'copy.flac'
    copy.write_bytes(path.read_bytes())
    with pytest.raises(TagError, match='old way'):                  # Library's save: refused, as for odd text
        tags.write_tags(copy, guard, {'title': 'New'})


@pytest.mark.parametrize('frames', [
    [(b'TIT2', b'\3' + LATIN), (b'TPE1', b'\0Band')],                               # says UTF-8, is not
    [(b'TIT2', b'\1\xff\xfeN\0\0\xd8o\0'), (b'TPE1', b'\0Band')],                   # half a letter
    [(b'TIT2', b'\3' + LATIN)]])                                                    # nothing else in the tag
def test_an_mp3_title_that_names_the_wrong_letters(engine, sources, guard, frames, bin_):
    path = odd_mp3(sources / 'tone.mp3', *frames)
    for to in ('flac', 'm4a', 'opus', 'wv'):
        made, notes, _warnings = convert(engine, guard, path, to)
        assert texts.ENCODE_TAGS_LOST.format(names='title') in notes, to
        assert tags.read_tags(made).fields['title'] == '' and SIGN not in shown(made)
    for to in ('aiff', 'wav'):
        made, notes, _warnings = convert(engine, guard, path, to)
        assert frames[0][1] in made.read_bytes() and 'Not kept' not in notes, to
    made, _notes, warnings = convert(engine, guard, path, 'mp3', beside=True)
    assert made == path and frames[0][1] in path.read_bytes() and warnings == ''


def test_a_frame_nobody_knows_and_an_m4a_title_are_named_too(engine, sources, guard):
    path = odd_mp3(sources / 'tone.mp3', (b'TIT2', b'\0Song'), (b'NCON', b'\0\1\2\3'))
    made, notes, _warnings = convert(engine, guard, path, 'flac')
    assert texts.ENCODE_TAGS_LOST.format(names='NCON') in notes
    path = sources / 'tone.m4a'
    audio = mp4.MP4(path)
    audio['\xa9nam'], audio['\xa9ART'] = ['NinoXX'], ['Band']
    audio.save()
    path.write_bytes(path.read_bytes().replace(b'NinoXX', LATIN + b'XX'))
    made, notes, _warnings = convert(engine, guard, path, 'flac')
    assert texts.ENCODE_TAGS_LOST.format(names='title') in notes and SIGN not in shown(made)
    made, notes, _warnings = convert(engine, guard, path, 'm4a')
    assert LATIN in made.read_bytes() and 'Not kept' not in notes


@pytest.mark.parametrize('to', ['mp3', 'flac', 'm4a', 'opus'])
def test_a_japanese_wav_from_an_old_recorder(engine, sources, guard, to):
    path = odd_wav(sources / 'old.wav')
    made, notes, _warnings = convert(engine, guard, path, to)
    assert texts.ENCODE_TAGS_LOST.format(names='title') in notes
    assert tags.read_tags(made).fields['title'] == '' and tags.read_tags(made).fields['artist'] == 'Band'
    assert SIGN not in shown(made)


def test_a_japanese_wav_becomes_an_aiff_with_the_same_bytes(engine, sources, guard):
    made, notes, _warnings = convert(engine, guard, odd_wav(sources / 'old.wav'), 'aiff')
    assert SJIS in made.read_bytes() and 'Not kept' not in notes


@pytest.mark.parametrize('name', [b'INAM', b'ICOP'])
def test_a_japanese_wav_keeps_its_text_in_a_new_wav(engine, sources, guard, bin_, name):
    path = odd_wav(sources / 'old.wav', name=name)
    made, notes, warnings = convert(engine, guard, path, 'wav', beside=True)
    assert made == path and SJIS in path.read_bytes() and SIGN.encode() not in path.read_bytes()
    assert 'Not kept' not in notes + warnings and tags.read_tags(path).fields['artist'] == 'Band'


def test_a_western_wav_still_reads_as_it_is_shown(engine, sources, guard):
    made, notes, _warnings = convert(engine, guard, odd_wav(sources / 'old.wav', LATIN), 'flac')
    assert tags.read_tags(made).fields['title'] == 'Niño' and 'Not kept' not in notes


def test_a_second_tag_that_cannot_be_read_is_named(engine, sources, guard, bin_):
    path = sources / 'tone.mp3'
    tag = apev2.APEv2()
    tag['Title'], tag['Artist'] = 'NinoXX', 'Band'
    tag.save(path)
    path.write_bytes(path.read_bytes().replace(b'NinoXX', LATIN + b'XX'))
    before = path.read_bytes()
    made, _notes, warnings = convert(engine, guard, path, 'mp3', beside=True)
    assert made.name == 'tone (1).mp3' and path.read_bytes() == before and bin_ == []
    assert 'APEv2' in warnings


def test_a_title_that_would_be_lost_leaves_the_original_in_its_place(engine, sources, guard, bin_, monkeypatch, in_language):
    path = odd_vorbis(sources / 'tone.flac')
    before = snapshot(sources)
    real = tagcopy.write
    monkeypatch.setattr(tagcopy, 'write', lambda *a: [*real(*a), 'title'])
    made, _notes, warnings = convert(engine, guard, path, 'flac', beside=True)
    assert made == sources / 'tone (1).flac' and bin_ == []
    assert {k: v for k, v in snapshot(sources).items() if k != made.name} == before
    assert warnings == texts.ENCODE_NOT_REPLACED.format(what=texts.TAG_NAMES['title'], name=made.name)


def test_a_wavpack_title_in_old_letters_is_named(engine, sources, guard):
    """mutagen gives up on the whole tag then: what FFmpeg reads is carried over, without the signs."""
    path = make_tone(sources / 'tone.wv')
    audio = mutagen.File(path)
    audio['Title'], audio['Artist'] = 'NinoXX', 'Band'
    audio.save()
    path.write_bytes(path.read_bytes().replace(b'NinoXX', LATIN + b'XX'))
    for to in ('flac', 'wv', 'mp3'):
        made, notes, _warnings = convert(engine, guard, path, to)
        assert texts.ENCODE_TAGS_LOST.format(names='title') in notes and tags.read_tags(made).fields['artist'] == 'Band'
        assert SIGN not in shown(made)
