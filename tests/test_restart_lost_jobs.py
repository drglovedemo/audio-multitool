"""Which cancelled GitHub jobs are started again (.github/restart_lost_jobs.py)."""
import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / '.github' / 'restart_lost_jobs.py'
spec = importlib.util.spec_from_file_location('restart_lost_jobs', PATH)
lost = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lost)

RUN = {'run_attempt': 1, 'head_sha': 'abc'}


def job(conclusion='success', steps=13, runner='GitHub Actions 1', minutes=10):
    return {'name': 'Tests (macos-latest)', 'conclusion': conclusion, 'steps': [{}] * steps, 'runner_name': runner,
            'created_at': '2026-12-27T07:57:15Z', 'completed_at': f'2026-12-27T08:{minutes - 3:02d}:16Z'}


LOST = job('cancelled', 0, '', 15)


def test_a_job_that_never_got_a_machine_is_started_again():
    assert lost.decide(RUN, [LOST, job()], 'abc')[0]


@pytest.mark.parametrize('jobs', [
    [job()], [job('failure')], [LOST, job('failure')],
    [job('cancelled', 0, '', 4)],                       # by hand, or by a newer push, while it waited
    [job('cancelled', 5, 'GitHub Actions 1', 20)]])     # stopped while it ran
def test_anything_else_is_left_alone(jobs):
    assert not lost.decide(RUN, jobs, 'abc')[0]


@pytest.mark.parametrize(('run', 'head'), [({**RUN, 'run_attempt': 4}, 'abc'), (RUN, 'newer'), (RUN, None)])
def test_it_stops_after_three_restarts_and_when_the_branch_moved_on(run, head):
    assert not lost.decide(run, [LOST], head)[0]
