"""The set's own player, without its looks (``panel.py``): plays a DJ set as one mix (``mixer``), keeps one song ahead (it is listened to and
its change planned in the background) and follows what is heard. The person can stop, skip, seek, mix at once and turn the knobs.

A song that cannot be played is left out. The maths (numpy, scipy) is imported with the first song, in the background. When something else in the app makes sound the set pauses, and the other way round.
"""
from __future__ import annotations

import threading
from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer, Signal

from core import proc, settings
from core.errors import Cancelled, MultitoolError

from .. import logic, memory
from .knobs import DROP, FADE, How, Knobs

if TYPE_CHECKING:
    from . import heard, mixer, plan

STOPPED, GETTING, PLAYING, PAUSED = 'stopped', 'getting', 'playing', 'paused'
FOLLOW_MS = 100                     # how often it is looked which song is heard
BUFFER_MS = 90                      # of sound ready in the output: a mix costs more than a song, and a knob may answer a moment later
LEAD_S = 1.2                        # "Mix now": the next song needs this long to be there
AGAIN_S = 4.0                       # "Previous" later than this in a song: the same one again
LAST_S = 3.0                        # with less of a song left than this no mix is planned any more
SET = 'set'                         # what the engine calls the stream


def _output():
    from core.sound.output import AudioOutput
    return AudioOutput


class SetPlayer(QObject):
    changed = Signal()              # the song, the state or the plan
    said = Signal(str, bool)        # something for the person to read (an error?)
    lost = Signal(int)              # the id of a song that could not be played
    _done = Signal(object, object, object)

    def __init__(self, ctx, parent=None, *, output=None):
        """``output(parent, decoder=…)``: the sound engine (tests give one without a sound card)."""
        super().__init__(parent)
        self.ctx, self._output = ctx, output
        self.audio = None
        self.songs: tuple = ()
        self.how = lambda one, other: How()     # (what was chosen for the change between two songs)
        self.state = STOPPED
        self.current: int | None = None             # the id of the song that is heard …
        self.mix: plan.Mix | None = None            # … and how it goes into the next one, once that is planned
        self._mix_for: tuple[int, int] | None = None
        self.stream: mixer.MixStream | None = None
        self._cue: tuple[mixer.Song, float] | None = None
        self._planned: tuple[mixer.Song, plan.Mix | None] | None = None     # what follows; the stream gets it as soon as it takes it …
        self._given: tuple | None = None            # … (which stream got which plan)
        self._pair: tuple = (None, None)            # the two songs the plan is about
        self._studied: set[str] = set()             # the paths of the songs the card is about
        self.whole = False                          # songs are played to their end (``SetList.whole``)
        self._bad: set[int] = set()                 # the ids of songs that could not be played
        self._known: dict[str, heard.Heard] = {}
        self._stamps: dict[str, tuple | None] = {}  # … and the file as it was then (``memory.stamp``)
        self._knobs = Knobs()
        self._asked = 0                             # counts what was asked for: an answer to an older question is not used
        self._token = proc.CancelToken()
        self._one_at_a_time = threading.Lock()
        self._making_sound = False
        self._others = False                        # the Player was started since: the media keys are its again
        self._done.connect(lambda answer, result, error: answer(result, error))
        self._timer = QTimer(self)
        self._timer.setInterval(FOLLOW_MS)
        self._timer.timeout.connect(self._follow)
        ctx.bus.hush.connect(self._hushed)
        ctx.bus.playing.connect(self._player_plays)

    # ----- what is asked of it -----
    @property
    def active(self) -> bool:
        return self.state != STOPPED

    @property
    def running(self) -> bool:
        return self.state in (GETTING, PLAYING)

    @property
    def number(self) -> int | None:
        """The place in the set of the song that is heard."""
        return next((n for n, one in enumerate(self.songs) if one.id == self.current), None)

    @property
    def song(self):
        number = self.number
        return self.songs[number] if number is not None else self._last_song if self.current is not None else None

    @property
    def following(self):
        """The song that comes next; None at the end of the set."""
        number = self.number
        if number is None:                          # it was taken out of the set while it plays: what stands in its place now
            number = min(self._last_number, len(self.songs)) - 1
        return next((one for one in self.songs[number + 1:] if one.id not in self._bad and not one.missing), None) if self.current is not None else None

    def play(self, songs, begin: int = 0):
        """Play these songs from number ``begin`` on."""
        songs = tuple(songs)
        if not songs:
            return
        self.songs, self._bad = songs, set()
        first = next((one for one in songs[max(0, begin):] if not one.missing), None)
        if first is not None:
            self._go(first, play=True)

    def show_set(self, songs, whole: bool | None = None):
        """The set was changed: what is heard goes on, what follows may be another song. ``whole``: ``SetList.whole``."""
        before = self._outlook()
        self.songs, self.whole = tuple(songs), self.whole if whole is None else whole
        if self.number is not None:
            self._last_number, self._last_song = self.number, self.songs[self.number]
        if self.active:
            if before != self._outlook():
                self.plan_again()
            self.changed.emit()

    def _outlook(self) -> tuple:
        """All that the next transition depends on."""
        song, following = self.song, self.following
        until = self._line_up(following)                    # (which presets came before counts too)
        return (song and song.result, following and following.id, tuple((one.id, one.result) for one in until), tuple(self._hows(until)), self.whole)

    def _line_up(self, last) -> list:
        """The songs that are played, up to and with ``last``."""
        songs = [one for one in self.songs if one.id not in self._bad and not one.missing]
        return songs[:next((n for n, one in enumerate(songs) if last is not None and one.id == last.id), -1) + 1]

    def _hows(self, songs) -> list:
        return [self.how(*pair) for pair in zip(songs, songs[1:])]

    def plan_again(self):
        """How it goes on is decided anew: the set, or the kind of a change, is another one."""
        if self.active and self.state != GETTING and not (self._mixing() and self.mix is not None):     # (not the change going on)
            self.mix = self._mix_for = None
            self._prepare()
            self.changed.emit()

    def toggle(self):
        if self.state == PLAYING:
            self.pause()
        elif self.state == PAUSED:
            self._quiet_others()
            self.audio.resume()
        elif self.state == STOPPED and self.songs:
            self._go(self.songs[0], play=True)

    def pause(self):
        if self.state == PLAYING:
            self.audio.pause()
        elif self.state == GETTING:
            self.stop()

    def stop(self):
        self._asked += 1
        if self.audio is not None:
            self.audio.stop()
        self._stopped()

    def next(self):
        """Into the next song now, without waiting for the beat."""
        following = self.following
        if following is None:
            return
        if self.state == PLAYING and self.stream is not None and self._mix_for == (self.current, following.id):
            self.stream.skip()
        else:
            self._go(following)

    def previous(self):
        number = self.number
        if self.current is None:
            return
        if self.at() > AGAIN_S or not number:
            self.seek(0.0)
        else:
            self._go(self.songs[number - 1])

    def seek(self, seconds: float):
        """To another place in the song that is heard."""
        song = self.song
        if song is None or self.audio is None or self.state == GETTING:
            return
        known = self._known.get(str(song.path))
        most = (known.ends if known else song.seconds or 0) - 1
        self._start(song, max(0.0, min(seconds, most)))

    def mix_now(self):
        """The next song comes in at the next bar."""
        song, following, stream = self.song, self.following, self.stream
        if following is None or stream is None or self._mixing() or self.state != PLAYING:
            return
        one, other, how = self._known.get(str(song.path)), self._known.get(str(following.path)), self.how(song, following)
        if one is None or other is None:
            self.next()
            return
        self._asked += 1

        def work():
            from . import plan
            key, at, speed = stream.now
            return plan.make(one, other, song.result, following.result, *how, now=at + LEAD_S * speed, speed=speed) if key == song.id else None
        self._in_background(work, lambda mix, error: self._take_plan(song, following, mix) if mix is not None else None)

    @property
    def knobs(self) -> Knobs:
        return self._knobs

    @knobs.setter
    def knobs(self, knobs: Knobs):
        self._knobs = knobs
        if self.stream is not None:
            self.stream.knobs = knobs

    @property
    def volume(self) -> int:
        own = logic.options()['set_volume']
        if not isinstance(own, int) or isinstance(own, bool):
            own = settings.current().section('player', {'volume': 80})['volume']
        return max(0, min(100, own)) if isinstance(own, int) else 80

    def study(self, one, other, how, answer):
        """What can be chosen for the transition of these two songs of the set (they need not play): ``answer(plan.Look, the plan.Mix
        ``how`` makes)``, both None when one of them cannot be read."""
        self._studied = {str(one.path), str(other.path)}
        until, whole = self._line_up(other), self.whole
        hows = self._hows(until)

        def work():
            from . import chain, plan
            from .tone import _ready
            _ready()
            songs = self._listen(one), self._listen(other), one.result, other.result
            planner = chain.planner()
            for each in (one, other):
                planner.know(each.path, each.result.bpm, cancel=self._token)
            look, best, mix = plan.look(*songs), planner.best(until, hows, whole), planner.chosen(until, hows, how, whole)
            if best is not None:
                look = replace(look, suggested=best.kind, why=best.why)
            drops = planner.drops(one, other, whole)
            if drops is not None and look.works[DROP] in ('', plan.NO_BASS):
                look = replace(look, works={**look.works, DROP: '' if drops else plan.NO_BASS})
            return look, mix or plan.make(*songs, *how)
        self._in_background(work, lambda found, _error: answer(*(found or (None, None))), always=True)

    def set_volume(self, volume: int):
        logic.save_options(set_volume=int(volume))
        if self.audio is not None:
            self.audio.set_volume(volume / 100)

    # ----- what is heard -----
    def place(self) -> mixer.Place | None:
        """What is heard at this moment."""
        if self.stream is None or self.audio is None or self.state not in (PLAYING, PAUSED):
            return None
        return self.stream.where(self.audio.position)

    def at(self) -> float:
        place = self.place()
        if place is None:
            return self._cue[1] if self._cue is not None and self.active else 0.0
        return place.at if place.key == self.current else place.other_at

    def shape(self, song) -> heard.Heard | None:
        """The song's level from beginning to end, once it was listened to."""
        return self._known.get(str(song.path)) if song is not None else None

    # ----- how it does it -----
    _last_number, _last_song = 0, None

    def _mixing(self) -> bool:
        return self.stream is not None and self.stream.mixing

    def _quiet_others(self):
        self._making_sound, self._others = True, False
        self.ctx.bus.hush.emit()
        self._making_sound = False

    def _player_plays(self, _path: str, running: bool):
        if running:
            self._others = True
            self.pause()
            self.ctx.bus.set_deck(None)

    def _hushed(self):
        if not self._making_sound:
            self.pause()

    def _in_background(self, work, answer, always: bool = False):
        """``work()`` on a thread, one after the other; then ``answer(result, error)`` here, unless something else was asked meanwhile (``always``: also then)."""
        asked, token = self._asked, self._token

        def run():
            result = error = None
            try:
                with self._one_at_a_time:
                    if (always or asked == self._asked) and not token.cancelled:
                        result = work()
            except Cancelled:
                return
            except MultitoolError as problem:
                error = problem
            except Exception as problem:                    # noqa: BLE001 (a mix that cannot be planned must not stop the set)
                error = MultitoolError(str(problem))
                self.ctx.log(f'DJ set: {problem!r}')
            if not token.cancelled:
                try:
                    self._done.emit(lambda *found: answer(*found) if always or asked == self._asked else None, result, error)
                except RuntimeError:                        # the window is gone
                    pass
        threading.Thread(target=run, name='set-player', daemon=True).start()

    def _listen(self, song) -> heard.Heard:
        from . import heard
        known = self._still_known(song)
        if known is None:
            stamp = memory.stamp(song.path)
            known = self._known[str(song.path)] = heard.listen(song.path, cancel=self._token)
            self._stamps[str(song.path)] = stamp
            near = self._studied | {str(one.path) for one in self.songs[max(0, (self.number or 0) - 2):(self.number or 0) + 4]} | {str(song.path)}
            for path in [path for path in self._known if path not in near]:     # both ends of a song are 8 MB
                del self._known[path]
                self._stamps.pop(path, None)
        return known

    def _still_known(self, song) -> heard.Heard | None:
        """What was heard in it, unless the file was replaced since: its start, end and loudness would be another song's."""
        path, now = str(song.path), memory.stamp(song.path)
        if path in self._known and now is not None and now != self._stamps.get(path):
            return None
        return self._known.get(path)

    def _go(self, song, play: bool = False):
        """This song of the set from its beginning; ``play``: also when the set is paused."""
        self._asked += 1
        play = play or self.state != PAUSED
        self.current, self._last_song, self._last_number = song.id, song, next((n for n, one in enumerate(self.songs) if one.id == song.id), 0)
        self.mix = self._mix_for = self._planned = None
        known = self._known.get(str(song.path))             # (whether the file is still the same is asked in the background: a drive may be asleep)
        if known is not None:
            self._start(song, known.begins, play)
            return
        self._set_state(GETTING)

        def work():
            from .tone import _ready
            _ready()                                        # scipy, here and not on the sound thread
            return self._listen(song)

        def answer(known, error):
            if known is None:
                self._unplayable(song, error)
                return
            self._start(song, known.begins, play)
        self._in_background(work, answer)

    def _trim(self, song) -> float:
        from . import plan
        known = self._known.get(str(song.path))
        return plan.trim_db(known) if known is not None else 0.0

    def _unplayable(self, song, error):
        self._bad.add(song.id)
        self.lost.emit(song.id)
        self.said.emit(str(error or ''), True)
        following = self.following
        if following is not None:
            self._go(following)
        else:
            self.stop()

    def _start(self, song, at: float, play: bool = False):
        """The stream begins anew, with this place of this song. ``play``: also when the set is paused."""
        from . import mixer, plan
        known = self._known.get(str(song.path))
        self._cue = mixer.Song(song.id, song.path, plan.trim_db(known) if known is not None else 0.0), at
        self._planned = self.mix = self._mix_for = None
        audio = self._ensure_audio()
        running, self.stream = audio.state in (PLAYING, PAUSED), None
        if running:
            audio.seek(0.0)                                 # (a new stream from the cue: the engine merges many in a row)
            if play and audio.state == PAUSED:
                self._quiet_others()
                audio.resume()
            self.state = PLAYING if play else audio.state
        else:
            self._quiet_others()
            audio.play(SET, 0.0)
        self._timer.start()
        self._prepare()
        self.changed.emit()

    def _ensure_audio(self):
        if self.audio is None:
            self.audio = (self._output or _output())(self, decoder=self._make_stream, buffer_ms=BUFFER_MS, log=lambda text: self.ctx.log(f'DJ set: {text}'))
            self.audio.state_changed.connect(self._engine_state)
            self.audio.ended.connect(lambda _path: self._stopped())
            self.audio.error.connect(self._engine_error)
            self.audio.note.connect(self.said)
            self.audio.set_volume(self.volume / 100)
        chosen = settings.current().section('player', {'output': None})['output']      # the output chosen in the Player
        try:
            device = (bytes.fromhex(chosen['id']), str(chosen['name'])[:200]) if isinstance(chosen, dict) else (None, '')
        except (KeyError, TypeError, ValueError):
            device = (None, '')
        self.audio.set_output(*device)
        return self.audio

    def _make_stream(self, _path, rate: int, _start: float):
        """On the sound thread: the engine starts "the song"."""
        from . import mixer
        song, at = self._cue
        self.stream = mixer.MixStream(song, at, rate, knobs=self._knobs)
        return self.stream

    def _prepare(self):
        """Listen to the next song and plan the change into it."""
        song, following = self.song, self.following
        self._asked += 1
        self._pair = song, following
        if following is None:
            self._planned = (None, None)
            self._mix_for = None
            self._give_plan()
            return
        from . import mixer
        self._planned = mixer.Song(following.id, following.path), None       # (if it is not ready in time: straight after this one)
        self._give_plan()
        how, at, until, whole = self.how(song, following), self.at(), self._line_up(following), self.whole
        hows = self._hows(until)

        def work():
            from . import chain, plan
            one, other, planner = self._listen(song), self._listen(following), chain.planner()
            for each in (song, following):
                planner.know(each.path, each.result.bpm, cancel=self._token)
            mix = planner.mixes(until, hows, whole)[-1] if len(until) > 1 and until[-2].id == song.id else planner.mixes([song, following], [how], whole)[0]
            if mix is not None and at > mix.out_at - LEAD_S:        # somebody went past the place
                mix = planner.later(song, following, how, at + LEAD_S)
            return mix or plan.make(one, other, song.result, following.result, *how)

        def answer(mix, error):
            if mix is None:
                if str(following.path) not in self._known:
                    self._leave_out(following, error)
                return
            self._take_plan(song, following, mix)
        self._in_background(work, answer)

    def _leave_out(self, song, error):
        """The next song cannot be read: the one after it is next."""
        self._bad.add(song.id)
        self.lost.emit(song.id)
        self.said.emit(str(error or ''), True)
        self._prepare()
        self.changed.emit()

    def _take_plan(self, song, following, mix: plan.Mix):
        from . import mixer, plan
        known = self._known.get(str(following.path))
        if song.id != self.current or self._mixing() and self.stream.now[0] == song.id:
            return                                          # (it is going over into the next one already)
        at = self.at()
        if at > mix.out_at - 0.1:                           # the place of the change is past already
            left = self._known[str(song.path)].ends - at if str(song.path) in self._known else 0
            mix = replace(mix, kind=FADE, out_at=at + 0.3, seconds=min(mix.seconds, max(0.3, left - 0.6)), tempo=1.0, on_beat=False, bar=0.0) \
                if left > LAST_S else None
        self.mix, self._mix_for = mix, (song.id, following.id)
        self._planned = mixer.Song(following.id, following.path, plan.trim_db(known) if known is not None else 0.0, known.begins if known is not None else 0.0), mix
        self._give_plan()
        self.changed.emit()

    def _give_plan(self):
        stream = self.stream
        planned, given = self._planned, self._given
        if planned is None or stream is None or stream.mixing or stream.now[0] != self.current or given is not None and given[0] is stream and given[1] is planned:
            return
        song, mix = planned
        if mix is not None and (given is None or given[0] is not stream) and stream.now[1] > mix.out_at - 0.1:
            self._prepare()                                 # another stream, begun behind the place of the mix: it is planned anew
            return
        self._given = stream, planned
        stream.set_next(song, mix)

    def _follow(self):
        """Which song is heard now? And whatever waits for the stream."""
        stream = self.stream
        if stream is None:
            return
        for key, why in stream.failed:
            self._bad.add(key)
            self.lost.emit(key)
            self.said.emit(why, True)
        stream.failed.clear()
        self._give_plan()
        place = self.place()
        if place is None or stream is not self.stream:
            return
        if place.key == self.current:
            self._remember_place(place)
            return
        song = next((one for one in self.songs if one.id == place.key), None)
        if song is None:                                    # it was taken out of the set while it came in: it plays, and what stood after it follows
            before = self.number
            self._last_song = self._pair[1] if self._pair[1] is not None and self._pair[1].id == place.key else self._last_song
            self._last_number = before + 1 if before is not None else self._last_number
        self.current = place.key
        if song is not None:
            self._last_song, self._last_number = song, self.number
        self._remember_place(place)
        self.mix = self._mix_for = None
        self._prepare()
        self.changed.emit()

    def _remember_place(self, place):
        """Where the engine begins when it has to begin anew by itself (another sound output)."""
        from . import mixer
        if self.song is not None:
            trim = self._cue[0].trim if self._cue[0].key == self.current else self._trim(self.song)
            self._cue = mixer.Song(self.current, self.song.path, trim), place.at

    def _engine_state(self, state: str):
        if state in ('playing', 'paused') and self.current is not None:
            self._set_state(PLAYING if state == 'playing' else PAUSED)

    def _engine_error(self, words: str):
        self.said.emit(words, True)
        if self.audio.state not in (PLAYING, PAUSED):
            self._stopped()

    def _stopped(self):
        self._timer.stop()
        self.current = self.mix = self._mix_for = self.stream = self._planned = self._given = None        # (the cue stays: the sound thread may ask for it still)
        self._set_state(STOPPED)

    def _set_state(self, state: str):
        self.state = state
        self.ctx.bus.set_deck(self if self.active and not self._others else None)
        self.changed.emit()

    def close(self):
        """The app closes."""
        self._token.cancel()
        self._timer.stop()
        if self.audio is not None:
            self.audio.close()
            self.audio = None
