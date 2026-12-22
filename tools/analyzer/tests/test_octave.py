"""Is it 90 or 180 BPM? (BPM-2) A few songs of tests/patterns.py, whose own report covers several hundred."""
import pytest

from tools.analyzer import dsp
from tools.analyzer.tests import patterns

STYLES = {name: style for groups in (patterns.TUNE, patterns.CHECK) for styles in groups.values()
          for name, style in styles.items()}


def found(name, bpm) -> dsp.Tempo:
    return dsp.estimate_tempo(patterns.song(STYLES[name], bpm, 25))


@pytest.mark.parametrize('name, bpm', [('boom bap', 90), ('boom bap swung', 85), ('hip-hop 16th hats', 95),
                                       ('reggaeton', 90), ('dembow on 3-6', 85), ('boom bap own bass', 100)])
def test_slow_songs_are_not_shown_at_double_speed(name, bpm):
    tempo = found(name, bpm)
    assert tempo.bpm == pytest.approx(bpm, abs=0.1)
    assert tempo.alternative == pytest.approx(bpm * 2, abs=0.2)      # and the note still names the other one


@pytest.mark.parametrize('name, bpm', [('house', 124), ('techno', 150), ('rock', 170), ('punk', 175), ('grunge two bars', 150),
                                       ('breakbeat', 160), ('two-step', 174), ('jungle', 174), ('amen two bars', 172)])
def test_fast_songs_keep_their_speed(name, bpm):
    assert found(name, bpm).bpm == pytest.approx(bpm, abs=0.1)


@pytest.mark.parametrize('name, bpm', [('slow hip-hop', 64), ('ballad', 60)])
def test_the_note_names_a_half_speed_below_70(name, bpm):
    tempo = found(name, bpm)
    assert tempo.bpm == pytest.approx(bpm * 2, abs=0.1) and tempo.alternative == pytest.approx(bpm, abs=0.1)


def test_house_gets_no_needless_note():
    assert found('house 16th hats', 128).alternative is None
