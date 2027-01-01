"""The transitions of a whole set, and what the app knows about its songs for them. No Qt.

The set's player, the card of a transition, "Order again" and the export all ask here, so they always say the same. What was heard in a song is kept on the
disk (``dj-songs.json`` beside the settings): listening takes about a second, once.
"""
from __future__ import annotations

import base64
import functools
import json
import os
import threading
from dataclasses import dataclass, field

import numpy as np

from core import parallel, settings

from .. import memory
from . import choose, form, heard, plan, voice
from .form import Form
from .knobs import AUTO, CUT, DROP, ECHO, How

FILE_NAME = 'dj-songs.json'
VERSION = 2                         # raise it whenever ``form``, ``voice`` or the sketch would come out differently
MOST_SONGS = 5000                   # those not used for longest go first
NEAR = 12                           # "Order again" listens to a song's transitions into so many others, the likeliest ones
MOST_TRIES = 20_000                 # pairs whose tries are remembered while the app runs
# What that takes (measured, songs of four minutes): 28 KB for a song that was used since the start, 45 KB for each one in the file, 10 KB for a pair.
# "Order again" on 200 songs: 2400 pairs, 23 MB, 17 s the first time and 0.1 s after that. So a smaller limit would cost more than it saves.


@dataclass(frozen=True, eq=False)
class Sketch:
    """What is remembered of a song: enough to say where it can be left and entered."""
    seconds: float
    begins: float
    ends: float
    full_to: float
    loud: float
    bpm: float                      # the speed ``form`` was read for
    form: Form | None
    voice: np.ndarray               # 0..1 for each ``voice.STEP_S``: how likely somebody sings or raps

    def fits(self, bpm: float | None) -> bool:
        return bool(bpm) and self.form is not None and self.form.grid_sure and abs(self.bpm / bpm - 1) < 0.003

    @functools.cached_property
    def sung(self) -> np.ndarray:
        """The same, sharper: below ``NO_VOICE`` nobody is taken to sing, above ``VOICE`` somebody is."""
        return np.clip((self.voice - NO_VOICE) / (VOICE - NO_VOICE), 0.0, 1.0)

    def voice_share(self, begins: np.ndarray, ends: np.ndarray) -> np.ndarray:
        """How much of a voice is heard between two times (arrays)."""
        added = np.concatenate([[0.0], np.cumsum(self.sung)])
        low, high = (np.clip(times / voice.STEP_S, 0, len(self.voice)) for times in (begins, ends))
        at = np.arange(len(added))
        return (np.interp(high, at, added) - np.interp(low, at, added)) / np.maximum(1e-6, (ends - begins) / voice.STEP_S)

    def mid_line(self, at: float) -> float:
        """0..1: somebody is in the middle of a line there; 0 in a breath between two."""
        near = self.sung[max(0, round((at - LINE_S) / voice.STEP_S)):max(1, round((at + LINE_S) / voice.STEP_S))]
        return float(near.min()) if len(near) else 0.0


NO_VOICE, VOICE = 0.3, 0.75          # (of songs it had never heard: below the first 14 % have one after all, above the second 97 %)
LINE_S = 0.25                       # a breath within so many seconds of a place is one there


_LISTENING = threading.Lock()       # this part is hard work in Python: one song at a time …
AT_ONCE = 2                         # … while the next one is decoded


def sketch_of(path, bpm: float, *, cancel=None) -> Sketch:
    """Listen to a whole song (about a second)."""
    sound = []
    song = heard.listen(path, cancel=cancel, whole=sound)
    if not sound:                                   # too long for that: it is left at its end
        return Sketch(song.seconds, song.begins, song.ends, song.full_to, song.loud, bpm, None, np.zeros(1, np.float32))
    with _LISTENING:
        built, sung = form.read((sound[0][:, 0] + sound[0][:, 1]) / 2, bpm), voice.read(sound[0])
    return Sketch(song.seconds, song.begins, song.ends, song.full_to, song.loud, bpm, built, sung)


class Ears:
    """The sketches, on the disk and in memory. From any thread."""

    def __init__(self, path=None):
        self.path = path or settings.config_path().parent / FILE_NAME
        self._lock = threading.RLock()
        self._stored: dict | None = None
        self._open: dict[str, tuple[object, Sketch]] = {}       # (without a limit: a set of more than MOST_SONGS would be listened to again and again)
        self._changed = False

    def find(self, path, bpm: float | None) -> Sketch | None:
        """What is known of a song at this speed (None: ``learn`` it)."""
        stamp, key = memory.stamp(path), str(path)
        if stamp is None or not bpm:
            return None
        with self._lock:
            seen = self._open.get(key)
            if seen is None or seen[0] != stamp:
                values = self._read().get(key)
                sketch = _from_stored(values, stamp) if values else None
                if sketch is None:
                    return None
                seen = self._open[key] = stamp, sketch
        return seen[1] if abs(seen[1].bpm / bpm - 1) < 0.003 else None

    def add(self, path, stamp, sketch: Sketch):
        if stamp is None:
            return
        with self._lock:
            self._open[str(path)] = stamp, sketch
            songs = self._read()
            songs.pop(str(path), None)
            songs[str(path)] = _to_stored(sketch, stamp)
            for key in list(songs)[:max(0, len(songs) - MOST_SONGS)]:
                del songs[key]
            self._changed = True

    def save(self):
        with self._lock:
            if not self._changed:
                return
            data = json.dumps({'version': VERSION, 'songs': self._read()}, separators=(',', ':')).encode('utf-8', 'surrogatepass')
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            temp.write_bytes(data)
            os.replace(temp, self.path)
            self._changed = False

    def _read(self) -> dict:
        if self._stored is None:
            try:
                data = json.loads(self.path.read_bytes().decode('utf-8', 'surrogatepass'))
                self._stored = data['songs'] if data.get('version') == VERSION and isinstance(data.get('songs'), dict) else {}
            except (OSError, ValueError, KeyError, AttributeError, TypeError):
                self._stored = {}                   # (it is only worked out again)
        return self._stored


def _to_stored(sketch: Sketch, stamp) -> dict:
    sung = base64.b85encode(np.round(np.clip(sketch.voice, 0, 1) * 255).astype(np.uint8).tobytes()).decode()
    numbers = [round(value, 4) for value in (sketch.seconds, sketch.begins, sketch.ends, sketch.full_to, sketch.loud, sketch.bpm)]
    return {'stamp': list(stamp), 'numbers': numbers, 'voice': sung, 'form': sketch.form.to_dict() if sketch.form is not None else None}


def _from_stored(values: dict, stamp) -> Sketch | None:
    try:
        if list(values['stamp']) != list(stamp):
            return None
        sung = np.frombuffer(base64.b85decode(values['voice']), np.uint8).astype(np.float32) / 255
        built = values['form']
        return Sketch(*(float(number) for number in values['numbers']), Form.from_dict(built) if built is not None else None, sung)  # pyright: ignore[reportCallIssue]
    except (KeyError, TypeError, ValueError):
        return None


@dataclass
class Planner:
    """Which transition each song of a set gets."""
    ears: Ears = field(default_factory=Ears)
    _tries: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def learn(self, songs, *, cancel=None, on_song=lambda done: None):
        """Listen to those songs of a set that are not known yet. One that cannot be read is left alone: whoever plays it will say so."""
        wanted = [song for song in songs if song.result.bpm and not song.missing and self.ears.find(song.path, song.result.bpm) is None]
        done = []

        def one(_index, song):
            self.know(song.path, song.result.bpm, cancel=cancel)
            done.append(song)
            on_song(len(done) / len(wanted))
        try:
            parallel.run_all(one, wanted, workers=AT_ONCE, cancel=cancel)
        finally:
            try:
                self.ears.save()
            except OSError:
                pass                                # worked out again next time

    def knows(self, songs) -> bool:
        """All of these were listened to."""
        return all(song.missing or not song.result.bpm or self.ears.find(song.path, song.result.bpm) is not None for song in songs)

    def know(self, path, bpm: float, *, cancel=None) -> Sketch | None:
        """One song, listened to now if it has to be."""
        found = self.ears.find(path, bpm)
        stamp = memory.stamp(path)
        if found is None and bpm and stamp is not None:
            found = sketch_of(path, bpm, cancel=cancel)
            self.ears.add(path, stamp, found)
        return found

    def tries(self, one, other, how: How = How(), whole: bool = False) -> list[choose.Try]:
        """What can be done between two songs of a set, the best first; [] where the bars of one are not known."""
        a, b = one.result, other.result
        if not a.bpm or not b.bpm or not a.camelot or not b.camelot:
            return []
        first, second = self.ears.find(one.path, a.bpm), self.ears.find(other.path, b.bpm)
        if first is None or second is None or not first.fits(a.bpm) or not second.fits(b.bpm):
            return []
        key = (str(one.path), a.bpm, a.camelot, str(other.path), b.bpm, b.camelot, tuple(how), whole)
        with self._lock:
            seen = self._tries.get(key)
        found = seen[2] if seen is not None and seen[0] is first and seen[1] is second else None        # (a song that was heard again is another sketch)
        if found is None:
            found = choose.tries(first, second, a, b, whole=whole, kinds=(how[0],) if how[0] else None, lengths=how[1])
            if not found and how[0] == DROP:                # no bass to drop into: as if nothing had been chosen
                found = choose.tries(first, second, a, b, whole=whole)
            with self._lock:
                if len(self._tries) >= MOST_TRIES:
                    self._tries.clear()
                self._tries[key] = first, second, found
        return found

    def drops(self, one, other, whole: bool = False) -> bool | None:
        """Is there a place in the next song to drop into? None where its bars are not known."""
        return any(each.kind == DROP for each in self.tries(one, other, How(DROP), whole)) if self.tries(one, other, How(), whole) else None

    def mixes(self, songs, hows, whole: bool = False) -> list[plan.Mix | None]:
        """The transition after each song but the last; None where ``plan.make`` has to do it."""
        made, before = [], ()
        for one, other, how in zip(songs, songs[1:], hows):
            best = self._best(one, other, how, whole, before, made[-1] if made else None)
            made.append(self.mix(best) if best is not None else None)
            before = (*before[-3:], best.kind if best is not None else AUTO)
        return made

    def _best(self, one, other, how: How, whole: bool, before: tuple, last: plan.Mix | None) -> choose.Try | None:
        """The best try that begins only when the song is there and at its own speed again after the mix it came in with (``last``). A length that was chosen by hand
        and leaves no room for that is halved."""
        free = max(last.in_at + last.seconds * last.tempo, last.back_to if last.tempo != 1 else 0.0) if last is not None else 0.0
        while True:
            best = choose.best([each for each in self.tries(one, other, how, whole) if last is None or self.mix(each).out_at >= free], before)
            if best is not None or how[1] <= heard.BAR:
                return best
            how = How(how[0], how[1] // 2)

    def best(self, songs, hows, whole: bool = False) -> choose.Try | None:
        """What the app itself would do into the last of these songs, whatever was chosen there."""
        if len(songs) < 2:
            return None
        mixes = self.mixes(songs[:-1], hows, whole)
        return self._best(*songs[-2:], How(), whole, tuple(mix.kind if mix is not None else AUTO for mix in mixes)[-3:], mixes[-1] if mixes else None)  # pyright: ignore[reportCallIssue]

    def chosen(self, songs, hows, how: How, whole: bool = False) -> plan.Mix | None:
        """The transition into the last of these songs, done as ``how``."""
        return self.mixes(songs, [*hows[:-1], how], whole)[-1] if len(songs) > 1 else None

    def later(self, one, other, how: How, at: float) -> plan.Mix | None:
        """The best transition that begins after this place of the song."""
        for whole in (False, True):
            found = [mix for each in self.tries(one, other, how, whole) if (mix := self.mix(each)).out_at > at]
            if found:
                return found[0]
        return None

    @staticmethod
    def mix(best: choose.Try) -> plan.Mix:
        """A try as the mixer wants it. Only from what the try itself was made of: the files are not looked at again, they may be gone or others by now."""
        first, second = best.one.form, best.other.form
        beat, times = first.bar / heard.BAR, choose.pace(first, second)
        leaves, in_at = first.first + best.leave * first.bar, second.first + best.enter * second.bar
        if best.kind == CUT:
            leaves, in_at = plan.before_the_beat(*_from_its_start(leaves, in_at, best.other.begins, second.bar))
            return plan.Mix(CUT, leaves, in_at, plan.CUT_S, on_beat=True, bar=first.bar, back_from=in_at, back_to=in_at, why=best.why)
        tempo = second.bar / heard.BAR / times / beat
        if best.kind == ECHO:
            leaves, in_at = plan.before_the_beat(*_from_its_start(leaves, in_at, best.other.begins, second.bar))
            if abs(tempo - 1) > plan.ECHO_BEND:
                beat, tempo = beat * tempo, 1.0
        seconds = best.beats * beat
        out_at = leaves if best.kind == ECHO else leaves - seconds
        glide = in_at + seconds * tempo
        return plan.Mix(best.kind, max(0.0, out_at), max(0.0, in_at), seconds, tempo, glide if tempo != 1 else in_at,
                        glide + plan.GLIDE_BEATS * second.bar / heard.BAR if tempo != 1 else in_at, True, best.beats, first.bar,
                        1.0 if tempo != 1 else 0.0, best.why)          # (1.0: should the song still be on its way back to its own speed, the mixer takes that into account)

    def points(self, songs, likely, whole: bool = False, *, cancel=None) -> dict[tuple[int, int], float]:
        """How good the best transition between songs is, for the pairs worth looking at: ``likely(a)`` gives the numbers of the songs that may follow."""
        found = {}
        for a in range(len(songs)):
            if cancel is not None:
                cancel.check()
            for b in list(likely(a))[:NEAR]:
                tries = self.tries(songs[a], songs[b], whole=whole)
                if tries:
                    found[a, b] = tries[0].points
        return found


def _from_its_start(leaves: float, in_at: float, begins: float, bar: float) -> tuple[float, float]:
    """A cut (or an echo) into a song's first full bar takes along what is played before it (v.9.1.1: half a second or more was missing). The other song makes room, so
    its bars go on in the next one's."""
    before = in_at - begins
    if not NEARLY * bar < before < (1 + NEARLY) * bar:
        return leaves, in_at
    return (leaves if before > (1 - NEARLY) * bar else leaves - before), begins


NEARLY = 0.04                       # of a bar


_planner: Planner | None = None
_making = threading.Lock()


def planner() -> Planner:
    """The app's own."""
    global _planner
    with _making:
        if _planner is None:
            _planner = Planner()
        return _planner

