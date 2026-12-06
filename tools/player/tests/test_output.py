"""The sound engine with a fake sound card: position maths, pause, seek, end of song, following the
system's output, format fallback, and plain errors."""
from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from conftest import make_tone
from tools.player import output, stream
from tools.player.output import Feeder

STEP = 0.005


def make(fakes, **backend_options):
    clock = fakes.Clock()
    backend = fakes.FakeBackend(clock, **backend_options)
    events, notes = [], []
    feeder = Feeder(backend, lambda kind, value: events.append((kind, value)), decoder=fakes.FakeDecoder,
                    clock=clock, log=notes.append)
    return feeder, backend, clock, events, notes


def run(feeder, clock, seconds, wait_for_decoder=False):
    """Tick the feeder while the fake time moves on by ``seconds``."""
    end = clock.t + seconds
    while clock.t < end - 1e-9:
        feeder.tick()
        decoder = feeder._decoder
        if wait_for_decoder and decoder and not decoder.finished and feeder.backend.sink.free() > 0:
            time.sleep(0.001)          # a real ffmpeg is still decoding: let it catch up
            continue
        clock.t += STEP
    feeder.tick()


def kinds(events, kind):
    return [value for k, value in events if k == kind]


def test_plays_to_the_end_with_the_right_position_and_length(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    assert len(backend.sink.played) == 44100 * 8                     # every frame, once
    assert bytes(backend.sink.played) == fakes.tone(1.0, 44100)
    assert feeder.position == pytest.approx(1.0, abs=1e-6)
    assert kinds(events, 'state') == ['connecting', 'playing', 'stopped']
    assert kinds(events, 'ended') == ['song.mp3']
    assert kinds(events, 'position')[-1] == pytest.approx(1.0)
    assert kinds(events, 'device') == ['Speakers']


def test_position_counts_only_sound_already_heard(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    feeder.tick()
    assert backend.sink.buffered() == backend.sink.size                 # 40 ms written, none heard yet
    assert backend.sink.size == 44100 * 8 * output.BUFFER_MS // 1000
    assert feeder.position == 0.0
    run(feeder, clock, 0.25)
    assert feeder.position == pytest.approx(0.25, abs=0.006)


def test_position_events_are_about_ten_a_second(fakes):
    feeder, _, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    assert 5 <= len(kinds(events, 'position')) <= 7


def test_pause_holds_the_position_and_resume_carries_on(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.3)
    feeder.post('pause')
    run(feeder, clock, 0.5)
    paused_at = feeder.position
    assert paused_at == pytest.approx(0.3, abs=0.006)
    assert backend.sink.suspended
    feeder.post('resume')
    run(feeder, clock, 0.2)
    assert feeder.position == pytest.approx(paused_at + 0.2, abs=0.006)
    assert kinds(events, 'state') == ['connecting', 'playing', 'paused', 'playing']


def test_seek_restarts_the_decoder_at_the_new_position(fakes):
    FakeDecoder = fakes.FakeDecoder
    FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('seek', 7.0)
    feeder.tick()
    assert [d.start_at for d in FakeDecoder.made] == [0.0, 7.0]
    assert FakeDecoder.made[0].stopped                                  # old ffmpeg stopped
    assert feeder.position == 7.0                                       # old buffered sound not counted
    run(feeder, clock, 0.5)
    assert feeder.position == pytest.approx(7.5, abs=output.BUFFER_MS / 1000 + 0.006)
    run(feeder, clock, 3.0)
    assert kinds(events, 'ended') == ['song.mp3']
    assert feeder.position == pytest.approx(10.0, abs=1e-6)
    assert len(backend.opened) == 1                                     # a seek keeps the sink


def test_seek_while_paused_stays_paused(fakes):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    feeder.post('pause')
    feeder.post('seek', 3.0)
    run(feeder, clock, 0.3)
    assert feeder.state == output.PAUSED
    assert feeder.position == 3.0
    feeder.post('resume')
    run(feeder, clock, 0.2)
    assert feeder.position > 3.1


def test_stop_stops_the_decoder_and_frees_the_output(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    feeder.post('stop')
    feeder.tick()
    assert fakes.FakeDecoder.made[0].stopped
    assert backend.sink.closed
    assert feeder.state == output.STOPPED
    assert kinds(events, 'ended') == []


def test_close_signals_when_done(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    feeder.tick()
    done = threading.Event()
    feeder.post('close', done)
    feeder.tick()
    assert done.is_set() and feeder.closed and backend.sink.closed


def test_the_next_song_reuses_the_open_output(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'one.mp3')
    run(feeder, clock, 1.2)
    feeder.post('play', 'two.mp3')
    run(feeder, clock, 1.2)
    assert kinds(events, 'ended') == ['one.mp3', 'two.mp3']
    assert len(backend.opened) == 1
    assert len(backend.sink.played) == 2 * 44100 * 8


def test_volume_reaches_the_output_and_new_outputs(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('volume', 0.3)
    feeder.post('play', 'song.mp3')
    feeder.tick()
    assert backend.sink.volume == 0.3
    feeder.post('volume', 2.0)
    feeder.tick()
    assert backend.sink.volume == 1.0


def test_follows_the_system_to_a_new_default_output(fakes):
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, notes = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 2.0)
    first = backend.sink
    backend.default = fakes.AIRPODS
    feeder.post('devices_changed')
    feeder.tick()
    assert first.closed
    device, fmt, _ = backend.opened[-1]
    assert device is fakes.AIRPODS and fmt.rate == 48000                  # the new device's own rate
    newest = fakes.FakeDecoder.made[-1]
    assert newest.rate == 48000 and newest.start_at == pytest.approx(2.0, abs=0.006)
    assert feeder.state == output.PLAYING
    assert kinds(events, 'device') == ['Speakers', 'AirPods']
    assert any('AirPods' in note for note in notes)
    run(feeder, clock, 0.5)
    assert feeder.position == pytest.approx(2.5, abs=0.012)


def test_a_device_that_only_appears_is_ignored(fakes):
    """macOS reports a reconnecting device in two steps: it appears, then becomes the default."""
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    feeder.post('devices_changed')                     # step 1: the list changed, default the same
    feeder.tick()
    assert len(backend.opened) == 1 and not backend.sink.closed
    backend.default = fakes.AIRPODS                     # step 2: it becomes the default
    feeder.post('devices_changed')
    feeder.tick()
    assert len(backend.opened) == 2


def test_a_device_change_while_paused_stays_paused(fakes):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    feeder.post('pause')
    feeder.tick()
    backend.default = fakes.AIRPODS
    feeder.post('devices_changed')
    feeder.tick()
    assert feeder.state == output.PAUSED and backend.sink.suspended
    assert feeder.position == pytest.approx(1.0, abs=0.006)


def test_a_device_change_when_not_playing_waits_for_the_next_play(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)                             # ended; the output stays open for the next song
    backend.default = fakes.AIRPODS
    feeder.post('devices_changed')
    feeder.tick()
    assert backend.sink.closed and len(backend.opened) == 1
    assert feeder.state == output.STOPPED
    feeder.post('play', 'next.mp3')
    feeder.tick()
    assert backend.opened[-1][0] is fakes.AIRPODS


def test_falls_back_to_16_bit_when_float_is_refused(fakes):
    feeder, backend, clock, events, notes = make(fakes, refuse={output.FLOAT})
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    fmt = backend.opened[0][1]
    assert fmt.sample == output.INT16 and fmt.frame_bytes == 4
    played = np.frombuffer(bytes(backend.sink.played), '<i2')
    assert len(played) == 44100 * 2
    expected = np.frombuffer(fakes.tone(1.0, 44100), '<f4')
    assert np.max(np.abs(played / 32767.0 - expected)) < 1e-4
    assert feeder.position == pytest.approx(1.0, abs=1e-6)
    assert kinds(events, 'ended') == ['song.mp3']
    assert any('refused float' in note for note in notes)


def test_to_int16_clips():
    data = np.array([0.0, 0.5, -0.5, 1.0, -1.0, 1.7, -3.0], '<f4').tobytes()
    assert np.frombuffer(output.to_int16(data), '<i2').tolist() == [0, 16383, -16383, 32767, -32767, 32767, -32767]


def test_no_sound_output_is_a_plain_message(fakes):
    feeder, backend, clock, events, _ = make(fakes, default=None)
    feeder.post('play', 'song.mp3')
    feeder.tick()
    assert kinds(events, 'error') == [output.NO_OUTPUT]
    assert output.NO_OUTPUT.startswith('No sound output found')
    assert feeder.state == output.STOPPED and fakes.FakeDecoder.made == []


def test_an_output_that_refuses_everything_is_a_plain_message(fakes):
    feeder, backend, clock, events, _ = make(fakes, refuse={output.FLOAT, output.INT16})
    feeder.post('play', 'song.mp3')
    feeder.tick()
    [message] = kinds(events, 'error')
    assert '“Speakers” could not be opened' in message
    assert feeder.state == output.STOPPED


def test_a_song_that_cannot_be_decoded_reports_the_error(fakes):
    from core.errors import MediaError
    fakes.FakeDecoder.fail = MediaError('“bad.mp3” could not be played.')
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'bad.mp3')
    run(feeder, clock, 0.1)
    assert kinds(events, 'error') == ['“bad.mp3” could not be played.']
    assert kinds(events, 'ended') == []
    assert feeder.state == output.STOPPED


def test_a_broken_output_stops_with_a_message(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.1)
    backend.sink.fail = 'IOError'
    run(feeder, clock, 0.05)
    [message] = kinds(events, 'error')
    assert 'stopped working' in message
    assert backend.opened[0][2].closed and feeder.state == output.STOPPED


def test_a_dry_output_is_logged_as_a_dropout(fakes):
    fakes.FakeDecoder.seconds = 2.0
    feeder, backend, clock, _, notes = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    clock.t += 0.2                                       # the sound thread froze for 200 ms
    run(feeder, clock, 0.2)
    assert sum('dropout' in note for note in notes) == 1


def test_plays_a_real_decoded_tone_through_the_fake_output(fakes, tmp_path):
    """The whole engine except the sound card: ffmpeg decodes, the Feeder feeds, the fake sink plays."""
    path = make_tone(tmp_path / 'tone.flac', seconds=1.5, rate=48000, channels=1)
    clock = fakes.Clock()
    backend = fakes.FakeBackend(clock)
    events = []
    feeder = Feeder(backend, lambda kind, value: events.append((kind, value)), clock=clock)
    feeder.post('play', path)
    deadline = time.monotonic() + 20
    while not kinds(events, 'ended') and time.monotonic() < deadline:
        run(feeder, clock, 0.1, wait_for_decoder=True)
    assert kinds(events, 'ended') == [path]
    assert len(backend.sink.played) / 8 / 44100 == pytest.approx(1.5, abs=0.01)   # resampled 48k → 44.1k
    assert feeder.position == pytest.approx(1.5, abs=0.01)
    samples = np.frombuffer(bytes(backend.sink.played), '<f4').reshape(-1, 2)
    assert np.array_equal(samples[:, 0], samples[:, 1])                  # mono became two equal channels
    assert 0.05 < np.abs(samples).max() <= 1.0


# --- through the real sound thread ----------------------------------------------------------------

def test_audio_output_plays_on_its_own_thread(qtbot, fakes, tmp_path):
    path = make_tone(tmp_path / 'tone.mp3', seconds=1.0)
    made = []

    def backend_factory(on_change):
        made.append(fakes.FakeBackend(fakes.Clock(speed=5.0), on_change=on_change))   # 5× real time
        return made[-1]

    out = output.AudioOutput(backend_factory=backend_factory)
    states, positions = [], []
    out.state_changed.connect(states.append)
    out.position_changed.connect(positions.append)
    try:
        with qtbot.waitSignal(out.ended, timeout=10000) as ended:
            out.play(path)
        assert ended.args == [path]
        assert states == ['connecting', 'playing', 'stopped']
        assert len(made[0].sink.played) / 8 / 44100 == pytest.approx(1.0, abs=0.03)   # mp3 adds padding
        assert positions[-1] == pytest.approx(1.0, abs=0.03) and out.position == positions[-1]
        assert positions == sorted(positions)
    finally:
        out.close()
    assert not out._thread.isRunning()
    assert made[0].sink.closed


def test_audio_output_follows_a_new_default_and_close_stops_everything(qtbot, fakes, tmp_path):
    path = make_tone(tmp_path / 'long.wav', seconds=30.0)
    made = []

    def backend_factory(on_change):
        made.append(fakes.FakeBackend(fakes.Clock(speed=1.0), on_change=on_change))
        return made[-1]

    out = output.AudioOutput(backend_factory=backend_factory)
    try:
        with qtbot.waitSignal(out.state_changed, check_params_cb=lambda s: s == output.PLAYING, timeout=5000):
            out.play(path)
        backend = made[0]
        with qtbot.waitSignal(out.device_changed, check_params_cb=lambda name: name == 'AirPods', timeout=5000):
            backend.default = fakes.AIRPODS
            backend.on_change()                          # what QMediaDevices.audioOutputsChanged calls
        qtbot.waitUntil(lambda: len(backend.opened) == 2 and len(backend.sink.played) > 0, timeout=5000)
        assert backend.opened[1][1].rate == 48000
        decoder = out._feeder._decoder
    finally:
        out.close()
    assert out.state == output.STOPPED
    assert backend.sink.closed
    assert decoder is None or decoder._token.cancelled


def test_stream_frame_size_matches_float_stereo():
    assert stream.FRAME_BYTES == output.SinkFormat(44100).frame_bytes == 8
