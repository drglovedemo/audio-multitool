"""The order of a DJ set (setorder.py): what a change is called, and the order proposed for made-up songs."""
from __future__ import annotations

import random
import time
from dataclasses import replace
from pathlib import Path

import pytest

from tools.analyzer import logic, setorder
from tools.analyzer.setorder import GOOD, HARD, POSSIBLE, UNKNOWN


def song(bpm, code, name='song'):
    return logic.Result(Path(f'{name}.mp3'), bpm=bpm, camelot=code)


def energetic(count, seed=1, codes=('8A', '9A', '8B')):
    """Songs that all go together well, so that the shape can be seen."""
    dice = random.Random(seed)
    return [logic.Result(Path(f'{n:03}.mp3'), bpm=dice.choice((126, 127, 128)), camelot=dice.choice(codes), energy=energy)
            for n, energy in enumerate(dice.sample([1 + 9 * n / count for n in range(count)], count))]


def crate(count, seed=1, speeds=((85, 104), (120, 130), (170, 176))):
    dice = random.Random(seed)
    return [song(dice.randint(*dice.choice(speeds)), f'{dice.randint(1, 12)}{dice.choice("AAB")}', f'{n:03}')
            for n in range(count)]


def names(songs, order):
    return [songs[n].path.name for n in order]


@pytest.mark.parametrize('one, other, fit, reason', [
    ((128, '8A'), (128, '8A'), GOOD, 'same key, same BPM'),
    ((128, '8A'), (130, '8A'), GOOD, 'same key, +2 BPM'),
    ((128, '8A'), (126.5, '9A'), GOOD, 'one key step up, −1.5 BPM'),
    ((128, '12A'), (128, '1A'), GOOD, 'one key step up, same BPM'),
    ((128, '1A'), (128, '12A'), GOOD, 'one key step down, same BPM'),
    ((128, '8A'), (128, '8B'), GOOD, 'major and minor of the same number, same BPM'),
    ((87, '8A'), (174, '8A'), GOOD, 'same key, same BPM at half speed'),
    ((174, '8A'), (88, '8A'), GOOD, 'same key, +2 BPM at double speed'),
    ((128, '8A'), (128, '10A'), POSSIBLE, 'two key steps up, same BPM'),
    ((128, '11A'), (128, '1A'), POSSIBLE, 'two key steps up, same BPM'),
    ((128, '10A'), (128, '8A'), HARD, 'the keys clash, same BPM'),
    ((100, '8A'), (109, '8A'), POSSIBLE, 'same key, +9 BPM'),
    ((100, '8A'), (115, '8A'), HARD, 'same key, +15 BPM'),
    ((100, '8A'), (109, '10A'), HARD, 'two key steps up, +9 BPM'),
    ((128, '8A'), (128, '9B'), HARD, 'the keys clash, same BPM'),
    ((None, '8A'), (128, '8A'), UNKNOWN, 'a BPM or key is missing'),
    ((128, ''), (128, '8A'), UNKNOWN, 'a BPM or key is missing'),
])
def test_a_change_is_named_with_its_reason(one, other, fit, reason):
    change = setorder.change(song(*one), song(*other))
    assert (change.fit, change.reason()) == (fit, reason)


def test_good_is_what_the_page_calls_mixing():
    songs = crate(60) + [song(100, '8A'), song(106, '8A'), song(94, '8A')]
    for one in songs:
        for other in songs:
            assert (setorder.change(one, other).fit == GOOD) == logic.mixes(one, other)


@pytest.mark.parametrize('count', [0, 1, 2, 3, 4, 25, 60])
def test_no_song_is_lost_or_doubled(count):
    assert sorted(setorder.propose(crate(count))) == list(range(count))


def test_the_same_songs_give_the_same_order_however_they_came_in():
    songs = crate(30)
    first = names(songs, setorder.propose(songs))
    assert names(songs, setorder.propose(songs)) == first
    mixed = songs[::-1]
    assert names(mixed, setorder.propose(mixed)) == first


@pytest.mark.parametrize('seed', range(4))
def test_the_order_is_better_than_the_one_the_songs_came_in_and_than_by_speed(seed):
    songs = crate(30, seed)
    proposed = setorder.count([songs[n] for n in setorder.propose(songs)])
    by_speed = setorder.count(sorted(songs, key=lambda s: s.bpm))
    came = setorder.count(songs)
    assert proposed[GOOD] >= 2 * max(came[GOOD], by_speed[GOOD], 1)
    assert proposed[HARD] < min(came[HARD], by_speed[HARD])


def test_a_set_that_can_be_perfect_is():
    perfect = [song(120 + n, f'{(n + 6) % 12 + 1}A', f'{n:02}') for n in range(12)]
    mixed = random.Random(3).sample(perfect, len(perfect))
    assert [mixed[n].bpm for n in setorder.propose(mixed)] == [s.bpm for s in perfect]


def test_slow_to_fast_over_the_whole_set():
    songs = crate(40, 5, speeds=((90, 130),))
    order = [songs[n].bpm for n in setorder.propose(songs)]
    thirds = [sum(part) / len(part) for part in (order[:13], order[13:27], order[27:])]
    assert thirds == sorted(thirds) and thirds[2] - thirds[0] > 15


def test_half_and_double_speed_stand_together():
    songs = [song(174, '8A', 'fast'), song(128, '3B', 'other'), song(87, '8A', 'slow')]
    order = names(songs, setorder.propose(songs))
    assert abs(order.index('fast.mp3') - order.index('slow.mp3')) == 1


@pytest.mark.parametrize('pins', [{0}, {29}, {0, 1, 2}, {4, 11, 12, 28}, set(range(30)), set(range(29))])
def test_pinned_songs_stay_where_they_are(pins):
    songs = crate(30)
    order = setorder.propose(songs, pins)
    assert sorted(order) == list(range(30)) and all(order[place] == place for place in pins)


def test_order_again_works_around_the_pins():
    songs = crate(30)
    free = setorder.count([songs[n] for n in setorder.propose(songs, {3, 17})])
    assert free[GOOD] > 2 * setorder.count(songs)[GOOD]


def test_songs_without_a_bpm_or_key_stay_where_they_were_put():
    songs = crate(12)
    songs[2], songs[7] = song(None, '8A', 'no beat'), song(120, '', 'no key')
    order = setorder.propose(songs)
    assert sorted(order) == list(range(12)) and (order[2], order[7]) == (2, 7)
    nothing = [song(None, ''), song(None, '4A'), song(99, '')]
    assert setorder.propose(nothing) == [0, 1, 2]


def test_equal_songs():
    songs = [song(128, '8A', 'copy') for _ in range(20)]
    assert sorted(setorder.propose(songs)) == list(range(20))


@pytest.mark.parametrize('count', [60, 200])
def test_large_sets_are_quick(count):
    songs = crate(count)
    began = time.process_time()
    setorder.propose(songs)
    assert time.process_time() - began < 3          # about 0.4 s; a slow test computer gets some room


def test_the_best_songs_for_a_place():
    before, after = song(124, '8A'), song(126, '9A')
    others = [song(170, '2B', 'clash'), song(125, '8A', 'best'), song(None, '8A', 'no beat'), song(125, '10A', 'fine')]
    assert names(others, setorder.suggest(before, after, others)) == ['best.mp3', 'fine.mp3', 'clash.mp3']
    assert setorder.suggest(None, None, others) == [0, 1, 3]


def test_keys_in_both_languages(in_language):
    english = in_language == 'en'
    keys = ('A minor', 'F# minor', 'Db major', '')
    assert [logic.short_key(key) for key in keys] == (['Am', 'F#m', 'Db', ''] if english else ['Lam', 'Fa#m', 'Reb', ''])
    assert [logic.shown_key(key) for key in keys] == (['A minor', 'F# minor', 'Db major', ''] if english else
                                                     ['La menor', 'Fa# menor', 'Reb mayor', ''])
    assert setorder.change(song(128, '8A'), song(130, '9A')).reason() == (
        'one key step up, +2 BPM' if english else 'sube un paso de tonalidad, +2 BPM')


def test_every_note_has_a_spanish_name():
    from tools.analyzer import texts_es_mx
    assert set(texts_es_mx.NOTE_NAMES) == {*logic.MAJOR_NAMES, *logic.MINOR_NAMES}


# ----- the other shapes -----

def test_the_groups_of_the_menu_hold_every_shape_once():
    assert setorder.SHAPES == ('tempo', 'falling_tempo', 'smooth', 'keys', 'artists', 'rising', 'peak', 'waves', 'ends')
    assert sum(setorder.GROUPS.values(), ()) == setorder.SHAPES and list(setorder.GROUPS) == ['speed', 'mix', 'energy']


@pytest.mark.parametrize('shape', setorder.SHAPES)
def test_every_shape_keeps_the_songs_the_pins_and_its_order(shape):
    songs = [replace(one, energy=n % 10 + 1.0) for n, one in enumerate(crate(30))]
    songs[5], artists = song(None, '8A', 'no beat'), [f'artist {n % 7}' for n in range(30)]
    order = setorder.propose(songs, {0, 11, 12}, shape, artists)
    assert sorted(order) == list(range(30)) and all(order[place] == place for place in (0, 5, 11, 12))
    free = setorder.propose(crate(30), (), shape, artists)
    mixed = setorder.propose(crate(30)[::-1], (), shape, artists[::-1])
    assert free == setorder.propose(crate(30), (), shape, artists) == [29 - n for n in mixed]
    for few in (0, 1, 2, 3):
        assert sorted(setorder.propose(crate(few), (), shape, artists[:few])) == list(range(few))


@pytest.mark.parametrize('shape', setorder.SHAPES)
def test_hard_changes_stay_the_dearest(shape):
    """Two groups of songs whose keys clash: one hard change between them is enough, whatever the artists say. A whole set of
    energies out of place may be worth one more."""
    songs = [replace(one, energy=n % 5 + 1.0, camelot='2A' if n % 2 else '8A') for n, one in enumerate(energetic(16))]
    order = setorder.propose(songs, (), shape, [f'artist {n % 4}' for n in range(16)])
    assert setorder.count([songs[n] for n in order])[HARD] <= (2 if shape in setorder.GROUPS['energy'] else 1)


def test_fast_to_slow():
    perfect = [song(140 - n, '8A', f'{n:02}') for n in range(12)]
    mixed = random.Random(3).sample(perfect, len(perfect))
    assert [mixed[n].bpm for n in setorder.propose(mixed, (), setorder.FAST_TO_SLOW)] == [one.bpm for one in perfect]


def test_smooth_does_not_mind_the_place():
    """The keys lead from 128 BPM down and up again: by speed that costs something, smooth takes the easy way."""
    chain = [song(bpm, f'{n + 1}A', f'{n}') for n, bpm in enumerate((128, 124, 120, 116, 120, 124, 128, 132))]
    mixed = random.Random(2).sample(chain, len(chain))
    order = [mixed[n].camelot for n in setorder.propose(mixed, (), setorder.SMOOTH)]
    assert order in ([one.camelot for one in chain], [one.camelot for one in chain][::-1])
    songs = crate(40)
    def price(shape):
        order = [songs[n] for n in setorder.propose(songs, (), shape)]
        return sum(setorder.cost(one, other) for one, other in zip(order, order[1:]))
    assert price(setorder.SMOOTH) < min(price(setorder.SLOW_TO_FAST), price(setorder.FAST_TO_SLOW))


def test_around_the_keys():
    songs = [song(128, f'{n % 12 + 1}A', f'{n:02}') for n in range(24)]         # every key twice: twice round the wheel
    mixed = random.Random(4).sample(songs, len(songs))
    ordered = [mixed[n] for n in setorder.propose(mixed, (), setorder.KEYS)]
    assert {step.steps for step in setorder.changes(ordered)} == {1}
    smooth = [mixed[n] for n in setorder.propose(mixed, (), setorder.SMOOTH)]
    assert setorder.SAME in {step.keys for step in setorder.changes(smooth)}        # the others stay on a key


@pytest.mark.parametrize('artist, names', [
    ('Ken Carson', {'ken carson'}), ('  KEN  Carson ', {'ken carson'}), ('', set()), (None, set()), (' & ', set()),
    ('OsamaSon & Rich Amiri', {'osamason', 'rich amiri'}), ('A, B; C', {'a', 'b', 'c'}), ('A x B vs. C', {'a', 'b', 'c'}),
    ('A feat. B', {'a'}), ('A (ft. B & C)', {'a'}), ('A & B featuring C', {'a', 'b'}), ('Daft Punk', {'daft punk'}),
    ('Malcolm X', {'malcolm x'}), ('Feat', {'feat'}),
])
def test_who_a_song_is_by(artist, names):
    assert setorder.main_artists(artist) == names


def side_by_side(artists, order):
    names = [setorder.main_artists(artists[n]) for n in order]
    return sum(bool(one & other) for one, other in zip(names, names[1:]))


@pytest.mark.parametrize('seed', range(4))
def test_the_same_artist_is_never_twice_in_a_row(seed):
    songs = energetic(20, seed)
    artists = ['One', 'ONE feat. Two', 'one & Three', 'Four'] * 5               # three of four are by One: 15 among 5 others …
    assert side_by_side(artists, setorder.propose(songs, (), setorder.ARTISTS, artists)) == 9           # … the fewest there can be
    artists = ['One'] * 9 + ['Two', 'Three'] * 5 + ['Four']      # (exactly every other song by one: the search may leave a pair)
    assert side_by_side(artists, setorder.propose(songs, (), setorder.ARTISTS, artists)) == 0
    assert side_by_side(artists, setorder.propose(songs, (), setorder.SMOOTH)) > 0         # (nobody said who they are by)


def test_songs_without_an_artist_are_not_by_the_same_one():
    songs = energetic(12)
    smooth = setorder.propose(songs, (), setorder.SMOOTH)
    for artists in (None, [''] * 12, [None] * 12):
        assert setorder.propose(songs, (), setorder.ARTISTS, artists) == smooth


@pytest.mark.parametrize('seed', range(3))
def test_waves_go_up_and_down(seed):
    songs = energetic(25, seed)
    values = [songs[n].energy for n in setorder.propose(songs, (), setorder.WAVES)]         # 4 waves of 6 songs: tops at 3, 9, 15, 21
    tops, lows = [values[n] for n in (3, 9, 15, 21)], [values[n] for n in (0, 6, 12, 18, 24)]
    assert min(tops) > max(lows) + 3


@pytest.mark.parametrize('seed', range(3))
def test_a_strong_start_and_finish(seed):
    songs = energetic(24, seed)
    values = [songs[n].energy for n in setorder.propose(songs, (), setorder.ENDS)]
    begin, middle, end = (sum(part) / len(part) for part in (values[:6], values[9:15], values[18:]))
    assert min(begin, end) > middle + 3


@pytest.mark.parametrize('shape', setorder.GROUPS['energy'])
def test_shapes_of_energy_without_energies_are_slow_to_fast(shape):
    songs = crate(20)
    assert setorder.propose(songs, (), shape) == setorder.propose(songs)
    same = [replace(one, energy=5.0) for one in songs]
    assert setorder.propose(same, (), shape) == setorder.propose(songs)


def test_the_outline_of_a_shape():
    for shape in setorder.SHAPES:
        line = setorder.curve(shape)
        if shape in (setorder.SMOOTH, setorder.ARTISTS):
            assert line is None
        else:
            assert len(line) == 24 and all(0 <= height <= 1 for height in line) and max(line) - min(line) > 0.6
    assert setorder.curve('tempo', 3) == [0, 0.5, 1] and setorder.curve('falling_tempo', 3) == [1, 0.5, 0]
    assert setorder.curve('ends', 3) == [1, 0, 1] and setorder.curve('peak', 5) == [0, 1 / 3, 2 / 3, 1, 0.35]
    assert setorder.curve('waves', 7) == pytest.approx([0, 1, 0, 1, 0, 1, 0]) and setorder.curve('waves', 1) == [0]


@pytest.mark.parametrize('shape', setorder.SHAPES)
def test_every_shape_is_quick(shape):
    songs = [replace(one, energy=n % 9 + 1.0) for n, one in enumerate(crate(200))]
    began = time.process_time()
    setorder.propose(songs, (), shape, [f'artist {n % 30}' for n in range(200)])
    assert time.process_time() - began < 4          # about 0.7 s; a slow test computer gets some room
