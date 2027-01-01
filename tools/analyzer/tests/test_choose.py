"""Where one song goes into the next (``live/choose.py``) and what is remembered for it (``live/chain.py``): made-up songs, no sound."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from tools.analyzer import dsp, setlist, setorder
from tools.analyzer.live import chain, choose, knobs, plan
from tools.analyzer.live.form import Form
from tools.analyzer.live.knobs import How
from tools.analyzer.logic import Result
from tools.analyzer.live.voice import STEP_S
from tools.analyzer.tests import live_sounds as sounds
from tools.analyzer.tests.conftest import write_wav


def sketch(bpm=120.0, bars=64, quiet=(), sung=(), sure=True, first=0.0, marks=(), hits=None):
    """A song of so many bars. ``quiet``, ``sung``: (from bar, to bar)."""
    bar, levels = 240 / bpm, np.zeros((bars, 5), np.float32)
    for begin, end in quiet:
        levels[begin:end] = -18.0
    seconds = first + bars * bar
    voice = np.zeros(int(seconds / STEP_S) + 1, np.float32)
    for begin, end in sung:
        voice[int((first + begin * bar) / STEP_S):int((first + end * bar) / STEP_S)] = 1.0
    form = Form(bar=bar, first=first, bars=bars, grid_sure=sure, phrase=0, phrase_sure=sure, levels=levels, drums=np.ones(bars), full=levels[:, 0] > -9,
                parts=((0, bars, 'full'),), marks=tuple(marks), hits=np.ones(bars) if hits is None else np.isin(np.arange(bars), hits) * 1.0)
    return chain.Sketch(seconds, first, seconds, seconds, -10.0, bpm, form, voice)


def result(bpm=120.0, camelot='8A'):
    return Result('x', bpm=bpm, camelot=camelot, key='A minor')


def first_of(one, other, a=None, b=None, **more):
    return choose.best(choose.tries(one, other, a or result(), b or result(), **more))


def test_two_voices_are_kept_apart():
    """Both sing nearly all the time; only where one of them pauses can they be mixed for long."""
    one, other = sketch(sung=((0, 48), (56, 64))), sketch(sung=((8, 64),))
    best = first_of(one, other)
    begins, ends = best.leave - best.beats // 4, best.leave
    if best.kind not in (knobs.ECHO, knobs.CUT):
        assert not any(bar < 48 or bar >= 56 for bar in range(begins, ends)) or best.enter + best.beats // 4 <= 8
    busy = first_of(sketch(sung=((0, 64),)), sketch(sung=((0, 64),)))
    assert best.points < busy.points


def test_it_leaves_at_a_phrase_and_never_early():
    one, other = sketch(marks=((48, 1.0),)), sketch(marks=((8, 1.0),))
    for best in choose.tries(one, other, result(), result()):
        assert best.leave >= 0.6 * 64 - 1 and best.enter <= 0.3 * 64 + 1
    best = first_of(one, other)
    assert best.leave % 8 == 0 and (best.enter + best.beats // 4) % 4 == 0


def test_whole_songs_stay_whole():
    best = first_of(sketch(), sketch(), whole=True)
    assert best.leave >= 64 - choose.WHOLE_BARS and best.enter == 0


def test_a_hole_is_not_mixed_into():
    """The last bars are nearly silent: it is left before."""
    assert first_of(sketch(quiet=((44, 64),)), sketch()).leave <= 48


def test_far_speeds_and_clashing_keys_get_a_short_one():
    far = first_of(sketch(120), sketch(150), result(120), result(150))
    assert far.kind in (knobs.ECHO, knobs.CUT)
    clash = first_of(sketch(), sketch(), result(), result(camelot='2B'))
    fits = first_of(sketch(), sketch())
    assert clash.points > fits.points
    double = first_of(sketch(87), sketch(174), result(87), result(174))        # counted at half its speed it is the same
    assert double.kind not in (knobs.ECHO, knobs.CUT)


def test_the_same_trick_is_not_done_again_and_again():
    tries = choose.tries(sketch(), sketch(), result(), result())
    first = choose.best(tries).kind
    assert choose.best(tries, (first,) * 3).kind != first


# ----- the whole set -----

@pytest.fixture
def planner(tmp_path):
    return chain.Planner(chain.Ears(tmp_path / 'songs.json'))


def songs_of(planner, tmp_path, *kinds):
    songs = []
    for number, (known, found) in enumerate(kinds):
        path = tmp_path / f'{number}.mp3'
        path.write_bytes(b'x' * (number + 1))
        planner.ears.add(path, chain.memory.stamp(path), known)
        songs.append(setlist.song(path, found))
    return songs


def test_the_plan_of_a_set(planner, tmp_path):
    songs = songs_of(planner, tmp_path, *[(sketch(bpm, first=0.4), result(bpm)) for bpm in (120, 123, 124, 126)], (sketch(sure=False), result()))
    hows = [How(), How(knobs.LAYERS, 16), How(), How()]
    mixes = planner.mixes(songs, hows)
    assert mixes[1].kind == knobs.LAYERS and mixes[1].beats == 16 and mixes[3] is None              # the bars of the last one are not known
    for mix, one, other in zip(mixes[:3], (120, 123, 124), (123, 124, 126)):
        if mix.kind not in (knobs.ECHO, knobs.CUT):
            assert mix.tempo == pytest.approx(one / other, abs=1e-4) and mix.seconds == pytest.approx(mix.beats * 60 / one)
        assert ((mix.out_at - 0.4) / (240 / one)) % 0.25 == pytest.approx(0, abs=1e-3) or mix.beats
        assert ((mix.in_at - 0.4) / (240 / other) + 1e-6) % 1 < 1e-3                                 # it comes in on a "one"
    for before, after in zip(mixes[:2], mixes[1:3]):                                                 # no song is left before it has come in
        assert before.in_at + before.seconds * before.tempo < after.out_at
    assert planner.chosen(songs[:2], hows[:1], How(knobs.FADE)).kind == knobs.FADE
    assert planner.best(songs[:3], hows[:2]).kind in knobs.KINDS
    later = planner.later(songs[0], songs[1], How(), mixes[0].out_at + 1)
    assert later is None or later.out_at > mixes[0].out_at + 1


@pytest.mark.parametrize('kind', (knobs.CUT, knobs.ECHO))
@pytest.mark.parametrize(('pickup', 'earlier'), ((0.0, 0.0), (0.6, 0.6), (1.98, 0.0)))
def test_a_cut_takes_the_whole_start_along(planner, tmp_path, pickup, earlier, kind):
    """What is played before the first full bar is heard too, and the bars of both songs still follow each other."""
    other = replace(sketch(first=2.5), begins=2.5 - pickup)
    songs = songs_of(planner, tmp_path, (sketch(), result()), (other, result()))
    tries = planner.tries(*songs, How(kind))
    best = next(each for each in tries if each.enter == 0)
    mix = planner.mix(best)
    assert mix.in_at == pytest.approx(other.begins - plan.CUT_EARLY_S)
    assert mix.out_at == pytest.approx(best.leave * 2.0 - earlier - plan.CUT_EARLY_S) and (mix.seconds < 0.02 or kind == knobs.ECHO)


def test_a_drop_lands_where_the_bass_comes_in():
    def lands(other, **more):
        return [each.enter + each.beats // 4 for each in choose.tries(sketch(), other, result(), result(), kinds=(knobs.DROP,), **more)]
    assert lands(sketch(quiet=((0, 6),)))[0] == 6                               # not only at phrases of four
    assert lands(sketch(quiet=((0, 8),)), whole=True)[0] == 8                   # all of the beginning is heard
    assert set(lands(sketch(hits=(5, 12)))) == {5, 12}                          # only on a hit
    chosen = set(lands(sketch(hits=(5, 12)), lengths=16))                       # (only the three best are kept)
    assert chosen and chosen <= {5, 12}
    assert lands(sketch(quiet=((0, 64),))) == [] and lands(sketch(hits=())) == []       # no bass, no drop
    assert 12 not in lands(sketch(hits=(5, 12), quiet=((13, 24),)))             # it does not go on


def test_no_drop_without_bass_also_when_chosen_by_hand(planner, tmp_path):
    songs = songs_of(planner, tmp_path, (sketch(), result()), (sketch(hits=()), result()), (sketch(quiet=((0, 8),)), result()))
    hows = [How(knobs.DROP, 16), How(knobs.DROP, 16)]
    assert [mix.kind == knobs.DROP for mix in planner.mixes(songs, hows)] == [False, True]
    assert (planner.drops(*songs[:2]), planner.drops(*songs[1:])) == (False, True)


def test_a_cut_goes_into_the_middle_only_on_a_sure_one():
    quiet_start, a = sketch(quiet=((0, 8),), marks=((8, 1.0),)), result()
    for sure in (True, False):
        other = replace(quiet_start, form=replace(quiet_start.form, one_sure=sure))
        for kind in (knobs.CUT, knobs.ECHO):
            entries = {each.enter for each in choose.tries(sketch(), other, a, a, kinds=(kind,))}
            assert entries == {0} if not sure else entries != {0}, kind


def test_songs_are_remembered_until_they_change(planner, tmp_path):
    song, = songs_of(planner, tmp_path, (sketch(sung=((4, 9),)), result()))
    planner.ears.save()
    again = chain.Ears(tmp_path / 'songs.json')
    known = again.find(song.path, 120.0)
    assert known.fits(120.0) and np.allclose(known.voice, planner.ears.find(song.path, 120).voice, atol=0.01) and known.form.bars == 64 and known.form.hits.all()
    assert again.find(song.path, 60.0) is None                                 # another speed: heard anew
    song.path.write_bytes(b'another song')
    assert chain.Ears(tmp_path / 'songs.json').find(song.path, 120.0) is None
    (tmp_path / 'songs.json').write_text('{broken')
    assert chain.Ears(tmp_path / 'songs.json').find(song.path, 120.0) is None


def test_the_order_hears_the_mixes():
    """Four songs that are the same on paper: the one order whose transitions are good is found."""
    songs = [result() for _ in range(4)]
    good = {(2, 0): 1.0, (0, 3): 1.0, (3, 1): 1.0}
    mixes = {(a, b): good.get((a, b), 15.0) for a in range(4) for b in range(4) if a != b}
    assert setorder.propose(songs, shape=setorder.SMOOTH, mixes=mixes) == [2, 0, 3, 1]


def test_a_song_is_not_left_before_it_is_back_at_its_own_speed(planner, tmp_path):
    """Two long mixes in a row, chosen by hand, in short songs: the second one is made shorter, or starts later."""
    songs = songs_of(planner, tmp_path, *[(sketch(bpm, bars=44), result(bpm)) for bpm in (120, 126, 121)])
    first, second = planner.mixes(songs, [How(knobs.LAYERS, 64)] * 2)
    assert first.beats == 64 and first.tempo != 1 and first.pace == 1.0
    assert second is None or second.out_at >= first.back_to


# ----- a song that changed is thought about anew (v.9.1.3) -----

@pytest.fixture
def asked(monkeypatch):
    """How often transitions were really worked out."""
    calls, real = [], choose.tries

    def counted(*args, **more):
        calls.append(args)
        return real(*args, **more)
    monkeypatch.setattr(choose, 'tries', counted)
    return calls


def heard_again(planner, song, known, content: bytes | None = None):
    """The song was listened to again, after its file was replaced by another (``content``)."""
    if content is not None:
        song.path.write_bytes(content)
    planner.ears.add(song.path, chain.memory.stamp(song.path), known)


def planned_anew(tmp_path, songs, known, **more):
    """What a planner says that never knew anything else."""
    fresh = chain.Planner(chain.Ears(tmp_path / 'fresh.json'))
    for song, each in zip(songs, known):
        fresh.ears.add(song.path, chain.memory.stamp(song.path), each)
    return fresh.mixes(songs, [How()] * (len(songs) - 1), **more)


@pytest.mark.parametrize('which', (0, 1))
@pytest.mark.parametrize('content', (b'quite another song', None), ids=('the file was replaced', 'the same file, heard another way'))
def test_a_song_that_was_heard_again_gets_new_transitions(planner, tmp_path, which, content):
    """Same path, same BPM, same key, and yet another song: nothing of the old one may be left, whichever of the two it is."""
    known = [sketch(marks=((48, 1.0),)), sketch(marks=((8, 1.0),))]
    songs = songs_of(planner, tmp_path, *[(each, result()) for each in known])
    before = planner.mixes(songs, [How()])
    known[which] = sketch(bars=40, first=1.3, quiet=((0, 8), (30, 40)), sung=((10, 20),))
    heard_again(planner, songs[which], known[which], content)
    after = planner.mixes(songs, [How()])
    assert after == planned_anew(tmp_path, songs, known) and after != before


def test_a_changed_song_that_was_not_heard_yet_has_no_transitions(planner, tmp_path, asked):
    songs = songs_of(planner, tmp_path, (sketch(), result()), (sketch(), result()))
    assert planner.tries(*songs) and len(asked) == 1
    songs[1].path.write_bytes(b'quite another song')
    assert planner.tries(*songs) == [] and planner.mixes(songs, [How()]) == [None] and planner.drops(*songs) is None
    songs[1].path.unlink()
    assert planner.tries(*songs) == [] and planner.mixes(songs, [How()]) == [None] and len(asked) == 1


def test_songs_that_did_not_change_are_thought_about_once(planner, tmp_path, asked):
    songs = songs_of(planner, tmp_path, *[(sketch(), result())] * 3)
    hows = [How(), How()]
    first = planner.mixes(songs, hows)
    worked_out = len(asked)
    assert planner.mixes(songs, hows) == first and planner.points(songs, lambda a: [b for b in range(3) if b == a + 1]) and len(asked) == worked_out == 2
    heard_again(planner, songs[2], sketch(bars=48), b'quite another song')
    planner.mixes(songs, hows)
    assert len(asked) == worked_out + 1                                         # only the pair it is in
    planner.mixes(songs, hows)
    assert len(asked) == worked_out + 1


def test_a_song_that_vanishes_while_its_set_is_planned(planner, tmp_path, monkeypatch):
    """Its drive was pulled out between two looks at it: the plan goes on with what is known, or without it, and does not break off."""
    songs = songs_of(planner, tmp_path, (sketch(), result()), (sketch(), result()))
    real, looks = planner.ears.find, []

    def find(path, bpm):
        looks.append(path)
        return real(path, bpm) if len(looks) <= 2 else None
    monkeypatch.setattr(planner.ears, 'find', find)
    assert planner.mixes(songs, [How()])[0] is not None


def test_a_real_file_that_is_replaced(planner, tmp_path):
    """The same with sound: both files have the same speed, and the second begins later and is shorter."""
    def write(path, **more):
        sound = sounds.SONGS[str(sounds.song(f'replaced-{more["seed"]}', 120, **more))]
        write_wav(path, sound[:, 0], dsp.RATE)
    paths = [tmp_path / 'one.wav', tmp_path / 'two.wav']
    write(paths[0], bars=40, seed=1)
    write(paths[1], bars=40, seed=2)
    songs = [setlist.song(path, result()) for path in paths]
    planner.learn(songs)
    before = planner.mixes(songs, [How()])
    write(paths[1], bars=32, lead=3.0, seed=3)
    assert not planner.knows(songs)
    planner.learn(songs)
    after = planner.mixes(songs, [How()])
    assert before[0] is not None and after[0] is not None
    assert after == planned_anew(tmp_path, songs, [planner.ears.find(song.path, 120.0) for song in songs]) and after != before


# ----- limits -----

def test_a_set_of_more_songs_than_are_kept_is_heard_once(planner, tmp_path, monkeypatch):
    monkeypatch.setattr(chain, 'MOST_SONGS', 2)
    songs = songs_of(planner, tmp_path, *[(sketch(), result())] * 4)
    assert planner.knows(songs)
    planner.ears.save()
    again = chain.Ears(tmp_path / 'songs.json')
    assert [again.find(song.path, 120.0) is not None for song in songs] == [False, False, True, True]


def test_forgetting_the_remembered_transitions_changes_no_answer(planner, tmp_path, monkeypatch, asked):
    songs = songs_of(planner, tmp_path, *[(sketch(bpm), result(bpm)) for bpm in (120, 121, 122, 123)])
    wanted = planner.points(songs, lambda a: [b for b in range(4) if b != a])
    monkeypatch.setattr(chain, 'MOST_TRIES', 5)
    assert planner.points(songs, lambda a: [b for b in range(4) if b != a]) == wanted and len(asked) == 12     # (still remembered)
    planner._tries.clear()
    assert planner.points(songs, lambda a: [b for b in range(4) if b != a]) == wanted and len(planner._tries) <= 5
