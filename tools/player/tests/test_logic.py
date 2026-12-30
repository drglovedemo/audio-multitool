"""The Player's song list: what a song shows and the order songs play in."""
from __future__ import annotations

import random

import pytest

from app import registry
from conftest import make_tone
from core.errors import MediaError
from tools.player import logic
from tools.player.logic import REPEAT_ALL, REPEAT_OFF, REPEAT_ONE, PlayerTrack, Queue, load_track


def songs(n):
    return [PlayerTrack(path=f'song{i}.mp3', title=f'Song {i}') for i in range(n)]


def titles(queue, positions):
    return [queue.tracks[i].title if i is not None else None for i in positions]


def walk(queue, steps):
    return [queue.next() for _ in range(steps)]


# --- reading songs --------------------------------------------------------------------------------

def test_load_track_reads_tags_and_length(fixture_dir):
    track = load_track(fixture_dir / 'tone.mp3')
    assert (track.title, track.artist, track.album) == ('Fixture Title', 'Fixture Artist', 'Fixture Album')
    assert track.length == pytest.approx(2.0, abs=0.1)
    assert track.has_cover is False


def test_load_track_without_tags_uses_the_file_name(tmp_path):
    path = make_tone(tmp_path / 'My Song.flac', seconds=1.0)
    track = load_track(path)
    assert track.title == 'My Song' and track.artist == ''
    assert track.length == pytest.approx(1.0, abs=0.05)


def test_load_track_of_a_file_without_tag_support_still_gets_a_length(tmp_path):
    path = make_tone(tmp_path / 'clip.mka', seconds=1.0, extra=['-c:a', 'flac'])
    track = load_track(path)
    assert track.title == 'clip' and track.length == pytest.approx(1.0, abs=0.05)


def test_load_track_of_a_damaged_file_is_a_plain_error(tmp_path):
    path = tmp_path / 'broken.mp3'
    path.write_bytes(b'this is not music')
    with pytest.raises(MediaError, match='broken.mp3'):
        load_track(path)


def test_the_player_is_first_in_the_sidebar():
    assert [tool.name for tool in registry.discover()] == ['player', 'downloader', 'library', 'converter', 'analyzer']
    found = {tool.name: tool for tool in registry.discover()}
    assert registry.widget_class(found['player'].spec).__name__ == 'PlayerTab'


def test_time_text():
    assert [logic.time_text(x) for x in (None, -1, 0, 5.9, 65, 3599, 3725)] == ['', '', '0:00', '0:05', '1:05', '59:59', '1:02:05']


def test_remembered_settings_are_always_valid(isolated_settings):
    assert logic.options() == {'volume': 80, 'shuffle': False, 'repeat': 'off', 'big_view': False, 'tall_list': False,
                               'mini_pos': None, **logic.COVER_SIZES, 'cover_place': 'centre', 'folder_rows': 'compact',
                               'row_cover': None, 'visualizer': True}
    logic.save_options(volume=250, shuffle='yes', repeat='sideways', big_view='yes', mini_pos='corner')
    assert logic.options() == {'volume': 100, 'shuffle': False, 'repeat': 'off', 'big_view': False, 'tall_list': False,
                               'mini_pos': None, **logic.COVER_SIZES, 'cover_place': 'centre', 'folder_rows': 'compact',
                               'row_cover': None, 'visualizer': True}
    for bad in ([1], [1, 2, 3], [1.5, 2], [True, 2], [10**6, 0], None):
        logic.save_options(mini_pos=bad)
        assert logic.options()['mini_pos'] is None, bad
    logic.save_options(mini_pos=[-1500, 300])              # left of the main screen: a second monitor is fine
    assert logic.options()['mini_pos'] == [-1500, 300]
    logic.save_options(volume='loud')
    assert logic.options()['volume'] == 80


def test_load_many_keeps_the_order_and_explains_what_it_skipped(tmp_path, fixture_dir):
    folder = tmp_path / 'm'
    folder.mkdir()
    for name in ('b.mp3', 'a.wav'):
        make_tone(folder / name, seconds=1.0)
    tracks, notes = logic.load_many([folder, fixture_dir / 'red.jpg', tmp_path / 'gone.mp3'])
    assert [t.path.name for t in tracks] == ['a.wav', 'b.mp3']
    assert any('red.jpg' in note for note in notes) and any('gone.mp3 (not found)' in note for note in notes)


# --- moving through the list ------------------------------------------------------------------------

def test_plays_in_list_order_and_stops_at_the_end():
    queue = Queue()
    queue.add(songs(3))
    assert walk(queue, 3) == [0, 1, 2]
    assert queue.next() is None
    assert queue.current_index == 2                    # the last song stays current


def test_previous_goes_back_and_stops_at_the_start():
    queue = Queue()
    queue.add(songs(3))
    queue.select(2)
    assert [queue.previous(), queue.previous(), queue.previous()] == [1, 0, None]
    assert queue.current_index == 0


def test_repeat_all_wraps_both_ways():
    queue = Queue()
    queue.add(songs(3))
    queue.set_repeat(REPEAT_ALL)
    assert walk(queue, 5) == [0, 1, 2, 0, 1]
    queue.select(0)
    assert queue.previous() == 2


def test_repeat_one_repeats_at_the_end_but_next_moves_on():
    queue = Queue()
    queue.add(songs(3))
    queue.set_repeat(REPEAT_ONE)
    queue.next()
    assert [queue.song_ended(), queue.song_ended()] == [0, 0]
    assert queue.next() == 1


def test_song_ended_without_repeat_moves_on():
    queue = Queue()
    queue.add(songs(2))
    queue.next()
    assert [queue.song_ended(), queue.song_ended()] == [1, None]


def test_unknown_repeat_mode_is_refused():
    with pytest.raises(ValueError):
        Queue().set_repeat('sometimes')


def test_an_empty_list_has_nothing_to_play():
    queue = Queue()
    assert queue.next() is None and queue.previous() is None and queue.song_ended() is None


# --- shuffle ----------------------------------------------------------------------------------------

@pytest.mark.parametrize('seed', range(5))
def test_shuffle_plays_every_song_once_per_round(seed):
    queue = Queue(random.Random(seed))
    queue.add(songs(8))
    queue.set_repeat(REPEAT_ALL)
    queue.set_shuffle(True)
    first_round = walk(queue, 8)
    second_round = walk(queue, 8)
    assert sorted(first_round) == sorted(second_round) == list(range(8))
    assert first_round[-1] != second_round[0]          # never the same song twice in a row
    assert [t.title for t in queue.tracks] == [f'Song {i}' for i in range(8)]   # the shown list did not move


def test_shuffle_without_repeat_stops_after_one_round():
    queue = Queue(random.Random(1))
    queue.add(songs(5))
    queue.set_shuffle(True)
    assert sorted(walk(queue, 5)) == list(range(5))
    assert queue.next() is None


def test_turning_shuffle_on_keeps_the_playing_song_first():
    queue = Queue(random.Random(2))
    queue.add(songs(6))
    queue.select(3)
    queue.set_shuffle(True)
    assert queue.play_order()[0] is queue.tracks[3]
    rest = walk(queue, 5)
    assert sorted(rest) == [0, 1, 2, 4, 5]


def test_turning_shuffle_off_continues_in_list_order():
    queue = Queue(random.Random(3))
    queue.add(songs(6))
    queue.set_shuffle(True)
    queue.select(2)
    queue.set_shuffle(False)
    assert queue.next() == 3


def test_picking_a_song_while_shuffling_starts_a_new_round_from_it():
    queue = Queue(random.Random(4))
    queue.add(songs(6))
    queue.set_shuffle(True)
    walk(queue, 3)
    assert queue.select(5) is queue.tracks[5]
    assert sorted(walk(queue, 5)) == [0, 1, 2, 3, 4]


def test_songs_added_while_shuffling_are_still_to_come():
    queue = Queue(random.Random(5))
    queue.add(songs(4))
    queue.set_shuffle(True)
    played = walk(queue, 2)
    queue.add(songs(3))
    later = walk(queue, 5)
    assert sorted(played + later) == list(range(7))


def list_steps(queue, steps):
    """Next ``steps`` times; how many of them went to the song right after the one before it in the list."""
    count = 0
    for _ in range(steps):
        here = queue.current_index
        there = queue.next()
        count += here is not None and there == here + 1
    return count


@pytest.mark.parametrize('seed', range(40))
def test_shuffle_next_is_never_the_next_song_in_the_list(seed):
    """Owner's report (v.8.7.2): with shuffle on, Next played the next song of the list. A shuffled order now never
    steps to the list's next song when another song can come instead (also across a repeat-all round)."""
    queue = Queue(random.Random(seed))
    queue.add(songs(10))
    queue.set_repeat(REPEAT_ALL)
    queue.set_shuffle(True)
    assert list_steps(queue, 30) == 0
    queue.select(4)                                     # a double-click starts a new round
    assert list_steps(queue, 12) == 0


@pytest.mark.parametrize('seed', range(40))
def test_songs_added_while_shuffling_never_follow_their_list_neighbour(seed):
    queue = Queue(random.Random(seed))
    queue.add(songs(6))
    queue.set_shuffle(True)
    queue.next()
    queue.add([PlayerTrack(path=f'more{i}.mp3', title=f'More {i}') for i in range(6)])
    assert list_steps(queue, 11) == 0


@pytest.mark.parametrize('seed', range(40))
def test_play_next_while_shuffling_scatters_the_rest(seed):
    """Play next with shuffle on: the first new song plays next, the others join the songs still to come at random
    places (they used to play next in list order)."""
    queue = Queue(random.Random(seed))
    queue.add(songs(10))
    queue.set_shuffle(True)
    queue.next()
    extra = [PlayerTrack(path=f'extra{i}.mp3', title=f'Extra {i}') for i in range(8)]
    queue.play_next(extra)
    assert queue.tracks[queue.next()] is extra[0]
    assert list_steps(queue, 16) == 0
    assert sorted(t.title for t in queue.play_order()) == sorted(t.title for t in queue.tracks)


def test_a_tiny_list_still_shuffles_when_the_list_order_cannot_be_avoided():
    queue = Queue(random.Random(1))
    queue.add(songs(2))
    queue.set_repeat(REPEAT_ALL)
    queue.set_shuffle(True)
    assert sorted(walk(queue, 2)) == [0, 1]             # two songs: one step must be the list's next song


# --- changing the list --------------------------------------------------------------------------------

def test_play_next_goes_right_after_the_playing_song():
    queue = Queue()
    queue.add(songs(3))
    queue.next()
    extra = PlayerTrack(path='extra.mp3', title='Extra')
    queue.play_next([extra])
    assert queue.tracks[1] is extra
    assert titles(queue, [queue.next(), queue.next()]) == ['Extra', 'Song 1']


def test_play_next_while_shuffling_is_next_in_the_play_order():
    queue = Queue(random.Random(6))
    queue.add(songs(5))
    queue.set_shuffle(True)
    queue.next()
    extra = PlayerTrack(path='extra.mp3', title='Extra')
    queue.play_next([extra])
    assert queue.tracks[queue.next()] is extra


def test_removing_the_playing_song_continues_from_where_it_was():
    queue = Queue()
    queue.add(songs(4))
    queue.select(1)
    assert queue.remove([1]) is True
    assert queue.current is None
    assert [t.title for t in queue.tracks] == ['Song 0', 'Song 2', 'Song 3']
    assert titles(queue, [queue.next()]) == ['Song 2']
    queue.select(1)
    queue.remove([1])
    assert titles(queue, [queue.previous()]) == ['Song 0']


def test_removing_the_playing_song_and_its_neighbours():
    queue = Queue()
    queue.add(songs(5))
    queue.select(2)
    queue.remove([1, 2, 3])
    assert titles(queue, [queue.next()]) == ['Song 4']


def test_removing_the_last_playing_song_ends_or_wraps():
    queue = Queue()
    queue.add(songs(3))
    queue.select(2)
    queue.remove([2])
    assert queue.next() is None
    queue.select(1)
    queue.set_repeat(REPEAT_ALL)
    queue.remove([1])
    assert titles(queue, [queue.next()]) == ['Song 0']


def test_removing_other_songs_keeps_the_playing_one():
    queue = Queue()
    queue.add(songs(4))
    queue.select(2)
    assert queue.remove([0, 3, 99]) is False
    assert queue.current.title == 'Song 2' and queue.current_index == 1


def test_removing_while_shuffling_drops_the_songs_from_the_play_order():
    queue = Queue(random.Random(7))
    queue.add(songs(6))
    queue.set_shuffle(True)
    queue.remove([0, 1])
    assert sorted(walk(queue, 4)) == [0, 1, 2, 3]
    assert len(queue.play_order()) == 4


def test_move_puts_songs_together_before_a_position():
    queue = Queue()
    queue.add(songs(5))
    queue.select(4)
    assert queue.move([3, 4], 1) == [1, 2]
    assert [t.title for t in queue.tracks] == ['Song 0', 'Song 3', 'Song 4', 'Song 1', 'Song 2']
    assert queue.current_index == 2                   # the playing song moved with its row
    assert queue.move([0], 5) == [4]
    assert queue.tracks[4].title == 'Song 0'


def test_the_same_file_twice_is_two_entries():
    queue = Queue()
    one, two = PlayerTrack(path='same.mp3', title='Same'), PlayerTrack(path='same.mp3', title='Same')
    queue.add([one, two])
    queue.select(1)
    assert queue.current is two and queue.current_index == 1
    queue.remove([0])
    assert queue.current is two


def test_clear_empties_everything():
    queue = Queue()
    queue.add(songs(3))
    queue.next()
    queue.clear()
    assert len(queue) == 0 and queue.current is None and queue.next() is None


def test_songs_of_a_selection_arriving_late_join_it_in_order_without_moving_anything_else():
    """V5.3: songs opened together from Explorer can reach the app in parts on a slow computer."""
    from core.folders import natural_key
    named = lambda *titles: [PlayerTrack(path=f'/m/{t}.mp3', title=t) for t in titles]     # noqa: E731
    q = logic.Queue()
    before, after = named('x', 'y'), named('z')
    first = named('3 song')
    q.add(before + first + after)
    q.select(2)                                                   # "3 song" plays
    late = named('12 song', '1 song', '5 song')
    q.add_to_group(first, late, key=lambda t: natural_key(t.path))
    names = [t.title for t in q.tracks]
    assert names == ['x', 'y', '3 song', '1 song', '5 song', '12 song', 'z']    # can't go before what plays: next
    assert q.current is first[0]
    q.add_to_group(first + late, [], key=lambda t: t.title)       # nothing new: nothing changes
    assert [t.title for t in q.tracks] == names


# --- Play after the list has ended (v.8.10.0) ---

def ended(count=3, **modes):
    queue = Queue(random.Random(5))
    queue.add(songs(count))
    queue.set_repeat(modes.get('repeat', REPEAT_OFF))
    queue.set_shuffle(modes.get('shuffle', False))
    queue.select(0)
    while queue.song_ended() is not None:
        pass
    assert queue.finished
    return queue


@pytest.mark.parametrize('shuffle', (False, True))
def test_play_after_the_end_starts_the_songs_added_since(shuffle):
    queue = ended(shuffle=shuffle)
    new = songs(1)
    queue.add(new)
    queue.resume()
    assert queue.current is new[0] and not queue.finished
    assert queue.song_ended() is None


@pytest.mark.parametrize('shuffle', (False, True))
def test_play_after_the_end_with_nothing_new_plays_the_list_again(shuffle):
    queue = ended(5, shuffle=shuffle)
    last = queue.current
    queue.resume()
    assert queue.current is queue.play_order()[0] and queue.current is not last
    heard = [queue.current]
    while queue.song_ended() is not None:
        heard.append(queue.current)
    assert {id(t) for t in heard} == {id(t) for t in queue.tracks} and len(heard) == 5


def test_a_pick_after_the_end_is_what_play_resumes():
    queue = ended()
    queue.select(1)
    assert queue.resume() == 1 and queue.current is queue.tracks[1]


def test_play_after_the_last_song_was_removed_starts_the_list_again():
    queue = ended()
    assert queue.remove([2]) and queue.current is None
    assert queue.resume() == 0
    queue.remove([0, 1])
    assert queue.resume() is None


@pytest.mark.parametrize('shuffle', [False, True])
def test_a_dj_set_plays_in_its_own_order_also_with_shuffle_on(shuffle):
    queue = Queue(random.Random(4))
    old, chosen = songs(12), songs(20)
    queue.add(old)
    queue.select(3)
    queue.set_shuffle(shuffle)
    queue.play_next(chosen)
    queue.select(next(n for n, song in enumerate(queue.tracks) if song is chosen[0]))
    queue.keep_in_order(chosen)
    order = queue.play_order()
    first = next(n for n, song in enumerate(order) if song is chosen[0])
    assert all(a is b for a, b in zip(order[first:], chosen))
    assert len(order) == 32 and queue.shuffle == shuffle
