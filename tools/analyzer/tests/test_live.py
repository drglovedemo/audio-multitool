"""Playing a DJ set as one mix (v.8.44.0): the beat of a song, how two go together, the stretching, the EQ and the stream."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from core.sound.limiter import CEILING
from core.sound.stream import FRAME_BYTES
from tools.analyzer import dsp
from tools.analyzer.live import heard, mixer, plan
from tools.analyzer.live.stretch import Stretcher
from tools.analyzer.live.tone import Knobs, Tone, decibels, filter_hz, gain
from tools.analyzer.tests import live_sounds as sounds
from tools.analyzer.tests import patterns

R = 48000


def result(bpm, code='8A', key='A minor'):
    return SimpleNamespace(bpm=bpm, camelot=code, key=key, energy=None)


def off(value, turn):
    """How far from a multiple of ``turn``."""
    return (value + turn / 2) % turn - turn / 2


# ----- the beat -----

@pytest.mark.parametrize('bpm', (87.0, 120.0, 128.5, 174.0))
@pytest.mark.parametrize('style', ('house', 'rock'))
def test_the_beat_is_found_where_it_is(bpm, style):
    song = sounds.hear(sounds.song('a', bpm, bars=30, lead=0.7, style=style))
    for end in (False, True):
        beat = song.beat(bpm * 1.002, end)                                      # (BPM & Key may be a little off)
        assert beat.sure and 60 / beat.period == pytest.approx(bpm, rel=0.0005)
        assert abs(off(beat.at + beat.first * 4 * beat.period - 0.7, 60 / bpm)) < 0.02


@pytest.mark.parametrize('kind', ('hip-hop', 'reggaeton', 'rock', 'house and techno', 'drum & bass'))
def test_the_beat_of_many_kinds_of_songs(kind):
    good = 0
    for seed in range(1300, 1306):
        style = patterns.random_style(kind, seed)
        beat = heard.find_beat(patterns.song(style, style.bpms[0], 45), style.bpms[0])
        good += abs(off(beat.first * 4 * beat.period, 60 / style.bpms[0])) < 0.03
    assert good >= 5


def test_noise_has_no_beat():
    noise = np.random.default_rng(1).normal(0, 0.2, 40 * dsp.RATE).astype(np.float32)
    assert not heard.find_beat(noise, 120.0).sure
    assert heard.find_beat(noise[:dsp.RATE], 120.0) is None and heard.find_beat(np.zeros(40 * dsp.RATE, np.float32), 120.0) is None


def test_what_a_song_is_like():
    song = sounds.hear(sounds.song('b', 120, bars=20, lead=1.5, tail=3.0))
    assert song.seconds == pytest.approx(44.5, abs=0.01) and song.begins == pytest.approx(1.5, abs=0.06)
    assert song.ends == pytest.approx(41.5, abs=0.3) and song.full_to == pytest.approx(41.5, abs=0.7)
    assert len(song.levels) == int(44.5 / heard.LEVEL_S) and -25 < song.loud < -8
    assert song.tail_at == 0 and len(song.head) == len(song.tail) == int(44.5 * dsp.RATE)
    assert plan.trim_db(song) == min(plan.MOST_UP, plan.TARGET_DB - song.loud)


def test_the_sound_is_gathered_in_one_piece(monkeypatch):
    monkeypatch.setattr(heard, 'GATHER', 5000)
    monkeypatch.setattr(heard, 'END_S', 0.5)
    sound = np.random.default_rng(1).normal(0, 0.1, (60_001, 2)).astype('<f4')
    data, found = sound.tobytes(), []
    for room in (10_000_000, 100_000):                                          # all of it; only so much at a time
        kept = heard._Gathered(room)
        for start in range(0, len(data), 7777):
            kept.add(data[start:start + 7777])
        assert kept.whole == (room > len(data)) and (not kept.whole or np.array_equal(kept.stereo(), sound))
        found.append(tuple(kept.end()))
        assert kept.frames == len(sound)
    both, keep = sound.mean(axis=1), int(0.5 * dsp.RATE)
    for levels, head, tail in found:
        assert np.allclose(head, both[:keep], atol=1e-6) and np.allclose(tail, both[-keep:], atol=1e-6)
        assert np.allclose(levels, found[0][0], atol=1e-5) and len(levels) == len(sound) // int(heard.LEVEL_S * dsp.RATE)


def test_the_beat_in_the_middle_is_counted_on():
    song = sounds.hear(sounds.song('c', 125, bars=60, lead=0.4))
    beat = song.beat_near(125, 61.0)
    assert abs(off(beat.at + beat.first * 4 * beat.period - 0.4, 60 / 125)) < 0.02


# ----- how one song goes into the next -----

def pair(one=120.0, other=124.0, **more):
    return (sounds.hear(sounds.song('one', one, bars=32, lead=0.3)), sounds.hear(sounds.song('other', other, bars=32, lead=0.6, seed=2, **more)))


@pytest.mark.parametrize(('one', 'other'), ((120.0, 124.0), (128.0, 122.0), (90.0, 93.0), (87.0, 174.0)))
def test_a_blend_lays_bar_on_bar(one, other):
    a, b = pair(one, other)
    mix = plan.make(a, b, result(one), result(other))
    times = 0.5 if other > 1.5 * one else 1
    assert (mix.kind, mix.on_beat) == (plan.BLEND, True) and mix.beats in (16, 32)
    assert mix.tempo == pytest.approx(one / (other * times), rel=0.001)
    assert mix.seconds == pytest.approx(mix.beats * 60 / one, rel=0.001)
    begins = (0.6 - mix.in_at) / mix.tempo + mix.out_at                         # where the first bar of the next song is heard in this one
    assert abs(off(begins - 0.3, 240 / one)) < 0.03
    assert a.full_to - 240 / one - 0.1 <= mix.out_at + mix.seconds <= a.full_to + 0.1       # and it ends with the song
    assert mix.speed(mix.in_at) == mix.tempo and mix.speed(mix.back_to) == 1.0
    assert mix.speed((mix.back_from + mix.back_to) / 2) == pytest.approx((1 + mix.tempo) / 2)


def test_what_auto_takes():
    a, b = pair()
    def kind(one, other, how=''):
        return plan.make(a, b, one, other, how).kind
    assert kind(result(120), result(124)) == plan.BLEND
    assert kind(result(120), result(124, '3A')) == plan.ECHO                    # the keys clash: hardly together
    far, _ = pair(150.0)
    assert plan.make(far, b, result(150), result(124)).kind == plan.ECHO
    cut = plan.make(far, b, result(150), result(124), plan.CUT)
    assert cut.kind == plan.CUT and cut.tempo == 1 and cut.seconds == plan.CUT_S and cut.on_beat
    assert abs(off((0.6 - cut.in_at) + cut.out_at - 0.3, 240 / 150)) < 0.03     # the next song begins where a bar would
    for how in (plan.BLEND, plan.FADE, plan.CUT):
        assert kind(result(120), result(124, '3A'), how) == how
    assert plan.make(a, b, result(None, '', ''), result(124)).on_beat is False
    assert kind(result(None, '', ''), result(124)) == plan.ECHO                 # (two full songs without a beat to go by would only muddy each other)


def test_mix_now_waits_for_the_next_bar():
    a, b = pair()
    mix = plan.make(a, b, result(120), result(124), now=20.0)
    assert 20.0 <= mix.out_at < 22.01 and abs(off(mix.out_at - mix.in_at + 0.6 - 0.3 - (0.6 - mix.in_at) * (1 - 1 / mix.tempo), 2.0)) < 0.03
    faster = plan.make(a, b, result(120), result(124), now=20.0, speed=1.05)    # this song is still gliding: the next one goes along
    assert faster.tempo == pytest.approx(mix.tempo * 1.05) and faster.seconds == pytest.approx(mix.seconds / 1.05)


# ----- changing the speed -----

@pytest.mark.parametrize('tempo', (0.94, 1.02, 1.09))
def test_stretching_stays_on_the_beat(tempo):
    beats = np.arange(0.5, 29, 60 / 127)
    t = np.arange(int(0.03 * R)) / R
    click = np.exp(-t * 180) * np.sin(2 * np.pi * 1800 * t)
    sound = np.sin(2 * np.pi * 55 * np.arange(30 * R) / R) * 0.2
    for beat in beats:
        sound[int(beat * R):int(beat * R) + len(click)] += click
    sound = np.stack([sound, sound], axis=1).astype(np.float32)
    stretcher, made, places, fed, dice = Stretcher(R, 0.0, lambda at: tempo if at < 12 else tempo + (1 - tempo) * min(1, (at - 12) / 8)), [], [], 0, np.random.default_rng(1)
    while True:
        frames = int(dice.integers(100, 900))
        want = stretcher.wants(frames)
        stretcher.feed(sound[fed:fed + want])
        fed += want
        stretcher.ended = fed >= len(sound)
        places.append((sum(map(len, made)), stretcher.at))
        piece = stretcher.take(frames)
        if not len(piece):
            break
        made.append(piece)
    out = np.concatenate(made)[:, 0]
    assert np.abs(np.diff(out)).max() < np.abs(np.diff(sound[:, 0])).max() * 1.1        # no clicks of its own
    found = np.abs(np.fft.irfft(np.fft.rfft(out, 2 ** 21) * np.conj(np.fft.rfft(click, 2 ** 21)), 2 ** 21)[:len(out)])
    frames, at = np.array(places).T
    away = []
    for beat in beats:
        want = int(np.interp(beat, at, frames))
        begin = max(0, want - R // 25)
        away.append((begin + found[begin:want + R // 25].argmax() - want) / R)
    assert np.abs(away).max() < 0.016 and abs(np.mean(away)) < 0.006


def test_at_its_own_speed_nothing_is_touched():
    sound = np.random.default_rng(1).normal(0, 0.2, (R, 2)).astype(np.float32)
    stretcher = Stretcher(R, 5.0)
    stretcher.feed(sound)
    stretcher.ended = True
    assert np.array_equal(np.concatenate([stretcher.take(333) for _ in range(200)]), sound)
    assert stretcher.at == pytest.approx(6.0) and stretcher.jumps == 0


# ----- the EQ and the filter -----

def level(hz: float, knobs: Knobs) -> float:
    """dB of a tone through the knobs."""
    tone, wave = Tone(R), np.sin(2 * np.pi * hz * np.arange(R) / R) * 0.3
    tone.knobs = knobs
    out = np.concatenate([tone.process(np.stack([wave, wave], axis=1)[n:n + 240].astype(np.float32)) for n in range(0, R, 240)])
    return 20 * math.log10(np.sqrt(np.mean(out[R // 2:] ** 2)) / (0.3 / math.sqrt(2)) + 1e-9)


def test_the_bands():
    assert level(50, Knobs(low=-1)) < -45 and abs(level(1000, Knobs(low=-1))) < 0.2
    assert level(700, Knobs(mid=-1)) < -30 and abs(level(50, Knobs(mid=-1))) < 0.3
    assert level(9000, Knobs(high=-1)) < -45 and abs(level(700, Knobs(high=-1))) < 0.3
    assert level(50, Knobs(low=1)) == pytest.approx(6, abs=0.3) and level(9000, Knobs(high=0.5)) == pytest.approx(3, abs=0.3)
    for hz in (50, 200, 700, 2500, 9000):                                       # together the bands are the song again
        assert abs(level(hz, Knobs(low=0.031, mid=0.031, high=0.031)) - 0.2) < 0.1


def test_the_filter():
    assert level(8000, Knobs(filter=-1)) < -50 and abs(level(50, Knobs(filter=-1))) < 1
    assert level(100, Knobs(filter=1)) < -50 and abs(level(12000, Knobs(filter=1))) < 1
    assert filter_hz(-0.5) < filter_hz(-0.1) and filter_hz(0.5) > filter_hz(0.1)
    assert gain(-1) == 0 and decibels(-1) is None and decibels(0) == 0 and decibels(1) == pytest.approx(6)


def test_knobs_in_the_middle_touch_nothing_and_turning_does_not_click():
    tone, wave = Tone(R), np.sin(2 * np.pi * 100 * np.arange(3 * R) / R) * 0.5
    sound, out = np.stack([wave, wave], axis=1).astype(np.float32), []
    turns = {0.5: Knobs(low=-1), 1.0: Knobs(filter=0.6), 1.5: Knobs(), 2.0: Knobs(filter=-0.5, mid=1)}
    for n in range(0, len(sound), 240):
        tone.knobs = next((knobs for at, knobs in turns.items() if int(at * R) // 240 * 240 == n), tone.knobs)
        out.append(tone.process(sound[n:n + 240]))
    out = np.concatenate(out)[:, 0]
    assert np.array_equal(out[:R // 2], sound[:R // 2, 0]) and np.array_equal(out[int(1.9 * R):2 * R], sound[int(1.9 * R):2 * R, 0])
    assert np.abs(np.diff(out)).max() < 2.5 * np.abs(np.diff(wave)).max()
    assert not tone.idle


# ----- the stream -----

def drain(stream, seconds, rate=dsp.RATE, size=240, until=lambda: False):
    """Its sound for so long (or to its end)."""
    out, made, empty = [np.zeros((0, 2), np.float32)], 0, 0
    while made < seconds * rate and not stream.finished and not until():
        data = stream.read(size * FRAME_BYTES)
        empty = 0 if data else empty + 1
        assert empty < 1000, 'stuck'
        out.append(np.frombuffer(data, '<f4').reshape(-1, 2))
        made += len(out[-1])
    return np.concatenate(out)


def test_a_cut_is_over_before_the_beat():
    """v.9.1.1: the next song's first drum is whole, and nothing of the other song is under it."""
    a, b = pair(120.0, 126.0)
    mix = plan.make(a, b, result(120), result(126), plan.CUT)
    def heard_with(one, other):
        """The stream with one of the two songs silent."""
        stream = mixer.MixStream(mixer.Song(1, a.path, one), mix.out_at - 1, dsp.RATE, decoder=sounds.Ready).start()
        stream.set_next(mixer.Song(2, b.path, other), mix)
        return drain(stream, 2)[:, 0]
    beat = round((1 + 0.6 - mix.in_at) * dsp.RATE)                              # the next song's first drum, in the stream
    before, after = heard_with(0.0, -200.0), heard_with(-200.0, 0.0)
    assert np.abs(before[:dsp.RATE - 100]).max() > 0.1 and np.abs(before[beat - round(0.015 * dsp.RATE):]).max() < 1e-4
    assert np.abs(after[:dsp.RATE - 100]).max() < 1e-4 and np.abs(after[beat:beat + 2000]).max() > 0.1


def test_the_beats_of_both_songs_fall_together_in_the_stream():
    a, b = pair(120.0, 126.0)
    mix = plan.make(a, b, result(120), result(126))
    stream = mixer.MixStream(mixer.Song(1, a.path), mix.out_at - 2, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, b.path), mix)
    out = drain(stream, mix.seconds + 25)
    assert len(out) == pytest.approx((mix.seconds + 25) * dsp.RATE, abs=600) and np.abs(out).max() <= CEILING + 1e-6
    assert stream.now[0] == 2 and stream.now[2] == 1.0                          # the next song, back at its own speed
    stream = mixer.MixStream(mixer.Song(1, a.path), mix.out_at - 1, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, b.path), mix)
    places = []
    made = 0
    while made < (mix.seconds + 1) * dsp.RATE:
        made += len(stream.read(240 * FRAME_BYTES)) // FRAME_BYTES
        places.append(stream.where(made / dsp.RATE))
    both = [place for place in places if place.other]
    assert len(both) > 100 and {place.key for place in both} == {1, 2} and both[0].share < 0.02 and both[-1].share > 0.98
    for place in both[2:-2]:
        one, other = (place.at, place.other_at) if place.key == 1 else (place.other_at, place.at)
        assert abs(off((one - 0.3) / 2.0 - (other - 0.6) / (240 / 126), 1.0)) * 2 < 0.035        # seconds between the two "ones"


def test_the_basses_change_over_in_the_middle():
    a, b = pair()
    mix = plan.make(a, b, result(120), result(124))
    stream = mixer.MixStream(mixer.Song(1, a.path), 0.0, dsp.RATE, decoder=sounds.Ready)
    stream._deck = SimpleNamespace(speed=1.0, stretch=SimpleNamespace(tempo=None))
    stream._begin(mix)
    size = round(mix.seconds * dsp.RATE)
    t = np.arange(size) / dsp.RATE
    def mixed(hz_out, hz_in):
        tones = [np.stack([np.sin(2 * np.pi * hz * t)] * 2, axis=1).astype(np.float32) * 0.3 if hz else np.zeros((size, 2), np.float32) for hz in (hz_out, hz_in)]
        stream._begin(mix)
        sound = stream._lay_over(np.arange(size) / size, *tones)[:, 0]
        return [float(np.abs(sound[int(share * size):int(share * size) + 2000]).max() / 0.3) for share in (0.02, 0.3, 0.7, 0.95)]
    low_out, low_in, high_out, high_in = mixed(50, 0), mixed(0, 50), mixed(3000, 0), mixed(0, 3000)
    assert low_out[1] > 0.9 and low_out[2] < 0.1 and low_in[1] < 0.1 and low_in[2] > 0.9
    assert high_out[0] > 0.9 and high_out[1] > 0.7 and high_out[3] < 0.3 and high_in[0] < 0.2 and high_in[1] > 0.4 and high_in[3] > 0.9


def test_a_hiccup_of_the_drive_does_not_pull_the_beats_apart():
    a, b = pair(120.0, 126.0)
    mix = plan.make(a, b, result(120), result(126))
    stream = mixer.MixStream(mixer.Song(1, a.path), mix.out_at - 0.5, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, b.path), mix)
    drain(stream, 2)
    assert stream.mixing
    before = stream._deck.at - stream._coming.at / mix.tempo
    stream._coming.decoder.waits = 5                                            # nothing comes for a while
    assert [stream.read(4096) for _ in range(3)] == [b''] * 3
    drain(stream, 1)
    assert stream._deck.at - stream._coming.at / mix.tempo == pytest.approx(before, abs=0.002)


def test_a_next_song_that_comes_late_starts_a_bar_later(monkeypatch):
    a, b = pair(120.0, 126.0)
    mix = plan.make(a, b, result(120), result(126))
    stream = mixer.MixStream(mixer.Song(1, a.path), mix.out_at - 0.5, dsp.RATE, decoder=sounds.Ready).start()
    monkeypatch.setattr(sounds.Ready, 'late', 2)
    stream.set_next(mixer.Song(2, b.path), mix)
    drain(stream, 9, until=lambda: stream.mixing)
    assert stream.mixing and stream._mix.out_at == pytest.approx(mix.out_at + mix.bar)


def test_songs_follow_each_other_without_a_plan_and_a_broken_one_is_left_out():
    a, _ = pair()
    stream = mixer.MixStream(mixer.Song(1, a.path), a.seconds - 1, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, sounds.Path('nowhere')))
    drain(stream, 1.5, until=lambda: bool(stream.failed))
    assert stream.failed == [(2, 'nowhere is broken')]
    out = drain(stream, 5)
    assert stream.finished and stream.read(4096) == b'' and len(out) < dsp.RATE


def test_skipping_and_the_end():
    a, b = pair()
    mix = plan.make(a, b, result(120), result(124))
    stream = mixer.MixStream(mixer.Song(1, a.path), 5.0, dsp.RATE, decoder=sounds.Ready).start()
    stream.set_next(mixer.Song(2, b.path, begins=b.begins), mix)
    drain(stream, 1)
    stream.skip()
    drain(stream, 1)
    assert stream.now[0] == 2 and stream.now[1] == pytest.approx(b.begins + 1.0, abs=0.1)       # from its beginning
    first = sounds.Ready.made[-2]
    assert first.stopped
    drain(stream, 200)
    assert stream.finished and not stream.failed
    stream.stop()


def test_a_loudness_found_later_is_reached_slowly():
    a, _ = pair()
    stream = mixer.MixStream(mixer.Song(1, a.path), 1.0, dsp.RATE, decoder=sounds.Ready).start()
    drain(stream, 0.2)
    stream.set_trim(1, -6.0)
    drain(stream, 0.2)
    assert 0.6 < stream._deck.trim < 0.97
    drain(stream, 1.6)
    assert stream._deck.trim == pytest.approx(10 ** (-6 / 20))


def test_real_files_from_beginning_to_end(tmp_path):
    """With FFmpeg, as in the app."""
    import time
    import wave

    from core.sound.stream import Decoder
    paths = []
    for name, bpm in (('one', 120.0), ('other', 125.0)):
        sounds.song(name, bpm, bars=9)
        paths.append(tmp_path / f'{name}.wav')
        with wave.open(str(paths[-1]), 'wb') as file:
            file.setnchannels(2)
            file.setsampwidth(2)
            file.setframerate(dsp.RATE)
            file.writeframes((sounds.SONGS[name] * 32767).astype('<i2').tobytes())
    a, b = map(heard.listen, paths)
    assert a.seconds == pytest.approx(18.0, abs=0.05) and abs(a.loud - sounds.hear('one').loud) < 0.2
    mix = plan.make(a, b, result(120), result(125))
    assert mix.on_beat and mix.kind == plan.BLEND
    stream = mixer.MixStream(mixer.Song(1, paths[0]), 5.0, 44100, decoder=Decoder).start()
    stream.set_next(mixer.Song(2, paths[1]), mix)
    made, began = 0, time.monotonic()
    while not stream.finished:
        data = stream.read(2048 * FRAME_BYTES)
        made += len(data) // FRAME_BYTES
        while not stream.fed():                                                 # (here it runs far faster than it is heard)
            time.sleep(0.01)
        assert time.monotonic() - began < 30 and not stream.failed
    stream.stop()
    glide = (mix.back_to - mix.in_at - mix.seconds * mix.tempo)
    long = mix.out_at - 5.0 + mix.seconds + (b.seconds - mix.in_at - mix.seconds * mix.tempo)
    assert made / 44100 == pytest.approx(long, abs=0.05 + glide * abs(1 / mix.tempo - 1))
