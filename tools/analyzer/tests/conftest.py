"""Made-up music with a known tempo and key, for the BPM & Key tests."""
from __future__ import annotations

import wave
from types import SimpleNamespace

import numpy as np
import pytest

from tools.analyzer import dsp

R = dsp.RATE
NOTES = {name: i for i, name in enumerate('C C# D D# E F F# G G# A A# B'.split())}


@pytest.fixture(autouse=True)
def no_real_sound(monkeypatch):
    """No test plays a DJ set on the computer's speakers."""
    from tools.analyzer.live import deck
    from tools.analyzer.tests import live_sounds
    monkeypatch.setattr(deck, '_output', lambda: live_sounds.silent_output)
    yield
    live_sounds.close_all()


def drums(bpm: float, seconds: float, style: str = 'house', seed: int = 1) -> np.ndarray:
    """A drum loop: house (kick every beat), rock (kick 1 & 3, snare 2 & 4, 8th hi-hats)."""
    rng = np.random.default_rng(seed)
    n = int(seconds * R)
    out = np.zeros(n, np.float32)
    beat = 60.0 / bpm
    t = np.arange(int(0.3 * R)) / R
    kick = np.sin(2 * np.pi * (50 + 80 * np.exp(-t * 30)) * t) * np.exp(-t * 10)
    snare = (rng.normal(size=len(t)) * 0.6 + np.sin(2 * np.pi * 200 * t)) * np.exp(-t * 20) * 0.6
    hat = np.diff(np.diff(rng.normal(size=len(t) + 2))) / 2 * np.exp(-t * 90) * 0.15

    def add(sound, at_seconds):
        at = int(at_seconds * R)
        if at < n:
            out[at:at + len(sound)] += sound[:n - at]

    for number in range(int(seconds / beat) + 1):
        start, place = number * beat, number % 4
        if style == 'house':
            add(kick, start)
            add(hat, start + beat / 2)
            if place in (1, 3):
                add(snare * 0.7, start)
        else:
            if place in (0, 2):
                add(kick, start)
            if place in (1, 3):
                add(snare, start)
            add(hat, start)
            add(hat, start + beat / 2)
    return out


def tone(midi: float, seconds: float) -> np.ndarray:
    """A piano-like note with six harmonics."""
    t = np.arange(int(seconds * R)) / R
    freq = 440 * 2 ** ((midi - 69) / 12)
    wave_ = sum(np.sin(2 * np.pi * freq * h * t) / h for h in range(1, 7) if freq * h < R / 2)
    return wave_ * np.minimum(1, t * 50) * np.exp(-t * 0.8)


def chords(progression, seconds_each: float = 2.0, cents: float = 0.0) -> np.ndarray:
    """[('A', True), ('D', True), …]: root and minor? Each chord with bass and octave."""
    parts = []
    for root, minor in progression:
        r = 48 + NOTES[root] + cents / 100
        parts.append(sum(tone(m, seconds_each) for m in (r - 12, r, r + (3 if minor else 4), r + 7, r + 12)))
    return (np.concatenate(parts) * 0.1).astype(np.float32)


# Progressions that clearly belong to one key.
PROGRESSIONS = {
    'A minor': [('A', 1), ('D', 1), ('E', 1), ('A', 1), ('F', 0), ('C', 0), ('G', 0), ('A', 1)],
    'E major': [('E', 0), ('A', 0), ('B', 0), ('E', 0), ('C#', 1), ('A', 0), ('B', 0), ('E', 0)],
    'F# minor': [('F#', 1), ('B', 1), ('C#', 1), ('F#', 1), ('D', 0), ('A', 0), ('E', 0), ('F#', 1)],
    'Bb major': [('A#', 0), ('D#', 0), ('F', 0), ('A#', 0), ('G', 1), ('D#', 0), ('F', 0), ('A#', 0)],
}


def song(key: str, bpm: float, seconds: float = 16.0, cents: float = 0.0) -> np.ndarray:
    music = np.tile(chords(PROGRESSIONS[key], 2.0, cents), int(np.ceil(seconds / 16)))[:int(seconds * R)]
    return (music + drums(bpm, seconds, 'house')[:len(music)] * 0.3).astype(np.float32)


def write_wav(path, samples: np.ndarray, rate: int = R):
    data = (np.clip(samples / max(1.0, float(np.abs(samples).max())), -1, 1) * 32000).astype('<i2')
    with wave.open(str(path), 'wb') as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(data.tobytes())
    return path


@pytest.fixture
def synth():
    return SimpleNamespace(drums=drums, tone=tone, chords=chords, song=song, write_wav=write_wav,
                           PROGRESSIONS=PROGRESSIONS, RATE=R)
