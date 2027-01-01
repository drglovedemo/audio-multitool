"""The measuring tools in ``perf/`` say "clearly slower" and "it keeps growing" when that is so, and only then. (Nothing is measured here.)"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

PERF = Path(__file__).resolve().parent.parent / 'perf'
NOW = {'version': '9.9.9', 'commit': 'abc', 'python': '3.15.1', 'system': 'Here', 'computer': 'One, 8 threads', 'date': '2027-01-01'}


@pytest.fixture
def tools(monkeypatch):
    monkeypatch.syspath_prepend(str(PERF))
    import bench
    import long_session
    yield bench, long_session
    for name in ('bench', 'long_session', 'memory', 'no_sound'):
        sys.modules.pop(name, None)


def test_only_a_clear_loss_is_called_one(tools):
    bench, _ = tools
    said = bench.verdict
    assert [said('a start (ms)', now, 400) for now in (300, 480, 520, 610)] == ['', '', 'slower', 'CLEARLY SLOWER']
    assert said('a page (ms)', 12, 4) == 'slower' and said('a page (ms)', 30, 4) == 'CLEARLY SLOWER'         # three times nearly nothing is not a loss yet
    assert said('a start (ms)', 610, 400, busy=1.5) == ''                                                  # the computer itself was that much slower
    assert said('in use (MB)', 130, 100, busy=3) == 'CLEARLY MORE'                                        # … which costs no memory
    speed = f'a mix ({bench.MORE_IS_BETTER})'
    assert [said(speed, now, 30) for now in (60, 29, 23, 15)] == ['', '', 'slower', 'CLEARLY SLOWER']


@pytest.mark.parametrize(('computer', 'now', 'code'), [(NOW['computer'], 1000, 1), (NOW['computer'], 420, 0), ('Another', 1000, 0)])
def test_the_saved_numbers_of_another_computer_are_no_measure(tools, capsys, computer, now, code):
    bench, _ = tools
    saved = {'about': {**NOW, 'computer': computer}, 'numbers': {'a start (ms)': 400, bench.YARDSTICK: 60}}
    assert bench.compare_saved({'a start (ms)': [now] * 3, 'something new (ms)': [1.0], bench.YARDSTICK: [60.0]}, NOW, saved) == code
    shown = capsys.readouterr().out
    assert ('CLEARLY SLOWER: a start' in shown) == bool(code) and ('from another computer' in shown) == (computer == 'Another')


def test_two_copies_are_compared_round_by_round(tools, capsys):
    bench, _ = tools
    busy = [100, 104, 200, 98, 101]                     # one round fell into a busy moment, for both
    assert bench.compare_copies({'x (ms)': [n * 1.01 for n in busy]}, {'x (ms)': busy}, Path('old')) == 0
    assert bench.compare_copies({'x (ms)': [n * 1.2 for n in busy]}, {'x (ms)': busy}, Path('old')) == 1
    assert 'WORSE by more than the rounds differ: x (ms)' in capsys.readouterr().out


def test_the_saved_numbers_can_be_read(tools):
    bench, _ = tools
    import json
    for path in PERF.glob('results-*.json'):
        saved = json.loads(path.read_text('utf-8'))
        assert set(NOW) <= set(saved['about']), path.name
        assert all(bench.unit(name) in bench.LIMITS and value > 0 for name, value in saved['numbers'].items()), path.name


def test_what_only_fills_up_at_first_does_not_grow(tools):
    _, long_session = tools
    def rows(*megabytes):
        return [{'after': n, 'MB': value, 'threads': 5} for n, value in enumerate(megabytes)]
    assert long_session.grows(rows(100, 180, 200, 204, 203, 205, 204, 206)) == []
    assert long_session.grows(rows(100, 180, 200, 220, 240, 260, 280, 300)) == ['MB']
    assert long_session.grows(rows(100, 180, 200, 200, 200, 200, 240, 240)) == []          # once more in the middle of it: something was kept, and then no more
