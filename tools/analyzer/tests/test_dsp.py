"""The BPM and key math, on made-up music with a known answer (no files, no FFmpeg)."""
import numpy as np
import pytest

from tools.analyzer import dsp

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
