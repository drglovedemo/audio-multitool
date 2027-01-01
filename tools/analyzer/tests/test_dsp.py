"""The BPM and key math, on made-up music with a known answer (no files, no FFmpeg)."""
import numpy as np
import pytest

from tools.analyzer import dsp
from tools.analyzer.tests import patterns

PITCHES = 'C C# D D# E F F# G G# A A# B'.split()
NAMES = {'A minor': (9, True), 'E major': (4, False), 'F# minor': (6, True), 'Bb major': (10, False)}


@pytest.mark.parametrize('bpm, style', [(124, 'house'), (128, 'house'), (110, 'rock'), (140, 'rock'),
                                        (122.5, 'house'), (165, 'rock')])
def test_tempo_is_exact(synth, bpm, style):
    tempo = dsp.estimate_tempo(synth.drums(bpm, 60, style))
    assert tempo.bpm == pytest.approx(bpm, abs=0.05)
    assert tempo.strength > 0.5


def test_whole_numbers_are_snapped(synth):
    assert dsp.estimate_tempo(synth.drums(128, 30)).bpm == 128.0


def test_a_speed_that_misses_the_beat_is_put_right():
    """Some rap at 142 was shown as 93.19: all that repeats, repeats at a beat nobody plays as well. This one was 165."""
    trap = patterns.CHECK['half-time (both right)']['trap']
    assert dsp.estimate_tempo(patterns.song(trap, 130.0, 40)).bpm == 130.0


@pytest.mark.parametrize('bpm', [76.0, 108.0])
def test_a_triplet_feel_is_no_wrong_speed(bpm):
    """Three hi-hats to a beat are half as many again as two: that alone does not make the song faster."""
    rng, step = np.random.default_rng(1), 60 / bpm / 3
    t = np.arange(int(0.2 * dsp.RATE)) / dsp.RATE
    kick, hat = np.sin(2 * np.pi * 55 * t) * np.exp(-12 * t), np.diff(rng.normal(size=len(t) + 1)) * np.exp(-90 * t) * 0.15
    snare = rng.normal(size=len(t)) * np.exp(-22 * t) * 0.4
    song = np.zeros(int(40 * dsp.RATE), np.float32)
    for number in range(int(39 / step)):
        at, place = int(number * step * dsp.RATE), number % 12
        song[at:at + len(t)] += (kick * (place in (0, 5, 6)) + snare * (place in (3, 9)) + hat).astype(np.float32)
    assert dsp.estimate_tempo(song).bpm == pytest.approx(bpm, abs=0.05)


def test_drum_and_bass_offers_the_half_tempo(synth):
    tempo = dsp.estimate_tempo(synth.drums(174, 60, 'rock'))
    assert {tempo.bpm, tempo.alternative} == {174.0, 87.0}


def test_a_changing_tempo_is_noticed(synth):
    """BPM-3: a song that speeds up, or changes half-way, is not one sure number. (A steady one has no such note.)"""
    steady = synth.drums(120, 120, 'rock')
    assert dsp.estimate_tempo(steady).changes is None
    grid = np.arange(len(steady))
    faster = np.cumsum(1 + 0.08 * grid / len(grid))         # 120 at the start, 129.6 at the end
    tempo = dsp.estimate_tempo(np.interp(faster[faster < len(grid) - 1], grid, steady).astype(np.float32))
    assert tempo.changes == pytest.approx((120.8, 128.8), abs=0.8) and 122 < tempo.bpm < 128
    halves = np.concatenate([synth.drums(120, 60, 'rock'), synth.drums(126, 60, 'rock')])
    tempo = dsp.estimate_tempo(halves)
    assert tempo.changes == pytest.approx((120, 126), abs=0.2)
    assert min(abs(tempo.bpm - 120), abs(tempo.bpm - 126)) < 0.2         # one that is played, not 123


@pytest.mark.parametrize('name', ['steady tone', 'noise', 'silence'])
def test_no_beat(synth, name):
    rng = np.random.default_rng(3)
    signal = {'steady tone': synth.tone(60, 20).astype(np.float32),
              'noise': (rng.normal(size=synth.RATE * 20) * 0.1).astype(np.float32),
              'silence': np.zeros(synth.RATE * 20, np.float32)}[name]
    tempo = dsp.estimate_tempo(signal)
    assert tempo.bpm is None and tempo.alternative is None


@pytest.mark.parametrize('key', list(NAMES))
@pytest.mark.parametrize('cents', [0, 30, -25])
def test_key(synth, key, cents):
    found = dsp.estimate_key(synth.song(key, 120, cents=cents))
    assert (found.tonic, found.minor) == NAMES[key], f'{PITCHES[found.tonic]} {"minor" if found.minor else "major"}'
    assert found.score > 0.6
    assert found.tuning_cents == pytest.approx(cents, abs=10)


def test_no_key_in_silence():
    assert dsp.estimate_key(np.zeros(dsp.RATE * 10, np.float32)).tonic is None


def test_profiles_line_up_with_their_tonic():
    """C major's profile must match C major best, and the minor one C minor."""
    for row, profile in enumerate((dsp.MAJOR_PROFILE, dsp.MINOR_PROFILE)):
        scores = dsp.key_scores(profile)
        assert divmod(int(np.argmax(scores)), 12) == (row, 0)


# ----- energy -----

def loud(signal, share=0.9):
    return (signal / np.abs(signal).max() * share).astype(np.float32)


def test_a_held_chord_has_no_energy_however_loud():
    """The score before v.9.0.0 gave this pad 8 of 10."""
    t = np.arange(20 * dsp.RATE) / dsp.RATE
    pad = sum(np.sin(2 * np.pi * hertz * t) for hertz in (110, 165, 220, 262, 330)) * (0.7 + 0.3 * np.sin(2 * np.pi * t / 9))
    assert dsp.estimate_energy(loud(pad)) < 2 and dsp.estimate_energy(loud(pad, 0.1)) == 1


def test_energy_from_soft_to_hard(synth):
    piano = synth.chords([('A', True), ('D', True), ('E', True)] * 4, 2.0)
    drums = patterns.TUNE['drum & bass']['amen']
    ballad = patterns.song(patterns.TUNE['very slow']['ballad'], 64, 24)
    house = patterns.song(patterns.TUNE['club and rock']['house'], 128, 24)
    order = [dsp.estimate_energy(one) for one in (loud(piano, 0.3), loud(piano), ballad, house, np.tanh(house * 5),
                                                  np.tanh(patterns.song(drums, 174, 24) * 5))]
    assert order == sorted(order) and len(set(order)) == len(order)
    assert order[1] < 3 and order[-1] > 7.5


def test_energy_still_tells_songs_apart_that_are_as_loud_as_can_be():
    """Both far above the loudness where the score before v.9.0.0 stopped counting: one is nearly all bass, the other hits all over."""
    t = np.arange(24 * dsp.RATE) / dsp.RATE
    house = patterns.song(patterns.TUNE['club and rock']['house'], 128, 24)
    bass = np.tanh(3 * np.sin(2 * np.pi * 50 * t) + house)
    full = np.tanh(12 * house)
    loudness = [20 * np.log10(np.sqrt(np.mean(np.square(one)))) for one in (bass, full)]
    assert min(loudness) > -9 and dsp.estimate_energy(full.astype(np.float32)) - dsp.estimate_energy(bass.astype(np.float32)) > 1


def test_one_look_at_the_song_is_enough_for_tempo_and_energy():
    from tools.analyzer.tests import patterns
    sound = patterns.song(patterns.random_style('rock', 5), 124.0, 20)
    heard = dsp.first_pass(sound)
    assert dsp.estimate_tempo(sound, heard) == dsp.estimate_tempo(sound) and dsp.estimate_energy(sound, heard) == dsp.estimate_energy(sound)
