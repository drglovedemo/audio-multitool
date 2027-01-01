"""Made-up music whose tempo, beats, bars, parts, key and voices are known exactly, for ``accuracy.py``. Only numpy, always the same sounds (fixed seeds).

It is easier than real music: steady players, clean sounds, clear harmony. So the numbers it gives are for noticing a change, not a promise about songs.
``tools/analyzer/tests/patterns.py`` has more drum styles (with uneven playing); what is here adds bars of three, a tempo that wanders, parts, keys and voices.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass, field

import numpy as np

RATE = 22050                        # what the analysis listens at (``dsp.RATE``)
MAJOR, MINOR = (0, 4, 7), (0, 3, 7)
# Chords as (steps above the key's own note, minor?), one a bar. PLAIN ones say their key clearly. In the others the relative key (the same seven notes) has as
# many of the chords, and only where the music is at home tells the two apart
PLAIN = {False: ((0, 0), (5, 0), (7, 0), (0, 0), (9, 1), (5, 0), (7, 0), (0, 0)), True: ((0, 1), (5, 1), (7, 1), (0, 1), (8, 0), (3, 0), (10, 0), (0, 1))}
CHORD = 0.12                        # how loud each note of a chord is beside the kick: soft chords under loud drums, as in most of this music
RELATIVE = {False: ((0, 0), (9, 1), (2, 1), (7, 0)), True: ((0, 1), (0, 1), (8, 0), (10, 0))}


@dataclass(frozen=True)
class Drums:
    """Where kick, snare, hi-hat and bass play, in steps of a quarter of a beat."""
    kick: tuple
    snare: tuple
    hat: tuple
    bass: tuple = ()                # empty: with the kick
    swing: float = 0.0              # how late every second step comes (0.33: a triplet feel)
    beats: int = 4                  # of a bar


EIGHTHS, SIXTEENTHS = tuple(range(0, 16, 2)), tuple(range(16))
ROCK = Drums((0, 8), (4, 12), EIGHTHS)
HOUSE = Drums((0, 4, 8, 12), (4, 12), (2, 6, 10, 14))
BOOM_BAP = Drums((0, 7, 10), (4, 12), EIGHTHS)
SWUNG = Drums((0, 7, 10), (4, 12), SIXTEENTHS, swing=0.33)
TRAP = Drums((0, 7, 10), (8,), SIXTEENTHS, bass=(0, 10))
SYNCOPATED = Drums((0, 3, 6, 11), (4, 12), EIGHTHS, bass=(0, 3, 6, 11, 14))
DEMBOW = Drums((0, 4, 8, 12), (3, 6, 11, 14), EIGHTHS)
TWO_STEP = Drums((0, 10), (4, 12), EIGHTHS)
WALTZ = Drums((0,), (4, 8), tuple(range(0, 12, 2)), beats=3)


@dataclass(eq=False)
class Song:
    sound: np.ndarray               # mono
    beats: np.ndarray               # s: where every beat is
    bars: np.ndarray                # s: where every bar begins …
    parts: list = field(default_factory=list)       # … and the bars with which a part begins (not the first)


def steady(bpm: float):
    """Beat number -> seconds."""
    return lambda beat: np.asarray(beat) * 60.0 / bpm


def wandering(bpm: float, share: float, beats: int):
    """The same for players without a click: from ``bpm`` less half of ``share`` evenly to as much above it. The number of beats per second grows in a straight
    line, so the time is found from the beat by solving a square."""
    low, rise = bpm / 60 * (1 - share / 2), bpm / 60 * share
    seconds = beats / (bpm / 60)
    return lambda beat: np.asarray(beat) / low if not rise else (np.sqrt(low ** 2 + 2 * rise / seconds * np.asarray(beat, float)) - low) / (rise / seconds)


def _lay(out: np.ndarray, sound: np.ndarray, at: float, level: float = 1.0):
    start = round(at * RATE)
    if 0 <= start < len(out):
        piece = sound[:len(out) - start]
        out[start:start + len(piece)] += piece * level


def _kit(rng) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(kick, snare, hi-hat), a little different for every seed."""
    t = np.arange(int(0.3 * RATE)) / RATE
    low, snare_hz = rng.uniform(46, 58), rng.uniform(170, 230)
    kick = np.sin(2 * np.pi * (low * t - 80 / 30 * np.exp(-t * 30))) * np.exp(-t * rng.uniform(9, 14))
    snare = (rng.normal(size=len(t)) * 0.5 + np.sin(2 * np.pi * snare_hz * t)) * np.exp(-t * 22) * 0.55
    hat = np.diff(rng.normal(size=len(t) + 1)) * np.exp(-t * 90) * 0.15
    return kick, snare, hat


@functools.lru_cache(maxsize=400)
def note(midi: float, seconds: float, harmonics: int = 5) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    hertz = 440 * 2 ** ((midi - 69) / 12)
    made = sum(np.sin(2 * np.pi * hertz * number * t) / number for number in range(1, harmonics + 1) if hertz * number < RATE / 2)
    return made * np.minimum(1, t * 60) * np.minimum(1, (seconds - t) * 40) * np.exp(-t * 0.6)


def song(parts, when, drums: Drums = ROCK, *, tonic: int = 9, minor: bool = True, chords=None, cents: float = 0.0, lead: float = 0.0, seed: int = 1) -> Song:
    """``parts``: ((bars, what plays), …) of k kick, s snare, h hi-hats, b bass, m chords. ``when``: beat number -> s; ``lead``: s of silence before it."""
    rng = np.random.default_rng(seed)
    kick, snare, hat = _kit(rng)
    chords = chords or PLAIN[minor]
    count = sum(bars for bars, _ in parts)
    beats = lead + when(np.arange(count * drums.beats + 1))
    out = np.zeros(int(beats[-1] * RATE) + 1)
    plays = [playing for bars, playing in parts for _ in range(bars)]

    for bar, playing in enumerate(plays):
        above, is_minor = chords[bar % len(chords)]
        root = (tonic + above) % 12 + cents / 100
        long = float(beats[(bar + 1) * drums.beats] - beats[bar * drums.beats])
        begin = float(beats[bar * drums.beats])
        if 'm' in playing:
            for up in (*(MINOR if is_minor else MAJOR), 12):
                _lay(out, note(48 + root + up, round(long * 0.97, 2)), begin, CHORD)
        steps = np.arange(4 * drums.beats)
        times = lead + when(bar * drums.beats + (steps + np.where(steps % 2, drums.swing, 0.0)) / 4)
        for step, at in zip(steps, times):
            if 'k' in playing and step in drums.kick:
                _lay(out, kick, at)
            if 's' in playing and step in drums.snare:
                _lay(out, snare, at, 0.9)
            if 'h' in playing and step in drums.hat:
                _lay(out, hat, at, 1.0 if step % 4 == 0 else 0.7)
            if 'b' in playing and step in (drums.bass or drums.kick):
                _lay(out, note(24 + root + (12 if root < 6 else 0), round(long * 0.24, 2), 2), at, 0.4)
    out += rng.normal(0, 0.003, len(out))
    edges = np.cumsum([bars for bars, _ in parts])[:-1]
    return Song((out / np.abs(out).max() * 0.8).astype(np.float32), beats[:-1], beats[:-1:drums.beats], [int(edge) for edge in edges])


# ---------------------------------------------------------------- voices

VOWELS = ((730, 1090, 2440), (270, 2290, 3010), (570, 840, 2410), (530, 1840, 2480), (300, 870, 2240))


def _syllable(rng, pitch: float, seconds: float) -> np.ndarray:
    """A short hiss, then a vowel that slides: many tones at whole multiples of a pitch, loud near the vowel's three formants."""
    t = np.arange(int(seconds * RATE)) / RATE
    hertz = pitch * (1 + rng.uniform(-0.12, 0.12) * t / seconds)
    phase = 2 * np.pi * np.cumsum(hertz) / RATE
    start, stop = (np.array(VOWELS[rng.integers(len(VOWELS))], float) * rng.uniform(0.92, 1.1) for _ in range(2))
    made = np.zeros(len(t))
    for number in range(1, int(5000 / pitch)):
        weight = 0.04 + sum(gain * np.exp(-((number * pitch - (a + b) / 2) / 130) ** 2 / 2) for a, b, gain in zip(start, stop, (1, 0.6, 0.35)))
        made += weight * np.sin(number * phase)
    made *= np.minimum(1, t / 0.02) * np.minimum(1, (seconds - t) / 0.04)
    hiss = np.diff(rng.normal(size=len(t) + 1)) * np.exp(-t * 60) * 0.5
    return made / np.sqrt(np.mean(made ** 2)) + hiss


def voices(seconds: float, lines, pitch: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """(the voice, [(from, to), …] of its lines in s). ``lines``: where somebody begins and ends to sing, roughly: a line is a row of whole syllables."""
    rng = np.random.default_rng(seed)
    out, real = np.zeros(int(seconds * RATE)), []
    for begin, end in lines:
        at = begin
        while at < end - 0.1:
            long = rng.uniform(0.12, 0.3)
            _lay(out, _syllable(rng, pitch * rng.uniform(0.85, 1.25), long), at, rng.uniform(0.7, 1.1))
            at += long + rng.uniform(0.0, 0.05)
        real.append((begin, at))
    return out, np.array(real)


def wide(made: Song, seed: int) -> np.ndarray:
    """A beat in stereo: the same in the middle, and a little that is only on the sides, as chords and cymbals usually have."""
    rng = np.random.default_rng(seed)
    delay = int(rng.uniform(0.007, 0.012) * RATE)
    bright = made.sound - np.convolve(made.sound, np.ones(41) / 41, mode='same')
    side = 0.5 * np.concatenate([np.zeros(delay), bright[:-delay]])
    return np.stack([made.sound + side, made.sound - side], axis=1)
