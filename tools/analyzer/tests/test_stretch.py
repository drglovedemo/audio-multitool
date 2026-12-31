"""Playing a song faster or slower (v.9.1.0): what is heard of a bass, a voice, drums, and the way back to its own speed."""
from __future__ import annotations

import numpy as np
import pytest

from tools.analyzer.live.stretch import Stretcher

SPEEDS = (0.92, 0.96, 0.98, 1.02, 1.04, 1.08)
RATES = [(speed, 48000) for speed in SPEEDS] + [(speed, rate) for speed in (0.96, 1.08) for rate in (44100, 96000)]


def stereo(sound):
    return np.stack([sound, sound], axis=1).astype(np.float32)


def play(sound, tempo, rate=48000, block=1024):
    """(what is heard, [(sample, place in the song)], the most of the song that was needed ahead, seconds)"""
    stretcher, made, places, fed, ahead = Stretcher(rate, 0.0, tempo if callable(tempo) else lambda at: tempo), [], [], 0, 0.0
    while True:
        want = stretcher.wants(block)
        stretcher.feed(sound[fed:fed + want])
        fed = min(len(sound), fed + want)
        stretcher.ended = fed >= len(sound)
        places.append((sum(map(len, made)), stretcher.at))
        ahead = max(ahead, fed / rate - stretcher.at)
        piece = stretcher.take(block)
        made.append(piece)
        if len(piece) < block:
            return np.concatenate(made), np.array(places).T, ahead


def beside(sound, tones, rate):
    """How loud all is that is not within 4 Hz of the tones, dB."""
    part = sound[rate // 2:-rate // 2, 0]
    power = np.abs(np.fft.rfft(part * np.blackman(len(part)))) ** 2
    hertz = np.fft.rfftfreq(len(part), 1 / rate)
    near = np.any([np.abs(hertz - tone) < 4 for tone in tones], axis=0)
    return 10 * np.log10(power[~near].sum() / power.sum())


def drums(rate, seconds, gap=0.43):
    """Clicks over a deep bass; (sound, one click, where they begin)"""
    t = np.arange(int(0.03 * rate)) / rate
    click = np.exp(-t * 180) * np.sin(2 * np.pi * 1800 * t)
    sound, beats = 0.2 * np.sin(2 * np.pi * 45 * np.arange(int(seconds * rate)) / rate), np.arange(0.5, seconds - 0.5, gap)
    for beat in beats:
        sound[int(beat * rate):int(beat * rate) + len(click)] += click
    return stereo(sound), click, beats


def lateness(out, places, click, beats, rate):
    """How far each click is from where it belongs, s."""
    size = 2 ** int(np.ceil(np.log2(len(out) + len(click))))
    found = np.abs(np.fft.irfft(np.fft.rfft(out[:, 0], size) * np.conj(np.fft.rfft(click, size)), size)[:len(out)])
    away, room = [], rate // 40
    for beat in beats:
        want = int(np.interp(beat, places[1], places[0]))
        away.append((found[want - room:want + room].argmax() - room) / rate)
    return np.array(away)


@pytest.mark.parametrize('tempo, rate', RATES)
def test_a_deep_bass_stays_steady(tempo, rate):
    out, _places, _ahead = play(stereo(0.4 * np.sin(2 * np.pi * 45 * np.arange(5 * rate) / rate)), tempo, rate)
    assert beside(out, [45], rate) < -50                                        # (the old way: -21 to -46)
    turning = np.exp(-2j * np.pi * 45 * np.arange(len(out)) / rate) * out[:, 0]
    swing = rate // 45 * 4
    line = np.convolve(turning, np.ones(swing) / swing, 'valid')[rate // 4:-rate // 4]
    assert np.ptp(20 * np.log10(np.abs(line))) < 0.3
    assert np.abs(np.diff(np.unwrap(np.angle(line)))).max() * rate / 2 / np.pi < 1


@pytest.mark.parametrize('tempo', SPEEDS)
@pytest.mark.parametrize('pitch', (98, 140))
def test_a_voice_gets_nothing_between_its_tones(tempo, pitch):
    tones = [pitch * number for number in range(1, 30)]
    t = np.arange(5 * 48000) / 48000
    out, _places, _ahead = play(stereo(sum(0.15 / number * np.sin(2 * np.pi * tone * t + number ** 2) for number, tone in enumerate(tones, 1))), tempo)
    assert beside(out, tones, 48000) < -40


@pytest.mark.parametrize('tempo, rate', RATES + [(way, rate) for way in ('glide', 'slow glide') for rate in (44100, 48000, 96000)])
def test_drums_stay_on_the_beat(tempo, rate):
    sound, click, beats = drums(rate, 15)
    begin = {'glide': 1.05, 'slow glide': 0.95}.get(tempo)
    out, places, _ahead = play(sound, tempo if begin is None else lambda at: begin + (1 - begin) * min(1.0, max(0.0, at - 1) / 11), rate)
    away = lateness(out, places, click, beats, rate)
    assert np.abs(away).max() < 0.006 and np.quantile(np.abs(away), 0.9) < 0.005 and abs(np.mean(away)) < 0.002
    assert np.abs(np.diff(out[:, 0])).max() < np.abs(np.diff(sound[:, 0])).max() * 1.1


def test_two_songs_keep_together():
    """Two decks with other blocks and other speeds: their beats are laid on each other for a whole mix."""
    one, click, beats = drums(48000, 12, 0.5)
    two, _click, others = drums(48000, 12, 0.5 * 1.05)
    first, second = play(one, 1.0), play(two, 1.05)
    a = np.interp(beats, first[1][1], first[1][0]) / 48000 + lateness(first[0], first[1], click, beats, 48000)
    b = np.interp(others, second[1][1], second[1][0]) / 48000 + lateness(second[0], second[1], click, others, 48000)
    size = min(len(a), len(b))
    apart = np.diff(a[:size]) - np.diff(b[:size])
    assert np.abs(np.cumsum(apart)).max() < 0.011


@pytest.mark.parametrize('tempo', (0.95, 1.05))
def test_to_another_speed_and_back_without_a_click(tempo):
    rate, t = 48000, np.arange(12 * 48000) / 48000
    sound = stereo(0.3 * np.sin(2 * np.pi * 45 * t) + 0.2 * np.sin(2 * np.pi * 330 * t) + 0.1 * np.sin(2 * np.pi * 1210 * t))
    sound[:, 1] *= 0.5
    out, places, _ahead = play(sound, lambda at: tempo if 2 <= at < 5 else 1.0)
    assert np.array_equal(out[:int(1.9 * rate)], sound[:int(1.9 * rate)])
    assert np.abs(np.diff(out, 2, axis=0)).max() < np.abs(np.diff(sound, 2, axis=0)).max() * 1.1
    # a while later it is the song itself again, bit for bit, at the place it says it is
    frame, at = (int(round(value)) for value in (places[0][-30], places[1][-30] * rate))
    assert 8 * rate < at < 11.5 * rate and np.array_equal(out[frame:], sound[at:])


@pytest.mark.parametrize('tempo', (0.9, 1.0, 1.03, 1.1))
def test_the_end_of_a_song_is_all_there(tempo):
    rate = 48000
    sound = np.random.default_rng(2).normal(0, 0.01, (3 * rate + 77, 2)).astype(np.float32)
    ring = 0.5 * np.sin(2 * np.pi * 700 * np.arange(rate // 20) / rate)        # the last 50 ms, up to the last sample
    sound[-len(ring):] += ring[:, None].astype(np.float32)
    out, _places, _ahead = play(sound, tempo)
    assert len(sound) / tempo - 2 <= len(out) < len(sound) / tempo + 0.012 * rate
    heard = np.flatnonzero(np.abs(out[:, 0]) > 0.2)
    assert (heard[-1] - heard[0]) / rate == pytest.approx(0.05 / tempo, abs=0.011)     # (each end may be 5 ms from its place)
    assert np.square(out[-rate // 10:]).sum() > np.square(ring).sum() * 2 / tempo * 0.8


@pytest.mark.parametrize('rate', (44100, 48000, 96000))
def test_little_of_the_song_is_needed_ahead(rate):
    sound = np.random.default_rng(3).normal(0, 0.1, (3 * rate, 2)).astype(np.float32)
    for tempo in (0.88, 1.0, 1.12):
        assert play(sound, tempo, rate)[2] < 0.2


def test_the_speed_may_change_at_any_time_and_silence_is_silence():
    stretcher, made = Stretcher(48000, 7.0), []
    for number in range(200):
        stretcher.tempo = lambda at, number=number: 0.9 + (number * 7 % 21) / 100
        stretcher.feed(np.zeros((stretcher.wants(700), 2), np.float32))
        made.append(stretcher.take(700))
    assert all(len(piece) == 700 for piece in made) and not np.concatenate(made).any()
    assert stretcher.at > 7
