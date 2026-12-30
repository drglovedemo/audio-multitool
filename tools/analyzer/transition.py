"""One change of a DJ set to listen to (v.8.27.0): the end of a song going over into the beginning of the next, as a DJ would
do it. No window code here; ``core/clip.py`` plays it.

The next song is played at the first one's tempo (its pitch stays, FFmpeg's ``atempo``) when the two are close enough for that,
and moved so that the beats fall together. It is a listening help, not a finished mix: the app joins the very end with the very
beginning, a DJ picks better places.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from core import proc
from core.errors import MediaError, MultitoolError

from . import logic, setorder, texts

ALONE_S, TOGETHER_S = 9.0, 8.0      # each song on its own, and both at once
LISTEN_S = 40.0                     # read of each song: enough to skip silence at an end
QUIET = 10 ** (-42 / 20)            # below this a song has not begun, or has ended
SAME_TEMPO = 0.12                   # further apart than this the next song keeps its own tempo
FADE_S = 0.6


@dataclass(frozen=True)
class Clip:
    samples: bytes                  # float32 stereo
    rate: int
    seconds: float
    matched: bool                   # the beats fall together


def _read(path: Path, rate: int, *, start: float = 0.0, tempo: float = 1.0, cancel=None):
    import numpy as np
    if not Path(path).is_file():
        raise MediaError(texts.NOT_FOUND.format(path=path))
    change = ['-af', f'atempo={tempo:.6f}'] if abs(tempo - 1) > 1e-4 else []
    result = proc.run([proc.exe('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', *(['-ss', f'{start:.2f}'] if start > 0 else []),
                       '-t', str(LISTEN_S), '-i', str(path), '-map', '0:a:0', *change, '-ac', '2', '-ar', str(rate), '-f', 'f32le', '-'],
                      cancel=cancel, check=False, text=False)
    samples = np.frombuffer(result.stdout, np.float32)
    samples = samples[:len(samples) // 2 * 2].reshape(-1, 2)
    if result.returncode or not len(samples):
        raise MediaError(texts.CLIP_UNREADABLE.format(name=Path(path).name))
    return samples


def _sounding(samples, rate: int):
    """(first, last + 1) of the samples between the silence at both ends."""
    import numpy as np
    step = max(1, rate // 20)
    blocks = np.sqrt(np.mean(np.square(samples[:len(samples) // step * step], dtype=np.float64).reshape(-1, step * 2), axis=1))
    loud = np.nonzero(blocks > QUIET)[0]
    return (loud[0] * step, min(len(samples), (loud[-1] + 1) * step)) if len(loud) else (0, len(samples))


def _onsets(samples, rate: int):
    import numpy as np

    from . import dsp
    mono = samples.mean(axis=1)
    places = np.arange(int(len(mono) * dsp.RATE / rate)) * rate / dsp.RATE
    return dsp._together(dsp.onset_curves(np.interp(places, np.arange(len(mono)), mono).astype(np.float32)))


def beat_shift(end, beginning, rate: int, bpm: float) -> int:
    """How many samples of ``beginning`` to skip (less than four beats) so that its beats fall on those of ``end``."""
    import numpy as np

    from . import dsp
    first, second = _onsets(end, rate), _onsets(beginning, rate)
    most = min(len(second) - 1, round(4 * 60 / bpm * dsp.FPS))
    length = min(len(first), len(second) - most)
    if most < 1 or length < dsp.FPS:
        return 0
    fits = np.array([np.dot(first[:length], second[shift:shift + length]) for shift in range(most)])
    best = int(fits.argmax())
    place = float(best)
    if 0 < best < most - 1:             # between two frames (each is 12 ms)
        before, here, after = fits[best - 1:best + 2]
        bend = before - 2 * here + after
        place += 0.5 * (before - after) / bend if bend else 0.0
    return max(0, round(place / dsp.FPS * rate))


def make(one, other, *, rate: int = 44100, cancel=None) -> Clip:
    """The change from set song ``one`` into ``other``."""
    import numpy as np
    logic.check_ready()
    a, b = one.result, other.result
    tempo = 1.0
    if a.bpm and b.bpm:
        step = setorder.change(a, b) if logic.can_mix(a) and logic.can_mix(b) else None
        times = {2: 2, -2: 0.5}.get(step.speed, 1) if step else min((1, 2, 0.5), key=lambda times: abs(b.bpm * times / a.bpm - 1))
        tempo = a.bpm / (b.bpm * times)
    matched = bool(a.bpm and b.bpm) and max(tempo, 1 / tempo) <= 1 + SAME_TEMPO
    length = logic.song_length(one.path, cancel)
    end = _read(one.path, rate, start=max(0.0, length - LISTEN_S), cancel=cancel)
    beginning = _read(other.path, rate, tempo=tempo if matched else 1.0, cancel=cancel)
    end = end[slice(*_sounding(end, rate))]
    beginning = beginning[_sounding(beginning, rate)[0]:]
    if min(len(end), len(beginning)) < 2 * rate:
        raise MultitoolError(texts.CLIP_TOO_SHORT)
    together = min(int(TOGETHER_S * rate), len(end) // 2, len(beginning) // 2)
    end = end[-(int(ALONE_S * rate) + together):]
    if matched:
        beginning = beginning[beat_shift(end[-together:], beginning[:together + int(5 * 60 / a.bpm * rate)], rate, a.bpm):]
    beginning = beginning[:together + int(ALONE_S * rate)]
    if len(beginning) < together:
        beginning = np.pad(beginning, ((0, together - len(beginning)), (0, 0)))
    turn = np.linspace(0, np.pi / 2, together, dtype=np.float32)[:, None]
    sound = np.concatenate([end[:-together], end[-together:] * np.cos(turn) + beginning[:together] * np.sin(turn), beginning[together:]])
    fade = min(int(FADE_S * rate), len(sound) // 4)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
    sound = sound.copy()
    sound[:fade] *= ramp
    sound[-fade:] *= ramp[::-1]
    peak = float(np.abs(sound).max())
    if peak > 1:
        sound /= peak
    return Clip(sound.astype('<f4').tobytes(), rate, len(sound) / rate, matched)
