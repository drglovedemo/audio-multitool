"""Songs that follow each other without a gap (v.8.10.0): the engine with a fake sound card, and the page."""
from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from conftest import make_tone
from core import proc
from core.errors import MediaError
from core.sound import output, stream
from tools.player import logic
from core.sound.eq import Equalizer
from core.sound.output import Feeder

from .test_output import kinds, make, played_floats, run
from .test_ui import failed, fill, make_tab, playing_title, wait_state    # noqa: F401  (make_tab is a fixture)

RATE, FRAME = 44100, 8


class Album:
    """A decoder factory: one long tone cut into songs, as a live album is. ``late``: names whose decoder has nothing
    ready yet; ``broken``: names that cannot be decoded; ``busy``: names whose ffmpeg is still decoding."""

    def __init__(self, fakes, **seconds):
        self.fakes, self.made, self.late, self.broken, self.busy = fakes, [], set(), set(), set()
        whole = fakes.tone(sum(seconds.values()), RATE)
        self.data, at = {}, 0
        for name, length in seconds.items():
            size = round(length * RATE) * FRAME
            self.data[name], at = whole[at:at + size], at + size
        self.whole = whole[:at]

    def __call__(self, path, rate, start=0.0):
        album, name = self, str(path)

        class Part(self.fakes.FakeDecoder):
            decoded = property(lambda self: self.error is None and name not in album.busy)
            finished = property(lambda self: name not in album.late and self.offset >= len(self.data))

            def read(self, max_bytes):
                return b'' if name in album.late else super().read(max_bytes)

        decoder = Part(path, rate, start)
        decoder.data = self.data[name][round(start * rate) * FRAME:]
        if name in self.broken:
            decoder.data, decoder.error = b'', MediaError(f'“{name}” could not be played.')
        self.made.append(decoder)
        return decoder

    def names(self):
        return [str(decoder.path) for decoder in self.made]


def album(fakes, backend=None, **seconds):
    feeder, backend, clock, events, notes = make(fakes, **(backend or {}))
    songs = feeder._make_decoder = Album(fakes, **seconds)
    return feeder, backend, clock, events, notes, songs


def until_written(feeder, clock, name):
    """Play until the first sound of ``name`` is in the sink but not heard yet (at most 40 ms ahead)."""
    for _ in range(4000):
        feeder.tick()
        if feeder._join_at is not None and feeder._joining[0] == name:
            return
        clock.t += 0.005
    raise AssertionError(f'{name} was never joined')


def heard(backend):
    return b''.join(bytes(sink.played) for _, _, sink in backend.opened)


def test_two_songs_join_to_the_sample(fakes):
    feeder, backend, clock, events, notes, songs = album(fakes, a=0.7331, b=0.5)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 7)
    run(feeder, clock, 1.5)
    assert heard(backend) == songs.whole                                  # every sample, once, nothing in between
    assert kinds(events, 'joined') == [7] and kinds(events, 'ended') == ['b']
    assert kinds(events, 'state') == ['connecting', 'playing', 'stopped']
    assert feeder.position == pytest.approx(0.5, abs=1e-6)                # b's own time
    assert len(backend.opened) == 1 and not [note for note in notes if 'dropout' in note]
    assert all(decoder.stopped for decoder in songs.made)


def test_the_page_is_told_when_the_new_song_is_heard_not_when_it_is_written(fakes):
    feeder, backend, clock, events, _, _ = album(fakes, a=0.5, b=0.5)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    until_written(feeder, clock, 'b')
    assert kinds(events, 'joined') == [] and 0.45 < feeder.position < 0.5     # still a's time
    while not kinds(events, 'joined'):
        clock.t += 0.005
        feeder.tick()
    assert len(backend.sink.played) >= round(0.5 * RATE) * FRAME
    places = [value for kind, value in events[events.index(('joined', 1)):] if kind == 'position']
    assert places[0] == pytest.approx(0.0, abs=0.006)
    run(feeder, clock, 0.2)
    assert feeder.position == pytest.approx(0.2, abs=0.012)


def test_the_next_song_is_decoded_only_once_this_one_is(fakes):
    feeder, _, clock, _, _, songs = album(fakes, a=1.0, b=0.5)
    songs.busy.add('a')
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.5)
    assert songs.names() == ['a']
    songs.busy.clear()
    feeder.tick()
    assert songs.names() == ['a', 'b']


def test_the_next_song_can_change_or_go_while_it_is_already_decoded(fakes):
    feeder, backend, clock, events, _, songs = album(fakes, a=0.5, b=0.3, c=0.3)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.2)
    feeder.post('next', 'c', 2)
    run(feeder, clock, 0.1)
    assert songs.names() == ['a', 'b', 'c'] and songs.made[1].stopped and not songs.made[2].stopped
    feeder.post('next', 'c', 3)                                           # the same song again: its decoder is kept
    run(feeder, clock, 0.6)
    assert heard(backend) == songs.data['a'] + songs.data['c']
    assert kinds(events, 'joined') == [3] and songs.names() == ['a', 'b', 'c']
    events.clear()
    feeder.post('play', 'a')
    feeder.post('next', 'b', 4)
    run(feeder, clock, 0.2)
    feeder.post('next', None, 5)                                          # taken off the list: a just ends
    run(feeder, clock, 0.6)
    assert kinds(events, 'joined') == [] and kinds(events, 'ended') == ['a']


def test_a_change_in_the_last_moment_is_answered_with_the_old_number(fakes):
    """b is already in the output: the page sees from the number that it must start another song."""
    feeder, _, clock, events, _, songs = album(fakes, a=0.5, b=0.5, c=0.5)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    until_written(feeder, clock, 'b')
    feeder.post('next', 'c', 2)
    run(feeder, clock, 0.1)
    assert kinds(events, 'joined') == [1] and feeder._next is None
    feeder.post('play', 'c')                                              # what the page does then
    run(feeder, clock, 0.8)
    assert kinds(events, 'ended') == ['c']


@pytest.mark.parametrize('written', (False, True))
def test_a_seek_back_near_the_end_stays_in_the_song_and_the_next_still_joins(fakes, written):
    feeder, backend, clock, events, _, songs = album(fakes, a=0.6, b=0.4)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    if written:
        until_written(feeder, clock, 'b')
    else:
        run(feeder, clock, 0.4)
    feeder.post('seek', 0.1)
    feeder.tick()
    assert feeder.position == 0.1 and songs.names()[-2:] == ['a', 'b'] and songs.made[1].stopped
    run(feeder, clock, 1.2)
    assert kinds(events, 'joined') == [1] and kinds(events, 'ended') == ['b']
    assert heard(backend).endswith(songs.whole[round(0.1 * RATE) * FRAME:])


def test_a_waiting_seek_wins_over_the_join(fakes):
    feeder, _, clock, events, _, songs = album(fakes, a=0.6, b=0.4)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.5)
    feeder.post('seek', 0.57)
    until_written(feeder, clock, 'b')                                     # b's start is in the output again
    feeder.post('seek', 0.2)                                              # merged: waits SEEK_EVERY
    run(feeder, clock, 0.03)
    assert kinds(events, 'joined') == [] and feeder.position == 0.2
    run(feeder, clock, 0.2)
    assert songs.made[-2].start_at == 0.2 and str(songs.made[-2].path) == 'a'


def test_pausing_at_the_join_holds_the_place_and_nothing_is_lost(fakes):
    feeder, backend, clock, events, _, songs = album(fakes, a=0.5, b=0.4)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    until_written(feeder, clock, 'b')
    feeder.post('pause')
    run(feeder, clock, 0.5)
    assert kinds(events, 'joined') == [] and feeder.state == output.PAUSED and feeder.position < 0.5
    feeder.post('resume')
    run(feeder, clock, 0.6)
    assert kinds(events, 'joined') == [1] and heard(backend) == songs.whole


def test_a_new_output_at_the_join_plays_the_end_of_the_song_and_then_the_next(fakes, monkeypatch):
    monkeypatch.setattr(output, 'DEVICE_SETTLE', 0.0)
    feeder, backend, clock, events, _, songs = album(fakes, a=0.5, b=0.4)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    until_written(feeder, clock, 'b')
    at = feeder.position
    backend.default = output.Device(b'headphones', 'Headphones', RATE)
    feeder.post('devices_changed')
    run(feeder, clock, 0.7)
    assert len(backend.opened) == 2 and songs.made[-2].start_at == at
    assert kinds(events, 'joined') == [1] and kinds(events, 'ended') == ['b'] and kinds(events, 'error') == []


def test_a_next_song_that_cannot_be_played_lets_this_one_end_the_old_way(fakes):
    """The page then starts it, and hears from the engine why it cannot be played."""
    feeder, _, clock, events, _, songs = album(fakes, a=0.4, b=0.4)
    songs.broken.add('b')
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.6)
    assert kinds(events, 'ended') == ['a'] and kinds(events, 'joined') == [] and kinds(events, 'error') == []
    assert songs.names() == ['a', 'b'] and all(decoder.stopped for decoder in songs.made)
    feeder.post('play', 'b')
    run(feeder, clock, 0.1)
    assert kinds(events, 'error') == ['“b” could not be played.']


def test_a_song_with_a_problem_in_it_is_an_error_and_nothing_joins(fakes):
    feeder, _, clock, events, _, songs = album(fakes, a=0.4, b=0.4)
    feeder.post('play', 'a')
    feeder.tick()
    songs.made[0].error = MediaError('“a” could not be read any more.')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.6)
    assert kinds(events, 'error') == ['“a” could not be read any more.'] and kinds(events, 'joined') == []
    assert songs.names() == ['a'] and feeder._next is None


def test_a_slow_next_song_starts_as_soon_as_it_has_sound(fakes):
    feeder, backend, clock, events, notes, songs = album(fakes, a=0.4, b=0.4)
    songs.late.add('b')
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.8)
    assert kinds(events, 'joined') == [1] and kinds(events, 'ended') == [] and feeder.state == output.PLAYING
    assert feeder.position == 0.0 and not [note for note in notes if 'dropout' in note]
    songs.late.clear()
    run(feeder, clock, 0.6)
    assert heard(backend) == songs.whole and kinds(events, 'ended') == ['b'] and songs.names() == ['a', 'b']


def test_a_slow_next_song_that_then_fails_is_blamed_itself(fakes):
    feeder, _, clock, events, _, songs = album(fakes, a=0.3, b=0.4)
    songs.late.add('b')
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.5)
    songs.made[1].data, songs.made[1].error = b'', MediaError('“b” could not be played.')
    songs.late.clear()
    run(feeder, clock, 0.1)
    assert [kind for kind, _ in events if kind in ('joined', 'error', 'ended')] == ['joined', 'error']


def test_very_short_songs_come_one_after_another(fakes):
    """Shorter than the output's 40 ms: the page hears of each before it can say what follows."""
    feeder, backend, clock, events, _, songs = album(fakes, a=0.3, b=0.01, c=0.3)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    for _ in range(300):
        feeder.tick()
        if kinds(events, 'joined') == [1] and feeder._next is None and feeder.state == output.PLAYING:
            feeder.post('next', 'c', 2)
        clock.t += 0.005
        if kinds(events, 'joined') == [1, 2]:
            break
    run(feeder, clock, 0.5)
    assert heard(backend) == songs.whole and kinds(events, 'joined') == [1, 2]


@pytest.mark.parametrize('command', (('stop',), ('play', 'c')))
def test_stop_or_another_song_forgets_the_next(fakes, command):
    feeder, _, clock, events, _, songs = album(fakes, a=0.6, b=0.4, c=0.4)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 0.3)
    feeder.post(*command)
    feeder.tick()
    assert songs.made[0].stopped and songs.made[1].stopped and feeder._next is None
    run(feeder, clock, 1.0)
    assert kinds(events, 'joined') == [] and songs.names().count('b') == 1


def test_the_same_song_again_and_again(fakes):
    """Repeat one: it joins itself."""
    feeder, backend, clock, events, _, songs = album(fakes, a=0.3)
    feeder.post('play', 'a')
    feeder.post('next', 'a', 1)
    run(feeder, clock, 0.4)
    feeder.post('next', 'a', 2)
    run(feeder, clock, 0.8)
    assert kinds(events, 'joined') == [1, 2] and kinds(events, 'ended') == ['a']
    assert heard(backend) == songs.data['a'] * 3


def test_the_equalizer_runs_on_across_the_join(fakes):
    gains = (0, 0, 0, 6, 9, 6, 0, 0, 0, 0)
    feeder, backend, clock, _, _, songs = album(fakes, a=0.5, b=0.5)
    feeder.post('eq', gains, True)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 1.3)
    whole = np.frombuffer(songs.whole, '<f4').reshape(-1, 2)
    e = Equalizer(RATE, 2, gains)
    expected = np.concatenate([e.process(whole), e.flush()])[:, 0]
    np.testing.assert_allclose(played_floats(backend.sink, 0, 1.0), expected, atol=1e-6)


def test_joins_on_a_16_bit_mono_output(fakes):
    feeder, backend, clock, events, _, songs = album(
        fakes, {'allow': lambda fmt: fmt.channels == 1 and fmt.sample == output.INT16}, a=0.4, b=0.4)
    feeder.post('play', 'a')
    feeder.post('next', 'b', 1)
    run(feeder, clock, 1.0)
    assert heard(backend) == output.to_output(songs.whole, output.SinkFormat(RATE, output.INT16, 1))
    assert kinds(events, 'joined') == [1]


def test_two_real_files_cut_from_one_recording_join_to_the_sample(fakes, tmp_path):
    """ffmpeg, the Feeder and the fake output: the two halves sound exactly like the uncut file."""
    whole = make_tone(tmp_path / 'whole.wav', seconds=1.5, rate=RATE)
    parts = [tmp_path / 'one.flac', tmp_path / 'two.flac']
    for path, cut in zip(parts, ('atrim=end_sample=30011', 'atrim=start_sample=30011')):
        proc.run([proc.exe('ffmpeg'), '-v', 'error', '-i', str(whole), '-af', cut, str(path)])

    def play(*paths):
        clock = fakes.Clock()
        backend = fakes.FakeBackend(clock)
        events = []
        feeder = Feeder(backend, lambda kind, value: events.append((kind, value)), clock=clock)
        feeder.post('play', paths[0])
        if len(paths) > 1:
            feeder.post('next', paths[1], 1)
        deadline = time.monotonic() + 30
        while not kinds(events, 'ended') and time.monotonic() < deadline:
            feeder.tick()
            busy = [d for d in (feeder._decoder, feeder._ahead) if d is not None and not d._done]
            if busy and backend.sink and backend.sink.buffered() < backend.sink.size:
                time.sleep(0.001)                       # ffmpeg is working: the fake clock waits for it
            elif busy and feeder._decoder.finished:
                time.sleep(0.001)
            else:
                clock.t += 0.005
        feeder.post('close')
        feeder.tick()
        return heard(backend), events

    expected, _ = play(whole)
    joined, events = play(*parts)
    assert kinds(events, 'joined') == [1] and len(expected) == round(1.5 * RATE) * FRAME
    assert joined == expected
    assert not [t for t in threading.enumerate() if t.name in ('player-decoder', 'player-decoder-stop') and t.is_alive()]


# ----- what the queue says comes next -----

def tracks(count):
    return [logic.PlayerTrack(f'song{n}.mp3', f'Song {n}') for n in range(count)]


@pytest.mark.parametrize('repeat', logic.REPEAT_MODES)
@pytest.mark.parametrize('shuffle', (False, True))
@pytest.mark.parametrize('count', (1, 2, 7))
def test_upcoming_is_always_where_the_queue_goes(repeat, shuffle, count):
    queue = logic.Queue()
    queue.add(tracks(count))
    queue.set_repeat(repeat)
    queue.set_shuffle(shuffle)
    assert queue.upcoming() is None                     # nothing plays yet
    queue.select(0)
    for _ in range(count * 4):
        told, current = queue.upcoming(), queue.current
        assert queue.upcoming() is told and queue.current is current    # looking changes nothing
        index = queue.song_ended()
        assert (None if index is None else queue.tracks[index]) is told
        if index is None:
            assert queue.upcoming() is None
            break


def test_each_shuffled_round_is_a_new_one_and_a_changed_list_makes_it_anew():
    queue = logic.Queue()
    queue.add(tracks(12))
    queue.set_repeat(logic.REPEAT_ALL)
    queue.set_shuffle(True)
    queue.select(0)
    rounds = []
    for _ in range(6):
        queue._current = queue._shuffled[-1]
        queue.upcoming()
        queue.song_ended()
        rounds.append(tuple(map(id, queue._shuffled)))
    assert len(set(rounds)) == 6
    queue._current = queue._shuffled[-1]
    queue.upcoming()
    new = tracks(1)
    queue._tracks.extend(new)
    queue._shuffled.insert(0, new[0])
    queue.upcoming()
    queue.song_ended()
    assert {id(t) for t in queue._shuffled} == {id(t) for t in queue.tracks}


# ----- the page -----

def test_the_page_follows_the_songs_without_the_sound_ever_stopping(qtbot, make_tab, fakes):    # noqa: F811
    tab = make_tab(seconds=0.5, speed=5.0)
    states, shown = [], []
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab._ensure_output().state_changed.connect(states.append)
    tab.shown.connect(lambda: shown.append(playing_title(tab)) if playing_title(tab) not in shown else None)
    tab.play_row(0)
    qtbot.waitUntil(lambda: tab.queue.finished, timeout=10000)
    qtbot.waitUntil(lambda: states and states[-1] == 'stopped', timeout=3000)
    assert states == ['connecting', 'playing', 'stopped'] and shown == ['a', 'b', 'c']
    played = np.frombuffer(bytes(tab.backends[0].sink.played), '<f4')
    np.testing.assert_allclose(played, np.frombuffer(fakes.tone(0.5, RATE) * 3, '<f4') * tab.audio.volume, atol=1e-6)
    assert tab.title_label.text() == 'c' and tab.elapsed_label.text() == '0:00'


def test_changes_to_the_list_shuffle_and_repeat_reach_the_engine(qtbot, make_tab):    # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')

    def told():
        qtbot.waitUntil(lambda: tab.audio._feeder._commands.empty(), timeout=3000)
        qtbot.wait(20)
        ahead = tab.audio._feeder._next
        assert (ahead[0].stem if ahead else None) == (tab._ahead.title if tab._ahead else None)
        return ahead[0].stem if ahead else None

    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    assert told() == 'b'
    tab.table.setCurrentItem(tab.table.songs()[1])
    tab.remove_selected()
    assert told() == 'c'
    tab.cycle_repeat()
    tab.cycle_repeat()                                  # repeat one
    assert told() == 'a'
    tab.cycle_repeat()                                  # off
    assert told() == 'c'
    fill(tab, 'd.mp3', 'e.mp3', 'f.mp3')
    tab.toggle_shuffle()
    assert told() == tab.queue.play_order()[1].title
    tab.toggle_shuffle()
    tab.next()
    assert told() == 'd'
    tab.play_row(len(tab.queue) - 1)
    assert told() is None
    tab.clear_list()
    assert told() is None


def test_a_song_joined_in_the_last_moment_before_a_change_gives_way(qtbot, make_tab, fakes):    # noqa: F811
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    before = tab._ahead_token                           # b
    tab.table.setCurrentItem(tab.table.songs()[1])
    tab.remove_selected()                               # now c, but the engine had b in the output already
    made = len(fakes.FakeDecoder.made)
    tab._song_joined(before)
    assert playing_title(tab) == 'c'
    qtbot.waitUntil(lambda: 'c' in [d.path.stem for d in fakes.FakeDecoder.made[made:]], timeout=3000)
    old = tab._ahead_token
    fill(tab, 'd.mp3', 'e.mp3')
    old = tab._ahead_token
    tab.next()                                          # Next was pressed just as the join arrives: one step, not two
    tab._song_joined(old)
    assert playing_title(tab) == 'd'
    qtbot.wait(50)
    old = tab._ahead_token
    tab.clear_list()
    tab._song_joined(old)
    assert playing_title(tab) is None and tab.title_label.text() == 'Nothing playing'


def test_a_broken_song_after_a_good_one_is_marked_and_skipped(qtbot, make_tab, fakes):    # noqa: F811
    from .test_ui import PickyDecoder
    tab = make_tab(seconds=0.5, speed=5.0, decoder=PickyDecoder(fakes))
    fill(tab, 'a.mp3', 'bad.mp3', 'c.mp3')
    tab.play_row(0)
    qtbot.waitUntil(lambda: tab.queue.finished, timeout=10000)
    assert failed(tab) == ['bad'] and playing_title(tab) == 'c'
