"""The math behind BPM & Key: tempo and musical key from audio samples.

Pure numpy: no files, no programs, no window code. Input is mono float32 audio at ``RATE``.

Tempo
    1. An onset curve ("how much new sound starts here") from the spectrogram: energy per
       log-spaced band, log-compressed, frame-to-frame increase summed over the bands.
    2. Its autocorrelation shows how often the pattern repeats. Every tempo from 50 to 220 BPM
       is scored by the autocorrelation at its beat length, weighted towards ~120 BPM (so a
       128 BPM song isn't called 64 or 256).
    3. Half or double? The drums decide (``_drums``), then where songs usually are (``_octave``).
    4. The winner is refined to 0.01 BPM by measuring how strongly the whole song pulses at
       that exact speed (a Fourier sum over the full onset curve, plus its 2nd–4th multiples).

Key
    1. A chromagram: the spectrum (A1 to ~B6) folded into the 12 pitch classes, after
       measuring how far the recording is tuned away from A = 440 Hz.
    2. The 12 values are compared (correlation) with 24 key profiles, the expected share of
       each pitch class in every major and minor key. The best match is the key.
       Profiles: Ibrahim Sha'ath's (KeyFinder), tuned for recorded music.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

RATE = 22050
MIN_SECONDS = 4.0

# --- tempo settings ---
ONSET_SIZE, ONSET_HOP = 1024, 256          # 46 ms frames, 86 per second
FPS = RATE / ONSET_HOP
ONSET_REGIONS = ((0, 200), (200, 2500), (2500, 1e9))   # Hz: low, middle, high sounds
BPM_LOW, BPM_HIGH = 50.0, 220.0
PRIOR_CENTER, PRIOR_OCTAVES = 120.0, 1.0   # preference for tempos near 120 BPM (log-Gaussian)
NO_BEAT = 0.1                              # beat repeats less clearly than this: no BPM
ALSO_RATIO = 0.4                           # half/double tempo scoring this share of the winner → "could also be"
ALSO_LOW, ALSO_HIGH = 70.0, 185.0          # … if it is a usual song tempo
HALF_LOW = 80.0                            # a song with a half-speed beat is shown at half speed down to this BPM: 75 counts as 150 (trap)
USUAL_FROM, USUAL_TO = 130.0, 160.0        # where such a song belongs without another sign
FAST_TO = 181.0                            # no song is faster than this: it is counted at half
SNARE_FLOOR, SNARE_LATER, KICK_STEADY = 0.35, 2.0, 0.5         # see _drums; the rest measured on tests/patterns.py (docs/tools.md)
SNARE_CLEAR, SNARE_NEVER = 0.45, 0.15
SNARE_REAL, KICK_REAL, KICK_EVEN = 0.42, 0.64, 0.9
DEMBOW_FROM, DEMBOW_KICK = 0.2, 0.45
TRUE_FROM, TRUE_TO = 60.0, 185.0           # BPM: where a better speed is looked for (_true_speed) …
TRUE_SECONDS = 300.0                       # … in so much of a song
TRUE_BETTER, TRUE_LEAST = 7.0, 0.03        # it must explain so many times more of the onsets, and this share at least. Of 46 songs 7 were wrong:
#                                            12 times and more; right ones 1.4 at most, and up to 4.2 with a triplet feel or in 6/8
TRUE_HALF = 0.85                           # its double is taken if that explains nearly as much
STEADY_PARTS, STEADY_WITHIN = 15.0, 0.004  # seconds a part has at least, and how close its tempo is to the song's
PART_SECONDS, MOST_PARTS = 20.0, 8         # a song is heard in 3 to 8 parts to see if its tempo changes …
CHANGE_WITHIN = 0.10                       # … by up to this share
CHANGE_SHOWN = 0.025                       # fastest part this much faster than the slowest: the tempo changes
PART_BEAT = 0.25                           # a part whose beat repeats less clearly has no say (a breakdown)
MIN_FLUX = 0.2                             # average onset strength below this: no beat at all

# --- energy settings ---
PUSH_LOW, PUSH_HIGH = -42.0, -6.0          # dB (see _push): a held chord, and the hardest of the songs it was measured on

# --- key settings ---
KEY_SIZE, KEY_HOP = 16384, 4096            # 0.74 s frames: 1.35 Hz per bin
KEY_LOW_HZ, KEY_HIGH_HZ = 52.0, 2000.0
KEY_PARTS = 6                              # so many parts of a song say which key they are in

# Sha'ath profiles, index 0 = the key's tonic (C for C major / C minor).
MAJOR_PROFILE = np.array([6.6, 2.0, 3.5, 2.3, 4.6, 4.0, 2.5, 5.2, 2.4, 3.7, 2.3, 3.4])
MINOR_PROFILE = np.array([6.5, 2.7, 3.5, 5.4, 2.6, 3.5, 2.5, 5.2, 4.0, 2.7, 4.3, 3.2])


@dataclass
class Tempo:
    bpm: float | None          # None: no steady beat
    strength: float            # 0..1, how clearly the beat repeats
    alternative: float | None  # half or double tempo that scored almost as well
    changes: tuple[float, float] | None = None     # slowest and fastest part, when the tempo is not steady
    octave_sure: bool = False  # the drums, or where such songs usually are, say that it is not the alternative
    steady: float = 0.0        # 0..1, how many parts of the song have exactly this tempo


@dataclass
class Key:
    tonic: int | None          # pitch class 0 = C … 11 = B; None: no pitched sound
    minor: bool
    score: float               # correlation of the best key, -1..1
    margin: float              # best minus runner-up
    runner_up: tuple[int, bool] | None
    tuning_cents: float        # how far the recording is from A = 440 Hz
    votes: float = 0.0         # 0..1, how many parts of the song have this key by themselves


# ---------------------------------------------------------------- helpers

def _spectra(signal: np.ndarray, size: int, hop: int, chunk: int = 512):
    """Magnitude spectra of Hann-windowed frames, a block of frames at a time (keeps memory low)."""
    if len(signal) < size:
        signal = np.pad(signal, (0, size - len(signal)))
    frames = sliding_window_view(signal, size)[::hop]
    window = np.hanning(size).astype(np.float32)
    for start in range(0, len(frames), chunk):
        yield np.abs(np.fft.rfft(frames[start:start + chunk] * window, axis=1)).astype(np.float32)


def _band_matrix(size: int, bands: int = 36, low: float = 30.0, high: float = 10000.0):
    """(bands × bins) 0/1 matrix grouping FFT bins into log-spaced bands, and each band's centre in Hz."""
    freqs = np.fft.rfftfreq(size, 1 / RATE)
    edges = np.geomspace(low, high, bands + 1)
    index = np.searchsorted(edges, freqs) - 1
    matrix = np.zeros((bands, len(freqs)), np.float32)
    inside = (index >= 0) & (index < bands)
    matrix[index[inside], np.nonzero(inside)[0]] = 1.0
    used = matrix.sum(axis=1) > 0
    return matrix[used], np.sqrt(edges[:-1] * edges[1:])[used]


def _interp(values: np.ndarray, positions: np.ndarray) -> np.ndarray:
    return np.interp(positions, np.arange(len(values)), values, right=0.0)


def _snapped(bpm: float) -> float:
    """Most produced music is at a whole number of BPM."""
    return float(round(bpm)) if abs(bpm - round(bpm)) < 0.05 else bpm


# ---------------------------------------------------------------- tempo

def onset_curves(signal: np.ndarray) -> np.ndarray:
    """``first_pass`` without the push."""
    return first_pass(signal)[0]


def first_pass(signal: np.ndarray) -> tuple[np.ndarray, float]:
    """(onset curves, push), both from one look at the spectrogram: it is most of the work, and tempo and energy need the same one.

    Onset curves: (3 × frames, FPS per second) how much new sound starts in each of the ONSET_REGIONS: mean 0, std 1 (or all 0).

    Low (kick, bass), middle (snare, voices) and high sounds (hi-hats) each get an equal say.
    Otherwise hi-hats, which cover most of the bands, outvote the kick and snare that people
    actually feel as the beat, and slow songs come out at double speed.

    Push: how much sound is added from frame to frame, on average, in dB: every band's increase, weighted as the ear hears it (A-weighting), so
    deep bass does not drown the rest. A held chord adds nothing however loud it is; and unlike plain loudness, which is the same for most modern
    songs, it still tells those apart."""
    bands, centers = _band_matrix(ONSET_SIZE)
    freqs = np.square(np.fft.rfftfreq(ONSET_SIZE, 1 / RATE))
    ear = 1.2589 * 12194.0 ** 2 * freqs ** 2 / ((freqs + 20.6 ** 2) * np.sqrt((freqs + 107.7 ** 2) * (freqs + 737.9 ** 2)) * (freqs + 12194.0 ** 2))
    weighted = (bands * ear).T.astype(np.float32)
    logs, added, frames, last = [], 0.0, 0, None
    for block in _spectra(signal, ONSET_SIZE, ONSET_HOP):
        logs.append(np.log1p(100.0 * (block @ bands.T)))
        levels = block @ weighted
        steps = np.diff(levels, axis=0, **({} if last is None else {'prepend': last}))
        added, frames, last = added + float(np.maximum(steps, 0.0).sum()), frames + len(steps), levels[-1:]
    full = np.sqrt(np.square(np.hanning(ONSET_SIZE)).sum() * ONSET_SIZE / 2)       # so that the level does not depend on the frame's size
    push = 20 * np.log10(max(1e-6, added / max(1, frames) / full))
    energy = np.concatenate(logs)
    flux = np.maximum(np.diff(energy, axis=0), 0.0)
    if flux.sum(axis=1).mean() < MIN_FLUX:          # a steady tone or near-silence: nothing starts
        return np.zeros((len(ONSET_REGIONS), len(flux))), push
    width = int(FPS * 0.5) | 1
    curves = np.zeros((len(ONSET_REGIONS), len(flux)))
    for curve, (low, high) in zip(curves, ONSET_REGIONS):
        part = flux[:, (centers >= low) & (centers < high)].sum(axis=1)
        # Remove slow loudness changes (half-second moving average), keep the peaks.
        part = np.maximum(part - np.convolve(part, np.ones(width) / width, mode='same'), 0.0)
        std = part.std()
        if std > 1e-9:
            curve[:] = (part - part.mean()) / std
    return curves, push


def _together(curves: np.ndarray) -> np.ndarray:
    """The regions added up to one onset curve, mean 0, std 1."""
    curve = curves.sum(axis=0)
    std = curve.std()
    return curve / std if std > 1e-9 else np.zeros_like(curve)


def _autocorrelation(curve: np.ndarray) -> np.ndarray:
    n = len(curve)
    spectrum = np.fft.rfft(curve, 2 * n)
    acf = np.fft.irfft(spectrum * np.conj(spectrum))[:n]
    return acf / acf[0] if acf[0] > 0 else np.zeros(n)


def _pulse(curve: np.ndarray, bpms: np.ndarray, harmonics: int = 4, size: int = 1 << 20) -> np.ndarray:
    """How strongly the whole curve repeats at each tempo (Fourier magnitude + its multiples).
    One long zero-padded FFT gives 0.005 BPM steps (enough for songs up to ~3 hours)."""
    magnitude = np.abs(np.fft.rfft(curve[:size], size))
    total = np.zeros(len(bpms))
    for k in range(1, harmonics + 1):
        total += _interp(magnitude, bpms * k / 60.0 / FPS * size) / k
    return total


def _fourier_tempogram(curve: np.ndarray, bpms: np.ndarray) -> np.ndarray:
    """Average strength of each tempo in ~12 s windows (Fourier magnitude of the onset curve)."""
    size, hop, nfft = 1024, 256, 16384
    if len(curve) < size:
        curve = np.pad(curve, (0, size - len(curve)))
    windows = sliding_window_view(curve, size)[::hop] * np.hanning(size)
    magnitude = np.abs(np.fft.rfft(windows, nfft, axis=1)).mean(axis=0)
    bins = bpms / 60.0 / FPS * nfft
    return _interp(magnitude, bins)


def _drums(curves: np.ndarray, bpm: float) -> str:
    """What the drums say about ``bpm``: 'slow' (it is really twice the beat, as hip-hop and reggaeton often look), 'fast' (these are real beats) or ''.

    The snare tells: it plays on every second beat, so at the right speed its pattern repeats after two beats. If it repeats after four and hardly
    after two, these are half beats. The snare is what is heard in the middle and the high sounds at once and not in the low ones (hi-hats are only
    high; the kick is low). A kick on every one of these beats (house, techno) says they are real beats; so does a snare that repeats well after two.
    A steady kick that repeats better after two, with a snare that repeats a little after both, is a dembow at twice its speed."""
    low, middle, high = np.maximum(curves, 0.0)
    snare = np.maximum(np.sqrt(middle * high) - low, 0.0)
    beat = 60.0 * FPS / bpm

    def again(curve, beats):            # how well the curve matches itself this many beats later
        return float(_interp(curve, beats * beat + np.arange(-1.0, 1.1, 0.5)).max())

    acf = _autocorrelation(np.convolve(snare - snare.mean(), [0.25, 0.5, 0.25], mode='same'))
    two, four = again(acf, 2), again(acf, 4)
    acf = _autocorrelation(np.convolve(curves[0] + curves[1], [0.25, 0.5, 0.25], mode='same'))
    kick, kick_two = again(acf, 1), again(acf, 2)
    if four >= SNARE_CLEAR and two < SNARE_NEVER:
        return 'slow'
    if four >= SNARE_FLOOR and four >= SNARE_LATER * two and not (kick >= KICK_STEADY and kick >= KICK_EVEN * kick_two):
        return 'slow'
    if DEMBOW_FROM <= two < SNARE_REAL and kick >= DEMBOW_KICK and kick < KICK_EVEN * kick_two:
        return 'slow'
    if two >= SNARE_REAL or (kick >= KICK_REAL and kick >= KICK_EVEN * kick_two):
        return 'fast'
    return ''


def _octave(curves: np.ndarray, bpm: float, other: float | None) -> tuple[float, float | None, bool]:
    """(the tempo, its half or double if that is worth a word, whether it is clear which of the two it is). ``other``: the one that scored nearly as well.
    First the drums decide, then where songs usually are: 75 counts as 150, as DJ programs have it, and never the other way round."""
    upper = max(bpm, other or 0.0)
    lower = upper / 2
    if upper > FAST_TO:                                 # 220: nobody counts that fast, the hi-hats do
        return lower, upper, _drums(curves, upper) != 'fast'
    if other is None and bpm < 100.0:
        return bpm, None, True                          # nothing else is likely
    drums = _drums(curves, upper)
    if drums == 'slow' and lower >= BPM_LOW:
        return (lower, upper, True) if lower >= HALF_LOW else (upper, lower, upper >= USUAL_FROM)
    if drums == 'fast':
        return upper, other and lower, True
    if upper <= USUAL_TO:
        if other is not None and lower < HALF_LOW:
            return upper, lower, True
        return bpm, other, other is None or (bpm == upper and lower < 85.0)
    return bpm, other or lower, False                   # 175 or 87, and nothing to tell: said so


def _steady(curve: np.ndarray, bpm: float) -> float:
    """How many parts of the song have exactly this tempo by themselves. Made music keeps it, whatever else is unclear about the beat."""
    near = np.arange(bpm * 0.9, bpm * 1.1, 0.02)
    parts = np.array_split(curve, max(3, min(MOST_PARTS, int(len(curve) / FPS // STEADY_PARTS))))
    return float(sum(abs(near[int(np.argmax(_pulse(part, near, size=1 << 17)))] / bpm - 1) < STEADY_WITHIN for part in parts) / len(parts))


def _changes(curve: np.ndarray, bpm: float) -> tuple[float, float, float] | None:
    """The slowest, the middle and the fastest tempo, when the parts of a song disagree clearly; None for a steady
    song. Only changes of up to CHANGE_WITHIN are seen."""
    count = min(int(len(curve) / FPS // PART_SECONDS), MOST_PARTS)
    if count < 3:
        return None
    near = np.arange(bpm * (1 - CHANGE_WITHIN), bpm * (1 + CHANGE_WITHIN), 0.02)
    tempos = []
    for part in np.array_split(curve, count):
        peak = int(np.argmax(_pulse(part, near, size=1 << 17)))
        acf = _autocorrelation(np.convolve(part, [0.25, 0.5, 0.25], mode='same'))
        clear = float(_interp(acf, 60.0 * FPS / near[peak] + np.arange(-1.0, 1.1, 0.5)).max()) >= PART_BEAT
        tempos.append(float(near[peak]) if clear and 0 < peak < len(near) - 1 else None)
    # One odd part is a mistake; a real change shows in two parts next to each other (or runs through all of them).
    agreed = [tempo for number, tempo in enumerate(tempos) if tempo is not None and any(
        other is not None and abs(other / tempo - 1) < CHANGE_SHOWN
        for other in tempos[max(0, number - 1):number] + tempos[number + 1:number + 2])]
    if len(agreed) < 3 or max(agreed) / min(agreed) - 1 < CHANGE_SHOWN:
        return None
    return min(agreed), sorted(agreed)[len(agreed) // 2], max(agreed)


def estimate_tempo(signal: np.ndarray, heard=None) -> Tempo:
    """The tempo in BPM (50–220), refined to 0.01 BPM; whole numbers when within 0.05. ``heard``: ``first_pass`` of it, if there is one already."""
    curves = (heard or first_pass(signal))[0]
    curve = _together(curves)
    if not curve.any():
        return Tempo(None, 0.0, None)
    bpms = np.arange(BPM_LOW, BPM_HIGH + 0.25, 0.25)
    # Two views of "this tempo repeats". The autocorrelation is also high at half the tempo
    # (the pattern repeats every two beats too); the Fourier tempogram is also high at double
    # the tempo (off-beats line up with a twice-as-fast grid). Both are high only at the beat.
    acf = _autocorrelation(np.convolve(curve, [0.25, 0.5, 0.25], mode='same'))
    lags = 60.0 * FPS / bpms
    repeat = np.clip(np.max([_interp(acf, lags + d) for d in (-0.5, 0.0, 0.5)], axis=0), 0.0, 1.0)
    fourier = _fourier_tempogram(curve, bpms)
    fourier /= max(fourier.max(), 1e-12)
    prior = np.exp(-0.5 * (np.log2(bpms / PRIOR_CENTER) / PRIOR_OCTAVES) ** 2)
    score = np.sqrt(repeat * fourier) * prior
    best = int(np.argmax(score))
    strength = float(repeat[best])
    if strength < NO_BEAT:
        return Tempo(None, strength, None)
    coarse = bpms[best]

    # Refine to 0.01 BPM over the whole song.
    fine = np.arange(coarse - 1.5, coarse + 1.5001, 0.01)
    pulse = _pulse(curve, fine)
    peak = int(np.argmax(pulse))
    bpm = float(fine[peak]) if 0 < peak < len(fine) - 1 else float(coarse)
    bpm = _snapped(bpm)
    better = _true_speed(curves, bpm)
    if better != bpm:
        bpm, best = _snapped(better), int(np.argmin(np.abs(bpms - better)))
        strength = float(repeat[best])

    # Half or double the tempo, if it scored nearly as well and is a usual song tempo.
    alternative = None
    for other in (bpm / 2, bpm * 2):
        if ALSO_LOW <= other <= ALSO_HIGH:
            rival = float(_interp(score, np.array([(other - BPM_LOW) / 0.25]))[0])
            if rival >= ALSO_RATIO * score[best]:
                alternative = other
    steady, scored = _steady(curve, bpm), bpm
    bpm, alternative, octave_sure = _octave(curves, bpm, alternative)
    if bpm != scored:
        strength = float(_interp(repeat, np.array([(bpm - BPM_LOW) / 0.25]))[0])
    changes = _changes(curve, bpm)
    if changes:             # the whole song's best fit may be a tempo that is played nowhere: show the middle part's
        slowest, middle, fastest = changes
        alternative = alternative and _snapped(middle) * alternative / bpm
        bpm, changes = _snapped(middle), (round(slowest, 1), round(fastest, 1))
    return Tempo(round(float(bpm), 2), strength, round(float(alternative), 2) if alternative else None, changes, bool(octave_sure), steady)


def explained(curves: np.ndarray, low: float, high: float) -> tuple[np.ndarray, np.ndarray]:
    """(speeds from ``low`` to ``high`` BPM, the share of the onsets that a repeating bar of four such beats explains): over a whole song only the
    right speed does, to a hundredth of a BPM.

    A speed that is wrong by 2/3 or 4/3 meets the sounds only at every third multiple of its bar. So these are left out: nothing remains for it."""
    count = curves.shape[1]
    size = 1 << (math.ceil(math.log2(count)) + 2)
    power = sum(np.abs(np.fft.rfft(curve, size)) ** 2 for curve in curves)
    speeds = np.exp(np.arange(math.log(low), math.log(high), 1.3 * FPS / count / 100))      # at the end a quarter of a 32nd note from one to the next
    places = speeds / 240.0 / FPS * size
    numbers = [number for number in range(1, 33) if number % 3]
    found = sum(np.interp(number * places, np.arange(len(power)), power) for number in numbers)
    total = float(np.square(curves).sum()) + 1e-9
    return speeds, (found / total - len(numbers)) * 2 / count                               # (without what noise would reach)


def _true_speed(curves: np.ndarray, bpm: float) -> float:
    """``bpm``, or the speed that explains the song far better (rap at 142 was heard as 93.19: hi-hats in threes)."""
    curves = curves[:, :int(TRUE_SECONDS * FPS)]
    speeds, share = explained(curves, TRUE_FROM, TRUE_TO)
    best = int(share.argmax())
    now = max(float(explained(curves, bpm * factor * 0.999, bpm * factor * 1.001)[1].max()) for factor in (0.5, 1, 2))
    if share[best] < max(TRUE_LEAST, TRUE_BETTER * now):
        return bpm
    double = np.abs(speeds / speeds[best] / 2 - 1) < 0.002
    if double.any() and share[double].max() >= TRUE_HALF * share[best]:
        return float(speeds[double][share[double].argmax()])
    return float(speeds[best])


def _octaves_apart(bpm: float, other: float) -> int:
    """How many times ``other`` must be doubled (or, below 0, halved) to come closest to ``bpm``."""
    return round(np.log2(bpm / other))


def estimate_mix_tempo(signal: np.ndarray, places: int) -> Tempo:
    """The tempo of a long mix heard at several places (equal pieces of ``signal``, one after the other): the one most
    places agree on, and the slowest and fastest of all places when they differ."""
    found = [tempo for tempo in map(estimate_tempo, np.array_split(signal, places)) if tempo.bpm is not None]
    clear = [tempo for tempo in found if tempo.strength >= PART_BEAT]
    if not clear:
        return max(found, key=lambda tempo: tempo.strength, default=Tempo(None, 0.0, None))

    def agreeing(one):
        return [t for t in clear if abs(t.bpm * 2.0 ** _octaves_apart(one.bpm, t.bpm) / one.bpm - 1) < 0.03]

    group = max(map(agreeing, clear), key=len)
    same_speed = max(([t for t in group if _octaves_apart(one.bpm, t.bpm) == 0] for one in group), key=len)
    chosen = sorted(same_speed, key=lambda tempo: tempo.bpm)[len(same_speed) // 2]
    ratios = [t.bpm * 2.0 ** _octaves_apart(chosen.bpm, t.bpm) / chosen.bpm for t in clear]
    # A place at 3/4 or 4/3 of the tempo is far more often misheard than really that much slower or faster.
    ratios = [ratio for ratio in ratios if min(abs(ratio / odd - 1) for odd in (3 / 4, 4 / 3)) > 0.02]
    slowest, fastest = min(ratios) * chosen.bpm, max(ratios) * chosen.bpm
    changes = (round(slowest, 1), round(fastest, 1)) if fastest / slowest - 1 >= CHANGE_SHOWN else None
    return Tempo(chosen.bpm, chosen.strength, chosen.alternative, changes, chosen.octave_sure, chosen.steady)


# ---------------------------------------------------------------- key

def estimate_tuning(spectrum: np.ndarray, freqs: np.ndarray) -> float:
    """Offset from A = 440 Hz tuning in semitones (-0.5..0.5), from the spectrum's strongest peaks."""
    inside = (freqs >= KEY_LOW_HZ) & (freqs <= KEY_HIGH_HZ)
    s = spectrum
    peaks = np.nonzero(inside[1:-1] & (s[1:-1] > s[:-2]) & (s[1:-1] >= s[2:]))[0] + 1
    if len(peaks) == 0:
        return 0.0
    peaks = peaks[np.argsort(s[peaks])[-60:]]                    # the 60 loudest
    a, b, c = np.log(s[peaks - 1] + 1e-12), np.log(s[peaks] + 1e-12), np.log(s[peaks + 1] + 1e-12)
    shift = 0.5 * (a - c) / np.where(np.abs(a - 2 * b + c) > 1e-12, a - 2 * b + c, 1e-12)
    freq = (peaks + np.clip(shift, -0.5, 0.5)) * (freqs[1] - freqs[0])
    deviation = 12 * np.log2(freq / 440.0)
    angle = 2 * np.pi * (deviation - np.round(deviation))
    weights = s[peaks]
    mean = np.angle(np.sum(weights * np.exp(1j * angle)))
    return float(mean / (2 * np.pi))


def chroma(signal: np.ndarray, parts: int = 1) -> tuple[np.ndarray, float, np.ndarray]:
    """12 pitch-class energies (C … B) for the whole signal, the tuning offset in semitones, and the same energies for each of ``parts`` equal parts."""
    freqs = np.fft.rfftfreq(KEY_SIZE, 1 / RATE)
    inside = np.nonzero((freqs >= KEY_LOW_HZ) & (freqs <= KEY_HIGH_HZ))[0]
    total = np.zeros(len(freqs))
    blocks = []
    for block in _spectra(signal, KEY_SIZE, KEY_HOP, chunk=64):
        total += block.sum(axis=0)
        blocks.append(block[:, inside])
    tuning = estimate_tuning(total, freqs)
    pitch = 12 * np.log2(freqs[inside] / 440.0) + 69 - tuning
    nearest = np.round(pitch)
    weight = np.maximum(0.0, 1.0 - 2.0 * np.abs(pitch - nearest))   # 1 at the note, 0 a quarter-tone away
    fold_matrix = np.zeros((len(inside), 12))
    fold_matrix[np.arange(len(inside)), nearest.astype(int) % 12] = weight
    # Square root evens out loud bass against quieter upper notes.
    frames = np.concatenate([np.sqrt(block) @ fold_matrix for block in blocks])
    return frames.sum(axis=0), tuning, np.array([part.sum(axis=0) for part in np.array_split(frames, parts)])


def key_scores(values: np.ndarray) -> np.ndarray:
    """(2 × 12) correlation with every key: row 0 major, row 1 minor; column = tonic."""
    scores = np.zeros((2, 12))
    for row, profile in enumerate((MAJOR_PROFILE, MINOR_PROFILE)):
        for tonic in range(12):
            scores[row, tonic] = np.corrcoef(values, np.roll(profile, tonic))[0, 1]
    return scores


def estimate_key(signal: np.ndarray) -> Key:
    values, tuning, parts = chroma(signal, KEY_PARTS)
    if values.sum() <= 1e-6 or np.allclose(values, values.mean()):
        return Key(None, False, 0.0, 0.0, None, round(tuning * 100, 1))
    scores = key_scores(values)
    order = np.argsort(scores, axis=None)[::-1]
    best, second = (divmod(int(i), 12) for i in order[:2])
    heard = [int(np.argmax(key_scores(part))) for part in parts if part.sum() > 1e-6 and not np.allclose(part, part.mean())]
    votes = heard.count(int(order[0])) / len(heard) if heard else 0.0
    return Key(best[1], bool(best[0]), float(scores[best]), float(scores[best] - scores[second]),
               (second[1], bool(second[0])), round(tuning * 100, 1), votes)


# ---------------------------------------------------------------- energy

def estimate_energy(signal: np.ndarray, heard=None) -> float:
    """How much drive a song has, 1 (calm) to 10 (full power): the app's own estimate, there is no standard for it. It is how
    hard new sounds hit (the push of ``first_pass``, which may be given as ``heard``), and up to 30 % less where few of them start. Another formula: raise
    ``memory.ENERGY_VERSION``."""
    if len(signal) < RATE:
        return 1.0
    curves, push = heard or first_pass(signal)
    curve = _together(curves)
    peaks = (curve[1:-1] > 1.0) & (curve[1:-1] >= curve[:-2]) & (curve[1:-1] > curve[2:])
    busy = peaks.sum() / (len(signal) / RATE)
    return round(1 + 9 * _part(push, PUSH_LOW, PUSH_HIGH) * (0.7 + 0.3 * _part(busy, 0.5, 6.0)), 1)


def _part(value: float, low: float, high: float) -> float:
    return min(1.0, max(0.0, (value - low) / (high - low)))
