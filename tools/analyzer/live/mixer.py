"""One continuous stream of a whole DJ set: each song goes over into the next as ``plan.Mix`` says. No Qt.

To the sound engine a ``MixStream`` is a song like any other (it has what ``core.sound.stream.Decoder`` has): the Feeder reads it on the
sound thread. The songs' own decoders run ahead on their threads; here they are stretched, laid over each other, sent through the EQ
and kept from clipping. ``where(seconds)`` says which song is heard at a moment of the stream, and where in it.
"""
from __future__ import annotations

import math
import threading
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from core.sound.limiter import Limiter
from core.sound.stream import FRAME_BYTES, Decoder

from . import plan
from .heard import BAR
from .knobs import CUT, ECHO, FADE
from .recipes import BASS_HZ, HIGH_HZ, NOTHING, ONE, Part, Recipe, echo_at, recipe, value
from .stretch import Stretcher
from .tone import SMALL, Knobs, Split, Sweep, Tone

AHEAD_S = 6.0                       # the next song's decoder starts this long before it is heard
BLOCK = 1024                        # frames made at once, at most
RECENT_S, SOFT_S = 3.0, 0.006       # what is kept of a song for its echo, and how soft each repeat begins and ends
EMPTY_DB = 8.0                      # a beat this much softer than the loudest of the last ones is not worth repeating
DARKER = 0.75                       # each repeat keeps this share of the highs of the one before
EASE_S, SUDDEN_S = 0.04, 0.006      # from the untouched song into its bands, and back; the second where all of it is there at once
BOTH = 0.18                         # so much quieter where both are full: two songs are louder than one
SKIP_S = 0.35                       # "Next": how long the one song goes over into the other
TRIM_S = 1.5                        # a loudness that is known late is reached within this
LATE_S = 0.02                       # a change off the beat that cannot begin in time is tried again after this
REMEMBER = 400                      # so many places of the stream are kept for ``where``


@dataclass(frozen=True)
class Song:
    """What is played: ``key`` is the caller's name for it."""
    key: int
    path: Path
    trim: float = 0.0               # dB
    begins: float = 0.0             # s: its first sound


@dataclass(frozen=True)
class Place:
    """What is heard at a moment. ``other``: the song that is coming in or going out, 0 for none."""
    key: int
    at: float
    speed: float = 1.0
    other: int = 0
    other_at: float = 0.0
    share: float = 0.0              # how far the change is, 0..1


class _Deck:
    """One song being played."""

    def __init__(self, song: Song, at: float, rate: int, decoder, tempo=lambda at: 1.0):
        self.song, self.rate = song, rate
        self.decoder = decoder(song.path, rate, at).start()
        self.stretch = Stretcher(rate, at, tempo)
        self.trim = 10 ** (song.trim / 20)
        self._recent: deque[np.ndarray] = deque()   # the last two seconds, for an echo
        self._kept = 0

    def remember(self, sound: np.ndarray):
        self._recent.append(sound)
        self._kept += len(sound)
        while self._kept - len(self._recent[0]) > RECENT_S * self.rate:
            self._kept -= len(self._recent.popleft())

    def recent(self) -> np.ndarray:
        return np.concatenate(self._recent) if self._recent else np.zeros((1, 2), np.float32)

    @property
    def at(self) -> float:
        return self.stretch.at

    @property
    def speed(self) -> float:
        return self.stretch.tempo(self.at)

    def ready(self, frames: int = 1) -> bool:
        """It has sound for so many frames, or never will have any more."""
        decoder = self.decoder
        return decoder.available() >= max(1, self.stretch.wants(frames)) * FRAME_BYTES or decoder.decoded or decoder.finished

    def take(self, frames: int) -> tuple[np.ndarray, bool]:
        """(up to ``frames`` samples, the song is over)"""
        data = self.decoder.read(self.stretch.wants(frames) * FRAME_BYTES)
        if data:
            self.stretch.feed(np.frombuffer(data, '<f4').reshape(-1, 2))
        self.stretch.ended = self.decoder.finished
        sound = self.stretch.take(frames)
        return sound, self.stretch.ended and len(sound) < frames

    def level(self, sound: np.ndarray) -> np.ndarray:
        wanted = 10 ** (self.song.trim / 20)
        if self.trim == wanted:
            return sound * self.trim if self.trim != 1 else sound
        most = len(sound) / (TRIM_S * self.rate)
        after = self.trim + max(-most, min(most, wanted - self.trim))
        ramp = np.linspace(self.trim, after, len(sound) + 1, dtype=np.float32)[1:, None]
        self.trim = after
        return sound * ramp


class _Voice:
    """One song during a mix: its bands, its filter and its loudness follow the curves of the preset (``recipes.Part``)."""

    def __init__(self, rate: int, part: Part):
        self.part = part
        self._split = None if (part.low, part.mid, part.high) == (ONE, ONE, ONE) else Split(rate, BASS_HZ, HIGH_HZ)
        self._sweep = None if part.filter == NOTHING else Sweep(rate, part.filter[0][1])

    def shaped(self, sound: np.ndarray, places: np.ndarray, quieter) -> np.ndarray:
        """``quieter``: a factor for all but the bass, where both songs are full."""
        part = self.part
        if self._split is not None:
            low, mid, high = self._split.parts(sound)
            sound = low * _loud(part.low, places) + (mid * _loud(part.mid, places) + high * _loud(part.high, places)) * quieter
        else:
            sound = sound * quieter
        if self._sweep is not None:
            sound = np.concatenate([self._sweep.step(sound[start:start + SMALL], value(part.filter, float(places[min(start + SMALL, len(places)) - 1])))
                                    for start in range(0, len(sound), SMALL)])
        return sound * _loud(part.level, places)


def _loud(points, places: np.ndarray):
    """The curve as a factor for every sample: equal power, so half and half is as loud as one."""
    if len(points) == 1:
        return points[0][1]
    at, values = zip(*points)
    return np.sin(np.interp(places, at, values) * (math.pi / 2))[:, None]


def _ramp(places: np.ndarray, begin: float, end: float) -> np.ndarray:
    """0 before ``begin``, 1 after ``end``."""
    return np.clip((places - begin) / max(1e-9, end - begin), 0.0, 1.0)[:, None]


class MixStream:
    """Plays ``song`` from ``at`` on, and whatever ``set_next`` says after it. Commands may come from any thread."""

    def __init__(self, song: Song, at: float, rate: int, *, knobs: Knobs = Knobs(), decoder=Decoder):
        self.rate, self.error, self.details = int(rate), None, ''
        self._make = decoder
        self._first = song, at
        self._lock = threading.RLock()
        self._deck: _Deck | None = None             # what plays …
        self._next: tuple[Song, plan.Mix | None] | None = None      # … what follows and how (None: when this one is over)
        self._coming: _Deck | None = None           # its deck, once it is needed
        self._mix: plan.Mix | None = None           # the change that is going on …
        self._mixed = 0                             # … and how many frames of it were made
        self._recipe: Recipe | None = None          # what its preset does …
        self._hurry: int | None = None              # frames made since "Next" was pressed during a mix
        self._voices: tuple[_Voice, _Voice] | None = None           # … to the song that goes, and to the one that comes
        self._echo: np.ndarray | None = None        # the whole echo
        self._leaving: list[threading.Thread] = []
        self._tone = Tone(rate)
        self._tone.knobs = knobs
        self._limiter = Limiter(rate, 2)
        self._made = 0                              # frames of the stream so far
        self._places: deque[tuple[int, Place]] = deque(maxlen=REMEMBER)
        self._over = False
        self._rest: np.ndarray | None = None        # what the limiter kept back, at the very end
        self.failed: list[tuple[int, str]] = []     # (key, why) of songs that could not be played

    # ----- from any thread -----
    def start(self) -> MixStream:
        self._deck = _Deck(*self._first, self.rate, self._make)
        return self

    def set_next(self, song: Song | None, mix: plan.Mix | None = None):
        """What follows the song that plays now. Ignored while a change is going on (ask ``mixing`` first)."""
        with self._lock:
            if self._mix is not None:
                return
            before = self._next
            self._next = (song, mix) if song is not None else None
            if self._coming is not None and (self._next is None or before is None or before[0].path != song.path or _start(before[1]) != _start(mix)):
                self._let_go(self._coming)
                self._coming = None

    def set_trim(self, key: int, trim: float):
        """How loud a song is was found out while it plays."""
        with self._lock:
            for deck in (self._deck, self._coming):
                if deck is not None and deck.song.key == key:
                    deck.song = Song(key, deck.song.path, trim, deck.song.begins)

    def skip(self):
        """Into the next song now, from its beginning, without a mix."""
        with self._lock:
            if self._mix is not None:
                self._hurry = self._hurry or 0          # out of the middle of it into the next song
            elif self._next is not None and self._deck is not None:
                song, mix = self._next
                self.set_next(song, plan.Mix(plan.FADE, self._deck.at, song.begins, SKIP_S))

    @property
    def knobs(self) -> Knobs:
        return self._tone.knobs

    @knobs.setter
    def knobs(self, knobs: Knobs):
        self._tone.knobs = knobs

    @property
    def mixing(self) -> bool:
        return self._mix is not None

    @property
    def now(self) -> tuple[int, float, float]:
        """(key, place in seconds, speed) of the song that is being made right now (a moment before it is heard)."""
        with self._lock:
            deck = self._deck
            return (deck.song.key, deck.at, deck.speed) if deck is not None else (self._first[0].key, self._first[1], 1.0)

    def where(self, seconds: float) -> Place:
        """What is heard at this moment of the stream."""
        frame = seconds * self.rate
        found = None
        with self._lock:
            places = list(self._places)
        for made, place in reversed(places):
            found = made, place
            if made <= frame:
                break
        if found is None:
            return Place(self._first[0].key, self._first[1])
        made, place = found
        later = max(0.0, min(0.5, (frame - made) / self.rate))
        return Place(place.key, place.at + later * place.speed, place.speed, place.other, place.other_at + later * place.speed if place.other else 0.0, place.share)

    def fed(self) -> bool:
        """Every song that is needed now has sound ready: for whoever reads faster than it is heard."""
        with self._lock:
            return all(deck is None or deck.ready(2 * BLOCK) for deck in (self._deck, self._coming))

    # ----- what the Feeder asks a decoder -----
    @property
    def decoded(self) -> bool:
        return False                                # nothing is joined to a set

    @property
    def finished(self) -> bool:
        return self._over and self._rest is not None and not len(self._rest)

    def available(self) -> int:
        return 0 if self.finished else FRAME_BYTES

    def read(self, max_bytes: int) -> bytes:
        frames = max_bytes // FRAME_BYTES
        with self._lock:
            if self._rest is not None:
                out, self._rest = self._rest[:frames], self._rest[frames:]
                return np.asarray(out, '<f4').tobytes()
            sound = self._make_sound(min(frames, BLOCK))
            if self._over:
                self._rest = np.concatenate([self._limiter.process(self._tone.process(sound)), self._limiter.flush()])
                return self.read(max_bytes)
            if not len(sound):
                return b''
            return np.asarray(self._limiter.process(self._tone.process(sound)), '<f4').tobytes()

    def stop(self, wait: float = 5.0):
        for thread in self._stop():
            thread.join(wait)

    def stop_in_background(self) -> threading.Thread:
        thread = threading.Thread(target=self.stop, name='set-player-stop', daemon=True)
        thread.start()
        return thread

    def _stop(self) -> list[threading.Thread]:
        with self._lock:
            for deck in (self._deck, self._coming):
                if deck is not None:
                    self._let_go(deck)
            self._deck = self._coming = self._next = self._mix = None
            self._over, self._rest = True, np.zeros((0, 2), np.float32)
            return self._leaving

    def _let_go(self, deck: _Deck):
        later = getattr(deck.decoder, 'stop_in_background', None)
        if later is None:
            deck.decoder.stop()
        else:
            self._leaving = [thread for thread in self._leaving if thread.is_alive()] + [later()]

    # ----- making the sound -----
    def _make_sound(self, frames: int) -> np.ndarray:
        nothing = np.zeros((0, 2), np.float32)
        if self._deck is None or not self._deck.ready():
            return nothing
        if self._mix is not None:
            return self._mix_sound(frames)
        deck, (song, mix) = self._deck, self._next or (None, None)
        if mix is not None:
            left = (mix.out_at - deck.at) / deck.speed
            if left < AHEAD_S:
                self._get_ready(song, mix)
            if left * self.rate < 1:
                if self._coming.ready():
                    self._begin(mix)
                    return self._mix_sound(frames)
                self._next = song, replace(mix, out_at=mix.out_at + (mix.bar or LATE_S))    # its decoder is not there yet: at the next bar
            else:
                frames = min(frames, max(1, int(left * self.rate)))
        elif song is not None and deck.decoder.decoded:
            self._get_ready(song, None)             # it follows at the very end: without a gap
        self._note(Place(deck.song.key, deck.at, deck.speed))
        sound, over = deck.take(frames)
        self._made += len(sound)
        sound = deck.level(sound)
        deck.remember(sound)
        if over and not len(sound):
            self._follow()
            return nothing
        return sound

    def _get_ready(self, song: Song, mix: plan.Mix | None):
        if self._coming is None:
            self._coming = _Deck(song, mix.in_at if mix is not None else 0.0, self.rate, self._make, mix.speed if mix is not None else lambda at: 1.0)

    def _begin(self, mix: plan.Mix):
        speed = self._deck.speed
        if mix.pace and abs(speed / mix.pace - 1) > 1e-6:       # this song was still gliding to its own speed when it was planned: the next one goes along
            mix = replace(mix, tempo=mix.tempo * speed / mix.pace, seconds=mix.seconds * mix.pace / speed, pace=speed)
            self._coming.stretch.tempo = mix.speed
        self._mix, self._mixed, self._hurry = mix, 0, None
        self._deck.stretch.tempo = lambda at: speed         # it does not change any more, so the beats stay together
        self._recipe = made = recipe(mix.kind if mix.on_beat or mix.kind in (CUT, ECHO) else FADE, mix.beats, mix.seconds)
        self._voices = _Voice(self.rate, made.goes), _Voice(self.rate, made.comes)
        self._echo = self._echo_of(mix, speed) if made.echo else None

    def _echo_of(self, mix: plan.Mix, speed: float) -> np.ndarray:
        """The last beat of the song that goes, without its bass and with soft ends, again and again: each time fainter and darker, and every time on a beat of
        the next song, whose beats may be longer or shorter."""
        every = max(1, round(mix.seconds / max(1, mix.beats) * self.rate))
        long = max(1, round(mix.bar / BAR / speed * self.rate)) if mix.bar else every
        _low, mid, high = Split(self.rate, BASS_HZ, HIGH_HZ).parts(self._deck.recent())
        mid, high = (band[_worth_it(mid + high, long)][:every].copy() for band in (mid, high))
        soft = min(int(SOFT_S * self.rate), len(mid) // 4)
        if soft:
            ramp = np.linspace(0, 1, soft)[:, None]
            for band in (mid, high):
                band[:soft] *= ramp
                band[-soft:] *= ramp[::-1]
        whole = np.zeros((every * max(1, mix.beats), 2), np.float32)
        for number in range(max(1, mix.beats)):
            whole[number * every:number * every + len(mid)] = (mid + high * DARKER ** number) * echo_at(number + 1, mix.beats)
        return whole

    def _mix_sound(self, frames: int) -> np.ndarray:
        mix, one, other = self._mix, self._deck, self._coming
        total = max(1, round(mix.seconds * self.rate))
        frames = min(frames, max(1, total - self._mixed))
        if not (one.ready(frames) and other.ready(frames)):         # a slow drive: both wait, or their beats would come apart
            return np.zeros((0, 2), np.float32)
        share = self._mixed / total
        heard, second = (one, other) if share < 0.5 and self._hurry is None else (other, one)
        self._note(Place(heard.song.key, heard.at, heard.speed, second.song.key, second.at, share))
        (incoming, _over), (outgoing, _over) = other.take(frames), one.take(frames)
        size = max(len(incoming), len(outgoing))
        incoming, outgoing = _filled(other.level(incoming), size), _filled(one.level(outgoing), size)
        places = (self._mixed + np.arange(size)) / total
        dry = outgoing
        if self._echo is not None:
            outgoing = self._echoes(size)
        self._mixed += size
        self._made += size
        sound = self._lay_over(places, outgoing, incoming)
        if self._echo is not None and places[0] * mix.seconds < SOFT_S:         # the song itself ends softly under its echo
            sound = (sound + dry * (1 - _ramp(places, 0.0, SOFT_S / mix.seconds))).astype(np.float32)
        done = self._mixed >= total or not size
        if self._hurry is not None:
            share = np.clip((self._hurry + np.arange(1, size + 1)) / (SKIP_S * self.rate), 0, 1)[:, None]
            sound = (sound * (1 - share) + incoming * share).astype(np.float32)
            self._hurry += size
            done = done or self._hurry >= SKIP_S * self.rate
        if done:
            self._let_go(one)
            self._deck, self._coming, self._mix, self._next, self._voices, self._echo = other, None, None, None, None, None
        return sound

    def _echoes(self, size: int) -> np.ndarray:
        return _filled(self._echo[self._mixed:self._mixed + size], size)

    def _lay_over(self, places: np.ndarray, outgoing: np.ndarray, incoming: np.ndarray) -> np.ndarray:
        made, (goes, comes) = self._recipe, self._voices
        if goes.part.plain and comes.part.plain:
            return (goes.shaped(outgoing, places, 1) + comes.shaped(incoming, places, 1)).astype(np.float32)
        together = _loud(goes.part.mid, places) * _loud(goes.part.level, places) * _loud(comes.part.mid, places) * _loud(comes.part.level, places)
        quieter = 1 if made.echo else 1 - BOTH * together
        sound = goes.shaped(outgoing, places, quieter) + comes.shaped(incoming, places, quieter)
        # from the untouched song into its bands, and at the end back to the other one, which is untouched again
        ease = min(0.1, EASE_S / self._mix.seconds)
        back = min(0.1, SUDDEN_S / self._mix.seconds) if made.sudden else ease
        if places[0] < ease and not made.echo:
            share = _ramp(places, 0.0, ease)
            sound = sound * share + outgoing * (1 - share)
        end = 1 - (plan.CUT_EARLY_S / self._mix.seconds if made.sudden else 0.0)      # (a drop: the drum it lands on begins a little before its beat, and has to be whole)
        if places[-1] > end - back:
            share = _ramp(places, end - back, end)
            sound = sound * (1 - share) + incoming * share
        return sound.astype(np.float32)

    def _follow(self):
        """The song is over (or could not be played) and no change was planned in time: the next one starts right here."""
        gone, self._deck = self._deck, None
        error = getattr(gone.decoder, 'error', None)
        if error is not None:
            self.failed.append((gone.song.key, str(error)))
        self._let_go(gone)
        if self._next is None:
            self._over = True
            return
        song, mix = self._next
        self._get_ready(song, plan.Mix(plan.CUT, 0.0, mix.in_at if mix is not None else 0.0, 0.0) if self._coming is None else mix)
        self._deck, self._coming, self._next = self._coming, None, None

    def _note(self, place: Place):
        self._places.append((self._made, place))


def _worth_it(sound: np.ndarray, long: int) -> slice:
    """The last beat in which something is heard."""
    ends = range(len(sound), long - 1, -long) or [len(sound)]
    loud = [10 * math.log10(float(np.square(sound[max(0, end - long):end]).mean()) + 1e-12) for end in ends]
    end = next(end for end, level in zip(ends, loud) if level >= max(loud) - EMPTY_DB)
    return slice(max(0, end - long), end)


def _start(mix: plan.Mix | None) -> tuple:
    return (mix.in_at, mix.tempo, mix.back_from, mix.back_to) if mix is not None else ()


def _filled(sound: np.ndarray, size: int) -> np.ndarray:
    return sound if len(sound) == size else np.concatenate([sound, np.zeros((size - len(sound), 2), np.float32)])
