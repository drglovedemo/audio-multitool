"""The sound engine with a fake sound card: position maths, pause, seek, end of song, following the
system's output, format fallback, and plain errors."""
from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from conftest import make_tone
from core.sound import output, stream, texts
from tools.player import eq_presets
from core.sound.output import Feeder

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


@pytest.fixture
def instant_moves(monkeypatch):
    """Act on an output change at the next tick instead of after DEVICE_SETTLE (tested on its own)."""
    monkeypatch.setattr(output, 'DEVICE_SETTLE', 0.0)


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


@pytest.mark.parametrize('command', (('play', 'other.mp3'), ('seek', 3.0)))
def test_nothing_of_the_old_place_is_heard_after_a_pause(fakes, command):
    """Another song chosen in a pause (or another place, then Play) began with what the paused output still held (v.9.1.2)."""
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.3)
    feeder.post('pause')
    feeder.tick()
    heard, waiting = len(backend.sink.played), backend.sink.buffered()
    assert waiting > 0
    backend.sink.queued[:] = b'\x99' * waiting                          # (so that it is known again)
    feeder.post(*command)
    feeder.post('resume')
    run(feeder, clock, 0.3)
    later = bytes(backend.sink.played)[heard:]
    assert later and b'\x99' * 8 not in later and feeder.state == output.PLAYING and len(backend.opened) == 1
    assert feeder.position > (3.1 if command[0] == 'seek' else 0.1)


def test_an_output_that_will_not_start_again_is_opened_anew(fakes, monkeypatch):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    feeder.post('pause')

    def no():
        raise output.NoSoundOutput('no')
    feeder.tick()
    monkeypatch.setattr(backend.sink, 'restart', no)
    feeder.post('play', 'other.mp3')
    run(feeder, clock, 0.2)
    assert len(backend.opened) == 2 and feeder.state == output.PLAYING and feeder.position > 0.1


def test_rapid_seeks_are_merged_and_the_newest_wins(fakes):
    """A held arrow key sends ~30 seeks a second; each used to start an ffmpeg (V8.6.2 merges them)."""
    FakeDecoder = fakes.FakeDecoder
    FakeDecoder.seconds = 30.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('seek', 2.0)                        # a single seek after a quiet moment starts at once
    feeder.tick()
    assert [d.start_at for d in FakeDecoder.made] == [0.0, 2.0]
    for n in range(30):                             # one second of key repeat
        feeder.post('seek', 2.0 + 0.1 * (n + 1))
        run(feeder, clock, 1 / 30)
    run(feeder, clock, 0.2)
    starts = [d.start_at for d in FakeDecoder.made][1:]
    assert len(starts) <= 1 + 1 / output.SEEK_EVERY + 1      # ~13 decoders instead of 31
    assert starts[-1] == pytest.approx(5.0)                   # the last target was reached
    assert feeder.state == output.PLAYING
    run(feeder, clock, 0.5)
    assert 5.5 < feeder.position <= 5.7 + 1e-6                # plays on from there (0.7 s later)


def test_a_waiting_seek_already_counts_as_the_place(fakes):
    """The place went back to the old one until the merged seek started, so held arrow keys lost half their skips."""
    fakes.FakeDecoder.seconds = 300.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    events.clear()
    feeder.post('seek', 60.0)
    run(feeder, clock, 0.02)
    feeder.post('seek', 120.0)
    run(feeder, clock, 0.03)
    assert feeder.position == 120.0 and len(fakes.FakeDecoder.made) == 2     # it has not gone there yet
    run(feeder, clock, 0.5)
    places = kinds(events, 'position')
    assert places == sorted(places) and 120.0 in places


def test_a_waiting_seek_back_is_kept_when_the_song_ends_meanwhile(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('seek', 0.97)
    feeder.tick()
    feeder.post('seek', 0.2)
    run(feeder, clock, 0.3)
    assert kinds(events, 'ended') == [] and feeder.state == output.PLAYING
    assert fakes.FakeDecoder.made[-1].start_at == 0.2


def test_a_waiting_seek_is_dropped_by_stop_and_kept_while_paused(fakes):
    FakeDecoder = fakes.FakeDecoder
    FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    feeder.post('seek', 1.0)
    feeder.post('pause')
    feeder.post('seek', 4.0)                        # waits: too soon after the first
    feeder.tick()
    assert not feeder.try_sleep()                   # the waiting seek keeps the thread ticking
    run(feeder, clock, 0.2)
    assert feeder.state == output.PAUSED and feeder.position == 4.0
    feeder.post('resume')
    feeder.post('seek', 6.0)
    feeder.post('seek', 8.0)
    feeder.post('stop')
    run(feeder, clock, 0.3)
    assert feeder.state == output.STOPPED and FakeDecoder.made[-1].start_at != 8.0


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


def test_the_output_is_let_go_a_moment_after_the_last_song(fakes):
    """An output left open can keep the computer from going to sleep and Bluetooth headphones awake."""
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    assert feeder.state == output.STOPPED and not backend.sink.closed    # the next song would use it at once
    assert not feeder.try_sleep()                                        # still has to close it
    run(feeder, clock, output.LET_GO_AFTER)
    assert backend.sink.closed and feeder.try_sleep()
    assert len(backend.sink.played) == 44100 * 8                         # nothing cut off
    feeder.post('play', 'two.mp3')                                       # and Play opens it again
    run(feeder, clock, 0.2)
    assert len(backend.opened) == 2 and feeder.state == output.PLAYING


def test_a_paused_song_keeps_its_output(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.3)
    feeder.post('pause')
    run(feeder, clock, 5.0)
    assert not backend.sink.closed and feeder.state == output.PAUSED


def test_the_volume_is_applied_to_the_sound_and_kept_for_the_next_song(fakes):
    """By the equalizer's module since v.8.24.0; the output itself always plays at full volume."""
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('volume', 0.3)
    for song in ('song.mp3', 'next.mp3'):
        feeder.post('play', song)
        run(feeder, clock, 0.3)
        assert feeder.volume == 0.3
        assert float(np.abs(played_floats(backend.sink, 0.0, 0.2)).max()) == pytest.approx(0.15, abs=0.001)
    feeder.post('volume', 2.0)
    run(feeder, clock, 0.3)
    assert feeder.volume == 1.0
    assert float(np.abs(played_floats(backend.sink, 0.7, 0.85)).max()) == pytest.approx(0.5, abs=0.001)


def test_follows_the_system_to_a_new_default_output(fakes, instant_moves):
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


def test_a_device_that_only_appears_is_ignored(fakes, instant_moves):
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


def test_a_device_change_while_paused_stays_paused(fakes, instant_moves):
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


def test_a_device_change_when_not_playing_waits_for_the_next_play(fakes, instant_moves):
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
    assert kinds(events, 'error') == [texts.NO_OUTPUT]
    assert texts.NO_OUTPUT.startswith('No sound output found')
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


def test_a_broken_output_is_reopened_and_playback_carries_on(fakes):
    fakes.FakeDecoder.seconds = 3.0
    feeder, backend, clock, events, notes = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.sink.fail = 'IOError'
    run(feeder, clock, 0.05)
    assert backend.opened[0][2].closed and len(backend.opened) == 2
    assert fakes.FakeDecoder.made[-1].start_at == pytest.approx(1.0, abs=0.01)     # the same place
    assert kinds(events, 'error') == [] and feeder.state == output.PLAYING
    assert any('reported a problem (IOError)' in note and 'Reopening' in note for note in notes)
    run(feeder, clock, 2.2)
    assert kinds(events, 'ended') == ['song.mp3']


def test_an_output_that_keeps_failing_pauses_with_a_message_and_play_carries_on(fakes):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.sinks['fail'] = 'FatalError'                 # every output opened from now on fails at once
    backend.sink.fail = 'FatalError'
    run(feeder, clock, 0.1)
    assert len(backend.opened) == 1 + output.MAX_RECOVERIES
    [message] = kinds(events, 'error')
    assert message == texts.NOT_RESPONDING.format(name='Speakers')
    assert feeder.state == output.PAUSED and feeder.position == pytest.approx(1.0, abs=0.01)
    assert feeder._sink is None and feeder._decoder is None         # nothing open, nothing decoding
    backend.sinks['fail'] = ''                           # it works again
    feeder.post('resume')
    run(feeder, clock, 0.5)
    assert feeder.state == output.PLAYING
    assert fakes.FakeDecoder.made[-1].start_at == pytest.approx(1.0, abs=0.01)
    assert feeder.position == pytest.approx(1.5, abs=0.02)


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


# ----- the live equalizer in the sound path (phase 5) -----

CUT_500 = (0, 0, 0, 0, -12, 0, 0, 0, 0, 0)          # the 440 Hz test tone sits next to this band
FLAT_GAINS = (0,) * 10
NUDGE = (0,) * 9 + (0.1,)        # hardly a change, but a boost: the limiter works (v.8.10.0: not with a flat EQ)


def played_floats(sink, start, end, rate=44100):
    """The left channel the sink has played between two times (seconds)."""
    data = np.frombuffer(bytes(sink.played), dtype='<f4').reshape(-1, 2)
    return data[int(start * rate):int(end * rate), 0]


def rms(x):
    return float(np.sqrt(np.mean(np.square(x.astype(np.float64)))))


def test_eq_off_passes_the_sound_on_as_an_exact_copy(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, False)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    assert bytes(backend.sink.played) == fakes.tone(1.0, 44100)


def test_eq_off_or_flat_leaves_loud_sound_alone_and_a_boost_keeps_it_under_full_scale(fakes):
    class Loud(fakes.FakeDecoder):
        def __init__(self, path, rate, start=0.0):
            super().__init__(path, rate, start)
            self.data = (np.frombuffer(self.data, dtype='<f4') * 3.0).astype('<f4').tobytes()     # peaks at 1.5

    for gains, on, quiet in ((FLAT_GAINS, False, False), (FLAT_GAINS, True, False), (NUDGE, True, True)):
        feeder, backend, clock, _, _ = make(fakes)
        feeder._make_decoder = Loud
        feeder.post('eq', gains, on)
        feeder.post('play', 'song.mp3')
        run(feeder, clock, 1.2)
        played = bytes(backend.sink.played)
        peak = float(np.abs(np.frombuffer(played, dtype='<f4')).max())
        assert (peak < 1.0) is quiet, (gains, on, peak)
        if not quiet:
            assert played == fakes.FakeDecoder.made[-1].data             # bit for bit


def test_eq_on_changes_the_sound(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    assert feeder._eq is not None and feeder._eq.rate == 44100
    run(feeder, clock, 0.7)
    plain = np.frombuffer(fakes.tone(1.0, 44100), dtype='<f4').reshape(-1, 2)[:, 0]
    assert len(backend.sink.played) == 44100 * 8                         # same length: nothing is lost or added
    assert rms(played_floats(backend.sink, 0.3, 0.9)) < 0.5 * rms(plain)    # 440 Hz is cut by about 10 dB


def test_a_slider_move_while_playing_is_heard_quickly_and_without_a_jump(fakes):
    fakes.FakeDecoder.seconds = 2.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', FLAT_GAINS, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    before = rms(played_floats(backend.sink, 0.3, 0.5))
    feeder.post('eq', CUT_500, True)
    run(feeder, clock, 0.5)
    heard_at = None
    for ms in range(0, 400, 10):                                         # first 10 ms block 15 % quieter
        start = 0.5 + ms / 1000
        if rms(played_floats(backend.sink, start, start + 0.01)) < 0.85 * before:
            heard_at = ms
            break
    assert heard_at is not None and heard_at <= 150                      # 40 ms sink + 50 ms change, with margin
    assert rms(played_floats(backend.sink, 0.9, 1.0)) < 0.5 * before
    whole = played_floats(backend.sink, 0.0, 1.0)
    assert float(np.abs(np.diff(whole)).max()) < 0.2                     # a 440 Hz sine at 0.5 never steps this much
    assert feeder.position == pytest.approx(1.0, abs=0.012)


def test_turning_the_eq_off_returns_to_an_exact_copy(fakes):
    fakes.FakeDecoder.seconds = 3.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('eq', CUT_500, False)
    run(feeder, clock, 1.5)
    whole = fakes.tone(3.0, 44100)
    tail = 44100 * 8 // 2                                                # the last half second heard so far
    heard = bytes(backend.sink.played)
    assert heard[-tail:] == whole[len(heard) - tail:len(heard)]
    assert heard[:8 * 44100 // 10] != whole[:8 * 44100 // 10]            # and it was cut at the start
    assert feeder._eq.passes_through


def test_a_seek_keeps_the_eq_and_a_new_song_starts_with_fresh_filters(fakes):
    fakes.FakeDecoder.seconds = 4.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    first = feeder._eq
    feeder.post('seek', 2.0)
    run(feeder, clock, 0.6)
    assert feeder._eq is not None and feeder._eq is not first
    assert rms(played_floats(backend.sink, 0.8, 1.0)) < 0.5 * rms(np.frombuffer(
        fakes.tone(1.0, 44100), dtype='<f4')[::2])
    feeder.post('play', 'next.mp3')
    feeder.tick()
    assert feeder._eq is not None and feeder._eq is not first


def test_a_new_output_device_gets_an_equalizer_at_its_own_rate(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    assert feeder._eq.rate == 44100
    backend.default = fakes.AIRPODS
    feeder.post('devices_changed')
    feeder.tick()
    assert feeder._eq.rate == 48000


def test_the_eq_also_works_on_a_16_bit_output(fakes):
    feeder, backend, clock, _, _ = make(fakes, refuse={output.FLOAT})
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    data = np.frombuffer(bytes(backend.sink.played), dtype='<i2').reshape(-1, 2)[:, 0]
    assert len(data) == 44100 and 0 < np.abs(data[13000:40000]).max() < 0.5 * 0.5 * 32767


def test_setting_the_eq_before_a_song_is_remembered_for_it(fakes):
    feeder, _, clock, events, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.tick()
    assert feeder._eq is None                                            # nothing playing: nothing built yet
    feeder.post('play', 'song.mp3')
    feeder.tick()
    assert feeder._eq is not None and feeder._eq.gains[4] == -12


def test_a_missing_scipy_is_a_plain_message(fakes, monkeypatch):
    def missing():
        raise ImportError('No module named scipy')
    monkeypatch.setattr(output, '_load_eq', missing)
    feeder, _, clock, events, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    feeder.tick()
    messages = kinds(events, 'error')
    assert messages and 'scipy' in messages[0] and 'Traceback' not in messages[0]
    assert feeder.state == output.STOPPED


def test_stopping_frees_the_equalizer(fakes):
    fakes.FakeDecoder.seconds = 5.0
    feeder, _, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.3)
    assert feeder._eq is not None
    feeder.post('stop')
    feeder.tick()
    assert feeder._eq is None


# ----- phase 6: when the output goes wrong, odd formats, bad songs, long plays -----

HEADPHONES = output.Device(b'headphones', 'Headphones', 44100)


def test_a_burst_of_output_changes_is_handled_once_after_it_settles(fakes):
    """A Bluetooth output connecting can send several changes in a row: only the last default is opened."""
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.default = fakes.AIRPODS
    feeder.post('devices_changed')
    run(feeder, clock, 0.05)
    backend.default = HEADPHONES
    feeder.post('devices_changed')
    feeder.post('devices_changed')
    run(feeder, clock, 0.1)
    assert len(backend.opened) == 1                          # still settling
    run(feeder, clock, output.DEVICE_SETTLE)
    assert [device for device, _, _ in backend.opened] == [fakes.SPEAKERS, HEADPHONES]   # AirPods never opened
    assert feeder.state == output.PLAYING


def test_an_output_unplugged_with_nothing_to_replace_it_pauses_and_keeps_the_place(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.default, backend.gone = None, {fakes.SPEAKERS.id}
    feeder.post('devices_changed')
    feeder.tick()
    assert kinds(events, 'error') == [texts.DISCONNECTED.format(name='Speakers')]
    assert feeder.state == output.PAUSED and backend.opened[0][2].closed
    assert feeder._decoder is None and fakes.FakeDecoder.made[0].stopped          # ffmpeg ended too
    held = feeder.position
    assert held == pytest.approx(1.0, abs=0.01)
    backend.default = fakes.AIRPODS                         # something is plugged in: it does not start by itself
    feeder.post('devices_changed')
    run(feeder, clock, 0.5)
    assert feeder.state == output.PAUSED and len(backend.opened) == 1 and feeder.position == held
    feeder.post('resume')                                   # Play carries on there, from the same place
    run(feeder, clock, 0.5)
    assert backend.opened[-1][0] is fakes.AIRPODS and feeder.state == output.PLAYING
    assert fakes.FakeDecoder.made[-1].start_at == pytest.approx(held) and fakes.FakeDecoder.made[-1].rate == 48000
    assert feeder.position == pytest.approx(held + 0.5, abs=0.02)


def test_play_while_there_is_still_no_output_stays_paused_with_a_message(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.default, backend.gone = None, {fakes.SPEAKERS.id}
    feeder.post('devices_changed')
    feeder.tick()
    feeder.post('resume')
    feeder.tick()
    assert kinds(events, 'error')[-1] == texts.NO_OUTPUT
    assert feeder.state == output.PAUSED and feeder.position == pytest.approx(1.0, abs=0.01)


def test_no_default_output_for_a_moment_while_ours_is_still_there_keeps_playing(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.default = None                                  # but the speakers are still connected
    feeder.post('devices_changed')
    run(feeder, clock, 0.5)
    assert feeder.state == output.PLAYING and len(backend.opened) == 1 and kinds(events, 'error') == []


def test_a_new_output_that_cannot_be_opened_pauses_with_a_message(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.default, backend.allow = fakes.AIRPODS, (lambda fmt: False)
    feeder.post('devices_changed')
    feeder.tick()
    [message] = kinds(events, 'error')
    assert '“AirPods” could not be opened' in message
    assert feeder.state == output.PAUSED and feeder.position == pytest.approx(1.0, abs=0.01)
    backend.allow = None
    feeder.post('resume')
    run(feeder, clock, 0.2)
    assert feeder.state == output.PLAYING and backend.opened[-1][0] is fakes.AIRPODS


def test_seeking_while_held_moves_the_place_for_when_play_is_pressed(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.default, backend.gone = None, {fakes.SPEAKERS.id}
    feeder.post('devices_changed')
    feeder.tick()
    feeder.post('seek', 3.0)
    feeder.tick()
    assert feeder.position == 3.0 and feeder.state == output.PAUSED and feeder._decoder is None
    backend.default = fakes.SPEAKERS
    feeder.post('resume')
    run(feeder, clock, 0.1)
    assert fakes.FakeDecoder.made[-1].start_at == 3.0 and feeder.state == output.PLAYING


def test_a_stuck_output_is_reopened_at_the_same_place(fakes):
    fakes.FakeDecoder.seconds = 4.0
    feeder, backend, clock, events, notes = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.sink.stuck = True                               # takes sound but plays none, with no error
    run(feeder, clock, output.STALL_SECONDS + 0.1)
    assert len(backend.opened) == 2 and backend.opened[0][2].closed
    assert any('stopped taking sound' in note for note in notes)
    assert fakes.FakeDecoder.made[-1].start_at == pytest.approx(1.0, abs=0.01)
    run(feeder, clock, 3.2)
    assert kinds(events, 'ended') == ['song.mp3'] and kinds(events, 'error') == []


def test_an_output_that_keeps_getting_stuck_pauses_with_a_message(fakes):
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    backend.sinks['stuck'] = True
    backend.sink.stuck = True
    run(feeder, clock, (output.MAX_RECOVERIES + 1) * (output.STALL_SECONDS + 0.05) + 0.1)
    assert len(backend.opened) == 1 + output.MAX_RECOVERIES
    assert kinds(events, 'error') == [texts.NOT_RESPONDING.format(name='Speakers')]
    assert feeder.state == output.PAUSED and feeder.position == pytest.approx(1.0, abs=0.01)


def test_an_output_that_recovers_for_a_while_gets_its_reopenings_back(fakes):
    """Only reopenings close together give up: one now and then (a busy computer) never stops the music."""
    fakes.FakeDecoder.seconds = 30.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    for _ in range(output.MAX_RECOVERIES + 2):
        backend.sink.fail = 'IOError'
        run(feeder, clock, output.RECOVERED_AFTER + 0.5)
    assert len(backend.opened) == output.MAX_RECOVERIES + 3
    assert kinds(events, 'error') == [] and feeder.state == output.PLAYING


class SlowDecoder:
    """The fake decoder, but ``hold`` makes it have nothing ready (ffmpeg slow, e.g. a file on a busy network drive)."""

    def __init__(self, fakes):
        self.fakes, self.made = fakes, []

    def __call__(self, path, rate, start=0.0):
        decoder = self.fakes.FakeDecoder(path, rate, start)
        decoder.hold = False
        read = decoder.read
        decoder.read = lambda max_bytes: b'' if decoder.hold else read(max_bytes)
        self.made.append(decoder)
        return decoder


def test_a_slow_decoder_is_a_logged_dropout_not_a_stuck_output(fakes):
    fakes.FakeDecoder.seconds = 2.0
    clock = fakes.Clock()
    backend = fakes.FakeBackend(clock)
    events, notes = [], []
    slow = SlowDecoder(fakes)
    feeder = Feeder(backend, lambda kind, value: events.append((kind, value)), decoder=slow, clock=clock,
                    log=notes.append)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    slow.made[0].hold = True
    run(feeder, clock, output.STALL_SECONDS * 2)
    slow.made[0].hold = False
    run(feeder, clock, 1.7)
    assert len(backend.opened) == 1                                       # the output was fine: not reopened
    assert sum('dropout' in note for note in notes) == 1
    assert kinds(events, 'ended') == ['song.mp3']
    assert bytes(backend.sink.played) == fakes.tone(2.0, 44100)           # every frame, once, after the gap


def test_an_output_that_only_takes_mono_hears_both_channels_mixed(fakes):
    feeder, backend, clock, events, notes = make(fakes, allow=lambda fmt: fmt.channels == 1)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    fmt = backend.opened[0][1]
    assert (fmt.channels, fmt.sample, fmt.rate) == (1, output.FLOAT, 44100)
    played = np.frombuffer(bytes(backend.sink.played), '<f4')
    expected = np.frombuffer(fakes.tone(1.0, 44100), '<f4').reshape(-1, 2).mean(axis=1)
    assert len(played) == 44100 and np.allclose(played, expected)
    assert feeder.position == pytest.approx(1.0, abs=1e-6) and kinds(events, 'ended') == ['song.mp3']
    assert any('Sound output: Speakers, float mono at 44100 Hz' in note for note in notes)


def test_an_output_that_only_takes_16_bit_mono(fakes):
    feeder, backend, clock, events, _ = make(fakes, allow=lambda fmt: fmt.channels == 1 and fmt.sample == output.INT16)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    assert backend.opened[0][1].frame_bytes == 2
    played = np.frombuffer(bytes(backend.sink.played), '<i2')
    assert len(played) == 44100 and feeder.position == pytest.approx(1.0, abs=1e-6)


def test_to_output_mixes_two_different_channels_for_mono():
    data = np.array([[0.5, -0.5], [1.0, 0.0], [0.25, 0.75]], '<f4').tobytes()
    mono = np.frombuffer(output.to_output(data, output.SinkFormat(44100, output.FLOAT, 1)), '<f4')
    assert mono.tolist() == [0.0, 0.5, 0.5]
    assert output.to_output(data, output.SinkFormat(44100)) is data                       # float stereo: untouched


def test_an_output_that_refuses_its_own_rate_gets_a_common_one_and_mono_is_the_last_resort(fakes):
    odd = output.Device(b'odd', 'Odd interface', 96000)
    feeder, backend, clock, _, _ = make(fakes, default=odd, allow=lambda fmt: fmt.rate == 44100 and fmt.channels == 2)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    assert backend.opened[0][1] == output.SinkFormat(44100, output.FLOAT, 2)
    assert fakes.FakeDecoder.made[0].rate == 44100                    # ffmpeg resamples to it: never the wrong speed
    assert [(f.rate, f.sample) for f in backend.tries] == [(96000, 'float'), (96000, 'int16'), (48000, 'float'),
                                                            (48000, 'int16'), (44100, 'float')]
    backend.allow = lambda fmt: fmt.channels == 1
    backend.tries.clear()
    feeder.post('stop')
    feeder.post('play', 'song.mp3')
    feeder.tick()
    assert [f.channels for f in backend.tries] == [2] * 6 + [1]       # every stereo format before mono


@pytest.mark.parametrize('rate', [88200, 96000])
def test_hi_res_songs_play_at_the_right_speed_on_a_44k_output(fakes, tmp_path, rate):
    path = make_tone(tmp_path / f'hires-{rate}.flac', seconds=1.0, rate=rate, frequency=1000)
    clock = fakes.Clock()
    backend = fakes.FakeBackend(clock, allow=lambda fmt: fmt.rate == 44100)
    events = []
    feeder = Feeder(backend, lambda kind, value: events.append((kind, value)), clock=clock)
    feeder.post('play', path)
    deadline = time.monotonic() + 20
    while not kinds(events, 'ended') and time.monotonic() < deadline:
        run(feeder, clock, 0.1, wait_for_decoder=True)
    samples = np.frombuffer(bytes(backend.sink.played), '<f4').reshape(-1, 2)[:, 0]
    assert len(samples) / 44100 == pytest.approx(1.0, abs=0.01)                    # the right length …
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
    assert np.argmax(spectrum) * 44100 / len(samples) == pytest.approx(1000, abs=3)   # … and the right pitch


def test_a_song_with_no_sound_in_it_is_a_plain_message(fakes):
    fakes.FakeDecoder.seconds = 0.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', '/music/silent.m4a')
    run(feeder, clock, 0.1)
    assert kinds(events, 'error') == ['“silent.m4a” could not be played: it has no sound in it.']
    assert kinds(events, 'ended') == [] and feeder.state == output.STOPPED


def test_seeking_past_the_end_ends_the_song_without_an_error(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    feeder.post('seek', 30.0)
    run(feeder, clock, 0.1)
    assert kinds(events, 'ended') == ['song.mp3'] and kinds(events, 'error') == []


def test_a_song_deleted_while_playing_fails_plainly_at_the_next_seek(fakes, tmp_path, instant_moves):
    path = make_tone(tmp_path / 'short.wav', seconds=0.8)
    clock = fakes.Clock()
    backend = fakes.FakeBackend(clock)
    events = []
    feeder = Feeder(backend, lambda kind, value: events.append((kind, value)), clock=clock)
    feeder.post('play', path)
    run(feeder, clock, 0.05)
    deadline = time.monotonic() + 10
    while not feeder._decoder._done and time.monotonic() < deadline:
        time.sleep(0.005)                       # ffmpeg has read the whole (short) file and closed it
    path.unlink()
    feeder.post('seek', 0.4)
    deadline = time.monotonic() + 10
    while not kinds(events, 'error') and time.monotonic() < deadline:
        run(feeder, clock, 0.05, wait_for_decoder=True)
    assert kinds(events, 'error') == ['“short.wav” could not be found (moved or deleted).']


class EndlessDecoder:
    """Hours of sound, made as it is read (constant memory), like ffmpeg on a 3-hour mix."""
    finished, error = False, None

    def __init__(self, path, rate, start=0.0):
        self.block = np.frombuffer(tone(1.0, rate), '<f4').tobytes()
        self.offset = 0

    def start(self):
        return self

    def read(self, max_bytes):
        n = max_bytes - max_bytes % stream.FRAME_BYTES
        start = self.offset % len(self.block)
        chunk = (self.block[start:] + self.block)[:n]
        self.offset += len(chunk)
        return chunk

    def stop(self):
        pass


def tone(seconds, rate):
    t = np.arange(int(seconds * rate)) / rate
    return np.repeat((0.5 * np.sin(2 * np.pi * 440 * t)).astype('<f4'), 2).tobytes()


def test_memory_does_not_grow_over_a_long_play(fakes):
    import tracemalloc
    clock = fakes.Clock()
    backend = fakes.FakeBackend(clock, keep=False)
    feeder = Feeder(backend, lambda kind, value: None, decoder=EndlessDecoder, clock=clock)
    feeder.post('eq', (6, 3, 0, 0, -3, 0, 2, 0, 0, 0), True)          # the whole sound path, equalizer included
    feeder.post('play', 'mix.mp3')

    def play(seconds, step=0.02):
        end = clock.t + seconds
        while clock.t < end:
            feeder.tick()
            clock.t += step

    play(20)                                                          # warm up (filters, numpy caches)
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        play(240)
        grown = tracemalloc.get_traced_memory()[0] - before
    finally:
        tracemalloc.stop()
    assert feeder.position == pytest.approx(260, abs=0.25)                # the last tick and the 40 ms in the output
    assert backend.sink.played_bytes == pytest.approx(260 * 44100 * 8, rel=0.001)
    assert grown < 256 * 1024, f'memory grew by {grown} bytes over 4 minutes of sound'


def test_threads_and_ffmpeg_end_when_songs_end_or_are_skipped(fakes, tmp_path):
    from core import proc
    processes = []

    class Watched(stream.Decoder):
        def __init__(self, path, rate, start=0.0):
            token = proc.CancelToken()
            attach = token.attach
            token.attach = lambda process: (processes.append(process), attach(process))
            super().__init__(path, rate, start, token=token)

    songs = [make_tone(tmp_path / f'{n}.wav', seconds=0.3) for n in range(3)]
    long_song = make_tone(tmp_path / 'long.wav', seconds=30.0)
    clock = fakes.Clock()
    backend = fakes.FakeBackend(clock)
    events = []
    feeder = Feeder(backend, lambda kind, value: events.append((kind, value)), decoder=Watched, clock=clock)
    feeder.post('play', long_song)
    run(feeder, clock, 0.2, wait_for_decoder=True)
    for path in songs:                                               # Next, Next, Next …
        feeder.post('play', path)
        deadline = time.monotonic() + 20
        while kinds(events, 'ended').count(path) == 0 and time.monotonic() < deadline:
            run(feeder, clock, 0.05, wait_for_decoder=True)
    assert kinds(events, 'ended') == songs
    feeder.post('close')                                             # waits for the old decoders' helper threads
    feeder.tick()
    assert len(processes) == 4 and all(process.poll() is not None for process in processes)   # no ffmpeg left
    assert not [t for t in threading.enumerate() if t.name == 'player-decoder-stop' and t.is_alive()]
    assert not [t for t in threading.enumerate() if t.name == 'player-decoder' and t.is_alive()]


# ----- V5.0: typed bands and the limiter in the sound path -----

def loud(fakes, factor):
    class Loud(fakes.FakeDecoder):
        def __init__(self, path, rate, start=0.0):
            super().__init__(path, rate, start)
            self.data = (np.frombuffer(self.data, dtype='<f4') * factor).astype('<f4').tobytes()
    return Loud


def test_typed_bands_reach_the_equalizer(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', (0, -12, 0), True, (100, 440, 5000), True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.6)
    assert feeder._eq.freqs == (100.0, 440.0, 5000.0) and feeder._eq.gains == (0.0, -12.0, 0.0)
    plain = np.frombuffer(fakes.tone(1.0, 44100), dtype='<f4').reshape(-1, 2)[:, 0]
    assert rms(played_floats(backend.sink, 0.3, 0.55)) < 0.35 * rms(plain)        # 440 Hz cut by 12 dB


@pytest.mark.parametrize('change', [
    ((0,) * 10 + (-12,), sorted(eq_presets.BANDS + (440,))),                       # a band added right on the tone
    ((0, 0, 0, 0, -12, 0, 0, 0, 0), [f for f in eq_presets.BANDS if f != 1000]),  # one removed
    ((0, 0, 0, 0, -12, 0, 0, 0, 0, 0), [31, 62, 125, 250, 440, 1000, 2000, 4000, 8000, 16000]),   # one retuned
])
def test_changing_the_bands_while_playing_has_no_jump(fakes, change):
    gains, freqs = change
    fakes.FakeDecoder.seconds = 2.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('eq', gains, True, tuple(freqs), True)
    run(feeder, clock, 0.6)
    whole = played_floats(backend.sink, 0.0, 1.1)
    assert float(np.abs(np.diff(whole)).max()) < 0.2                     # a 440 Hz sine at 0.5 never steps this much
    assert feeder._eq.freqs == tuple(float(f) for f in freqs)


def test_with_the_limiter_off_loud_sound_goes_past_full_scale_and_on_it_stays_under(fakes):
    for limiter, quiet in ((False, False), (True, True)):
        feeder, backend, clock, _, _ = make(fakes)
        feeder._make_decoder = loud(fakes, 3.0)                          # peaks at 1.5
        feeder.post('eq', NUDGE if limiter else FLAT_GAINS, True, None, limiter)
        feeder.post('play', 'song.mp3')
        run(feeder, clock, 1.2)
        played = np.frombuffer(bytes(backend.sink.played), dtype='<f4')
        assert (float(np.abs(played).max()) < 1.0) is quiet, limiter
        if not limiter:                                                   # flat, no limiter: an exact copy
            assert bytes(backend.sink.played) == (np.frombuffer(fakes.tone(1.0, 44100), dtype='<f4') * 3.0).astype(
                '<f4').tobytes()


@pytest.mark.parametrize('start_on', (True, False))
def test_switching_the_limiter_while_loud_sound_plays_has_no_jump(fakes, start_on):
    fakes.FakeDecoder.seconds = 2.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder._make_decoder = loud(fakes, 2.4)                              # peaks at 1.2
    feeder.post('eq', NUDGE, True, None, start_on)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('eq', NUDGE, True, None, not start_on)
    run(feeder, clock, 0.6)
    whole = played_floats(backend.sink, 0.0, 1.1)
    steps = np.abs(np.diff(whole))
    own = 1.2 * 2 * np.pi * 440 / 44100                                  # the most the sine itself moves per sample
    assert float(steps.max()) < own * 1.05       # switching at once would step about 0.2 at a peak (1.2 → 0.97)
    assert feeder._eq.limiter is (not start_on)


def test_turning_the_eq_off_also_blends_the_limiter_out_before_the_exact_copy(fakes):
    fakes.FakeDecoder.seconds = 3.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder._make_decoder = loud(fakes, 2.4)
    feeder.post('eq', NUDGE, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('eq', NUDGE, False)
    run(feeder, clock, 1.5)
    assert feeder._eq.passes_through                                      # untouched once the limiter is fully out
    whole = played_floats(backend.sink, 0.0, 2.0)
    assert float(np.abs(np.diff(whole)).max()) < 0.08                    # and no jump on the way


# ----- V8.6.1: the sound thread sleeps while idle; scipy only when a band is in use -----
def test_the_feeder_says_when_it_may_sleep_and_a_command_wakes_it(fakes):
    feeder, _, clock, _, _ = make(fakes)
    woken = []
    feeder.wake = lambda: woken.append(1)
    feeder.tick()
    assert feeder.try_sleep()                                   # stopped, nothing queued
    feeder.post('volume', 0.5)
    feeder.post('volume', 0.6)
    assert woken == [1]                                         # one wake for the first command only
    assert not feeder.try_sleep()                               # a command is waiting
    feeder.post('play', 'song.mp3')
    feeder.tick()
    assert feeder.state == output.PLAYING and not feeder.try_sleep()
    feeder.post('pause')
    feeder.tick()
    assert feeder.try_sleep()
    feeder.post('devices_changed')
    feeder.tick()
    assert not feeder.try_sleep()                               # the output check is due later: keep ticking
    clock.t += output.DEVICE_SETTLE + 0.01
    feeder.tick()
    assert feeder.try_sleep() and len(woken) == 2           # woken by volume (asleep) and devices_changed (asleep)


def test_the_sound_thread_sleeps_when_idle_and_commands_still_arrive(qtbot, fakes):
    """Stopped or paused, the 5 ms timer stops (it woke the computer 200 times a second); play after idle, a seek and a
    volume change while paused, resume after pause and an output change while paused all still work."""
    fakes.FakeDecoder.seconds = 30.0
    made = []

    def backend_factory(on_change):
        made.append(fakes.FakeBackend(fakes.Clock(speed=1.0), on_change=on_change))
        return made[-1]

    out = output.AudioOutput(backend_factory=backend_factory, decoder=fakes.FakeDecoder, preload_eq=False)
    feeder = out._feeder
    ticks, tick = [], feeder.tick
    feeder.tick = lambda: (ticks.append(1), tick())

    def sleeps():
        qtbot.waitUntil(lambda: feeder._asleep, timeout=3000)
        count = len(ticks)
        qtbot.wait(100)
        assert len(ticks) == count and not out._worker._timer.isActive()

    try:
        sleeps()                                                # warmed up, nothing playing
        with qtbot.waitSignal(out.state_changed, check_params_cb=lambda s: s == output.PLAYING, timeout=3000):
            out.play('song.mp3')                                # play after idle
        backend = made[0]
        qtbot.waitUntil(lambda: len(backend.sink.played) > 44100 * 8 // 5, timeout=3000)
        count = len(ticks)
        qtbot.wait(100)
        assert len(ticks) >= count + 5                          # playing: ticking as before
        with qtbot.waitSignal(out.state_changed, check_params_cb=lambda s: s == output.PAUSED, timeout=3000):
            out.pause()
        sleeps()
        with qtbot.waitSignal(out.position_changed, check_params_cb=lambda p: p == 12.0, timeout=3000):
            out.seek(12.0)                                      # seek while paused
        out.set_volume(0.3)
        qtbot.waitUntil(lambda: out.volume == 0.3, timeout=3000)
        assert out.state == output.PAUSED
        sleeps()
        played = len(backend.sink.played)
        with qtbot.waitSignal(out.state_changed, check_params_cb=lambda s: s == output.PLAYING, timeout=3000):
            out.resume()                                        # resume after pause
        qtbot.waitUntil(lambda: len(backend.sink.played) > played + 44100 * 8 // 10, timeout=3000)
        assert feeder.position >= 12.0
        out.pause()
        sleeps()
        backend.default = fakes.AIRPODS                         # an output change while paused and asleep
        backend.on_change()
        qtbot.waitUntil(lambda: len(backend.opened) == 2 and out.state == output.PAUSED, timeout=3000)
        assert backend.sink.suspended                           # paused stays paused on the new output
        sleeps()
        with qtbot.waitSignal(out.state_changed, check_params_cb=lambda s: s == output.STOPPED, timeout=3000):
            out.stop()
        sleeps()
    finally:
        out.close()
    assert not out._thread.isRunning() and backend.sink.closed


@pytest.fixture
def filters(monkeypatch):
    """scipy's filters as the test says: ``ready`` or not, and whether loading them on the sound thread is allowed."""
    from core.sound import eq
    state = {'ready': False, 'loaded_here': 0, 'missing': False}
    real = eq.load_filters

    def load():
        if state['missing']:
            raise ImportError('No module named scipy')
        if not state['ready']:
            state['loaded_here'] += 1
            state['ready'] = True
        return real()

    monkeypatch.setattr(eq, 'load_filters', load)
    monkeypatch.setattr(eq, 'filters_ready', lambda: state['ready'])
    return state


def test_a_flat_eq_starts_the_song_without_waiting_for_scipy(fakes, filters):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('eq', FLAT_GAINS, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.3)
    assert feeder._eq is not None and filters['loaded_here'] == 0 and not kinds(events, 'error')
    assert len(backend.sink.played) > 0


def test_a_band_moved_while_scipy_still_loads_waits_without_stopping_the_sound(fakes, filters):
    fakes.FakeDecoder.seconds = 2.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.filters_loading = lambda: True                       # the background import is under way
    feeder.post('eq', FLAT_GAINS, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.3)
    feeder.post('eq', CUT_500, True)
    run(feeder, clock, 0.3)
    assert filters['loaded_here'] == 0 and feeder._eq_waiting and feeder._eq.gains[4] == 0
    assert feeder.position == pytest.approx(0.6, abs=0.05) and not feeder.try_sleep()     # the sound went on
    filters['ready'] = True                                     # the background import finished
    run(feeder, clock, 0.4)
    assert not feeder._eq_waiting and feeder._eq.gains[4] == -12 and filters['loaded_here'] == 0
    assert rms(played_floats(backend.sink, 0.85, 0.95)) < 0.5 * rms(played_floats(backend.sink, 0.1, 0.25))
    whole = played_floats(backend.sink, 0.0, 0.95)
    assert float(np.abs(np.diff(whole)).max()) < 0.2           # the usual ramp: no jump
    assert not kinds(events, 'error')


def test_a_band_moved_with_no_background_load_loads_scipy_there(fakes, filters):
    feeder, _, clock, _, _ = make(fakes)
    feeder.post('eq', FLAT_GAINS, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    feeder.post('eq', CUT_500, True)
    feeder.tick()
    assert filters['loaded_here'] == 1 and feeder._eq.gains[4] == -12 and not feeder._eq_waiting


def test_a_missing_scipy_when_a_band_moves_is_a_plain_message(fakes, filters):
    filters['missing'] = True
    feeder, _, clock, events, _ = make(fakes)
    feeder.post('eq', FLAT_GAINS, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.2)
    assert not kinds(events, 'error')                           # flat: plays without scipy
    feeder.post('eq', CUT_500, True)
    feeder.tick()
    messages = kinds(events, 'error')
    assert messages and 'scipy' in messages[0] and 'Traceback' not in messages[0]


def test_a_song_starting_with_a_band_in_use_loads_scipy_first(fakes, filters):
    feeder, _, clock, _, _ = make(fakes)
    feeder.post('eq', CUT_500, True)
    feeder.post('play', 'song.mp3')
    feeder.tick()
    assert filters['loaded_here'] == 1 and feeder._eq.gains[4] == -12


def test_old_decoders_stop_off_the_sound_thread_and_close_waits_for_them(fakes):
    """V8.6.1: Next and seek no longer wait for the old ffmpeg's process-tree kill (~240 ms on Windows)."""
    class SlowStop(fakes.FakeDecoder):
        def stop_in_background(self):
            def stop():
                time.sleep(0.4)
                self.stop()
            thread = threading.Thread(target=stop, name='player-decoder-stop', daemon=True)
            thread.start()
            return thread

    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder._make_decoder = SlowStop
    feeder.post('play', 'a.mp3')
    run(feeder, clock, 0.2)
    started = time.perf_counter()
    feeder.post('play', 'b.mp3')                                        # Next
    feeder.tick()
    feeder.post('seek', 2.0)
    feeder.tick()
    assert time.perf_counter() - started < 0.2                           # neither waited for the old ffmpeg
    assert feeder.state == output.PLAYING and feeder._decoder.start_at == 2.0
    assert [d.stopped for d in fakes.FakeDecoder.made] == [False, False, False]   # still being stopped
    feeder.post('close')
    feeder.tick()
    assert all(d.stopped for d in fakes.FakeDecoder.made) and feeder._stopping == []


# --- the Player's own output (v.8.8.0) -----------------------------------------------------------------------------

def test_a_chosen_output_is_used_whatever_the_system_default(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('output', fakes.INTERFACE.id, 'Interface')
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    device, fmt, _ = backend.opened[-1]
    assert device is fakes.INTERFACE and fmt.rate == 96000 and len(backend.opened) == 1
    backend.default = fakes.AIRPODS                       # the computer's sound moves to the headphones
    feeder.post('devices_changed')
    run(feeder, clock, 0.5)
    assert len(backend.opened) == 1 and not backend.sink.closed and feeder.state == output.PLAYING
    assert kinds(events, 'note') == []


def test_choosing_an_output_while_playing_moves_there_at_the_same_place(fakes):
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 2.0)
    first = backend.sink
    feeder.post('output', fakes.INTERFACE.id, 'Interface')
    feeder.tick()
    assert first.closed and backend.opened[-1][0] is fakes.INTERFACE and feeder.state == output.PLAYING
    assert fakes.FakeDecoder.made[-1].start_at == pytest.approx(2.0, abs=0.006)
    run(feeder, clock, 0.5)
    assert feeder.position == pytest.approx(2.5, abs=0.012)
    feeder.post('output', None, '')                       # back to following the system default
    feeder.tick()
    assert backend.opened[-1][0] is fakes.SPEAKERS and feeder.state == output.PLAYING
    feeder.post('output', fakes.SPEAKERS.id, 'Speakers')  # the device already playing: nothing restarts
    feeder.tick()
    assert len(backend.opened) == 3 and backend.opened[-1][0] is fakes.SPEAKERS and not backend.sink.closed


def test_choosing_an_output_while_paused_applies_at_the_next_play(fakes):
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    feeder.post('pause')
    feeder.post('output', fakes.AIRPODS.id, 'AirPods')
    feeder.tick()
    assert feeder.state == output.PAUSED and backend.sink.closed and len(backend.opened) == 1
    assert feeder.position == pytest.approx(1.0, abs=0.006)
    feeder.post('resume')
    run(feeder, clock, 0.5)
    assert backend.opened[-1][0] is fakes.AIRPODS and feeder.state == output.PLAYING
    assert fakes.FakeDecoder.made[-1].start_at == pytest.approx(1.0, abs=0.006)


def test_choosing_an_output_while_stopped_opens_it_at_the_next_play(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)                              # ended; the output stays open for the next song
    feeder.post('output', fakes.AIRPODS.id, 'AirPods')
    feeder.tick()
    assert backend.sink.closed and len(backend.opened) == 1
    feeder.post('play', 'next.mp3')
    feeder.tick()
    assert backend.opened[-1][0] is fakes.AIRPODS


def test_a_missing_chosen_output_uses_the_default_says_so_and_goes_back_when_it_returns(fakes, instant_moves):
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, _ = make(fakes)
    backend.gone = {fakes.INTERFACE.id}                    # chosen, but unplugged
    feeder.post('output', fakes.INTERFACE.id, 'Interface')
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.0)
    assert backend.opened[-1][0] is fakes.SPEAKERS and feeder.state == output.PLAYING
    assert kinds(events, 'note') == [(texts.CHOSEN_MISSING.format(name='Interface', using='Speakers'), True)]
    feeder.post('play', 'next.mp3')                       # the next song: no second note
    run(feeder, clock, 1.0)
    assert len(kinds(events, 'note')) == 1
    backend.gone = set()                                   # plugged in again
    at = feeder.position
    feeder.post('devices_changed')
    feeder.tick()
    assert backend.opened[-1][0] is fakes.INTERFACE and feeder.state == output.PLAYING
    assert fakes.FakeDecoder.made[-1].start_at == pytest.approx(at, abs=0.006)        # the same place
    assert kinds(events, 'note')[-1] == (texts.CHOSEN_BACK.format(name='Interface'), False)
    backend.gone = {fakes.INTERFACE.id}                    # unplugged while playing on it
    feeder.post('devices_changed')
    feeder.tick()
    assert backend.opened[-1][0] is fakes.SPEAKERS and feeder.state == output.PLAYING
    assert kinds(events, 'note')[-1] == (texts.CHOSEN_MISSING.format(name='Interface', using='Speakers'), True)
    assert kinds(events, 'error') == []


def test_without_a_choice_the_engine_follows_the_default_and_lists_no_outputs_unless_asked(fakes, instant_moves):
    """(The page asks for the list once its engine starts, for the speaker menu; the engine itself never does.)"""
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    backend.default = fakes.AIRPODS
    feeder.post('devices_changed')
    feeder.tick()
    assert backend.opened[-1][0] is fakes.AIRPODS and backend.listed == 0


def test_the_outputs_are_listed_on_request_and_again_after_a_change(fakes, instant_moves):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('outputs')
    feeder.tick()
    assert kinds(events, 'outputs') == [[(b'speakers', 'Speakers'), (b'airpods', 'AirPods'), (b'interface', 'Interface')]]
    backend.gone = {fakes.AIRPODS.id}
    feeder.post('devices_changed')
    feeder.tick()
    assert kinds(events, 'outputs')[-1] == [(b'speakers', 'Speakers'), (b'interface', 'Interface')]


def test_audio_output_lists_and_chooses_outputs_on_the_sound_thread(qtbot, fakes, tmp_path):
    fakes.FakeDecoder.seconds = 5.0
    backends, threads = [], []

    def factory(on_change):
        backends.append(fakes.FakeBackend(fakes.Clock(speed=1.0), on_change=on_change))
        original = backends[-1].outputs
        backends[-1].outputs = lambda: (threads.append(threading.current_thread()), original())[1]
        return backends[-1]
    audio = output.AudioOutput(backend_factory=factory, decoder=fakes.FakeDecoder, preload_eq=False)
    try:
        listed = []
        audio.outputs_listed.connect(listed.append)
        audio.list_outputs()
        qtbot.waitUntil(lambda: bool(listed), timeout=3000)
        assert [name for _, name in listed[0]] == ['Speakers', 'AirPods', 'Interface']
        assert threads and all(t is not threading.main_thread() for t in threads)
        audio.set_output(fakes.INTERFACE.id, 'Interface')
        audio.play(str(tmp_path / 'song.mp3'))
        qtbot.waitUntil(lambda: bool(backends[0].opened) and backends[0].opened[-1][0] is fakes.INTERFACE, timeout=3000)
    finally:
        audio.close()


def test_a_chosen_output_that_refuses_to_open_falls_back_to_the_default_and_is_tried_again(fakes, instant_moves,
                                                                                            monkeypatch):
    """Review of v.8.8.0: a chosen output another app holds alone paused with "could not be opened"."""
    monkeypatch.setattr(output, 'BUSY_RETRY', 1.0)
    fakes.FakeDecoder.seconds = 10.0
    feeder, backend, clock, events, _ = make(fakes)
    backend.busy = {fakes.INTERFACE.id}
    feeder.post('output', fakes.INTERFACE.id, 'Interface')
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    assert backend.opened[-1][0] is fakes.SPEAKERS and feeder.state == output.PLAYING
    assert kinds(events, 'note') == [(texts.CHOSEN_BUSY.format(name='Interface', using='Speakers'), True)]
    assert kinds(events, 'error') == []
    feeder.post('play', 'next.mp3')                       # the next song does not knock on the busy output again
    run(feeder, clock, 0.5)
    assert len(backend.opened) == 1 and len(kinds(events, 'note')) == 1
    backend.busy = set()                                    # the other app let go
    run(feeder, clock, output.BUSY_RETRY)
    feeder.post('play', 'third.mp3')
    run(feeder, clock, 0.2)
    assert backend.opened[-1][0] is fakes.INTERFACE
    assert kinds(events, 'note')[-1] == (texts.CHOSEN_BACK.format(name='Interface'), False)


def test_listing_the_outputs_never_asks_a_driver_for_its_format(monkeypatch):
    """Some drivers take over half a second to answer and stop all of Python meanwhile (v.8.13.4): only the output that
    is about to be opened is asked."""
    from PySide6 import QtMultimedia
    asked = []

    class QtDevice:
        def __init__(self, name):
            self.name = name

        def isNull(self):               # noqa: N802 (Qt's name)
            return False

        def id(self):
            return self.name.encode()

        def description(self):
            return self.name

        def preferredFormat(self):      # noqa: N802 (Qt's name)
            asked.append(self.name)
            return type('Format', (), {'sampleRate': lambda _: 96000})()

    devices = [QtDevice('Speakers'), QtDevice('Slow driver')]
    monkeypatch.setattr(QtMultimedia, 'QMediaDevices', type('QMediaDevices', (), {
        'audioOutputs': staticmethod(lambda: devices), 'defaultAudioOutput': staticmethod(lambda: devices[0])}))
    backend = output.QtBackend()
    assert [device.name for device in backend.outputs()] == ['Speakers', 'Slow driver']
    speakers = backend.default_output()
    assert backend.has_output(speakers) and asked == []
    assert backend.own_rate(speakers) == 96000 and asked == ['Speakers']


# ----- v.8.24.0: the limiter keeps back a few ms; none of it may get lost -----

@pytest.mark.parametrize('sample', (output.FLOAT, output.INT16))
def test_a_boosted_song_plays_to_its_very_last_sample(fakes, sample):
    feeder, backend, clock, events, _ = make(fakes, refuse=set() if sample == output.FLOAT else {output.FLOAT})
    feeder.post('eq', NUDGE, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 1.2)
    assert len(backend.sink.played) == 44100 * (8 if sample == output.FLOAT else 4)
    assert kinds(events, 'ended') == ['song.mp3'] and feeder.position == pytest.approx(1.0, abs=0.001)


def test_boosted_songs_still_follow_each_other_without_a_gap(fakes):
    feeder, backend, clock, events, _ = make(fakes)
    feeder.post('eq', NUDGE, True)
    feeder.post('play', 'song.mp3')
    feeder.post('next', 'next.mp3', 7)
    run(feeder, clock, 0.99)
    assert not kinds(events, 'joined')
    run(feeder, clock, 0.03)
    assert kinds(events, 'joined') == [7]                                # when its first sample is heard, not before
    run(feeder, clock, 1.2)
    assert len(backend.sink.played) == 2 * 44100 * 8 and kinds(events, 'ended') == ['next.mp3']
    both = np.frombuffer(bytes(backend.sink.played), dtype='<f4').reshape(-1, 2)[:, 0]
    plain = np.tile(np.frombuffer(fakes.tone(1.0, 44100), dtype='<f4').reshape(-1, 2)[:, 0], 2)
    assert rms(both[44000:44200] - plain[44000:44200]) < 0.02


def test_the_page_hears_how_far_a_boost_is_held_back(fakes):
    feeder, _, clock, events, _ = make(fakes)
    feeder.post('volume', 0.08)
    feeder.post('eq', (0, 12) + (0,) * 8, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.1)
    assert all(db < 0.05 for db in kinds(events, 'held_back'))           # room enough at a low volume
    feeder.post('volume', 1.0)
    feeder.tick()
    assert kinds(events, 'held_back')[-1] == pytest.approx(9, abs=0.1)
    feeder.post('eq', (0, 12) + (0,) * 8, False)
    feeder.tick()
    assert kinds(events, 'held_back')[-1] == 0


@pytest.mark.parametrize('gains', (FLAT_GAINS, (0, 12) + (0,) * 8))
def test_muted_in_a_pause_nothing_is_heard_when_play_goes_on(fakes, gains):
    """Up to 50 ms at the old volume wait in the output."""
    fakes.FakeDecoder.seconds = 3.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', gains, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('pause')
    feeder.tick()
    heard = len(backend.sink.played)
    feeder.post('volume', 0.0)
    feeder.post('resume')
    run(feeder, clock, 0.4)
    assert not np.frombuffer(bytes(backend.sink.played)[heard:], '<f4').any() and backend.sink.volume == 1.0
    feeder.post('volume', 0.5)
    run(feeder, clock, 0.4)
    assert float(np.abs(np.frombuffer(bytes(backend.sink.played)[-8000:], '<f4')).max()) > 0.1


def test_the_volume_going_down_in_a_pause_and_a_seek_there(fakes):
    fakes.FakeDecoder.seconds = 5.0
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.5)
    feeder.post('pause')
    feeder.post('volume', 0.2)
    feeder.post('seek', 2.0)
    feeder.tick()
    heard = len(backend.sink.played)
    feeder.post('resume')
    run(feeder, clock, 0.4)
    later = np.abs(np.frombuffer(bytes(backend.sink.played)[heard:], '<f4'))
    assert later.max() <= 0.101 and later[-4000:].max() == pytest.approx(0.1, abs=0.002) and backend.sink.volume == 1.0


def test_the_note_about_a_boost_is_right_while_nothing_plays(fakes):
    feeder, _, _, events, _ = make(fakes)
    feeder.post('eq', (12,) * 10, True)
    feeder.tick()
    assert kinds(events, 'held_back')[-1] > 12
    feeder.post('eq', (1,) * 10, True)
    feeder.tick()
    assert kinds(events, 'held_back')[-1] < 1


def test_the_sleep_fade_is_heard_evenly_with_a_boost_too(fakes):
    feeder, backend, clock, _, _ = make(fakes)
    feeder.post('eq', (0, 12) + (0,) * 8, True)
    feeder.post('play', 'song.mp3')
    run(feeder, clock, 0.4)
    feeder.post('volume', 1.0, 0.5)
    run(feeder, clock, 0.4)
    assert feeder.volume == 0.5
    before, after = rms(played_floats(backend.sink, 0.2, 0.35)), rms(played_floats(backend.sink, 0.6, 0.75))
    assert after == pytest.approx(before / 2, rel=0.02)


def test_the_sound_goes_first_while_something_plays():
    """v.9.0.1: beside long work of another thread the output ran dry."""
    import sys
    usual = sys.getswitchinterval()
    one, other = object(), object()
    try:
        output._let_sound_go_first(one, True)
        output._let_sound_go_first(other, True)
        output._let_sound_go_first(one, False)
        assert sys.getswitchinterval() == pytest.approx(output.SHORT_TURN)
        output._let_sound_go_first(other, False)
        assert sys.getswitchinterval() == pytest.approx(output.LONG_TURN)
    finally:
        sys.setswitchinterval(usual)
