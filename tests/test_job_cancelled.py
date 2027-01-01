"""What a job says once it was cancelled."""
import threading

import pytest

from core import texts
from core.jobs import CANCELLED, JobManager

pytestmark = pytest.mark.gui


@pytest.mark.parametrize('said, shown', [(None, texts.CANCELLED), ('3 of 10 converted', '3 of 10 converted')])
def test_work_that_stops_by_itself_no_longer_says_that_it_is_being_cancelled(qtbot, said, shown):
    """Most batches end with what they have got; the row in Activity then said "Cancelled · Cancelling…" for good."""
    begun, go = threading.Event(), threading.Event()

    def work(job):
        begun.set()
        go.wait(5)
        if said:
            job.report(message=said)
        return 'what was done until then'
    manager = JobManager()
    job = manager.submit('Convert', 'Converter', work)
    assert begun.wait(5)                    # (cancelled before it begins, a job is another case)
    job.cancel()
    assert job.message == texts.JOB_CANCELLING
    with qtbot.waitSignal(job.told, timeout=5000):
        go.set()
    assert (job.state, job.message) == (CANCELLED, shown)
