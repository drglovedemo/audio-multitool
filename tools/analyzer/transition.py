"""One change of a DJ set to listen to (v.8.27.0): exactly what the set's player makes of it (``live/``, v.8.44.0), with a few seconds of each
song before and after. No window code here; ``core/clip.py`` plays it.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from core import proc
from core.errors import MultitoolError

from . import logic, texts

ALONE_S = 8.0                       # each song on its own
FADE_S = 0.6
SHORTEST_S = 8.0                    # a song shorter than this has no change to speak of
WAIT_S = 0.01                       # FFmpeg is not as fast as this is made
PATIENCE_S = 20.0


@dataclass(frozen=True)
class Clip:
    samples: bytes                  # float32 stereo
    rate: int
    seconds: float
    matched: bool                   # the beats fall together


def make(one, other, how: tuple = ('', 0), *, before: tuple = ((), ()), whole: bool = False, rate: int = 44100, cancel=None) -> Clip:
    """The change from set song ``one`` into ``other`` (``how``: ``live.knobs.How``). ``before``: the songs of the set before ``one`` and how each goes into the
    next one, because the app does not do the same trick again and again; ``whole``: ``SetList.whole``."""
    logic.check_ready()
    import numpy as np

    from core.sound.stream import FRAME_BYTES

    from .live import chain, heard, mixer, plan
    a, b = heard.listen(one.path, cancel=cancel), heard.listen(other.path, cancel=cancel)
    if min(a.ends - a.begins, b.ends - b.begins) < SHORTEST_S:
        raise MultitoolError(texts.CLIP_TOO_SHORT)
    planner = chain.planner()
    for song in (one, other):
        planner.know(song.path, song.result.bpm, cancel=cancel)
    mix = planner.mixes([*before[0], one, other], [*before[1], how], whole)[-1] or plan.make(a, b, one.result, other.result, *how)
    begin = max(a.begins, mix.out_at - ALONE_S)
    cancel = cancel or proc.CancelToken()
    stream = mixer.MixStream(mixer.Song(1, one.path, plan.trim_db(a)), begin, rate).start()
    try:
        stream.set_next(mixer.Song(2, other.path, plan.trim_db(b)), mix)
        wanted = round((mix.out_at - begin + mix.seconds + ALONE_S) * rate)
        parts, made, moved = [], 0, time.monotonic()
        while made < wanted and not stream.finished:
            cancel.check()
            data = stream.read(min(4096, wanted - made) * FRAME_BYTES) if stream.fed() else b''
            if data:
                parts.append(np.frombuffer(data, '<f4'))
                made, moved = made + len(data) // FRAME_BYTES, time.monotonic()
            elif time.monotonic() - moved > PATIENCE_S:
                raise MultitoolError(texts.CLIP_UNREADABLE.format(name=other.path.name))
            else:
                time.sleep(WAIT_S)
    finally:
        stream.stop_in_background()
    sound = np.concatenate(parts).reshape(-1, 2).copy()
    fade = min(int(FADE_S * rate), len(sound) // 4)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
    sound[:fade] *= ramp
    sound[-fade:] *= ramp[::-1]
    return Clip(sound.astype('<f4').tobytes(), rate, len(sound) / rate, mix.on_beat)
