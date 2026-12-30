"""A DJ set: moving, pinning, swapping, taking out, choosing a speed, and Undo (setlist.py)."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools.analyzer import logic, setlist, setorder


def made(name, bpm=120.0, code='8A', sure=True, other=None, **more):
    found = logic.Result(Path(f'{name}.mp3'), bpm=bpm, bpm_alternative=other, camelot=code, key='A minor' if code else '',
                         beat_strength=0.9 if sure else 0.1, key_score=0.9, key_margin=0.9)
    return setlist.song(found.path, found, title=name, **more)


def names(songs):
    return ' '.join(one.name for one in songs)


@pytest.fixture
def five():
    """a-e, each a perfect step after the one before."""
    new = setlist.SetList()
    new.start([made(name, 120 + n, f'{n + 1}A') for n, name in enumerate('abcde')])
    assert names(new.songs) == 'a b c d e'
    return new


def ids(new, wanted):
    return [one.id for one in new.everything() if one.name in wanted]


def test_a_new_set_is_in_order_and_leaves_nothing_out():
    new = setlist.SetList()
    new.start([made('c', 124, '3A'), made('no beat', None), made('a', 120, '1A'), made('no key', 120, ''), made('b', 122, '2A')])
    assert names(new.songs) == 'a b c' and names(new.aside) == 'no beat no key'
    assert [change.fit for change in new.changes()] == [setorder.GOOD] * 2


@pytest.mark.parametrize('songs, to, after', [
    ('a', 3, 'b c a d e'), ('e', 0, 'e a b c d'), ('ac', 5, 'b d e a c'), ('bd', 1, 'a b d c e'), ('c', 2, 'a b c d e'), ('c', 3, 'a b c d e'),
    ('a', 99, 'b c d e a')])
def test_moving(five, songs, to, after):
    moved = five.move(ids(five, songs), to)
    assert names(five.songs) == after and moved == (after != 'a b c d e')
    assert five.last_change == ('move' if moved else 'new')


def test_one_step_up_or_down(five):
    assert not five.step(ids(five, 'a'), -1) and not five.step(ids(five, 'e'), 1)
    five.step(ids(five, 'c'), -1)
    assert names(five.songs) == 'a c b d e'
    five.step(ids(five, 'cb'), 1)
    assert names(five.songs) == 'a d c b e'


def test_a_song_beside_the_set_can_be_put_in(five):
    five.add([made('x', None)])
    assert names(five.aside) == 'x'
    five.move(ids(five, 'x'), 2)
    assert names(five.songs) == 'a b x c d e' and not five.aside
    assert [change.fit for change in five.changes()][1:3] == [setorder.UNKNOWN] * 2
    assert setlist.propose(five.songs)[2] == 2                          # Order again leaves it where it was put
    five.undo()
    assert names(five.aside) == 'x' and five.step(ids(five, 'x'), -1) and names(five.songs) == 'a b c d e x'


def test_pinned_songs_stay_when_it_is_ordered_again(five):
    five.move(ids(five, 'e'), 0)
    five.pin(ids(five, 'e'), True)
    five.move(ids(five, 'b'), 5)
    five.order(setlist.propose(five.songs))
    assert five.songs[0].name == 'e' and names(five.songs[1:]) in ('a b c d', 'd c b a')


def test_undo_goes_back_step_by_step(five):
    before = five.songs
    five.move(ids(five, 'a'), 5)
    five.pin(ids(five, 'b'), True)
    five.take_out(ids(five, 'cd'))
    five.count_as(ids(five, 'e')[0], 62)
    five.start([made('z')])
    assert [five.undo() for _ in range(5)] == ['new', 'speed', 'out', 'pin', 'move']
    assert five.songs == before
    assert five.undo() == 'new' and not five.songs and five.undo() == ''


def test_an_unsure_bpm_offers_its_half_or_double():
    assert made('a', 87, sure=False, other=174).speeds() == (87, 174)
    assert made('a', 174, sure=False, other=87).speeds() == (87, 174)
    assert made('a', 90, sure=False).speeds() == (90, 180) and made('a', 128, sure=False).speeds() == (64, 128)


def test_the_speed_chosen_counts_only_in_the_set(five):
    unsure = made('x', 87, '5A', sure=False, other=174)
    five.add([unsure])
    assert [one.name for one in five.to_decide()] == ['x']
    five.count_as(unsure.id, 174)
    chosen = five.get(unsure.id)
    assert chosen.result.bpm == 174 and chosen.found.bpm == 87 and not five.to_decide()
    five.count_as(unsure.id, 87)
    assert five.get(unsure.id).result.bpm == 87 and not five.to_decide()


def test_better_songs_come_from_the_set_and_from_outside(five):
    five.swap(ids(five, 'b')[0], five.songs[4])
    assert names(five.songs) == 'a e c d b'
    outside, clash, silent = made('new', 121.5, '2A'), made('clash', 170, '8B'), made('silent', None)
    better = five.better_for(ids(five, 'e')[0], [outside, clash, silent])
    assert better[0].song.name == 'b' and better[0].number == 4
    assert better[0].before.fit == better[0].after.fit == setorder.GOOD
    assert any(one.song is outside and one.number is None for one in better)
    assert not any(one.song in (clash, silent) for one in better)
    five.swap(ids(five, 'e')[0], better[0].song)
    assert names(five.songs) == 'a b c d e' and five.better_for(ids(five, 'b')[0]) == []


def test_a_song_from_outside_takes_the_place(five):
    five.swap(ids(five, 'c')[0], made('new', 122, '3A'))
    assert names(five.songs) == 'a b new d e' and five.last_change == 'swap'
    assert five.better_for(five.songs[2].id, [made('new', 122, '3A')]) == []      # it is in the set already


def test_pinned_songs_are_not_offered_for_another_place(five):
    five.swap(ids(five, 'b')[0], five.songs[4])
    five.pin(ids(five, 'b'), True)
    assert all(one.song.name != 'b' for one in five.better_for(ids(five, 'e')[0]))


def test_more_songs_go_where_they_fit_best(five):
    five.add([made('new', 122.5, '3A')])
    assert names(five.songs) in ('a b new c d e', 'a b c new d e')
    five.add([])
    assert five.undo() == 'add'


def test_what_is_found_out_about_a_file_is_no_step_of_undo(five):
    five.move(ids(five, 'a'), 5)
    number = ids(five, 'b')[0]
    five.know({number: {'missing': True}})
    assert five.last_change == 'move' and five.get(number).missing
    five.undo()
    assert five.get(number).missing


def test_a_long_set_stays_quick():
    import time
    new = setlist.SetList()
    songs = [made(f's{n}', 90 + n % 60, f'{n % 12 + 1}{"AB"[n % 2]}') for n in range(300)]
    new.start(songs, list(range(300)))
    began = time.process_time()
    new.better_for(new.songs[150].id, songs)
    assert time.process_time() - began < 0.5
