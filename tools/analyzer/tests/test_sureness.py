"""How sure a BPM or key is, and what the person put right (v.8.42.0)."""
import json

import numpy as np
import pytest

from tools.analyzer import dsp, logic, memory
from tools.analyzer.tests import patterns


def result(**more):
    return logic.Result('x.mp3', **{'bpm': 150.0, 'key': 'A minor', 'camelot': '8A', 'beat_strength': 0.9, 'key_score': 0.9, 'key_margin': 0.1, **more})


@pytest.mark.parametrize('kind', ['hip-hop', 'reggaeton', 'rock', 'house and techno', 'drum & bass'])
def test_songs_nobody_chose_are_shown_right_and_mostly_sure(kind):
    """Dice-rolled drums with other seeds than the ones the rule was measured on. 75 counts as 150."""
    sure = right = 0
    songs = [patterns.random_style(kind, 700_000 + number) for number in range(8)]
    for style in songs:
        bpm = style.bpms[0]
        found = logic.analyze_samples('x', patterns.song(style, bpm, 45))
        fits = abs(found.bpm / bpm - 1) < 0.01 or bpm < dsp.HALF_LOW and abs(found.bpm / bpm - 2) < 0.02
        right, sure = right + fits, sure + found.bpm_sure
    assert right >= 7 and sure >= 6


def test_trap_counts_as_140_and_is_sure():
    trap = patterns.CHECK['half-time (both right)']['trap']
    found = logic.analyze_samples('x', patterns.song(trap, 140, 40))
    assert found.bpm == pytest.approx(140, abs=0.1) and found.bpm_sure and found.bpm_alternative == pytest.approx(70, abs=0.1)
    assert not any('70' in note for note in found.notes())


@pytest.mark.parametrize('kind, seed', [('drum & bass', 5), ('hip-hop', 7), ('rock', 11), ('reggaeton', 3)])
def test_a_real_result_can_be_written_down(tmp_path, kind, seed):
    """No number of numpy's own kind: the file of remembered results could not be saved."""
    song = tmp_path / 'a.mp3'
    song.write_bytes(b'music')
    style = patterns.random_style(kind, seed)
    found = logic.analyze_samples(song, patterns.song(style, style.bpms[0], 30))
    store = memory.Remembered()
    store.add(found, memory.stamp(song))
    store.save()
    assert memory.Remembered().find(song) == found and type(found.bpm_sure) is type(found.key_sure) is bool


def test_what_makes_a_bpm_sure():
    assert result().bpm_sure and not result(beat_strength=0.1).bpm_sure
    assert result(beat_strength=0.1, beat_steady=0.9).bpm_sure                      # a weak beat, but the same tempo all the way
    assert not result(bpm_alternative=75.0).bpm_sure and result(bpm_alternative=75.0, octave_sure=True).bpm_sure
    assert result(bpm_alternative=75.0, octave_sure=True).notes() == []
    assert not result(bpm_slowest=140.0, bpm_fastest=155.0).bpm_sure


def test_what_makes_a_key_sure():
    unclear = {'key_margin': 0.01}
    assert not result(**unclear).key_sure and result(**unclear, key_votes=0.83).key_sure
    assert not result(**unclear, key_votes=0.67).key_sure and not result(key_score=0.3, key_votes=1.0).key_sure


def test_the_parts_of_a_song_vote_on_its_key():
    t = np.arange(dsp.RATE * 12) / dsp.RATE

    def chord(*notes):
        return sum(np.sin(2 * np.pi * 440 * 2 ** ((note - 69) / 12) * t) for note in notes).astype(np.float32) * 0.1
    same = np.concatenate([chord(57, 60, 64), chord(62, 65, 69), chord(64, 67, 71)] * 2)
    assert dsp.estimate_key(same).votes <= 1.0
    steady = np.concatenate([chord(57, 60, 64, 69)] * 6)
    assert dsp.estimate_key(steady).votes == 1.0


def test_names_codes_and_relatives():
    assert logic.camelot_of('A minor') == '8A' and logic.camelot_of('nothing') == '' and logic.relative_key('A minor') == 'C major'
    assert logic.relative_key('C major') == 'A minor' and logic.speeds(140) == [70, 140] and logic.speeds(90) == [45, 90, 180]


def test_a_choice_counts_more_than_a_range_and_any_analysis(tmp_path):
    song = tmp_path / 'a.mp3'
    song.write_bytes(b'music')
    found = result(bpm=150.0, bpm_alternative=75.0, key_margin=0.0)
    found.path = song
    store = memory.Remembered()
    store.add(found, memory.stamp(song))
    store.save()
    memory.choose(song, bpm=75.0)
    memory.choose(song, key='C major')
    again = memory.Remembered().find(song)
    assert (again.bpm, again.bpm_alternative, again.key, again.camelot) == (75.0, 150.0, 'C major', '8B') and again.bpm_sure and again.key_sure
    assert logic.in_range(again, '90–180').bpm == 75.0
    song.write_bytes(b'other tags')                                                 # its tags were saved: another stamp, the same song
    assert memory.Remembered().find(song) is None
    assert memory.Remembered().put_right(found).bpm == 75.0
    memory.forget_choice(song)
    assert memory.Remembered().put_right(found).bpm == 150.0


@pytest.mark.parametrize('content', ['', '[]', '{"x": 3}', '{"SONG": {"bpm": "fast", "key": 7}}', '{"SONG": {"bpm": -1, "key": "H"}}'])
def test_a_damaged_list_of_choices_changes_nothing(tmp_path, content):
    song = tmp_path / 'a.mp3'
    memory._chosen_path().parent.mkdir(parents=True, exist_ok=True)
    memory._chosen_path().write_text(content.replace('SONG', json.dumps(memory._key(song))[1:-1]))
    found = result()
    found.path = song
    assert memory.Remembered().put_right(found) == found


def test_choices_are_not_lost_to_a_damaged_or_a_held_file(tmp_path, monkeypatch):
    for name in 'abc':
        memory.choose(tmp_path / name, bpm=100.0)
    with monkeypatch.context() as held:
        held.setattr(memory.Path, 'read_bytes', lambda self: (_ for _ in ()).throw(PermissionError('held')))
        with pytest.raises(PermissionError):
            memory.choose(tmp_path / 'd', bpm=100.0)
        assert memory.chosen() == {}
    assert len(memory.chosen()) == 3


def test_a_damaged_file_of_choices_is_kept_aside(tmp_path):
    memory.choose(tmp_path / 'a', bpm=100.0)
    path = memory._chosen_path()
    path.write_bytes(path.read_bytes()[:-5])
    memory.choose(tmp_path / 'b', bpm=90.0)
    assert len(memory.chosen()) == 1 and len(list(path.parent.glob('bpm-key-chosen.broken-*.json'))) == 1


@pytest.mark.gui
def test_putting_a_song_right_on_the_page(qtbot, isolated_settings, tmp_path, monkeypatch):
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from PySide6.QtWidgets import QMenu
    from tools.analyzer import texts, ui
    song = tmp_path / 'a.wav'
    song.write_bytes(b'RIFF')
    asked = []
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', lambda self, ids, again=False: asked.append((list(ids), again)))
    tab = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    tab.load([song])
    qtbot.waitUntil(lambda: len(tab.entries) == 1 and not tab.busy(), timeout=10000)
    [entry] = tab.entries.values()
    found = result(bpm=144.0, bpm_alternative=72.0, key_margin=0.0, key_alternative='Bb minor')
    found.path = entry.path
    entry.result = found

    def lines():
        menu = QMenu(tab)
        tab._add_corrections(menu, entry)
        return menu, {part.title(): [(line.text(), line.isChecked()) for line in part.actions()] for part in menu.findChildren(QMenu)}
    menu, shown = lines()
    assert shown == {texts.RIGHT_BPM: [('72 BPM', False), ('144 BPM', True)],
                     texts.RIGHT_KEY: [('8A  A minor', True), ('3A  Bb minor', False), ('8B  C major', False)]}
    assert texts.LET_APP_DECIDE not in [line.text() for line in menu.actions()]
    menu.findChildren(QMenu)[0].actions()[0].trigger()
    assert entry.result.bpm == 72 and entry.result.bpm_sure and texts.NOTE_CHOSEN in tab.table.songs()[0].text(ui.NOTES)
    menu, _ = lines()
    menu.findChildren(QMenu)[1].actions()[1].trigger()
    assert (entry.result.key, entry.result.camelot, entry.result.key_sure) == ('Bb minor', '3A', True)
    menu, shown = lines()
    assert shown[texts.RIGHT_BPM] == [('72 BPM', True), ('144 BPM', False)]             # and back again
    asked.clear()
    menu.actions()[-1].trigger()
    assert asked == [([entry.id], True)] and memory.chosen() == {}


def test_nobody_counts_at_220(tmp_path):
    """A song at 110 whose hi-hats run twice as fast came out at 220, and that was "sure" (v.8.44.0)."""
    assert memory.FASTEST == dsp.FAST_TO
    for seed in range(12):
        style = patterns.random_style('house and techno', 820_000 + seed)
        found = logic.analyze_samples('x', patterns.song(style, 100 + seed, 30))
        assert found.bpm <= dsp.FAST_TO
    curves = np.random.default_rng(1).normal(size=(3, 4000))
    bpm, other, _sure = dsp._octave(curves, 220.0, None)
    assert (bpm, other) == (110.0, 220.0)
    assert memory.outdated(result(bpm=220.0, beat_steady=1.0)) and not memory.outdated(result(bpm=110.0, beat_steady=1.0))
    assert not memory.outdated(result(bpm=220.0, beat_steady=1.0, bpm_chosen=True))
