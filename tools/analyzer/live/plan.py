"""How one song goes into the next: which preset, when, for how long and at what speed. Only decided here; ``mixer`` does it, and what a preset
does to the sound is in ``recipes``. No Qt.

``look`` says what a person can choose for two songs: which presets work, how long a mix can be, and which preset is suggested and why. "Auto" takes the suggested
one (v.9.0.1: until then it only went by speeds and keys, and the owner found the suggestions better by ear).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .. import setorder
from .heard import BAR, Heard, shift_between
from .knobs import AUTO, BLEND, CUT, DROP, ECHO, FADE, FILTER, LAYERS, LENGTHS, OPEN

MATCH_WITHIN = 0.12                 # speeds further apart than this are not matched
LONG, SHORT, QUICK, TAIL = 32, 16, 8, 4      # beats: most presets, a drop, a fade, an echo
DROPS = (8, 16, 32)                 # beats a drop may take
LONGEST_S, SHORTEST_S = 24.0, 3.0   # what the app chooses is halved while it is longer, and no song is mixed for less
LOOSE_FADE_S, CUT_S = 4.0, 0.012    # a fade without a beat; how long a cut takes (only so long that it does not click)
CUT_EARLY_S = 0.035                 # a cut is made so long before the beat: a drum is heard some 20 ms before the place where a beat is counted
ECHO_BEND = 0.03                    # an echo bends the next song this much at most; beyond it, the repeats come on the next song's beats instead
GLIDE_BEATS = 32                    # the next song is back at its own speed after so many beats
OWN_S = 12.0                        # a song is heard alone for this long at least before the next one comes in
SHARE_OF_NEXT = 0.4                 # a mix takes this much of the next song at most
NEARLY = 0.2                        # beats: a song that begins this little after a beat begins on it
SOME_BPM = 120.0                    # what a beat lasts where nobody knows
TARGET_DB, MOST_UP, MOST_DOWN = -9.0, 5.0, 6.0      # every song is brought to this loudness, within these
ON_BEAT = (BLEND, FILTER, OPEN, LAYERS, DROP)       # both songs are heard for long: only beat on beat
USUAL = {BLEND: LONG, FILTER: LONG, OPEN: LONG, LAYERS: LONG, DROP: SHORT, ECHO: TAIL, FADE: QUICK}
NO_BEAT, TOO_FAR, NO_BASS = 'beat', 'speed', 'bass'      # why a preset cannot be used


@dataclass(frozen=True)
class Mix:
    """One change. Song places are in seconds of each song."""
    kind: str                       # a preset, never AUTO
    out_at: float                   # where the song that plays is when the next one starts
    in_at: float                    # where the next one starts
    seconds: float                  # how long both are heard
    tempo: float = 1.0              # the next song's speed while both play …
    back_from: float = 0.0          # … until this place in it, then back to its own by …
    back_to: float = 0.0            # … this one
    on_beat: bool = False
    beats: int = 0
    bar: float = 0.0                # s of the song that plays: a change that cannot begin in time waits this long
    pace: float = 0.0               # how fast the song that plays was thought to be then, where the next one goes along with it (0: it does not)
    why: str = ''                   # the key of its reason (``texts.MIX_WHY``), where the place was chosen by ear (``choose.py``)

    def speed(self, at: float) -> float:
        """The next song's speed at a place in it."""
        if at <= self.back_from:
            return self.tempo
        if at >= self.back_to or abs(self.tempo - 1) < 1e-9:
            return 1.0
        return self.tempo + (1 - self.tempo) * (at - self.back_from) / (self.back_to - self.back_from)


@dataclass(frozen=True)
class Look:
    """What can be chosen for two songs."""
    works: dict = field(default_factory=dict)       # preset -> '' or why it cannot be used
    most: int = LENGTHS[-1]                         # beats there is room for
    beat_s: float = 60 / SOME_BPM                   # s of one beat
    suggested: str = AUTO
    why: str = ''                                   # the key of its reason (``texts.MIX_WHY``)


def trim_db(heard: Heard) -> float:
    """What a song is turned up or down by, so that all are about equally loud."""
    return max(-MOST_DOWN, min(MOST_UP, TARGET_DB - heard.loud))


class _Two:
    """Two songs beside each other."""

    def __init__(self, one: Heard, other: Heard, a, b, now: float | None = None):
        self.one, self.other = one, other
        self.change = setorder.change(a, b) if a.bpm and b.bpm and a.key and b.key else None
        times = min((1, 2, 0.5), key=lambda times: abs(math.log2(b.bpm * times / a.bpm))) if a.bpm and b.bpm else 1.0
        self.near = bool(a.bpm and b.bpm) and setorder._within(b.bpm * times / a.bpm - 1, MATCH_WITHIN)
        self.first = one.beat_near(a.bpm, now) if now is not None else one.beat(a.bpm, True)
        self.second = other.beat(b.bpm * times if b.bpm else None, False)
        self.clear = self.first is not None and self.second is not None and self.first.sure and self.second.sure
        self.room = min(one.full_to - (one.begins + OWN_S if now is None else now), SHARE_OF_NEXT * (other.full_to - other.begins))
        self.beat_s = self.first.period if self.clear else 60 / (a.bpm or SOME_BPM)

    def why_not(self, kind: str) -> str:
        """'' for a preset that works."""
        if kind in ON_BEAT:
            return NO_BEAT if not self.clear else TOO_FAR if not self.near else NO_BASS if kind == DROP and not self.drop() else ''
        return ''

    def drop(self, wanted: int = 0) -> int:
        """How many beats a drop takes, so that it lands where the next song's bass hits, best where it comes in: ``wanted`` if that will do, 0 if none does."""
        begins, beat = _first_beat(self.second, self.other.begins), self.second.period
        found = {beats: self.other.drop(begins + beats * beat, beat) for beats in {*DROPS, wanted} if 0 < beats <= self.most()}
        if found.get(wanted):
            return wanted
        best = max(found, key=lambda beats: (found[beats], beats == SHORT), default=0)
        return best if found.get(best) else 0

    def most(self) -> int:
        return max((beats for beats in LENGTHS if beats * self.beat_s <= max(self.room, LENGTHS[0] * self.beat_s)), default=LENGTHS[0])


def make(one: Heard, other: Heard, a, b, kind: str = AUTO, beats: int = 0, *, now: float | None = None, speed: float = 1.0) -> Mix:
    """The change from ``one`` (its result ``a``) into ``other`` (``b``), as ``kind`` and ``beats`` long (0: the app chooses). ``now``: not at the
    song's end but as soon as this place in it is reached, at the next bar; ``speed``: how fast ``one`` plays there."""
    two = _Two(one, other, a, b, now)
    first, second, clear = two.first, two.second, two.clear
    kind = kind or _suggest(two, a, b)[0]
    why = two.why_not(kind)
    if why:                                             # (chosen before the BPM was put right, or for other songs)
        kind = _suggest(two, a, b)[0] if why == NO_BASS else FADE
    matched = clear and two.near and kind != CUT and (kind != ECHO or abs(second.period / first.period - 1) <= ECHO_BEND)
    if kind == CUT:
        seconds, beats = CUT_S, 0
    elif matched or kind == ECHO:
        beats = two.drop(beats) if kind == DROP else min(beats, two.most()) if beats else _usual(two, kind)
        seconds = beats * (second.period * speed if clear and not matched else two.beat_s)      # (an echo repeats on the next song's beats)
    else:
        long = beats * two.beat_s if beats else LOOSE_FADE_S
        seconds = min(long, max(two.room, 1.0) if beats else 0.25 * min(one.ends - one.begins, other.ends - other.begins))
        beats = 0
    tempo = second.period / first.period if matched else 1.0
    if now is None:
        out_at = max(one.begins, (one.full_to if beats or kind == CUT else one.ends) - (0.0 if kind == ECHO else seconds))
    else:
        out_at = now
    in_at = _first_beat(second, other.begins) if matched and kind in ON_BEAT else other.begins
    if clear and (matched or kind in (CUT, ECHO)):
        in_at, out_at = _on_the_bar(first, second, shift_between(first, second)[0], in_at, out_at, backward=now is None)
    if kind in (CUT, ECHO):
        out_at, in_at = before_the_beat(out_at, in_at)
    if kind != ECHO:                                    # (an echo goes on where the song is over)
        seconds = min(seconds, max(CUT_S, one.seconds - out_at))
    # ``seconds`` is counted in the song that plays; it may be running faster or slower itself
    glide = other.begins if not matched else in_at + seconds * tempo
    return Mix(kind, out_at, in_at, seconds / speed, tempo * speed if matched else 1.0, glide,
               glide + GLIDE_BEATS * second.period if matched else glide, matched or (clear and kind in (CUT, ECHO)), beats, BAR * first.period if clear else 0.0,
               speed if matched else 0.0)


def before_the_beat(out_at: float, in_at: float) -> tuple[float, float]:
    """Where a cut is made so that the next song's first drum is whole, and the one the other song would play there is not heard at all."""
    return max(0.0, out_at - CUT_EARLY_S), max(0.0, in_at - CUT_EARLY_S)


def _usual(two: _Two, kind: str) -> int:
    """How long the app makes it."""
    beats = USUAL[kind]
    if kind == ECHO and _thin(two.other.opening(two.beat_s * SHORT)):
        return 2 * TAIL                                 # (it fills what the next song leaves empty)
    while beats > BAR and beats * two.beat_s > LONGEST_S:
        beats //= 2
    while beats > BAR and beats * two.beat_s > max(SHORTEST_S, two.room):
        beats //= 2
    return beats


def _first_beat(beat, begins: float) -> float:
    """The next song's first beat: what stands before it (half a beat of a word) would put every step of the mix off the beat."""
    place = beat.at + beat.first * BAR * beat.period
    return place + math.ceil((begins - place) / beat.period - NEARLY) * beat.period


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


# ---------------------------------------------------------------- what is suggested

BASS_BOTH = -9.0                    # dB: the bass of a song's end or beginning, beside all of it, from which it is "heavy"
THIN = 8.0                          # dB: the next song's first beats are this much softer than it usually is, or have so little bass: it starts without its beat
QUIET_END = 7.0                     # dB: the end is this much softer than the song
ENERGY_UP = 1.0                     # the next song has this much more energy (of 10)


def look(one: Heard, other: Heard, a, b) -> Look:
    """What a person can choose here, and what the app would try. Rules, no more: nothing here knows what singing is, or taste."""
    two = _Two(one, other, a, b)
    works = {kind: two.why_not(kind) for kind in (*ON_BEAT, ECHO, FADE, CUT)}
    return Look(works, two.most(), two.beat_s, *_suggest(two, a, b))


def _thin(start) -> bool:
    return start.softer > THIN or start.bass < -THIN


def _suggest(two: _Two, a, b) -> tuple[str, str]:
    ending, start = two.one.ending(two.beat_s * SHORT), two.other.opening(two.beat_s * SHORT)
    if not two.clear:                                   # (two full songs would only muddy each other in a fade)
        return (FADE if ending.softer > QUIET_END or start.softer > THIN else ECHO), 'beat'
    if not two.near:
        return ECHO, 'speed'
    if two.change is not None and two.change.keys == setorder.FAR:
        return ECHO, 'keys'
    if _thin(start):
        return LAYERS, 'thin_start'                     # (the song before carries on longest there: no hole)
    if a.energy is not None and b.energy is not None and b.energy - a.energy >= ENERGY_UP and two.drop():
        return DROP, 'energy'
    if ending.softer > QUIET_END:
        return FILTER, 'quiet_end'
    if min(ending.bass, start.bass) > BASS_BOTH:
        return BLEND, 'bass'
    return OPEN, 'steady'
