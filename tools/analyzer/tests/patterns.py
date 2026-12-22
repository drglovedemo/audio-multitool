"""Made-up drum loops of many styles with a known tempo, for judging the octave (90 or 180 BPM?) of BPM & Key.

``python tools/analyzer/tests/patterns.py`` prints, per style, how often the right tempo, its double or its half is
shown, and how often the note names the right one (about 700 songs, 10 minutes). The tests use a few of the same songs.
Every song has bass and chords, uneven playing (timing and loudness), a fill every fourth bar and some noise.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.analyzer import dsp  # noqa: E402

R = dsp.RATE
EIGHTHS, SIXTEENTHS, OFFBEATS, QUARTERS = range(0, 16, 2), range(16), (2, 6, 10, 14), (0, 4, 8, 12)


@dataclass
class Style:
    """One bar of 16 steps (or two, ``steps=32``): where the kick, the snare and the hi-hat play."""
    kick: tuple
    snare: tuple
    hat: tuple = tuple(EIGHTHS)
    bpms: tuple = ()
    swing: float = 0.0          # how late the off steps come, in steps (0.33 = triplet feel)
    ghosts: tuple = ()          # quiet snare notes
    bass: tuple | None = None   # None: with the kick
    snare_level: float = 1.0
    hat_level: float = 1.0
    music: float = 1.0          # loudness of the chords and the voice-like sounds
    noise: float = 0.01
    snare_hz: float = 190.0     # 400: a thin snare, nothing in the low sounds
    seed: int = 1
    steps: int = 16


SLOW, SLOWER = (75, 80, 85, 88, 90, 95, 100), (60, 64, 68, 70, 73)
CLUB, FAST = (100, 112, 118, 124, 128, 135, 140, 150, 160, 170, 175), (165, 170, 172, 174, 176, 180)

# Each group's styles; the second set was not looked at while the rule was being tuned.
TUNE = {
    'slow': {
        'boom bap': Style((0, 3, 8, 10), (4, 12), bpms=SLOW),
        'boom bap swung': Style((0, 7, 10), (4, 12), bpms=SLOW, swing=0.3, noise=0.03),
        'hip-hop 16th hats': Style((0, 6, 10), (4, 12), SIXTEENTHS, SLOW, 0.15, hat_level=0.7),
        'boom bap thin snare': Style((0, 7, 8), (4, 12), bpms=SLOW, bass=(), snare_hz=400),
        'reggaeton': Style(QUARTERS, (3, 6, 11, 14), bpms=SLOW),
        'reggaeton 16th hats': Style(QUARTERS, (3, 6, 11, 14), SIXTEENTHS, SLOW, music=1.5),
        'r&b ghosts': Style((0, 5, 10), (4, 12), SIXTEENTHS, SLOW, 0.2, ghosts=(7, 9, 15), music=2.0),
    },
    'club and rock': {
        'house': Style(QUARTERS, (4, 12), OFFBEATS, CLUB),
        'house 16th hats': Style(QUARTERS, (4, 12), SIXTEENTHS, CLUB, 0.15),
        'techno': Style(QUARTERS, (), OFFBEATS, CLUB, bass=(2, 6, 10, 14)),
        'rock': Style((0, 8), (4, 12), bpms=CLUB, music=2.0),
        'rock syncopated': Style((0, 6, 8), (4, 12), bpms=CLUB, music=2.0),
        'disco': Style(QUARTERS, (4, 12), SIXTEENTHS, CLUB, bass=EIGHTHS),
        'rock thin snare': Style((0, 8), (4, 12), bpms=CLUB, music=2.0, bass=(), snare_hz=400),
        'rock two bars thin': Style((0, 8, 10, 16, 22, 24), (4, 12, 20, 28), bpms=CLUB, bass=(), snare_hz=400, steps=32),
        'rock two bars': Style((0, 8, 10, 16, 22, 24), (4, 12, 20, 28), bpms=CLUB, music=2.0, steps=32),
        'breakbeat': Style((0, 6, 10, 16, 18, 27), (4, 12, 20, 28), bpms=CLUB, ghosts=(15, 23), steps=32),
    },
    'drum & bass': {
        'two-step': Style((0, 10), (4, 12), bpms=FAST),
        'two-step 16th hats': Style((0, 10), (4, 12), SIXTEENTHS, FAST, music=1.5),
        'two bars': Style((0, 10, 16, 18, 26), (4, 12, 20, 28), bpms=FAST, ghosts=(7, 25), steps=32),
        'amen': Style((0, 2, 10, 11), (4, 12), bpms=FAST, ghosts=(7, 9, 15)),
    },
    'very slow': {
        'ballad': Style((0, 8), (4, 12), bpms=SLOWER, music=2.0),
        'slow hip-hop': Style((0, 3, 8, 10), (4, 12), bpms=SLOWER),
        'slow jam 16ths': Style((0, 7, 10), (4, 12), SIXTEENTHS, SLOWER, 0.15),
    },
}
CHECK = {
    'slow': {
        'boom bap sparse': Style((0, 10), (4, 12), bpms=SLOW, swing=0.2, seed=11),
        'boom bap busy': Style((0, 2, 7, 10, 11), (4, 12), bpms=SLOW, swing=0.25, ghosts=(6, 15), noise=0.04, seed=12),
        'lo-fi quiet hats': Style((0, 7, 8), (4, 12), EIGHTHS, SLOW, 0.33, hat_level=0.3, music=2.5, noise=0.05, seed=13),
        'dembow soft snare': Style(QUARTERS, (3, 6, 11, 14), OFFBEATS, SLOW, snare_level=0.6, music=2.0, seed=14),
        'dembow on 3-6': Style((0, 4, 8, 12), (3, 6, 11, 14), EIGHTHS, SLOW, ghosts=(7, 15), noise=0.03, seed=15),
        'boom bap own bass': Style((0, 5, 10), (4, 12), EIGHTHS, SLOW, 0.2, bass=(0, 6, 8, 14), snare_hz=400, seed=17),
        'soul': Style((0, 8, 11), (4, 12), EIGHTHS, SLOW, 0.1, ghosts=(9,), music=3.0, seed=16),
    },
    'club and rock': {
        'house claps loud': Style(QUARTERS, (4, 12), OFFBEATS, CLUB, snare_level=1.6, music=2.0, seed=21),
        'garage-like': Style((0, 4, 7, 8, 12), (4, 12), OFFBEATS, CLUB, 0.25, seed=22),
        'techno 16ths': Style(QUARTERS, (), SIXTEENTHS, CLUB, noise=0.05, seed=23),
        'punk': Style((0, 2, 8, 10), (4, 12), bpms=CLUB, music=3.0, seed=24),
        'rock four snares': Style((0, 8), QUARTERS, bpms=CLUB, music=2.0, seed=25),
        'indie': Style((0, 7, 8, 14), (4, 12), bpms=CLUB, ghosts=(9,), music=3.0, noise=0.03, seed=26),
        'funk rock two bars': Style((0, 3, 10, 16, 23, 26), (4, 12, 20, 28), SIXTEENTHS, CLUB, 0.1, ghosts=(7, 9, 25),
                                    music=2.0, seed=27, steps=32),
        'pop-punk thin': Style((0, 3, 8, 16, 24, 26), (4, 12, 20, 28), bpms=CLUB, bass=EIGHTHS, snare_hz=400, seed=29,
                               steps=32),
        'grunge two bars': Style((0, 2, 8, 16, 18, 21, 26), (4, 12, 20, 28), bpms=CLUB, music=3.0, seed=28, steps=32),
    },
    'drum & bass': {
        'steppers': Style((0, 6, 10), (4, 12), bpms=FAST, music=2.0, seed=31),
        'thin two-step': Style((0, 10), (4, 12), bpms=FAST, bass=(0, 3, 8), snare_hz=400, seed=35),
        'rollers': Style((0, 10), (4, 12), SIXTEENTHS, FAST, ghosts=(7, 9, 14), music=1.5, noise=0.03, seed=32),
        'jungle': Style((0, 2, 11), (4, 12, 15), bpms=FAST, ghosts=(7, 9), bass=(0, 6), seed=33),
        'amen two bars': Style((0, 2, 10, 11, 16, 18, 27), (4, 12, 20, 30), bpms=FAST, ghosts=(7, 9, 23), seed=34, steps=32),
    },
    'very slow': {
        'slow soul': Style((0, 7, 8), (4, 12), bpms=SLOWER, music=2.5, ghosts=(15,), seed=41),
        'slow dembow': Style(QUARTERS, (3, 6, 11, 14), bpms=SLOWER, seed=42),
    },
    'half-time (both right)': {
        'trap': Style((0, 7, 10), (8,), SIXTEENTHS, (130, 140, 150, 160, 170), seed=51),
        'half-time drum & bass': Style((0, 10), (8,), SIXTEENTHS, FAST, seed=52),
    },
}


# How likely a kick is on each step, besides the first.
KICKS = {2: 0.25, 3: 0.2, 5: 0.1, 6: 0.35, 7: 0.25, 8: 0.6, 10: 0.5, 11: 0.15, 13: 0.08, 14: 0.25}
BREAKS = {2: 0.3, 3: 0.1, 6: 0.2, 7: 0.2, 10: 0.75, 11: 0.3, 14: 0.15}


def random_style(kind: str, seed: int) -> Style:
    """A song of this kind with dice-rolled kicks, hats, bass, swing and loudness (patterns nobody chose)."""
    rng = np.random.default_rng(seed)
    bars = int(rng.integers(1, 3))

    def pick(chances):
        return tuple(16 * bar + step for bar in range(bars) for step, chance in chances.items() if rng.random() < chance)

    kick = tuple(16 * bar for bar in range(bars)) + pick(BREAKS if kind == 'drum & bass' else KICKS)
    snare = tuple(16 * bar + step for bar in range(bars) for step in (4, 12))
    if kind in ('reggaeton', 'house and techno'):
        bars, kick = 1, QUARTERS
        choices = ((3, 6, 11, 14), (3, 6, 11, 14), (3, 7, 11, 14), (3, 6, 10, 14)) if kind == 'reggaeton' else ((), (4, 12))
        snare = choices[rng.integers(len(choices))]
    fast = kind in ('rock', 'house and techno', 'drum & bass')
    bpms = {'rock': CLUB[-5:], 'house and techno': CLUB[-5:], 'drum & bass': FAST}.get(kind, SLOW)
    hats = (tuple(EIGHTHS), tuple(EIGHTHS), tuple(SIXTEENTHS), QUARTERS if kind == 'rock' else OFFBEATS)
    basses = (None, None, (), tuple(EIGHTHS), pick(KICKS))
    return Style(kick, snare, hats[rng.integers(4)], (bpms[rng.integers(len(bpms))],),
                 rng.uniform(0, 0.1 if fast else 0.33) if rng.random() < 0.6 else 0.0,
                 pick({7: 0.25, 9: 0.25, 15: 0.25}) if rng.random() < 0.5 else (), basses[rng.integers(5)],
                 snare_level=rng.uniform(0.6, 1.5), hat_level=rng.uniform(0.3, 1.3), music=rng.uniform(0.8, 3),
                 noise=rng.uniform(0.005, 0.05), snare_hz=(190.0, 400.0)[rng.integers(2)], seed=seed, steps=16 * bars)


def random_styles(seed: int, count: int) -> dict:
    return {f'random {kind}': {str(number): random_style(kind, seed + number) for number in range(count)}
            for kind in ('hip-hop', 'reggaeton', 'rock', 'house and techno', 'drum & bass')}


def song(style: Style, bpm: float, seconds: float = 40.0) -> np.ndarray:
    rng = np.random.default_rng(style.seed * 1000 + int(bpm * 10))
    n = int(seconds * R)
    out = np.zeros(n + 5 * R, np.float32)     # room for the longest chord at the end
    t = np.arange(int(0.25 * R)) / R
    kick = np.sin(2 * np.pi * (50 * t - 80 / 30 * np.exp(-t * 30))) * np.exp(-t * 12)
    snare = (rng.normal(size=len(t)) * 0.5 + np.sin(2 * np.pi * style.snare_hz * t)) * np.exp(-t * 22) * 0.6
    hat = np.diff(rng.normal(size=len(t) + 1)) * np.exp(-t * 90) * 0.15
    step = 60.0 / bpm / 4

    def add(sound, at, level):
        at = int((at + rng.normal(0, 0.004)) * R)
        if 0 <= at < n:
            out[at:at + len(sound)] += (sound * level * rng.uniform(0.75, 1.1)).astype(np.float32)

    def note(midi, length, harmonics):
        lt = np.arange(int(length * R)) / R
        f = 440 * 2 ** ((midi - 69) / 12)
        tone = sum(np.sin(2 * np.pi * f * h * lt) / h for h in range(1, harmonics + 1))
        return tone * np.minimum(1, lt * 60) * np.minimum(1, (length - lt) * 40)

    roots = (45, 41, 48, 43)                    # Am F C G
    bass = {root: note(root - 12, step * 1.8, 3) * 0.25 for root in roots}
    pads = {root: sum(note(root + 12 + up, step * 15.5, 4) for up in (0, 7, 12)) * 0.03 for root in roots}
    voices = [note(m, step * length, 6) * 0.08 for m in (64, 67, 69, 72) for length in (1.5, 3, 5)]
    for bar in range(int(seconds / (step * 16)) + 1):
        root = roots[bar % 4]
        fill = bar % 4 == 3
        add(pads[root], bar * 16 * step, style.music)
        for i in range(16):
            at = (bar * 16 + i + (style.swing if i % 2 else 0)) * step
            place = (bar * 16 + i) % style.steps
            if place in style.kick:
                add(kick, at, 1.0)
            if place in (style.kick if style.bass is None else style.bass):
                add(bass[root], at, 1.0)
            if place in style.snare or (fill and i in (13, 15)):
                add(snare, at, style.snare_level)
            if place in style.ghosts:
                add(snare, at, 0.25)
            if i in style.hat:
                add(hat, at, style.hat_level * (1.0 if i % 4 == 0 else 0.7))
            if rng.random() < 0.18:             # a voice: anywhere on the grid, sometimes between
                add(voices[rng.integers(len(voices))], at + rng.choice((0, 0, step / 2)), style.music)
    out = out[:n]
    return (out / np.abs(out).max() * 0.8 + rng.normal(0, style.noise, n)).astype(np.float32)


def verdict(shown, bpm) -> str:
    for name, factor in (('right', 1), ('double', 2), ('half', 0.5)):
        if shown is not None and abs(shown / (bpm * factor) - 1) < 0.01:
            return name
    return 'other'


def table(groups) -> dict:
    """{group: {style: [(bpm, Tempo), …]}}"""
    return {group: {name: [(bpm, dsp.estimate_tempo(song(style, bpm))) for bpm in style.bpms]
                    for name, style in styles.items()} for group, styles in groups.items()}


def report(results, each=True):
    for group, styles in results.items():
        total = {}
        lines = []
        for name, songs in styles.items():
            counts = dict.fromkeys(('right', 'double', 'half', 'other', 'no hint', 'extra hint'), 0)
            wrong = []
            for bpm, tempo in songs:
                kind = verdict(tempo.bpm, bpm)
                counts[kind] += 1
                if kind != 'right':
                    wrong.append(f'{bpm:g}→{tempo.bpm:g}' if tempo.bpm else f'{bpm:g}→none')
                    if verdict(tempo.alternative, bpm) != 'right':
                        counts['no hint'] += 1
                elif tempo.alternative:
                    counts['extra hint'] += 1
            for key, value in counts.items():
                total[key] = total.get(key, 0) + value
            lines.append(f'  {name:22}' + ''.join(f'{v:11}' for v in counts.values()) + '  ' + ' '.join(wrong))
        print(f'{group:24}' + ''.join(f'{k:>11}' for k in total))
        if each:
            print('\n'.join(lines))
        print('  all                   ' + ''.join(f'{v:11}' for v in total.values()))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for title, groups in (('TUNE', TUNE), ('CHECK', CHECK)):
        print('=====', title)
        report(table(groups))
    print('===== RANDOM')
    report(table(random_styles(20_000, 50)), each=False)
