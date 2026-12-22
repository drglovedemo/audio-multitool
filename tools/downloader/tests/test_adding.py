"""Links can be added while others download (DOWNLOAD-6, PRODUCT-1). yt-dlp is never run."""
import threading
from pathlib import Path

import pytest

from core.bus import Bus
from core.jobs import JobManager
from core.proc import CancelToken
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui
from tools.downloader.run import Run

A, B, C = 'https://site/a', 'https://site/b', 'https://site/c'


# ---------- the growing list (no window) ----------

def test_links_added_while_it_runs_are_done_by_the_same_run():
    run, done, first = Run(lambda: 2), [], threading.Event()

    def download(link):
        if link == 1:
            first.set()
            assert more.wait(5)
        done.append(link)
    more = threading.Event()
    run.add([1])
    worker = threading.Thread(target=run.work, args=(download, CancelToken()))
    worker.start()
    assert first.wait(5) and run.add([2, 3])
    more.set()
    worker.join(5)
    assert sorted(done) == [1, 2, 3] and not worker.is_alive()
    assert run.add([4]) is False                                    # too late: it needs a run of its own


def test_at_most_so_many_at_a_time_and_a_change_counts_at_once():
    allowed, running, most = [1], [], []
    lock = threading.Lock()

    def download(link):
        with lock:
            running.append(link)
            most.append((link, len(running)))
        if link == 3:
            allowed[0] = 3
        threading.Event().wait(0.03)
        with lock:
            running.remove(link)
    run = Run(lambda: allowed[0])
    run.add(range(10))
    run.work(download, CancelToken())
    assert all(count == 1 for link, count in most if link <= 3) and max(count for _, count in most) == 3


def test_a_bug_in_one_link_ends_the_run_with_that_error():
    run = Run(lambda: 1)
    run.add([1, 2])
    with pytest.raises(ZeroDivisionError):
        run.work(lambda link: 1 / 0, CancelToken())


def test_progress_counts_the_added_links():
    run = Run()
    run.add([1])
    assert run.progress(1, 50) == 50
    run.add([2])
    assert run.progress(1, 100) == 50


# ---------- the page ----------

@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    """A page whose downloads wait until ``tab.let_go`` is set; ``tab.asked`` are the requests that started."""
    isolated_settings.set('parallel_downloads', 1)
    page = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    page.asked, page.let_go, page.trouble = [], threading.Event(), {}

    def download(request, guard, on_update, log, cancel):
        page.asked.append(request)
        while not page.let_go.wait(0.02):
            cancel.check()
        if request.url in page.trouble:
            raise page.trouble[request.url]
        return logic.Result(request.url, files=[Path(__file__)])
    monkeypatch.setattr(logic, 'download', download)
    yield page
    page.let_go.set()


def add(tab, *links):
    tab.urls.setPlainText('\n'.join(links))
    tab.start_button.click()


def finish(qtbot, tab):
    tab.let_go.set()
    qtbot.waitUntil(lambda: not tab.running, timeout=10000)


@pytest.mark.gui
def test_the_same_button_adds_links_while_downloading(in_language, qtbot, tab):
    add(tab, A)
    assert tab.start_button.text() == texts.ADD_TO_DOWNLOADS and not tab.start_button.isEnabled()   # nothing to add yet
    tab.urls.setPlainText('no link')
    assert not tab.start_button.isEnabled()
    qtbot.waitUntil(lambda: len(tab.asked) == 1, timeout=5000)
    add(tab, B, C)
    assert tab.urls.toPlainText() == '' and tab.summary.text() == texts.MSG_ADDED.format(count=2)
    assert [tab.table.item(row, 1).text() for row in (1, 2)] == [texts.STATUS_WAITING] * 2
    assert tab.job.title == texts.JOB_DOWNLOAD.format(count=3) and len(tab.ctx.jobs.jobs) == 1
    tab.mode_switch.buttons['video'].click()                        # what was added stays audio
    finish(qtbot, tab)
    assert [(r.url, r.mode) for r in tab.asked] == [(A, 'audio'), (B, 'audio'), (C, 'audio')]
    assert tab.summary.text() == texts.SUMMARY_DOWNLOADED.format(count=3) + '.'         # all of them, added up
    assert tab.start_button.text() == texts.DOWNLOAD and tab.start_button.isEnabled()


@pytest.mark.gui
def test_a_link_that_is_under_way_is_added_once(qtbot, tab):
    add(tab, 'https://youtu.be/abc')
    add(tab, 'https://www.youtube.com/watch?v=abc')
    assert tab.table.rowCount() == 1 and tab.summary.text() == texts.ALREADY_UNDER_WAY.format(count=1)
    tab.mode_switch.buttons['video'].click()
    add(tab, 'https://www.youtube.com/watch?v=abc')                 # as a video: something else
    assert tab.table.rowCount() == 2
    finish(qtbot, tab)
    tab.mode_switch.buttons['audio'].click()
    add(tab, 'https://youtu.be/abc')                                # finished: it may be asked for again
    assert tab.table.rowCount() == 3
    finish(qtbot, tab)


@pytest.mark.gui
def test_cancel_stops_the_added_links_too(qtbot, tab):
    add(tab, A)
    qtbot.waitUntil(lambda: len(tab.asked) == 1, timeout=5000)
    add(tab, B, C)
    tab.cancel()
    qtbot.waitUntil(lambda: not tab.running, timeout=10000)
    assert len(tab.asked) == 1 and tab.unfinished_links == {0, 1, 2}
    assert [tab.table.item(row, 1).text() for row in range(3)] == [texts.STATUS_CANCELLED] * 3
    assert tab.summary.text() == 'Nothing downloaded: 3 links not finished (cancelled).'


@pytest.mark.gui
def test_a_link_that_fails_does_not_hold_up_the_next(qtbot, tab):
    tab.trouble = {A: OSError(9999, 'strange'), B: ValueError('a bug')}
    add(tab, A)
    add(tab, B)
    add(tab, C)
    finish(qtbot, tab)
    assert tab.summary.text().startswith('1 downloaded, 2 failed.')
    assert 'strange' in tab.table.item(0, 1).text() and 'a bug' in tab.table.item(1, 1).text()
    assert any('ValueError' in line for line in tab.job.lines())


@pytest.mark.gui
def test_links_added_just_as_the_run_ends_still_download(qtbot, tab, monkeypatch):
    monkeypatch.setattr(Run, 'add', lambda run, links, real=Run.add: real(run, links) if not run._parts else False)
    add(tab, A)
    add(tab, B)                                                     # the run says: too late
    assert tab.table.item(1, 1).text() == texts.STATUS_WAITING
    finish(qtbot, tab)
    assert [r.url for r in tab.asked] == [A, B] and tab.summary.text() == '2 downloaded.'
