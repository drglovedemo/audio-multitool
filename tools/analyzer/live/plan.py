"""How one song goes into the next: when, for how long and at what speed. Only decided here; ``mixer`` does it. No Qt.

- **Blend**: a long mix on the beat. The next song comes in at the speed of the one that ends, the basses change over in the middle, and
  afterwards it glides to its own speed.
- **Fade**: a short one, on the beat where both songs have a clear one.
- **Cut**: the next song begins on the beat where the one before stops.

"Auto" takes a blend for a good change (a shorter one for a possible change), a fade where the keys clash but the beats fit, and a cut
where the speeds are too far apart. Without a clear beat in both songs nothing is laid over each other for long: a fade.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .. import setorder
from .heard import BAR, Heard, shift_between
from .knobs import AUTO, BLEND, CUT, FADE

MATCH_WITHIN = 0.12                 # speeds further apart than this are not matched
LONG, SHORT, QUICK = 32, 16, 8      # beats: a blend, a shorter one, a fade
LONGEST_S, SHORTEST_S = 24.0, 3.0   # a blend is halved while it is longer, and no song is mixed for less
LOOSE_FADE_S, CUT_S = 4.0, 0.06     # a fade without a beat; how long a cut takes
GLIDE_BEATS = 32                    # the next song is back at its own speed after so many beats
OWN_S = 12.0                        # a song is heard alone for this long at least before the next one comes in
TARGET_DB, MOST_UP, MOST_DOWN = -9.0, 5.0, 6.0      # every song is brought to this loudness, within these


@dataclass(frozen=True)
class Mix:
    """One change. Song places are in seconds of each song."""
    kind: str                       # BLEND, FADE or CUT
    out_at: float                   # where the song that plays is when the next one starts
    in_at: float                    # where the next one starts
    seconds: float                  # how long both are heard
    tempo: float = 1.0              # the next song's speed while both play …
    back_from: float = 0.0          # … until this place in it, then back to its own by …
    back_to: float = 0.0            # … this one
    on_beat: bool = False
    beats: int = 0
    bar: float = 0.0                # s of the song that plays: a change that cannot begin in time waits this long

    def speed(self, at: float) -> float:
        """The next song's speed at a place in it."""
        if at <= self.back_from:
            return self.tempo
        if at >= self.back_to or abs(self.tempo - 1) < 1e-9:
            return 1.0
        return self.tempo + (1 - self.tempo) * (at - self.back_from) / (self.back_to - self.back_from)


def trim_db(heard: Heard) -> float:
    """What a song is turned up or down by, so that all are about equally loud."""
    return max(-MOST_DOWN, min(MOST_UP, TARGET_DB - heard.loud))


def auto(change: setorder.Change | None, clear: bool, near: bool) -> str:
    """``clear``: both songs have a beat to go by; ``near``: their speeds can be matched."""
    if not clear:
        return FADE
    if not near:
        return CUT
    return BLEND if change is not None and change.fit in (setorder.GOOD, setorder.POSSIBLE) else FADE


def make(one: Heard, other: Heard, a, b, kind: str = AUTO, *, now: float | None = None, speed: float = 1.0) -> Mix:
    """The change from ``one`` (its result ``a``) into ``other`` (``b``), as ``kind``. ``now``: not at the song's end but as soon as this
    place in it is reached, at the next bar; ``speed``: how fast ``one`` plays there."""
    change = setorder.change(a, b) if a.bpm and b.bpm and a.key and b.key else None
    times = 1.0
    if a.bpm and b.bpm:
        times = min((1, 2, 0.5), key=lambda times: abs(math.log2(b.bpm * times / a.bpm)))
    near = bool(a.bpm and b.bpm) and setorder._within(b.bpm * times / a.bpm - 1, MATCH_WITHIN)
    first = one.beat_near(a.bpm, now) if now is not None else one.beat(a.bpm, True)
    second = other.beat(b.bpm * times if b.bpm else None, False)
    clear = first is not None and second is not None and first.sure and second.sure
    share = shift_between(first, second)[0] if clear else 0.0
    asked, kind = kind, kind or auto(change, clear, near)
    matched = clear and near and kind != CUT
    if kind == CUT:
        seconds, beats = CUT_S, 0
    elif matched:
        beats = (LONG if change is not None and change.fit == setorder.GOOD else SHORT) if kind == BLEND else QUICK
        if asked == BLEND:
            beats = LONG
        while beats > BAR and beats * first.period > LONGEST_S:
            beats //= 2
        room = one.full_to - (one.begins + OWN_S if now is None else now)
        while beats > BAR and beats * first.period > max(SHORTEST_S, min(room, 0.4 * (other.full_to - other.begins))):
            beats //= 2
        seconds = beats * first.period
    else:
        beats, seconds = 0, min(LOOSE_FADE_S * (2 if kind == BLEND else 1), 0.25 * (one.ends - one.begins), 0.25 * (other.ends - other.begins))
    tempo = second.period / first.period if matched else 1.0
    if now is None:
        out_at = max(one.begins, (one.full_to if beats or kind == CUT else one.ends) - seconds)
    else:
        out_at = now
    in_at = other.begins
    if clear and (matched or kind == CUT):
        in_at, out_at = _on_the_bar(first, second, share, in_at, out_at, backward=now is None)
    seconds = min(seconds, max(CUT_S, one.seconds - out_at))
    # ``seconds`` is counted in the song that plays; it may be running faster or slower itself
    glide = other.begins if not matched else in_at + seconds * tempo
    return Mix(kind, out_at, in_at, seconds / speed, tempo * speed if matched else 1.0, glide,
               glide + GLIDE_BEATS * second.period if matched else glide, matched or (clear and kind == CUT), beats, BAR * first.period if clear else 0.0)


def _on_the_bar(first, second, share: float, in_at: float, out_at: float, backward: bool) -> tuple[float, float]:
    """The next song's first sound, and the nearest place in the other one that is at the same point of the bar."""
    bar_in, bar_out = BAR * second.period, BAR * first.period
    phase = ((in_at - second.at) / bar_in) % 1.0
    wanted = (phase + share) % 1.0
    here = ((out_at - first.at) / bar_out) % 1.0
    move = (wanted - here) % 1.0
    if backward and move > 0:
        move -= 1.0
    return in_at, out_at + move * bar_out
