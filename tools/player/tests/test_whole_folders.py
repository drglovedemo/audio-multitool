"""A folder in the Player's list stays one folder (v.8.25.2, owner's report): he played 8 songs of a folder and opened a song of
another artist from Explorer, and the folder showed as two. The song now stands above the folder, and the music goes back to
where the folder was left."""
import random
from pathlib import Path

import pytest

from tools.player import remember
from tools.player.logic import REPEAT_ALL, PlayerTrack, Queue

from .test_ui import make_tab    # noqa: F401  (a fixture)

CARTI, OTHER = Path('/music/Playboi Carti'), Path('/music/Other')


def folder(where, count, name='c'):
    return [PlayerTrack(where / f'{name}{n}.mp3', f'{name}{n}', length=60, folder=where) for n in range(1, count + 1)]


def loose(title):
    return PlayerTrack(Path(f'/music/{title}.mp3'), title, length=60)


def names(tracks):
    return ' '.join(t.title for t in tracks)


def runs(queue):
    """How many folder rows each folder has."""
    found, before = {}, None
    for track in queue.tracks:
        if track.folder != before and track.folder is not None:
            found[track.folder] = found.get(track.folder, 0) + 1
        before = track.folder
    return found


def playing(count=5, at=3):
    queue = Queue()
    queue.add(folder(CARTI, count))
    queue.select(at - 1)
    return queue


def open_song(queue, *tracks):
    """What opening songs from Explorer does."""
    queue.play_next(tracks)
    queue.select(queue.tracks.index(tracks[0]))


def test_a_song_opened_in_the_middle_of_a_folder_leaves_it_whole_and_the_music_goes_back():
    queue = playing()
    open_song(queue, loose('che'))
    assert names(queue.tracks) == 'che c1 c2 c3 c4 c5' and queue.current.title == 'che'
    assert queue.upcoming().title == 'c4' and queue.still_to_come() == 120
    queue.song_ended()
    assert queue.current.title == 'c4'
    queue.previous()
    assert queue.current.title == 'che'
    queue.previous()
    assert queue.current.title == 'c3'                  # Previous goes back the way it came
    assert [queue.tracks[queue.next()].title for _ in range(3)] == ['che', 'c4', 'c5']
    assert queue.next() is None and names(queue.play_order()) == 'che c1 c2 c3 c4 c5'


def test_one_song_after_another_opened_from_explorer():
    queue = playing()
    open_song(queue, loose('a'))
    open_song(queue, loose('b'))                        # while “a” still plays
    assert names(queue.tracks) == 'a b c1 c2 c3 c4 c5' and queue.upcoming().title == 'c4'
    queue.next()
    open_song(queue, loose('d'))                        # and one from where the folder went on
    assert runs(queue) == {CARTI: 1} and queue.upcoming().title == 'c5'


def test_between_folders_and_after_a_folders_last_song_it_simply_follows():
    queue = playing(at=5)
    open_song(queue, loose('che'))
    assert names(queue.tracks) == 'c1 c2 c3 c4 c5 che' and queue.next() is None


def test_a_folder_opened_in_the_middle_of_a_folder_and_a_song_in_the_middle_of_that():
    queue = playing()
    open_song(queue, *folder(OTHER, 3, 'o'))
    assert names(queue.tracks) == 'o1 o2 o3 c1 c2 c3 c4 c5'
    open_song(queue, loose('che'))
    assert names(queue.tracks) == 'che o1 o2 o3 c1 c2 c3 c4 c5'
    assert [queue.tracks[queue.next()].title for _ in range(4)] == ['o2', 'o3', 'c4', 'c5']


def test_picking_another_song_forgets_the_way_back():
    queue = playing()
    open_song(queue, loose('che'))
    queue.select(1)                                     # a double-click on “c1”
    assert names(queue.play_order()) == 'che c1 c2 c3 c4 c5' and queue.upcoming().title == 'c2'


def test_removing_songs_on_the_way():
    queue = playing()
    open_song(queue, loose('che'))
    queue.remove([3])                                   # “c3”, which the music left after
    assert queue.upcoming().title == 'c4'
    queue.remove([0])                                   # “che” itself, while it plays
    assert queue.current is None and queue.tracks[queue.next()].title == 'c4'


def test_shuffle_on_and_off_while_it_plays():
    queue = playing()
    queue.set_shuffle(True)
    open_song(queue, loose('che'))
    assert runs(queue) == {CARTI: 1}
    queue.set_shuffle(False)
    assert queue.upcoming().title == 'c4'


@pytest.mark.parametrize('seed', range(60))
def test_whatever_is_put_in_no_folder_is_split_and_what_was_promised_plays_next(seed):
    rng = random.Random(seed)
    queue = Queue(random.Random(seed))
    queue.add(folder(CARTI, 6) + [loose('x')] + folder(OTHER, 4, 'o'))
    queue.set_repeat(rng.choice([REPEAT_ALL, 'off']))
    queue.select(rng.randrange(11))
    for turn in range(40):
        kind = rng.randrange(8)
        count = len(queue)
        if kind == 0:
            open_song(queue, *[loose(f'{turn}-{n}') for n in range(rng.randint(1, 3))])
        elif kind == 1:
            queue.bring_next([t for t in rng.sample(queue.tracks, 2) if t.folder is None or t is not queue.current])
        elif kind == 2 and count > 6:
            queue.remove([rng.randrange(count)])
        elif kind == 3:
            queue.previous()
        elif kind == 4:
            queue.set_shuffle(not queue.shuffle)
        elif kind == 5 and queue.current is not None:
            group = [queue.current]
            queue.add_to_group(group, [loose(f'{turn}-late')], key=lambda t: t.title)
        else:
            told = queue.upcoming()
            place = queue.next()
            if place is not None and told is not None:
                assert queue.tracks[place] is told
        order = queue.play_order()
        assert sorted(map(id, order)) == sorted(map(id, queue.tracks)) and len(set(map(id, order))) == len(order)
        # (songs of a folder brought next without their folder row leaving it are the menu's business: test_list_menu)
        if kind in (0, 5):
            before = runs(queue)
            open_song(queue, loose(f'{turn}-last'))
            assert runs(queue) == before


def test_the_page_shows_one_folder_and_goes_on_after_the_song(make_tab):        # noqa: F811
    tab = make_tab()
    tab._loaded((folder(CARTI, 5), []))
    tab.play_row(2)
    che = loose('che')
    tab._loaded(([che], []), play_now=True, opened='first')
    assert [g.song_count for g in tab.table.groups()] == [5] and tab.table.topLevelItemCount() == 2
    assert tab.table.payloads() == list(tab.queue.tracks) and tab.queue.current is che
    assert tab.queue.upcoming().title == 'c4' and 'c4' in tab.list_head.next_label.full_text()
    tab.queue.next()
    tab._loaded(([loose('che')], []), play_now=True, opened='first')        # opened again later: the one in the list plays
    assert len(tab.queue) == 6 and tab.queue.current is che and tab.queue.upcoming().title == 'c5'
    assert 'c5' in tab.list_head.next_label.full_text()


def test_play_next_of_a_song_from_a_subfolder_does_not_split_the_folder(make_tab):     # noqa: F811
    tab = make_tab()
    songs = folder(CARTI, 4) + [PlayerTrack(CARTI / 'Live' / 'live.mp3', 'live', folder=CARTI)]
    tab._loaded((songs, []))
    tab.play_row(1)
    tab.table.clearSelection()
    tab.table.song_for(songs[-1]).setSelected(True)
    tab.list_menu.play_next()
    assert names(tab.queue.tracks) == 'live c1 c2 c3 c4' and names(tab.queue.play_order()) == 'c1 c2 live c3 c4'
    assert len(tab.table.groups()) == 1 and tab.table.payloads() == list(tab.queue.tracks)


def test_a_song_dragged_away_by_hand_plays_where_it_was_put():
    queue = playing()
    open_song(queue, loose('che'))
    che, *others = queue.tracks
    queue.reorder([*others[:1], che, *others[1:]], [che])
    assert queue.upcoming().title == 'c2'


def test_the_way_back_is_there_after_a_restart(isolated_settings):
    queue = playing()
    open_song(queue, loose('che'))
    remember.write(remember.SavedList(list(queue.tracks), queue.current_index, detour=queue.detour()))
    saved = remember.read(remember.list_file())
    again = Queue()
    again.add(saved.tracks)
    again.select(saved.current)
    again.set_detour(*saved.detour)
    assert again.upcoming().title == 'c4'
    text = remember.list_file().read_text('ascii')
    for wrong in ('[99, [0]]', '[3]', '"x"', '[3, "ab"]', '[0, [0]]', '[[1], [0]]'):
        remember.list_file().write_text(text.replace('"detour": [3, [0]]', f'"detour": {wrong}'), 'ascii')
        found = remember.read(remember.list_file())                     # a damaged place never costs the list
        assert len(found.tracks) == 6
        if found.detour is not None:
            again.set_detour(*found.detour)
            assert len(again.play_order()) == 6
