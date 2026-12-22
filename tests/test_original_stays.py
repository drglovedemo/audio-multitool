"""Convert next to originals (v.8.10.0): a new file that holds less than its original (a video's picture, a second audio
track, a sampler's loop points, part of the sound) never takes the original's place. A stand-in Recycle Bin is used."""
import os
import struct
from pathlib import Path

import pytest
from mutagen import flac, id3

from conftest import ffmpeg, make_tone
from core import media, safety, tags, texts
from core.encode import EncodeSettings, Engine

FLAC, MP3 = EncodeSettings('flac', 'flac', 'flac'), EncodeSettings('libmp3lame', 'mp3', 'mp3', bitrate=192)
MP4, M4A = EncodeSettings('aac', 'mp4', 'mp4'), EncodeSettings('aac', 'ipod', 'm4a', bitrate=192)
WAV, AIFF = EncodeSettings('pcm_s16le', 'wav', 'wav'), EncodeSettings('pcm_s16be', 'aiff', 'aiff')
LOOPS = (b'smpl', struct.pack('<9I', 0, 0, 0, 60, 0, 0, 0, 1, 0) + struct.pack('<6I', 0, 0, 0, 99, 0, 0))
TONES = ('-f', 'lavfi', '-i', 'sine=d=1', '-f', 'lavfi', '-i', 'sine=frequency=880:d=1')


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


def beside(engine, guard, path, settings):
    warnings = []
    made = engine.convert(path, guard, 'Converted', settings, beside=True, notice=lambda text: None, warning=warnings.append)
    return made, warnings


def stays(engine, guard, bin_, path, settings, *missing):
    """The original is as it was, the new file beside it, and the one warning names what is ``missing``."""
    before = path.read_bytes()
    made, warnings = beside(engine, guard, path, settings)
    assert path.read_bytes() == before and bin_ == [] and made == path.with_stem(path.stem + ' (1)')
    assert warnings == [texts.ENCODE_NOT_REPLACED.format(
        what=', '.join(texts.TAG_NAMES.get(name, name) for name in missing), name=made.name)]
    return made


def replaced(engine, guard, bin_, path, settings):
    before = path.read_bytes()
    made, warnings = beside(engine, guard, path, settings)
    assert made == path and warnings == [] and [one.read_bytes() for one in bin_] == [before]


def with_chunks(path, *chunks) -> Path:
    """Put these (id, contents) at the end of a WAV or AIFF file."""
    data = path.read_bytes()
    order = '<I' if data[:4] == b'RIFF' else '>I'
    for name, body in chunks:
        data += name + struct.pack(order, len(body)) + body + b'\0' * (len(body) & 1)
    path.write_bytes(data[:4] + struct.pack(order, len(data) - 8) + data[8:])
    return path


def test_a_music_video_is_not_replaced_by_its_sound(engine, tmp_path, guard, bin_, in_language):
    clip = tmp_path / 'clip.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'testsrc=d=1', *TONES[:4], '-c:v', 'mpeg4', '-c:a', 'aac', clip)
    made = stays(engine, guard, bin_, clip, MP4, 'video')
    assert [s['codec_type'] for s in media.probe(made)['streams']] == ['audio']


def test_a_second_audio_track_and_subtitles_count_too(engine, tmp_path, guard, bin_):
    two = tmp_path / 'two.m4a'
    ffmpeg(*TONES, '-map', '0', '-map', '1', '-c:a', 'aac', two)
    stays(engine, guard, bin_, two, M4A, 'other audio tracks')
    words = tmp_path / 'words.srt'
    words.write_bytes(b'1\n00:00:00,000 --> 00:00:01,000\nla la\n')
    song = tmp_path / 'song.mp4'
    ffmpeg(*TONES[:4], '-i', words, '-map', '0', '-map', '1', '-c:a', 'aac', '-c:s', 'mov_text', song)
    stays(engine, guard, bin_, song, MP4, 'subtitles')


def test_a_cover_is_no_video(engine, sources, guard, bin_):
    path = sources / 'tone.m4a'
    copy = guard.folder('Tagged') / 'tone.m4a'
    copy.write_bytes(path.read_bytes())
    tags.write_tags(copy, guard, {'title': 'x'}, cover=(sources / 'red.jpg').read_bytes())
    path.write_bytes(copy.read_bytes())
    replaced(engine, guard, bin_, path, M4A)
    assert tags.read_tags(path).cover_count == 1


@pytest.mark.parametrize('chunk, name', [
    (LOOPS, 'loop points'), ((b'acid', b'\2' * 24), 'loop points'), ((b'inst', b'\1' * 7), 'loop points'),
    ((b'iXML', b'<BWFXML><NOTE>take 3</NOTE></BWFXML>'), 'recording notes'), ((b'bext', b'take 3' + b'\0' * 596), 'recording notes'),
    ((b'LIST', b'adtllabl' + struct.pack('<II', 8, 1) + b'Mk1\0'), 'cue points'),
    ((b'ResU', b'logic'), 'data of other programs'), ((b'LIST', b'exifever\4\0\0\x000220'), 'data of other programs')])
def test_a_wav_with_more_than_sound_and_tags(engine, sources, guard, bin_, chunk, name):
    stays(engine, guard, bin_, with_chunks(sources / 'tone.wav', chunk), WAV, name)


def test_an_aiff_with_loops_and_a_plain_one(engine, sources, guard, bin_):
    path = with_chunks(sources / 'tone.aiff', (b'MARK', struct.pack('>HHI', 1, 1, 100) + b'\3Mk1'), (b'INST', b'\1' * 20))
    stays(engine, guard, bin_, path, AIFF, 'cue points', 'loop points')


def test_padding_and_text_chunks_do_not_count(engine, sources, guard, bin_):
    path = with_chunks(sources / 'tone.wav', (b'JUNK', b'\0' * 40), (b'LIST', b'INFOICOP\5\0\0\x002020\0\0'), (b'PAD ', b'\0' * 7))
    replaced(engine, guard, bin_, path, WAV)
    assert tags.read_tags(path).fields['title'] == 'Fixture Title'


def test_loop_points_are_a_note_in_a_new_file(engine, sources, guard):
    path = with_chunks(sources / 'tone.wav', LOOPS, (b'ResU', b'logic'), (b'bext', b'\0' * 602))
    for settings in (MP3, WAV, FLAC):
        notes, warnings = [], []
        engine.convert(path, guard, 'Converted', settings, notice=notes.append, warning=warnings.append)
        assert texts.ENCODE_TAGS_LOST.format(names='loop points') in notes and warnings == []


def test_what_other_programs_keep_in_a_flac_or_mp3(engine, sources, guard, bin_):
    path = sources / 'tone.flac'
    audio = flac.FLAC(path)
    block = flac.MetadataBlock(b'riffsomething')
    block.code = 2
    audio.metadata_blocks.append(block)
    audio.save()
    stays(engine, guard, bin_, path, FLAC, 'data of other programs')
    song = sources / 'tone.mp3'
    id3.delete(song)
    words = b'LYRICSBEGINLYR00005la la'
    song.write_bytes(song.read_bytes() + words + b'%06dLYRICS200' % len(words))
    before = song.read_bytes()
    made, [warning] = beside(engine, guard, song, MP3)              # FFmpeg stumbles over them too
    assert song.read_bytes() == before and bin_ == [] and made != song and 'lack: lyrics' in warning


@pytest.mark.parametrize('fmt, settings', [('flac', FLAC), ('mp3', MP3), ('m4a', M4A), ('wav', WAV), ('aiff', AIFF),
                                           ('ogg', EncodeSettings('libopus', 'ogg', 'ogg')), ('opus', EncodeSettings('libopus', 'opus', 'opus')),
                                           ('wma', EncodeSettings('wmav2', 'asf', 'wma', bitrate=192))])
def test_an_ordinary_song_is_still_replaced(engine, sources, guard, bin_, fmt, settings):
    replaced(engine, guard, bin_, sources / f'tone.{fmt}', settings)


# ---------- a damaged original ----------

def noise(path, *args, seconds=8) -> Path:
    ffmpeg('-f', 'lavfi', '-i', f'anoisesrc=d={seconds}:a=0.3:seed=7', *args, path)
    return path


def spoiled(path, count=400) -> Path:
    data = bytearray(path.read_bytes())
    middle = len(data) // 2
    data[middle:middle + count] = b'\0' * count
    path.write_bytes(data)
    return path


@pytest.mark.parametrize('name, args, settings', [
    ('song.flac', (), FLAC), ('song.mp3', ('-c:a', 'libmp3lame'), MP3), ('song.m4a', ('-c:a', 'aac'), M4A),
    ('song.ogg', ('-c:a', 'libvorbis'), EncodeSettings('libvorbis', 'ogg', 'ogg'))])
def test_a_song_damaged_in_the_middle_stays(engine, tmp_path, guard, bin_, in_language, name, args, settings):
    """Often only a moment of the sound is gone, too short for the length check: FFmpeg's words say so."""
    if name == 'song.ogg' and 'libvorbis' not in engine.encoders:
        pytest.skip('this FFmpeg cannot make it (Homebrew has no libvorbis)')
    path = spoiled(noise(tmp_path / name, *args))
    before = path.read_bytes()
    made, [warning] = beside(engine, guard, path, settings)
    assert path.read_bytes() == before and bin_ == [] and made == path.with_stem('song (1)')
    why = texts.ENCODE_LESS_SECONDS.format(seconds=1) if name == 'song.ogg' else texts.ENCODE_LESS_SOUND
    assert why.split(' s ')[-1] in warning and warning.endswith(f'{made.name}.')


def test_a_song_that_would_get_shorter_stays(engine, tmp_path, guard, bin_, in_language):
    path = noise(tmp_path / 'song.flac')
    path.write_bytes(path.read_bytes()[:path.stat().st_size * 6 // 10])
    before = path.read_bytes()
    made, [warning] = beside(engine, guard, path, FLAC)
    assert path.read_bytes() == before and bin_ == [] and made == path.with_stem('song (1)')
    assert f' {media.stated_length(path) - media.stated_length(made):.1f} s ' in warning and made.name in warning


def test_a_healthy_flac_with_an_old_tag_behind_it_is_replaced(engine, tmp_path, guard, bin_):
    """FFmpeg takes the 128 bytes of an ID3v1 tag for a broken frame, but every sample is there."""
    path = noise(tmp_path / 'song.flac')
    path.write_bytes(path.read_bytes() + b'TAG' + b'\0' * 125)
    replaced(engine, guard, bin_, path, FLAC)


def test_a_healthy_wav_written_as_a_stream_is_replaced(engine, tmp_path, guard, bin_):
    path = noise(tmp_path / 'song.wav')
    data = bytearray(path.read_bytes())
    at = data.index(b'data')
    data[4:8] = data[at + 4:at + 8] = b'\xff' * 4
    path.write_bytes(data)
    replaced(engine, guard, bin_, path, WAV)


# ---------- the third review (v.8.10.0) ----------

def test_a_studios_empty_chunks_do_not_count(engine, sources, guard, bin_):
    """Many programs write these into every WAV: no loops, no cue points, no notes, and padding without a name."""
    empty = struct.pack('<9I', 0, 0, 22675, 60, 0, 0, 0, 0, 0)
    path = with_chunks(sources / 'tone.wav', (b'smpl', empty), (b'cue ', b'\0' * 4), (b'bext', b'\0' * 346 + b'\1\0' + b'\0' * 254),
                       (b'\0\0\0\0', b'\0' * 10))
    replaced(engine, guard, bin_, path, WAV)


def test_a_root_note_without_loops_counts(engine, sources, guard, bin_):
    path = with_chunks(sources / 'tone.wav', (b'smpl', struct.pack('<9I', 0, 0, 22675, 48, 0, 0, 0, 0, 0)))
    stays(engine, guard, bin_, path, WAV, 'loop points')


def test_a_wav_for_more_than_4_gb_with_a_recorders_notes(engine, sources, guard, bin_):
    """RF64: the sound's length is in the chunk 'ds64'; the notes stand behind the sound."""
    data = with_chunks(sources / 'tone.wav', LOOPS, (b'iXML', b'<BWFXML>take 3</BWFXML>')).read_bytes()
    at = data.index(b'data')
    sound = struct.unpack_from('<I', data, at + 4)[0]
    path = sources / 'large.wav'
    path.write_bytes(b'RF64' + b'\xff' * 4 + b'WAVEds64' + struct.pack('<IQQQI', 28, len(data) + 28, sound, sound // 2, 0)
                     + data[12:at + 4] + b'\xff' * 4 + data[at + 8:])
    stays(engine, guard, bin_, path, WAV, 'loop points', 'recording notes')


def silent_wav(path, size) -> Path:
    path.write_bytes(b'RIFF' + b'\0' * 4 + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 2, 44100, 176400, 4, 16)
                     + b'data' + b'\0' * (4 + size))
    return path


def test_the_silence_of_a_recording_cut_off_is_no_list_of_chunks(tmp_path, monkeypatch):
    from core import soundbytes
    made = []
    real = soundbytes.Chunk
    monkeypatch.setattr(soundbytes, 'Chunk', lambda *args: made.append(args) or real(*args))
    assert soundbytes.extra_chunks(silent_wav(tmp_path / 'cut.wav', 4_000_000)) == [] and len(made) < 10


def test_what_only_the_second_tag_of_an_mp3_says(engine, sources, guard, bin_):
    from mutagen import apev2
    song, plain = sources / 'tone.mp3', (sources / 'tone.mp3').read_bytes()
    title = tags.read_tags(song).fields['title']

    def with_ape(**entries):
        song.write_bytes(plain)
        ape = apev2.APEv2()
        for name, value in entries.items():
            ape[name if name.isupper() else name.replace('_', ' ')] = value
        ape.save(song)
        del bin_[:]

    for same in ({'Title': title}, {'Title': title.lower(), 'MP3GAIN_UNDO': '+003,+003,N'}):    # nothing is lost
        with_ape(**same)
        replaced(engine, guard, bin_, song, MP3)
    for entries, name in (({'Title': 'Another title'}, 'second tag'),
                          ({'Notes_of_mine': apev2.APEValue(b'\1\2\3', apev2.BINARY)}, 'Notes of mine'),
                          ({'Related': apev2.APEValue('https://example.com', apev2.EXTERNAL)}, 'Related')):
        with_ape(**entries)
        made = stays(engine, guard, bin_, song, MP3, name)
        made.unlink()


@pytest.mark.parametrize('behind', [False, True])
def test_a_flac_whose_id3_tag_says_more_or_the_same(engine, tmp_path, guard, bin_, behind):
    path = noise(tmp_path / 'song.flac')
    audio = flac.FLAC(path)
    audio['title'] = 'A song with a name of more than thirty letters'
    audio.save()
    plain = path.read_bytes()

    def tagged(title, composer=''):
        if behind:
            return plain + b'TAG' + title.encode()[:30].ljust(30, b'\0') + composer.encode()[:30].ljust(30, b'\0') + b'\0' * 65
        id3_file = tmp_path / 'only.id3'
        frames = id3.ID3()
        frames.add(id3.TIT2(encoding=3, text=title))
        if composer:
            frames.add(id3.TCOM(encoding=3, text=composer))
        frames.save(id3_file, v1=0)
        return id3_file.read_bytes() + plain

    path.write_bytes(tagged('A song with a name of more than thirty letters', 'Someone Else'))
    made = stays(engine, guard, bin_, path, FLAC, 'second tag')
    made.unlink()
    path.write_bytes(tagged('A song with a name of more than thirty letters'))
    replaced(engine, guard, bin_, path, FLAC)


@pytest.mark.parametrize('kind', ['Leaflet', 'Artist', 'Media'])
def test_a_new_cover_leaves_a_wavpacks_other_pictures(sources, tmp_path, guard, kind):
    from mutagen import apev2, wavpack
    from core.tags import FrontCover
    path = tmp_path / 'song.wv'
    ffmpeg('-i', str(sources / 'tone.wav'), '-c:a', 'wavpack', str(path))
    audio = wavpack.WavPack(path)
    if audio.tags is None:
        audio.add_tags()
    picture = apev2.APEValue(b'x.jpg\0' + (sources / 'red.jpg').read_bytes()[:-2], apev2.BINARY)
    audio.tags[f'Cover Art ({kind})'] = picture
    audio.save()
    copy = guard.folder('Tagged') / 'song.wv'
    copy.write_bytes(path.read_bytes())
    assert not tags.has_front_cover(copy)
    tags.write_tags(copy, guard, {}, cover=FrontCover((sources / 'red.jpg').read_bytes()))
    kept = wavpack.WavPack(copy).tags
    assert kept[f'Cover Art ({kind})'].value == picture.value and kept[tags.APE_COVER].value.endswith((sources / 'red.jpg').read_bytes())
    assert tags.read_cover(copy)[0] == (sources / 'red.jpg').read_bytes()                  # the new one is shown
