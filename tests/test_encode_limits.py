"""What Convert says about the drive, very large files, chapters and files it cannot read (v.8.10.0)."""
import subprocess

import pytest
from mutagen import flac

from conftest import ffmpeg
from core import encode, media, texts
from core.encode import PRESETS, EncodeSettings, Engine
from core.errors import ConversionError, FileProblem, MediaError, ProcessFailed


@pytest.fixture(scope='module')
def engine():
    return Engine().discover()


def convert(engine, guard, source, preset):
    notes = []
    encoder, muxer, extension = PRESETS[preset]
    return engine.convert(source, guard, 'Converted', EncodeSettings(encoder, muxer, extension), notice=notes.append), notes


@pytest.mark.parametrize('said, name', [
    ('Error writing trailer of converted.mp3: No space left on device', 'The drive is full, so “covered.mp3”'),
    ('Error opening output file converted.mp3.\nError opening output files: Permission denied', '“covered.mp3”'),
    ('[in#0] Error opening input: Permission denied', '“covered.flac”')])
def test_a_full_drive_is_said_so_and_not_tried_twice(engine, sources, guard, monkeypatch, said, name):
    ffmpeg('-i', sources / 'tone.wav', '-i', sources / 'red.jpg', '-map', '0:a', '-map', '1:v', '-c:v', 'copy',
           '-disposition:v:0', 'attached_pic', sources / 'covered.flac')
    runs = []

    def fail(args, **kwargs):
        runs.append(args)
        raise ProcessFailed('FFmpeg failed (exit code 1). ' + said)

    monkeypatch.setattr(encode, 'run_ffmpeg', fail)
    with pytest.raises(FileProblem, match=name):
        convert(engine, guard, sources / 'covered.flac', 'MP3')
    assert len(runs) == 1


def test_files_over_4_gb(engine, sources, guard, monkeypatch):
    assert encode.pcm_bytes('pcm_s24le', 96000, 2, 7200) == 96000 * 2 * 3 * 7200
    assert encode.pcm_bytes('pcm_f32le', 48000, 1, 10) == 48000 * 4 * 10 and encode.pcm_bytes('flac', 48000, 2, 10) == 0
    runs = []
    real = encode.run_ffmpeg
    monkeypatch.setattr(encode, 'run_ffmpeg', lambda args, **kw: (runs.append(args), real(args, **kw)))
    _out, notes = convert(engine, guard, sources / 'tone.flac', 'WAV / PCM')
    assert '-rf64' not in runs[0] and notes == []           # an ordinary WAV stays exactly that
    monkeypatch.setattr(encode, 'BIGGEST_IFF', 1000)
    out, notes = convert(engine, guard, sources / 'tone.flac', 'WAV / PCM')
    assert runs[1][runs[1].index('-rf64') + 1] == 'auto' and notes == [texts.ENCODE_RF64]
    assert media.first_audio(media.probe(out))['codec_name'] == 'pcm_s16le'
    with pytest.raises(ConversionError, match='cannot be larger than 4 GB'):
        convert(engine, guard, sources / 'tone.flac', 'AIFF / PCM')
    assert len(runs) == 2                                   # said before the work, not after it


@pytest.fixture
def chaptered(sources, tmp_path):
    listed = tmp_path / 'chapters.txt'
    listed.write_bytes(b';FFMETADATA1\ntitle=Book\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=400\ntitle=One\n'
                       b'[CHAPTER]\nTIMEBASE=1/1000\nSTART=400\nEND=900\ntitle=Two\n')
    for name in ('book.mp3', 'book.opus'):
        ffmpeg('-i', sources / 'tone.wav', '-i', listed, '-map', '0:a', '-map_metadata', '1', '-map_chapters', '1',
               tmp_path / name)
    return tmp_path


@pytest.mark.parametrize('preset', list(PRESETS))
def test_chapters_are_kept_or_the_row_says_not(engine, chaptered, guard, preset):
    if PRESETS[preset][0] not in engine.encoders:
        pytest.skip('this FFmpeg cannot make it (Homebrew has no libvorbis)')
    for source in ('book.mp3', 'book.opus'):
        out, notes = convert(engine, guard, chaptered / source, preset)
        kept = len(media.probe(out, chapters=True).get('chapters', [])) == 2
        by_tag = preset == 'WAV / PCM' and source == 'book.mp3'         # in its ID3 tag, which ffprobe does not look for
        assert (texts.ENCODE_NO_CHAPTERS in notes) == (not kept and not by_tag), source


def decoded(path, sample):
    return subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a', '-c:a', sample, '-f', 'md5', '-'],
                          capture_output=True, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout


@pytest.mark.parametrize('preset, sample', [('FLAC', 'pcm_s24le'), ('WavPack', 'pcm_f32le')])
def test_an_mp3s_short_first_piece_does_not_set_the_block_size(engine, sources, guard, preset, sample):
    """FFmpeg from 2026 on: WavPack failed with "invalid block size: 47", FLAC came out in tiny blocks."""
    out, _notes = convert(engine, guard, sources / 'tone.mp3', preset)
    rate = int(media.first_audio(media.probe(out))['sample_rate'])
    if preset == 'FLAC':
        assert flac.FLAC(out).info.max_blocksize == encode.block_size('flac', rate, 2) > 4000
    assert decoded(out, sample) == decoded(sources / 'tone.mp3', sample)        # every sample, none added


def test_block_sizes_are_the_ones_ffmpeg_always_chose():
    assert [encode.block_size('flac', r, 2) for r in (8000, 44100, 48000, 96000, 192000)] == [576, 4608, 4608, 8192, 16384]
    assert [encode.block_size('wavpack', r, 2) for r in (8000, 44100, 192000)] == [32000, 22050, 48000]
    assert encode.block_size('wavpack', 44100, 1) == 44100 and encode.block_size('alac', 44100, 2) == 0
    assert encode.block_size('flac', None, 2) == 0


def test_empty_and_junk_files_are_explained_without_ffprobes_own_words(tmp_path):
    empty, junk = tmp_path / 'empty.mp3', tmp_path / 'junk.wav'
    empty.write_bytes(b'')
    junk.write_bytes(b'this is only text ' * 50)
    with pytest.raises(MediaError, match='empty.mp3 is empty'):
        media.probe_source(empty)
    with pytest.raises(MediaError) as error:
        media.probe_source(junk)
    assert str(error.value) == texts.MEDIA_NOT_MEDIA.format(name='junk.wav')


def test_more_file_types_are_found_in_folders():
    assert {'.dsf', '.dff', '.aifc', '.mp2', '.m4v', '.wmv'} <= media.MEDIA_EXTENSIONS
    assert not media.AUDIO_EXTENSIONS & {'.m4v', '.wmv'}
    assert encode.is_lossless('dsd_lsbf_planar') and encode.is_lossless('wavpack') and not encode.is_lossless('mp3')
