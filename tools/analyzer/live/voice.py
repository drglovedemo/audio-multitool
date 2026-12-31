"""Where in a song somebody sings or raps, so that a mix never lays two voices over each other and never cuts a line in half. No Qt.

What is looked at, ten times a second: how loud each of 20 bands is, how much of it is only left or only right (a voice is in the middle),
how much is new there, and above all what is NOT the loop: a beat repeats, so for every moment the dozen most similar other moments of the same song
are looked up, and what stands out from them is mostly the voice. A tiny network (3137 numbers, below) turns that, with three seconds
around it, into one likelihood.

It learned from 47 songs, nearly all of them rap of the same few artists, and from mixes made of their beats and voices; what is right was said by Demucs,
a program that takes songs apart and errs too. Other music may come out worse. Its answers are set so that they are likelihoods: of the moments
above 0.8, 97 % have a voice, of those below 0.2, 13 % (measured on artists it had not learned from).
"""
from __future__ import annotations

import base64

import numpy as np

from .. import dsp

STEP_S = 0.1                        # s: one answer
FRAMES = 2                          # looks at the spectrum for each
SIZE = 2048                         # samples: 93 ms, fine enough to tell the bands apart, short enough for syllables
BANDS, FINE = 20, 40                # of what the network sees, and of the spectrum (two make one)
LOW, HIGH = 80.0, 9000.0            # Hz
LOUD = 90                           # percentile of a song's level that counts as 0 dB
FLOOR = 1e-7                        # -70 dB: quieter is all the same
NOTHING = 1e-7                      # power of the loudest moments: below it there is no song
SILENT = -50.0                      # dB: no voice in what is softer than this beside the song
AROUND = 4                          # steps on both sides that must be alike too, when similar moments are looked up …
APART = 15                          # … which are at least this many steps away (else a long word would be its own loop)
ALIKE = 12                          # … and so many of them
BLOCK = 4000                        # steps: a long mix is compared in pieces, or it would need gigabytes
YES = 0.7                           # from here on it counts as a voice: it finds more of the pauses than 0.5 does
PAUSE_S = 0.3                       # s: a shorter hole is a breath inside a line


def read(stereo: np.ndarray, rate: int = dsp.RATE) -> np.ndarray:
    """How likely a voice is (0..1), for each ``STEP_S`` of a song. ``stereo``: (samples, 2), or one row of samples for mono."""
    sound = np.asarray(stereo, np.float32)
    sound = sound[:, None] if sound.ndim == 1 else sound
    middle, side = _bands(sound, rate)
    if not len(middle):
        return np.zeros(0, np.float32)
    loud = float(np.percentile(middle.sum(axis=1), LOUD))
    if loud < NOTHING * SIZE:
        return np.zeros(len(middle) // FRAMES, np.float32)
    seen, level = _seen(middle / loud, side / loud)
    voice = 1 / (1 + np.exp(-(SURE * _network(seen) + LEAN)))
    return np.where(level < SILENT, 0.0, voice).astype(np.float32)


def share(voice: np.ndarray, begin_s: float, end_s: float) -> float:
    """How much of a voice there is between two times, 0..1; what lies outside the song has none."""
    first, last = round(begin_s / STEP_S), round(end_s / STEP_S)
    return float(voice[max(0, first):max(0, last)].sum()) / max(1, last - first)


def gaps(voice: np.ndarray, least_s: float = PAUSE_S) -> list[tuple[float, float]]:
    """The pauses between lines, as (from, to) in seconds: no voice for ``least_s`` or longer. The start and the end of a song count too."""
    quiet = np.concatenate([[False], np.asarray(voice) < YES, [False]])
    turns = np.flatnonzero(quiet[1:] != quiet[:-1]).reshape(-1, 2)
    return [(float(first * STEP_S), float(last * STEP_S)) for first, last in turns if (last - first) * STEP_S >= least_s - 1e-6]


# ---------------------------------------------------------------- what the network sees

def _bands(sound: np.ndarray, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """The power in FINE bands of the middle (both sides together) and of the side (what differs between them), FRAMES times a step."""
    step = rate * STEP_S / FRAMES
    count = int(len(sound) / (step * FRAMES) + 1e-6) * FRAMES
    starts = np.round(np.arange(count) * step).astype(int)
    matrix, window = _matrix(rate).T, np.hanning(SIZE).astype(np.float32)
    pair = [sound.mean(axis=1)] + ([(sound[:, 0] - sound[:, 1]) / 2] if sound.shape[1] > 1 else [])
    powers = []
    for signal in pair:
        frames = np.lib.stride_tricks.sliding_window_view(np.pad(signal - signal.mean() if len(signal) else signal, (SIZE // 2, SIZE)), SIZE)
        power = np.empty((count, FINE), np.float32)
        for at in range(0, count, 256):
            spectrum = np.fft.rfft(frames[starts[at:at + 256]] * window, axis=1)
            power[at:at + 256] = (spectrum.real ** 2 + spectrum.imag ** 2) @ matrix
        powers.append(power)
    return powers[0], powers[1] if len(powers) > 1 else np.zeros_like(powers[0])


def _matrix(rate: int) -> np.ndarray:
    """(FINE x bins) overlapping bands, as far apart as the ear hears them (mel)."""
    def mel(hertz):
        return 2595 * np.log10(1 + hertz / 700)

    edges, bins = np.linspace(mel(LOW), mel(HIGH), FINE + 2), mel(np.fft.rfftfreq(SIZE, 1 / rate))
    up = (bins - edges[:-2, None]) / (edges[1:-1] - edges[:-2])[:, None]
    down = (edges[2:, None] - bins) / (edges[2:] - edges[1:-1])[:, None]
    return np.maximum(0, np.minimum(up, down)).astype(np.float32)


def _seen(middle: np.ndarray, side: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(what the network sees of each step, how loud the step is in dB beside the song). The numbers only even out the sizes."""
    logs = 10 * np.log10(middle + FLOOR)
    flux = _by_step(np.abs(np.diff(logs, axis=0, prepend=logs[:1])))
    level, sides = (10 * np.log10(_by_step(part) + FLOOR) for part in (middle, side))
    pieces = [_loop(piece) for piece in np.array_split(level, -(-len(level) // BLOCK))]
    least, usual, unlike = (np.concatenate(part) for part in zip(*pieces))
    loudest = level.max(axis=1)
    seen = [_pairs(level - level.mean(axis=0)) / 10, _pairs(np.clip(sides - level, -40, 10)) / 10 + 1, _pairs(level - usual) / 8, _pairs(level - least) / 8,
            _pairs(flux) / 3 - 1, unlike[:, None] - 1, (loudest - loudest.max())[:, None] / 10]
    return np.concatenate(seen, axis=1).astype(np.float32), 10 * np.log10(_by_step(middle).sum(axis=1) + 1e-12)


def _by_step(values: np.ndarray) -> np.ndarray:
    return values.reshape(-1, FRAMES, values.shape[1]).mean(axis=1)


def _pairs(values: np.ndarray) -> np.ndarray:
    return values.reshape(len(values), BANDS, -1).mean(axis=2)


def _loop(level: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """What the beat alone sounds like at each step, taken from the moments most like it: (a low guess, the middle one, how unlike they still are)."""
    count, wanted = len(level), min(ALIKE, len(level) - 2 * APART - 1)
    if wanted < 2:                  # too short to repeat
        return level, level, np.zeros(count, np.float32)
    shape = _pairs(level)
    shape = ((shape - shape.mean(axis=0)) / (shape.std() + 1e-6)).astype(np.float32)
    with_near = np.pad(shape, ((AROUND, AROUND), (0, 0)))
    with_near = np.lib.stride_tricks.sliding_window_view(with_near, 2 * AROUND + 1, axis=0).reshape(count, -1)
    size = np.square(with_near).sum(axis=1)
    apart = size[:, None] + size[None] - 2 * (with_near @ with_near.T)
    for off in range(1 - APART, APART):
        rows = np.arange(max(0, -off), min(count, count - off))
        apart[rows, rows + off] = np.inf
    nearest = np.argpartition(apart, wanted, axis=1)[:, :wanted]
    unlike = np.sqrt(np.maximum(np.take_along_axis(apart, nearest, axis=1), 0).mean(axis=1) / with_near.shape[1])
    ordered = np.sort(level[nearest], axis=1)
    return ordered[:, wanted // 4], ordered[:, wanted // 2], unlike


# ---------------------------------------------------------------- the network

def _network(seen: np.ndarray) -> np.ndarray:
    """One number per step, above 0 for a voice: 16 mixtures of what is seen, looked at over 5 steps that lie 1, 2, 4 and 8 apart."""
    numbers = iter([np.frombuffer(base64.b64decode(text), np.int8).reshape(shape).astype(np.float32) * scale for shape, scale, text in NUMBERS])
    state = np.maximum(seen @ next(numbers).T + next(numbers), 0)
    for spread in SPREADS:
        taps, base = next(numbers), next(numbers)
        half = len(taps[0]) // 2 * spread
        padded = np.pad(state, ((half, half), (0, 0)))
        near = sum(padded[tap * spread:tap * spread + len(state)] * taps[:, tap] for tap in range(len(taps[0]))) + base
        state = state + np.maximum(near @ next(numbers).T + next(numbers), 0)
    return state @ next(numbers) + next(numbers)[0]


SPREADS = (1, 2, 4, 8)
SURE, LEAN = 0.6136, 0.9272          # turns the network's number into a likelihood that holds on songs it does not know
# (shape, size of one step, the numbers as bytes): learned, not to be read
NUMBERS = (
    ((16, 102), 0.00338688, 
     '9SopUR0OCi7zAC4GAh0s+d/y9SDuEwzS9wDm8u4ABPgT3OIVEAEHCBAHPTkREw0EzO7zFCtTLu3tA9ElBv8ONyQVGhr//fUAIRMW4NX29unj4fAgEwoNGfXh'
     '2N4L+RTu+PYS8ij3Hj9aJighHxkXMB4PCC0cE+306/P5+/zuExkMCATmDOYDKh4LDRMb+/vzCBEd6igPSgT45PIC+i4cHRU1+gXz7AfyBfsADgL02wD/7vce'
     'Df7f7g36xfXN89zeBOvm8/4EBSPp+vLwET02RSXq7wkJAicvBg0UA/3qCBENGvff+uvy0+Pn8soi7ur2DwHxBPEMBMDEytbW0+Qn5g3SysrI+AAIEzEpOCcV'
     'GBQPHx4pIxMH7wgF8QLP9jMnFfkECQPwEvfJ993O7vcZ6xz5/BLbB///9Nzb4uQED/EWAiMEEQXkBA0K/BMVLAQCDyoDMh8ZGPkD/AQXHh8e9xkhFRrrCu8L'
     'FQsj+w0E7vcJ8g4oBBP4IBby9P0UGf8K6P0bD/z+DRsSCB37Dh399Q0EDSALIt7zCyMdMy/wCBfo8gEpGgoDFBsW8BkHDxze5AQE7Qz5Cs7q6eEOAyXp9/Qn'
     'CsyzBeq6i7QAJDXv9yAx7Awi/BQHCPcaGPndA/0UChL88Cv7BBfl8AEe/Q/3FugB5AD+7ePb9v4o3BEEB/si9eTr8aTyPycp0t8W++LoCjD8/doVFQIEFBTX'
     '0OkH3/wQFgwDAx0gWw4O6+Cl9mILUc0DRU0vDwTh7QkvCADnqagcK/4W6Q4XLSgF6e/kHyMN5ty8k/9kIOzDAv73DN39+y81G2BXdDAVJB4+Mxcv8T9FJPMh'
     '4jnh/dzp+BMHCwL9Ag8/KwwYJgbvv+TPJOn91NfV4OP2ydbY+RDW6cch4vEmAyz09Asl/Ovry8f4/M4S+hYAGEYRHCL6+gvjDwr4IAAoDPHq+83ZOwju8/rq'
     '9ff9EQUDFSf/DTUd8+nP8QQW7Qn31+z4/v/f5/cI9RH+Dgb4/xTg2dPfLCMVGQIuIx8OBeTs5PbmBvDf3+7iKBcN6wTm9AQh8eHF78T1AQ7RzKHJmo2Wgb+j'
     '2hT3Ftn6+urJ5ggACM/c1rbo0t0OIygOEATW38jB8vv48QMcHioDFQkD1tPY1v8q7uH8C+8N//4L+vkE+wTu7vjlGvb03BECBP/6CAIKCfr26fDYANH7/x4u'
     'NBwUBxz4/fftD/4Q+QHc/b0aywkN0ggGx+f+M+rFxrDNugKw66kJICIVCtUR9g4C+dzR49znAAvyAgQsGz3v88rpCgXx+ev2Cw05GTz/Hw4FLvQb9h75OAz0'
     'KCAiEjg4BBkZ6o+v9A/jBewRuNMY6ciz1p3538y8+PQa8Rsf9PcC8P8HES4A9B0N7f76HRXn5/wTJPXs+uz+JxUH+OoJ1yIF/CMW++gCDvjxFPDgFBoNFP0b'
     'BPLtCgna3uv7AQf78AUO5u32BACyzL/Px9j6/QkRHPbdDwwN5B3fDgH3EwPA4SAZ9vLU5r/W0bXW4OL1Dsfp7N3t6v36AAcdLSkQTQknDv/49QX0DAv06wb2'
     'BRknEgILGCQfByb3+vjR4vnp8ecJBQvzBP7/6PP3/Af/+9PICwr28wESBuoBCRciDQD7H7kLyu8zIgICGBEuEC1FKjccDBnAvewhGufRCvIm6QLT+xz1xczw'
     '6uHjKQTwMDtcSCIsFiLR8grpEiY4NToSA/f0697m2+YK6ub01P4G/Prt6+0ADjIo+vn/IyQwKBEHIhL63fzo8xgaFP8BThL2/TEp4fj00wTy2RUk7PsUKSTK'
     '3/Ttr7rg7PIn3/LsBNAE+BHm91JDO2BMUv7Xrtn2DPb4NuL9/vPfHkEgHDkuDejq1xUS6fAk4v3d3fYaJwj/JSb1zujY/+Tm++8j7jIi//Ha6x4W6RZTAcfY'
     '5x/xEkQfFfv95g75FAkS+c/4AzQI5QUD8APxDPH9q/kY+fM5fDAHoLDi80ZlHQkjy+et1PXk1wYsHNy8lLrkKSwI8wkDAt4D+BL8Bzn/89XN2eIcFe0O8PkS'
     'FvTy1eMQAQoIEPoQKxYrEf4zIiQEDg4Z9/8D7hD+/fAv+Qzm5NPt5A8B+ygrASUj7hf3BALv9AgG2foV9PDo5PT04NL47s/g0O7X87zcsLDQxxgJ4QjnAAwG'
     'DAUBHhkh5hvbAAka'),
    ((16,), 0.00220715, 'DOtT2DkOVw8kFA/6gSXs8Q=='),
    ((16, 5), 0.00797402, 
     'CRgjUwfG6tP/9N3J/a/8JCUSIeMj/xpcJtjY1oHfCTwBNh0fN/pGKwjg4snr4+jYutRE9/0YOA7d8LfL/tgY0c0XMRtXK8LMycnNQx1DWP4='),
    ((16,), 0.00343339, '33kyf9nDct5XUHhb4Geaew=='),
    ((16, 16), 0.00471625, 
     'MinEDxHQOwENEtAgBTf61gzjGAzGUDThByMM+8+6JQEhBfYb6O/D6xML5v/+0T3IuTEeGc8A+UzW5fzKx+DfFlz+2CRK5C+0Ei/kWBX9sf1FVNzlPNoNtixU'
     '/0Q8M9XVGvrIER3kSRVMGBMmBhH7GeYkFze/EiUTtSsNx9rwJQ7OYRcK+Sk0SsFUQvnz4RcDshlEH+UkCjPYDRm29qcTRF2yxf82CxoUNQnQ6sj+MdbCChcV'
     '7wcRM8HME84AsjBT/eXVLAY9+0HO+xv//9og+jlUxN9EhO6eFn/WOydevtyrBR3q6xXPMtUd+q3Zzx0u49UuGAMpJBgWISbZ0OE5Mg=='),
    ((16,), 0.00203829, 'fg7CPCtKJ+pwJoEc0i4Omg=='),
    ((16, 5), 0.00601426, 
     '5tTqHQMb47AU6jbnONzWu9wDtermuc+s/EpDOH0lKfs4MxvJ5u/o3VVCQR/9+p2yo6C3tyQSxOmt2Jfe7NG7zhjqz7SBqQsiFT06BNvgZfQ='),
    ((16,), 0.0060538, '5CPqR98YML1/6zjazzC4qA=='),
    ((16, 16), 0.00590194, 
     'KPQAASfh1+YH/QEfCSQY4ej97f3ouy/7CQz0C+pz/O8zB/waDwb8Jdzv59wK+CIkOQMP6CIo2xATCiAh+er43vAZ2znHB/kDHz40Serg5NtM0OrhQdnu5/0M'
     '0PjqDyXx6/vZQvL4KBcKHfITFP8O7SYD6hQZ9fDpFyvyFhsO3h7jFwzxEdIO1i/Z6ePn/Mvk3BUYGN4AFgC775EJ0vXrC9T6OfjuKA4fxBDD7vH3NWD35OP/'
     'CR3bEvPkig/lnjo82x0G+/i9/PI2BCf31XTV9h325grdKhobMkExQgPM6N/98fgSFuLSAvcQEPL86P/mCfQWAvfWLfcNG+z0yX/I8w=='),
    ((16,), 0.00299, 'p0XnD2n1QyQT1oGORkD6Zw=='),
    ((16, 5), 0.0048627, 
     'SRv5eTQ/AIsWqxX7A8jL3Rv01F9PL//rKtvjbl0P7RdL/iIYKegc7RDILFDbR0zp9DrkYMXrFRSY/N7V3wGsn/exrvUcGDdfYD4wuIH/w74='),
    ((16,), 0.0038837, '25sLb8F5uYFpD8TfDqFW7Q=='),
    ((16, 16), 0.00464038, 
     'tiwX3f0IxyHk3wYfL+L65A7W/+b/yw/ZHf8LJvQ+ycDy7sgOGDLr2u7T8zQO3Qft+uQhItIjBO0eJSDcBDQSySDUAQYe7xfbA/cEGh3UDCzaEiIhMkPn2PEL'
     '4P8T1yEG2jlF+4sPD3/7SzGl6jrq1xNq0gdBqd8iCQ052//UACG+PEv0Hdv/CyH58BcXxgQGFTJB4Ry08fu7FjD/xcjkOCw0EQ3rBgYG0wT98K4W7sXQACX1'
     '5+AV2i7QGdrSzdjD0AUd4RLe1NTFDTUnESznL/vm+isPJgLHA7MIHgLKNUEsD+096AERBwLWDiE98xv8t9Q38vUD8gYiGy4ey9fnvw=='),
    ((16,), 0.00263459, 'E0lYXAZcgZju9bChjUNSSw=='),
    ((16, 5), 0.00548339, 
     'RDhSxje2yCC4uh/nf04GBLUy9Rb4Mfy1oNHW39zFDRnF+Pok+NE9AyT22igtPzAU6RxKSRtXNBG/7tDy4uhLOD42QAIm6bS/Kf+t2h/Cs6I='),
    ((16,), 0.00392371, 'CXFI2+/ftn/nvchno3Hx5g=='),
    ((16, 16), 0.00508818, 
     'JUUs1ckEzxMnz9AM1BnjLBrkQfogKr3qMvrt7iPeARArSvffC+fQEgEH5jUEBcYAF8IxAyUn8B0TDOn9GQb86hsnQwj87u8HDcyZ/+4S+DwFQRgXBM7dBgLt'
     'oAbjC8kU4CDT8D0DJuAZCunNDfPu1vXnJMfrFBIFFM803ujm9gIH2CkV1iXP6vq0BQIM0SbT3+faEtrtIKnL9hrs/TkZWSnbJADXCB8VCgz4/A4SNPUotPrm'
     'QAjjKfAAECwPACLwQiACzwI67RUpPfUdK9bsITBsFwkF7+ooKoG7Ot0a9g7uUeXX1c7ZLyfhINMD7AjpHN4b9vEO1tvcHjQqDQ7p2g=='),
    ((16,), 0.00227333, 'GMBOx29UGR657rBw7X8CpQ=='),
    ((16,), 0.00272684, 'ZN4qun9DRoWe5L7Czk47wQ=='),
    ((1,), 0.00155101, 'gQ=='),
)
