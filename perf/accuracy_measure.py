"""What ``accuracy.py`` measures, one function for each part: made-up music in, {name: number} and a list of what came out wrong back. Nothing is played or saved.

The usual measures of this field are used where they fit, so the numbers mean what others mean by them:
    tempo   Accuracy 1: within 4 % of the truth. Accuracy 2: also at 2, 3, 1/2 or 1/3 of it. And within 0.1 BPM, which mixing needs
    key     exact, and the MIREX score: 1 right, 0.5 a fifth away, 0.3 the relative key, 0.2 major instead of minor or the other way round
    voice   precision (of what was called a voice, how much is one) and recall (of the voice, how much was found), a tenth of a second at a time
"""
from __future__ import annotations

import functools
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy import fft

from tools.analyzer import dsp, logic
from tools.analyzer.live import chain, form, heard, knobs, mixer, voice
from tools.analyzer.live.stretch import Stretcher

import accuracy_sounds as sounds
from accuracy_sounds import BOOM_BAP, DEMBOW, HOUSE, RATE, ROCK, SWUNG, SYNCOPATED, TRAP, TWO_STEP, WALTZ, Song, song, steady, wandering

ALL = 'kshbm'


# ---------------------------------------------------------------- tempo

TEMPOS = (                          # (name, drums, BPM): plain ones with fractions, and the traps
    ('rock', ROCK, 101.25), ('rock', ROCK, 118.4), ('rock', ROCK, 133.33), ('rock', ROCK, 160.7), ('rock', ROCK, 127.96), ('rock', ROCK, 110.03),
    ('house', HOUSE, 119.9), ('house', HOUSE, 123.45), ('house', HOUSE, 139.8),
    ('boom bap', BOOM_BAP, 61.3), ('boom bap', BOOM_BAP, 72.6), ('boom bap', BOOM_BAP, 84.9), ('boom bap', BOOM_BAP, 93.7),
    ('swing', SWUNG, 82.35), ('swing', SWUNG, 91.8), ('swing', SWUNG, 97.15),
    ('syncopated 808', SYNCOPATED, 88.6), ('syncopated 808', SYNCOPATED, 104.45), ('syncopated 808', SYNCOPATED, 146.2),
    ('trap, half-time snare', TRAP, 132.75), ('trap, half-time snare', TRAP, 141.3), ('trap, half-time snare', TRAP, 155.55),
    ('dembow', DEMBOW, 92.3), ('dembow', DEMBOW, 98.65),
    ('drum & bass', TWO_STEP, 172.4), ('drum & bass', TWO_STEP, 177.85),
    ('3/4', WALTZ, 92.6), ('3/4', WALTZ, 118.25), ('3/4', WALTZ, 142.9), ('3/4', WALTZ, 174.3),
)
WANDERING = ((ROCK, 117.3, 0.01), (HOUSE, 124.0, 0.015), (BOOM_BAP, 90.4, 0.02))       # … and players without a click: so much faster at the end
SONG_S = 40.0


def made_for(drums, bpm: float, seconds: float = SONG_S, when=None, **more) -> Song:
    bars = max(4, int(seconds * bpm / 60 / drums.beats))
    return song(((bars, ALL),), when or steady(bpm), drums, **more)


def near(found: float | None, bpm: float, times=(1,), within: float = 0.04) -> bool:
    return found is not None and any(abs(found / (bpm * factor) - 1) <= within for factor in times)


def tempo(cases=TEMPOS, moving=WANDERING) -> tuple[dict, list]:
    off, wrong, one, two, exact, sure = [], [], 0, 0, 0, []
    for number, (name, drums, bpm) in enumerate(cases):
        said = dsp.estimate_tempo(made_for(drums, bpm, tonic=number % 12, seed=number).sound)
        found = said.bpm
        first, second = near(found, bpm), near(found, bpm, (1, 2, 3, 1 / 2, 1 / 3))
        one, two = one + first, two + second
        if second:
            factor = min((1, 2, 3, 1 / 2, 1 / 3), key=lambda factor: abs(found / (bpm * factor) - 1))
            off.append(abs(found / factor - bpm))
        exact += first and off[-1] <= 0.1
        if not first or off[-1] > 0.1:
            wrong.append(f'{name} at {bpm:g} BPM: heard as {found or "no beat"}, {"called sure" if said.octave_sure else "not sure"}')
        if logic.Result(Path(name), bpm=found, bpm_alternative=said.alternative, beat_strength=said.strength, beat_steady=said.steady, octave_sure=said.octave_sure,
                        bpm_slowest=said.changes and said.changes[0], bpm_fastest=said.changes and said.changes[1]).bpm_sure:
            sure.append(first)
    result = {'tempo_1': 100 * one / len(cases), 'tempo_2': 100 * two / len(cases), 'tempo_exact': 100 * exact / len(cases),
              'tempo_sure_right': 100 * sum(sure) / max(1, len(sure)),
              'tempo_off': float(np.median(off)), 'tempo_off_worst': max(off)}
    if moving:
        away = []
        for number, (drums, bpm, share) in enumerate(moving):
            beats = int(SONG_S * 2 * bpm / 60 / 4) * 4
            found = dsp.estimate_tempo(made_for(drums, bpm, SONG_S * 2, wandering(bpm, share, beats), seed=50 + number).sound).bpm
            away.append(100 * min(abs((found or 1e9) / (bpm * factor) - 1) for factor in (0.5, 1, 2)))
        result['tempo_moving_off'] = max(away)
    return result, wrong


# ---------------------------------------------------------------- key

def mirex(found: tuple[int, bool], truth: tuple[int, bool]) -> float:
    """1, 0.5, 0.3, 0.2 or 0 (the score of the yearly MIREX contest)."""
    apart = (found[0] - truth[0]) % 12
    if found == truth:
        return 1.0
    if found[1] == truth[1]:
        return 0.5 if apart in (5, 7) else 0.0
    if apart == 0:
        return 0.2
    return 0.3 if apart == (3 if truth[1] else 9) else 0.0


# name -> (what plays, chords, how far from 440 Hz: cents, one for each song in turn)
KEYS = {'key_plain': ('m', sounds.PLAIN, (0,)), 'key_drums': (ALL, sounds.PLAIN, (0,)), 'key_relative': (ALL, sounds.RELATIVE, (0,)),
        'key_detuned': (ALL, sounds.PLAIN, (-40, 40, -25, 25, 33, -33, 15))}


def key(groups=tuple(KEYS), tonics=range(12)) -> tuple[dict, list]:
    result, wrong, scores, tuning, sure = {}, [], [], [], []
    for group in groups:
        playing, chords, cents = KEYS[group]
        right = 0
        truths = [(tonic, minor) for minor in (False, True) for tonic in tonics]
        for number, truth in enumerate(truths):
            off = cents[number % len(cents)]
            made = song(((8, playing),), steady(112.0), (ROCK, SYNCOPATED)[number % 2], tonic=truth[0], minor=truth[1], chords=chords[truth[1]], cents=off, seed=number)
            found = dsp.estimate_key(made.sound)
            got = found.tonic, found.minor
            tuning.append(abs(found.tuning_cents - off))
            scores.append(mirex(got, truth))
            right += got == truth
            if logic.Result(Path(group), key=logic.key_name(*got), key_score=found.score, key_margin=found.margin, key_votes=found.votes).key_sure:
                sure.append(got == truth)
            if got != truth:
                wrong.append(f'{group[4:]}: {logic.key_name(*truth)} {f"{off:+d} cents " if off else ""}heard as {logic.key_name(*got)}')
        result[group] = 100 * right / len(truths)
    return {**result, 'key_mirex': float(np.mean(scores)), 'key_sure_right': 100 * sum(sure) / max(1, len(sure)),
            'key_tuning_worst': max(tuning)}, wrong


# ---------------------------------------------------------------- beats, bars, phrases

def _halves(calm: str = 'm') -> tuple:
    """The parts of a song of some four minutes: bars, what plays."""
    return (8, 'hm'), (16, ALL), (8, calm), (24, ALL), (8, calm), (16, ALL), (8, 'hm')


LONG_ONES = (                       # (name, drums, BPM, parts, s before the first bar, how much faster at the end)
    ('rock 93.7', ROCK, 93.7, _halves(), 0.0, 0.0),
    ('house 126.34', HOUSE, 126.34, ((8, 'kh'), (16, ALL), (16, 'hm'), (32, ALL), (16, 'm'), (32, ALL), (8, 'kh')), 0.4, 0.0),
    ('trap 141.3', TRAP, 141.3, ((8, 'm'), (16, ALL), (8, 'hm'), (32, ALL), (16, 'm'), (32, ALL), (16, 'hm'), (8, 'm')), 0.73, 0.0),
    ('boom bap 84.9', BOOM_BAP, 84.9, _halves('bm'), 1.1, 0.0),
    ('drum & bass 173.52', TWO_STEP, 173.52, ((16, 'hm'), (32, ALL), (16, 'm'), (48, ALL), (16, 'hm'), (32, ALL), (8, 'm')), 0.2, 0.0),
    ('odd intro 110.03', ROCK, 110.03, ((5, 'hm'), (16, ALL), (8, 'm'), (24, ALL), (8, 'hm'), (32, ALL), (8, 'm')), 0.31, 0.0),
)
SPEEDING = (('rock, 0.4 % faster at the end', ROCK, 117.3, _halves(), 0.0, 0.004), ('boom bap, 1 % faster', BOOM_BAP, 92.0, _halves(), 0.0, 0.01))
SURE_MS = 50.0                      # a grid that is called sure and is this far off ruins a mix


@functools.lru_cache(maxsize=2)
def long_song(name: str) -> tuple[Song, float | None, form.Form | None]:
    """(the song, the BPM the app shows, how the app thinks it is built)"""
    number, (_, drums, bpm, parts, lead, share) = next((n, one) for n, one in enumerate(LONG_ONES + SPEEDING) if one[0] == name)
    beats = sum(bars for bars, _ in parts) * drums.beats
    made = song(parts, wandering(bpm, share, beats), drums, tonic=(5 * number) % 12, minor=number % 2 == 0, lead=lead, seed=number + 7)
    shown = dsp.estimate_tempo(made.sound).bpm
    return made, shown, form.read(made.sound, shown)


def _from_grid(times: np.ndarray, first: float, step: float) -> np.ndarray:
    """ms: how late each of these times is beside the nearest line of a grid."""
    return ((times - first + step / 2) % step - step / 2) * 1000


def beats(names=tuple(one[0] for one in LONG_ONES), moving=tuple(one[0] for one in SPEEDING)) -> tuple[dict, list]:
    """The grid over whole songs, the bar lines and the phrases."""
    off, drift, counted, wrong, bars, sure = [], [], [], [], 0, 0
    right, real_edges, phrases, false = 0, 0, 0, 0
    for name in names:
        made, shown, built = long_song(name)
        if built is None:
            wrong.append(f'{name}: no grid at all')
            continue
        late = _from_grid(made.beats, built.first, built.bar / 4)
        off.extend(np.abs(late))
        drift.append(abs(float(np.polyfit(made.beats, late, 1)[0]) * 240))
        speed = 60 / np.diff(made.beats).mean()
        counted.append(240_000 * min(abs(shown / (speed * factor) - 1) for factor in (0.5, 1, 2)))
        bar = float(np.abs(_from_grid(made.bars, built.first, built.bar)).max())
        whole = abs(built.bar / float(np.diff(made.bars).mean()) - 1) < 0.01            # counted twice as fast, its bars are half as long
        bars, sure = bars + (bar < SURE_MS and whole), sure + built.one_sure
        false += (built.one_sure and bar >= SURE_MS) or (built.grid_sure and np.abs(late).max() >= SURE_MS)
        if not whole:
            wrong.append(f'{name}: counted at {built.bpm:.1f} BPM, so its bars are not the real ones')
        elif bar >= SURE_MS:
            wrong.append(f'{name}: the bar lines are {bar:.0f} ms off{" and called sure" if built.one_sure else ""}')
        real = made.bars[made.parts]
        found = [built.at(bar) for bar, _strength in built.marks[:len(real)]]           # (as many as there are: the clearest ones)
        hits = [min((abs(edge - one) for one in found), default=9.0) < built.bar / 2 for edge in real]
        right, real_edges = right + sum(hits), real_edges + len(real)
        phrase = round((built.at(built.phrase) - made.bars[made.parts[0]]) / built.bar) % 8 == 0
        phrases += phrase
        false += built.phrase_sure and not phrase
        if not phrase or not all(hits):
            wrong.append(f'{name}: {sum(hits)} of {len(real)} parts found, phrases {"right" if phrase else "wrong"}{", sure" if built.phrase_sure else ""}')
    for name in moving:
        made, shown, built = long_song(name)
        worst = float(np.abs(_from_grid(made.beats, built.first, built.bar / 4)).max()) if built is not None else 0.0
        if built is not None and built.grid_sure and worst >= SURE_MS:
            false += 1
            wrong.append(f'{name}: called sure, and {worst:.0f} ms off')
    count = len(names)
    return {'beat_off': float(np.median(off)), 'beat_off_worst': float(max(off)), 'beat_drift': max(drift), 'beat_drift_bpm': max(counted),
            'bar_right': 100 * bars / count, 'bar_sure': 100 * sure / count, 'part_found': 100 * right / real_edges,
            'phrase_right': 100 * phrases / count, 'false_sure': float(false)}, wrong


# ---------------------------------------------------------------- voice

VOICES = (                          # (drums, BPM, the voice's pitch in Hz, dB beside the beat (both on average), where somebody sings)
    (TRAP, 141.3, 118.0, 1.0, ((6.0, 9.1), (9.9, 12.8), (13.8, 15.2), (22.0, 25.4), (26.1, 29.0), (30.3, 32.5))),
    (ROCK, 104.0, 205.0, -1.0, ((4.5, 7.2), (8.4, 11.0), (17.5, 21.2), (22.3, 24.0), (33.0, 37.0))),
    (HOUSE, 124.0, 240.0, -4.0, ((10.0, 13.5), (15.0, 18.2), (27.0, 29.1), (30.2, 33.7))),
    (BOOM_BAP, 88.0, 98.0, -2.0, ((2.0, 5.5), (6.2, 9.9), (10.6, 14.0), (20.5, 24.2), (25.0, 28.8), (29.5, 31.0))),
)
SOFTER = -12.0                      # dB: … and the same once more as a voice far behind the music, where not all of it can be found
EDGE_S = 0.15                       # so near to the beginning or end of a line nothing is counted: a step there is half voice, half none


def voice_found(cases=VOICES, softer=(0.0, SOFTER)) -> tuple[dict, list]:
    wrong, alone, counted = [], [], {less: np.zeros(3) for less in softer}
    for number, (drums, bpm, pitch, loud, lines) in enumerate(cases):
        beat = made_for(drums, bpm, SONG_S, tonic=(7 * number) % 12, minor=number % 2 == 0, seed=100 + number)
        stereo = sounds.wide(beat, number) * 0.6
        alone.append(float((voice.read(stereo) >= voice.YES).mean()))
        sung, real = sounds.voices(len(stereo) / RATE, lines, pitch, number)
        sung *= stereo.std() / sung[sung != 0].std()
        for less, counts in counted.items():
            said = voice.read((stereo + 10 ** ((loud + less) / 20) * sung[:, None]).astype(np.float32)) >= voice.YES
            middle = (np.arange(len(said)) + 0.5) * voice.STEP_S
            truth = np.any([(middle > begin) & (middle < end) for begin, end in real], axis=0)
            clear = np.all([np.abs(middle - edge) > EDGE_S for edge in real.ravel()], axis=0)
            found = np.array([(flags & clear).sum() for flags in (said & truth, said, truth)])
            counts += found
            wrong.append(f'voice {number + 1} at {loud + less:+.0f} dB: {100 * found[0] / max(1, found[1]):.0f} % of what was called a voice is one, '
                         f'{100 * found[0] / found[2]:.0f} % of the voice was found')
    result = {'voice_alone': 100 * float(np.mean(alone))}
    for less, (hit, called, there) in counted.items():
        name = 'voice_soft' if less else 'voice'
        result |= {f'{name}_precision': 100 * float(hit) / max(1.0, float(called)), f'{name}_recall': 100 * float(hit / there)}
    return result, wrong


# ---------------------------------------------------------------- stretching

STRETCH_RATE, BENDS = 48000, (-12, -6, -2, 2, 6, 12)


def stretched(sound: np.ndarray, speed: float, rate: int = STRETCH_RATE, block: int = 1024) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(what comes out, its sample numbers, the places in the song that these belong to)"""
    stretcher, fed, made, count, at = Stretcher(rate, 0.0, lambda at: speed), 0, [], [], []
    both = np.repeat(sound[:, None], 2, axis=1).astype(np.float32)
    while True:
        want = stretcher.wants(block)
        stretcher.feed(both[fed:fed + want])
        fed = min(len(both), fed + want)
        stretcher.ended = fed >= len(both)
        count.append(sum(map(len, made)))
        at.append(stretcher.at)
        made.append(stretcher.take(block)[:, 0])
        if len(made[-1]) < block:
            return np.concatenate(made), np.array(count), np.array(at)


def _cents(sound: np.ndarray, tones) -> list[float]:
    """How far the strongest tone near each of these (Hz) is from it, in hundredths of a half step."""
    size, found = 1 << 20, []
    power = np.abs(np.fft.rfft(sound * np.blackman(len(sound)), size))
    for hertz in tones:
        low, high = (int(hertz * 2 ** (side / 12) * size / STRETCH_RATE) for side in (-0.5, 0.5))
        peak = low + int(power[low:high].argmax())
        a, b, c = np.log(power[peak - 1:peak + 2])              # (the top of a curve through the three highest points)
        found.append(1200 * float(np.log2((peak + 0.5 * (a - c) / (a - 2 * b + c)) * STRETCH_RATE / size / hertz)))
    return found


def _hits(seconds: float) -> tuple[np.ndarray, np.ndarray]:
    """(snares of a low body and a noise, over a bass, when they are)"""
    rng, rate = np.random.default_rng(5), STRETCH_RATE
    t = np.arange(int(0.15 * rate)) / rate
    hit = (rng.normal(size=len(t)) * 0.35 + np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 28) * 0.6
    sound, when = 0.15 * np.sin(2 * np.pi * 48 * np.arange(int(seconds * rate)) / rate), np.arange(0.5, seconds - 0.5, 0.437)
    for at in when:
        start = int(at * rate)
        sound[start:start + len(hit)] += hit
    return sound, when


def _rise_ms(sound: np.ndarray, near: int) -> tuple[float, float]:
    """(ms from a tenth to half of a hit's loudest moment, that loudest moment), looked at above the bass and every 0.25 ms."""
    step = STRETCH_RATE // 4000
    part = np.diff(sound[near - 40 * 48:near + 30 * 48], prepend=sound[near - 40 * 48 - 1])
    loud = np.sqrt(np.square(part[:len(part) // step * step]).reshape(-1, step).mean(axis=1))
    loud = np.convolve(loud, np.ones(4) / 4, mode='same')
    top = int(loud.argmax())
    begin = np.flatnonzero(loud[:top + 1] < 0.1 * loud[top])
    half = np.flatnonzero(loud[:top + 1] >= 0.5 * loud[top])
    return (float(half[0]) - (float(begin[-1]) if len(begin) else 0.0)) * 0.25, float(loud[top])


def stretching(bends=BENDS) -> tuple[dict, list]:
    rate, seconds, tones = STRETCH_RATE, 8.0, (55.0, 220.0, 659.26, 1760.0)
    t = np.arange(int(seconds * rate)) / rate
    chord = sum(0.2 * np.sin(2 * np.pi * hertz * t + number) for number, hertz in enumerate(tones))
    drums, when = _hits(seconds)
    before = [_rise_ms(drums, int(at * rate)) for at in when]
    cents, long, level, smear, softer, said = [], [], [], [], [], []
    for bend in bends:
        speed = 1 + bend / 100
        out, _count, _at = stretched(chord, speed)
        cents.extend(map(abs, _cents(out[rate // 4:-rate // 4], tones)))
        long.append(1000 * abs(len(out) - len(chord) / speed) / rate)
        level.append(abs(20 * np.log10(out[rate // 2:-rate // 2].std() / chord[rate // 2:-rate // 2].std())))
        out, count, at = stretched(drums, speed)
        after = [_rise_ms(out, int(np.interp(place, at, count))) for place in when]
        smear.append(float(np.mean([b[0] - a[0] for a, b in zip(before, after)])))
        softer.append(float(np.mean([20 * np.log10(a[1] / b[1]) for a, b in zip(before, after)])))
        said.append(f'{bend:+d} %: hits start {smear[-1]:.2f} ms slower and are {softer[-1]:.2f} dB softer')
    return {'stretch_cents': max(cents), 'stretch_long': max(long), 'stretch_level': max(level), 'stretch_smear': max(smear), 'stretch_softer': max(softer)}, said


# ---------------------------------------------------------------- beat on beat, from the mixer's own sound

def _pair_song(name: str, drums, bpm: float, seed: int, lead: float, minor: bool) -> Song:
    """About a minute and a half."""
    bars = max(6, round(bpm / 60 * 90 / drums.beats / 8))
    parts = ((8, 'hm'), (8 * (bars // 2 - 1), ALL), (8, 'm'), (8 * (bars - bars // 2 - 1), ALL))
    return song(parts, steady(bpm), drums, tonic=9 if minor else 0, minor=minor, lead=lead, seed=seed)


PAIRS = (                           # two songs each (name, drums, BPM) and the presets tried with them
    (('rock 118.4', ROCK, 118.4), ('house 123.45', HOUSE, 123.45), (knobs.BLEND, knobs.FILTER, knobs.OPEN, knobs.DROP)),
    (('boom bap 93.7', BOOM_BAP, 93.7), ('syncopated 88.6', SYNCOPATED, 88.6), (knobs.BLEND, knobs.FADE)),
    (('trap 141.3', TRAP, 141.3), ('trap 149.1', TRAP, 149.1), (knobs.LAYERS, knobs.FILTER)),
    (('boom bap 87.15', BOOM_BAP, 87.15), ('drum & bass 173.52', TWO_STEP, 173.52), (knobs.BLEND,)),
)


class _Ready:
    """A decoder whose song is in memory, in place of ffmpeg's."""
    songs: dict[str, np.ndarray] = {}
    error, details, decoded = None, '', True

    def __init__(self, path, _rate, start=0.0):
        self._sound, self._at = self.songs[str(path)][round(start * RATE):], 0

    def start(self):
        return self

    def available(self) -> int:
        return (len(self._sound) - self._at) * mixer.FRAME_BYTES

    @property
    def finished(self) -> bool:
        return self._at >= len(self._sound)

    def read(self, most: int) -> bytes:
        piece = self._sound[self._at:self._at + most // mixer.FRAME_BYTES]
        self._at += len(piece)
        return piece.astype('<f4').tobytes()

    def stop(self):
        self._at = len(self._sound)


class _Ears:
    """What the planner knows of the songs, without the app's own file."""

    def __init__(self, known: dict):
        self._known = known

    def find(self, path, _bpm):
        return self._known[str(path)]


def _known(name: str, made: Song, side: int) -> tuple[SimpleNamespace, chain.Sketch]:
    """A song as the set's player has it: the BPM, the key and the bars as the app finds them, not as they are. It will be played on one side only."""
    _Ready.songs[name] = made.sound[:, None] * np.array([side == 0, side == 1], np.float32)
    shown, key_ = dsp.estimate_tempo(made.sound).bpm, dsp.estimate_key(made.sound)
    step, seconds = round(heard.LEVEL_S * RATE), len(made.sound) / RATE
    levels = np.sqrt(np.square(made.sound[:len(made.sound) // step * step]).reshape(-1, step).mean(axis=1))
    entry = SimpleNamespace(path=Path(name), missing=False, result=SimpleNamespace(
        bpm=shown, key=logic.key_name(key_.tonic, key_.minor), camelot=logic.camelot(key_.tonic, key_.minor), energy=5.0))
    return entry, chain.Sketch(seconds, *heard._shape(levels, seconds), shown, form.read(made.sound, shown), np.zeros(int(seconds / voice.STEP_S) + 1, np.float32))


LOOK_MS, ALIKE = 45, 0.55           # a beat is looked for so far around its place, and has to sound so much like the song there (0..1)

AFTER_S = 0.5                       # s: the beat with which the next song goes on alone counts too (a drop lands on it); after it that song glides to its own speed


def _transition(one, other, mix) -> tuple[np.ndarray, list]:
    """(what the mixer makes of a transition, from a second before it; for each of both songs: at which moments of it the song is where). One song is only on the
    left and the other only on the right, so each can be heard by itself in the very same sound."""
    stream = mixer.MixStream(mixer.Song(1, one.path), mix.out_at - 1, RATE, decoder=_Ready).start()
    stream.set_next(mixer.Song(2, other.path), mix)
    made, size, nothing, places = [], 0, 0, ([], [])
    while size < (mix.seconds + AFTER_S + 1.5) * RATE:
        data = stream.read(1024 * mixer.FRAME_BYTES)
        nothing = 0 if data else nothing + 1
        if nothing > 100:                           # (now and then it has to gather a little first)
            raise RuntimeError('the mixer gives nothing')
        made.append(np.frombuffer(data, '<f4').reshape(-1, 2))
        place = stream.where(size / RATE)
        for key_, second in ((place.key, place.at), (place.other, place.other_at)):
            if key_:
                places[key_ - 1].append((size / RATE, second))
        size += len(made[-1])
    stream.stop()
    return np.concatenate(made), [np.array(each).T for each in places]


def _only_hits(sound: np.ndarray) -> np.ndarray:
    """The sounds above the chords (2000 to 9000 Hz), where a drum's beginning is sharp and nothing else repeats within a few ms."""
    size = fft.next_fast_len(len(sound), True)
    hertz = fft.rfftfreq(size, 1 / RATE)
    return fft.irfft(fft.rfft(sound, size) * np.interp(hertz, (2000, 2800, 8000, 9500), (0, 1, 1, 0)), size)[:len(sound)]


def _beats_heard(made: Song, own: np.ndarray, sound: np.ndarray, places: np.ndarray, seconds: float) -> dict[int, float]:
    """{number of the beat in the song: when it is heard (s)}, found by laying the song's own sound at each beat over what came out.
    ``own``: the hits of that sound."""
    out, (when, at) = _only_hits(sound), places
    look, size, found = round(LOOK_MS / 1000 * RATE), round(0.07 * RATE), {}
    lead = round(0.01 * RATE)                       # a little of what is before the beat too
    for number, beat in enumerate(made.beats):
        if not at[0] < beat < at[-1]:
            continue
        place = float(np.interp(beat, at, when))
        begin, start = round(place * RATE) - lead, round(beat * RATE) - lead
        if not 1.0 <= place <= 1.0 + seconds + AFTER_S or begin < look or begin + look + size > len(out) or start < 0:
            continue
        piece = own[start:start + size]
        room = out[begin - look:begin + look + size]
        loud = np.sqrt(np.convolve(room ** 2, np.ones(size), 'valid') * (piece ** 2).sum()) + 1e-9
        alike = np.correlate(room, piece, 'valid') / loud
        best = int(alike.argmax())
        if alike[best] >= ALIKE and np.abs(room[best:best + size]).max() > 0.003 and 0 < best < len(alike) - 1:
            found[number] = (begin - look + best + lead) / RATE
    return found


def playback(pairs=PAIRS) -> tuple[dict, list]:
    off, ends, planned, said, count = [], [], [], [], 0
    for number, (one, other, kinds) in enumerate(pairs):
        songs = [_pair_song(*each, seed=20 + 2 * number + side, lead=0.3 + 0.4 * side, minor=number % 2 == 0) for side, each in enumerate((one, other))]
        known, hits = [_known(each[0], made, side) for side, (each, made) in enumerate(zip((one, other), songs))], [_only_hits(made.sound) for made in songs]
        planner = chain.Planner(ears=_Ears({str(entry.path): sketch for entry, sketch in known}))
        entries = [entry for entry, _ in known]
        for kind in kinds:
            mix = planner.chosen(entries, [knobs.How()], knobs.How(kind))
            name = f'{one[0]} into {other[0]}, {kind}'
            count += 1
            if mix is None or not mix.on_beat:
                said.append(f'{name}: not planned beat on beat')
                continue
            sound, places = _transition(entries[0], entries[1], mix)
            heard_ = [_beats_heard(made, hits[side], sound[:, side], places[side], mix.seconds) for side, made in enumerate(songs)]
            first, second = (np.array(sorted(each.values())) for each in heard_)
            if len(first) < 8 or not len(second):
                said.append(f'{name}: too few beats to be heard ({len(first)} and {len(second)})')
                continue
            # the line through the first song's beats stands for it also where it is soft already
            numbers = np.array(sorted(heard_[0]))
            step, begin = np.polyfit(numbers, first, 1)
            away = _from_grid(second, begin, step / max(1, round(step / float(np.median(np.diff(second))))))      # (one of them may count twice as fast)
            off.extend(np.abs(away))
            moved = float(np.mean(away[-4:]) - np.mean(away[:4])) if len(away) >= 8 else 0.0
            ends.append(abs(moved))
            planned.append(kind)
            said.append(f'{name}: {len(away)} beats, middle {np.median(away):+.1f} ms, worst {np.abs(away).max():.2f} ms, from start to end {moved:+.1f} ms')
        for each in (one, other):
            _Ready.songs.pop(each[0], None)
    return {'mix_on_beat': 100 * len(planned) / count, 'mix_off': float(np.median(off)), 'mix_off_most': float(np.quantile(off, 0.95)), 'mix_off_worst': float(max(off)),
            'mix_drift': max(ends)}, said
