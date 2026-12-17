"""Decoding a song with ffmpeg for the Player: the command line, real decoding, stopping, errors."""
from __future__ import annotations

import shutil
import time

import numpy as np
import pytest

from conftest import make_tone
from core import proc
from core.errors import MediaError, ToolMissing
from tools.player import stream


class RecordingToken(proc.CancelToken):
    """A CancelToken that remembers every program attached to it."""

    def __init__(self):
        super().__init__()
        self.seen = []

    def attach(self, process):
        self.seen.append(process)
        super().attach(process)


def drain(decoder, timeout=20):
    parts, deadline = [], time.monotonic() + timeout
    while not decoder.finished and time.monotonic() < deadline:
        data = decoder.read(1 << 16)
        if data:
            parts.append(data)
        else:
            time.sleep(0.002)
    return b''.join(parts)


def test_command_from_the_start():
    args = stream.ffmpeg_command('ffmpeg', 'song.m4a', 48000)
    assert args == ['ffmpeg', '-hide_banner', '-nostdin', '-loglevel', 'error', '-i', 'song.m4a',
                    '-map', '0:a:0', '-vn', '-f', 'f32le', '-ac', '2', '-ar', '48000', '-']
    assert '-ss' not in args


def test_command_for_a_seek_puts_the_position_before_the_input():
    args = stream.ffmpeg_command('ffmpeg', 'song.m4a', 44100, start=83.25)
    assert args[args.index('-ss') + 1] == '83.250'
    assert args.index('-ss') < args.index('-i')
    assert args[-3:] == ['-ar', '44100', '-']


def test_decodes_a_song_to_float_stereo_at_the_wanted_rate(tmp_path):
    path = make_tone(tmp_path / 'tone.flac', seconds=1.0, rate=22050, channels=1)
    decoder = stream.Decoder(path, 44100).start()
    data = drain(decoder)
    assert decoder.finished and decoder.error is None
    assert len(data) % stream.FRAME_BYTES == 0
    frames = np.frombuffer(data, '<f4').reshape(-1, 2)
    assert len(frames) / 44100 == pytest.approx(1.0, abs=0.005)
    assert np.array_equal(frames[:, 0], frames[:, 1])
    assert 0.05 < np.abs(frames).max() <= 1.0


def test_decoding_from_a_position(tmp_path):
    path = make_tone(tmp_path / 'tone.wav', seconds=2.0)
    decoder = stream.Decoder(path, 44100, start=1.5).start()
    assert len(drain(decoder)) / stream.FRAME_BYTES / 44100 == pytest.approx(0.5, abs=0.01)


def test_reads_are_whole_frames_and_never_wait(tmp_path):
    path = make_tone(tmp_path / 'tone.wav', seconds=1.0)
    decoder = stream.Decoder(path, 44100)
    assert decoder.read(4096) == b''                   # nothing decoded yet: returns at once
    decoder.start()
    while decoder.available() < 100:
        time.sleep(0.002)
    assert len(decoder.read(13)) == 8                  # 13 bytes asked: one whole frame given
    decoder.stop()


def test_stop_kills_ffmpeg(tmp_path):
    path = make_tone(tmp_path / 'long.wav', seconds=60.0)
    token = RecordingToken()
    decoder = stream.Decoder(path, 44100, token=token, buffer_seconds=0.1).start()
    deadline = time.monotonic() + 10
    while decoder.available() < 0.1 * 44100 * 8 and time.monotonic() < deadline:
        time.sleep(0.005)                              # the buffer fills up; ffmpeg is now waiting
    [process] = token.seen
    assert process.poll() is None
    decoder.stop()
    assert process.poll() is not None                  # ffmpeg is gone
    assert decoder.finished and decoder.available() == 0 and decoder.error is None
    assert not decoder._thread.is_alive()


def test_a_file_that_cannot_be_decoded_gives_a_plain_error(tmp_path):
    path = tmp_path / 'broken.mp3'
    path.write_bytes(b'not music at all' * 100)
    decoder = stream.Decoder(path, 44100).start()
    drain(decoder)
    assert isinstance(decoder.error, MediaError)
    assert '“broken.mp3” could not be played' in str(decoder.error)


def test_a_missing_ffmpeg_is_reported(tmp_path):
    decoder = stream.Decoder(tmp_path / 'song.mp3', 44100, ffmpeg=str(tmp_path / 'no-ffmpeg')).start()
    drain(decoder)
    assert isinstance(decoder.error, ToolMissing)


def test_buffer_is_bounded(tmp_path):
    path = make_tone(tmp_path / 'long.wav', seconds=30.0)
    decoder = stream.Decoder(path, 44100, buffer_seconds=0.2).start()
    time.sleep(0.5)
    assert decoder.available() <= 0.2 * 44100 * 8 + 65536       # at most one chunk over the limit
    decoder.stop()


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='needs ffmpeg')
def test_decoder_uses_the_ffmpeg_from_settings(tmp_path, isolated_settings):
    path = make_tone(tmp_path / 'tone.wav', seconds=0.5)
    isolated_settings.set('tool_paths', {'ffmpeg': str(tmp_path / 'missing-ffmpeg')})
    decoder = stream.Decoder(path, 44100).start()
    drain(decoder)
    assert isinstance(decoder.error, ToolMissing) and 'Settings' in str(decoder.error)


# ----- phase 6: plain messages for songs that cannot be played -----

@pytest.mark.parametrize('lines, expected', [
    (['[in#0] Error opening input: No such file or directory'], '“a.mp3” could not be found (moved or deleted).'),
    (['Error opening input: Permission denied'], '“a.mp3” could not be opened: the app is not allowed to read it.'),
    (['Error opening input: Invalid data found when processing input'],
     '“a.mp3” could not be played: it is damaged or is not a sound file.'),
    (["Stream map '' matches no streams."], '“a.mp3” could not be played: it has no sound in it.'),
    (['Error while decoding: Input/output error'],
     '“a.mp3” stopped: the file could not be read any more (was its drive disconnected?).'),
    (['something new', 'and odd'], '“a.mp3” could not be played. ffmpeg said: something new\nand odd'),
    ([], '“a.mp3” could not be played.'),
])
def test_ffmpeg_errors_become_plain_messages(lines, expected):
    error = stream.explain('a.mp3', lines)
    assert isinstance(error, MediaError) and str(error) == expected


def test_a_missing_song_is_said_plainly(tmp_path):
    decoder = stream.Decoder(tmp_path / 'gone.mp3', 44100).start()
    drain(decoder)
    assert str(decoder.error) == '“gone.mp3” could not be found (moved or deleted).'
    assert 'No such file' in decoder.details                           # ffmpeg's own words, for the log


def test_an_empty_file_is_said_plainly(tmp_path):
    path = tmp_path / 'empty.mp3'
    path.write_bytes(b'')
    decoder = stream.Decoder(path, 44100).start()
    drain(decoder)
    assert str(decoder.error) == '“empty.mp3” could not be played: it is damaged or is not a sound file.'


def test_a_video_without_sound_is_said_plainly(tmp_path):
    from conftest import ffmpeg
    path = tmp_path / 'silent film.mp4'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=red:s=32x32:d=1', path)
    decoder = stream.Decoder(path, 44100).start()
    drain(decoder)
    assert str(decoder.error) == '“silent film.mp4” could not be played: it has no sound in it.'


def test_a_seek_far_into_a_three_hour_mix_uses_a_fast_seek():
    assert stream.ffmpeg_command('ffmpeg', 'mix.mp3', 44100, 3 * 3600 - 10)[5:7] == ['-ss', '10790.000']


def test_stop_in_background_kills_ffmpeg_on_a_helper_thread(tmp_path):
    """V8.6.1: the sound thread hands the slow process-tree kill (~240 ms on Windows) to a helper thread; the tree kill
    stays because ffmpeg can be a launcher that starts the real one (GitHub's Windows test computer has such a shim)."""
    path = make_tone(tmp_path / 'long.wav', seconds=60.0)
    token = RecordingToken()
    decoder = stream.Decoder(path, 44100, token=token, buffer_seconds=0.1).start()
    deadline = time.monotonic() + 10
    while decoder.available() < 0.1 * 44100 * 8 and time.monotonic() < deadline:
        time.sleep(0.005)
    [process] = token.seen
    started = time.perf_counter()
    helper = decoder.stop_in_background()
    assert time.perf_counter() - started < 0.1 and helper.name == 'player-decoder-stop'
    helper.join(15)
    assert not helper.is_alive() and process.poll() is not None and not decoder._thread.is_alive()
    assert decoder.finished and decoder.available() == 0
