"""How right the app is on made-up music: a small, quick part of what ``perf/accuracy.py`` measures, with limits that leave room over today's numbers (a close
call may fall the other way on a Mac), so these fail when something really got worse. The numbers of 1 January 2027 stand beside them.

Only what no other test measures: bars of three, fractions of a BPM in clean loops, all 24 keys, the grid over four minutes, exactly where a voice is, the pitch after
stretching, and the beats of two songs in the mixer's own sound."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PERF = Path(__file__).resolve().parents[3] / 'perf'
sys.path.insert(0, str(PERF))
import accuracy  # noqa: E402
import accuracy_measure as measure  # noqa: E402
import accuracy_sounds as sounds  # noqa: E402
sys.path.remove(str(PERF))


def test_the_speed_to_a_tenth_of_a_bpm():
    """Also in bars of three, with a triplet feel and with an 808 off the beat."""
    wanted = {('3/4', 92.6), ('3/4', 142.9), ('swing', 91.8), ('syncopated 808', 104.45), ('boom bap', 93.7), ('rock', 133.33)}
    found, wrong = measure.tempo([case for case in measure.TEMPOS if (case[0], case[2]) in wanted], ())
    assert found['tempo_2'] == 100 and found['tempo_exact'] >= 80, wrong        # (100)
    assert found['tempo_off_worst'] < 0.1                                       # (0.01)


def test_all_24_keys():
    found, wrong = measure.key(('key_plain', 'key_drums'))
    assert found['key_plain'] >= 90, wrong                                      # (100)
    assert found['key_drums'] >= 62 and found['key_mirex'] >= 0.82, wrong       # (79 and 0.93)
    assert found['key_tuning_worst'] < 10                                       # (3)


def test_the_grid_stays_on_the_beat_for_four_minutes():
    found, wrong = measure.beats(('trap 141.3',), ('boom bap, 1 % faster',))
    assert found['beat_off_worst'] < 16 and found['beat_drift'] < 8, wrong      # ms (8 and 2)
    assert found['bar_right'] == 100 and found['phrase_right'] == 100 and found['false_sure'] == 0, wrong


def test_a_voice_is_found_where_it_is_and_nowhere_else():
    found, wrong = measure.voice_found(measure.VOICES[1:3], (0.0,))
    assert found['voice_precision'] > 90 and found['voice_recall'] > 90, wrong  # (100 and 100)
    assert found['voice_alone'] < 8                                             # (0)


def test_stretching_keeps_the_pitch_and_the_hits():
    found, said = measure.stretching((-12, 6))
    assert found['stretch_cents'] < 2 and found['stretch_long'] < 12 and found['stretch_level'] < 0.3      # (0.4, 4, 0.01)
    assert found['stretch_smear'] < 3.5 and found['stretch_softer'] < 1.5, said                            # (1.5 ms, 0.4 dB)


def test_two_songs_beat_on_beat_out_of_the_mixer():
    """Everything together: the speed, the grid, the plan, the stretching and the mixer."""
    one, other, _kinds = measure.PAIRS[1]
    found, said = measure.playback(((one, other, ('blend',)),))
    assert found['mix_on_beat'] == 100, said
    assert found['mix_off'] < 7 and found['mix_off_worst'] < 16 and found['mix_drift'] < 8, said            # ms (2, 5 and 1)


# ----- the measuring itself -----

def test_what_counts_as_a_near_miss_of_a_key():
    a_minor, c_major = (9, True), (0, False)
    assert [measure.mirex(found, a_minor) for found in (a_minor, (4, True), (2, True), c_major, (9, False), (10, True))] == [1, 0.5, 0.5, 0.3, 0.2, 0]
    assert [measure.mirex(found, c_major) for found in (c_major, (7, False), a_minor, (0, True), (3, True))] == [1, 0.5, 0.3, 0.2, 0]


def test_the_made_up_song_is_where_it_says():
    made = sounds.song(((4, 'k'), (4, 'km')), sounds.wandering(100, 0.1, 32), sounds.ROCK, lead=0.5)
    assert len(made.beats) == 32 and made.parts == [4] and made.bars[1] == made.beats[4] and made.beats[0] == 0.5
    speeds = 60 / (made.beats[1:] - made.beats[:-1])
    assert speeds[0] == pytest.approx(95, abs=0.6) and speeds[-1] == pytest.approx(105, abs=0.6)
    at = round(made.beats[0] * sounds.RATE)
    assert abs(made.sound[at - 200:at - 5]).max() < 0.02 < 0.3 < abs(made.sound[at:at + 400]).max()


def test_only_a_clear_loss_is_called_one():
    assert set(json.loads(accuracy.RESULTS.read_text('utf-8'))) == set(accuracy.LIMITS)
    for name, limit in accuracy.LIMITS.items():
        worse = -1 if limit.more else 1
        said = [accuracy.verdict(name, 50 + worse * step, 50.0) for step in (limit.same / 2, -limit.same * 2, limit.loss * 1.01)]
        assert said == ['same', 'better', 'CLEARLY WORSE'] and limit.same < limit.loss
    assert accuracy.verdict('beat_off', 5.0, None) == 'new'
