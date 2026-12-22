"""Cancel keeps count of what was saved, and Continue downloads the rest (v.8.10.0). yt-dlp is never run."""
import json
import threading
import time

import pytest

from core import safety
from core.bus import Bus
from core.errors import Cancelled
from core.jobs import JobManager
from core.proc import CancelToken
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, ui
from tools.downloader.publish import add_to_history
from tools.downloader.tests.test_again import fake_ytdlp

LIST = 'https://site/list'


@pytest.fixture
def tab(qtbot, isolated_settings):
    widget = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    return widget


def wait(qtbot, tab):
    qtbot.waitUntil(lambda: not tab.job.active and not tab.cancel_button.isVisibleTo(tab), timeout=10000)


# ---------- logic ----------

def test_a_cancelled_download_says_what_it_saved(guard, monkeypatch, fixture_dir):
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, ['One', 'Two', 'Three'], cancel_after=2))
    with pytest.raises(logic.Stopped) as stopped:
        logic.download(logic.Request(LIST), guard)
    result = stopped.value.result
    assert [p.name for p in result.files] == ['Artist - One.m4a', 'Artist - Two.m4a'] and result.cancelled


def test_the_parts_of_a_cancelled_playlist_are_added_up(guard, monkeypatch, fixture_dir, isolated_settings):
    isolated_settings.set('parallel_downloads', 2)
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, ['One', 'Two', 'Three', 'Four'], cancel_after=1))
    with pytest.raises(logic.Stopped) as stopped:           # each of the two parts stops after its first song
        logic.download(logic.Request('https://www.youtube.com/playlist?list=PL1'), guard)
    assert {p.name for p in stopped.value.result.files} == {'Artist - One.m4a', 'Artist - Two.m4a'}


def test_continue_leaves_the_saved_songs_out_and_still_skips_what_was_downloaded_before(guard, monkeypatch, fixture_dir):
    add_to_history(logic.archive_path('audio'), ['youtube Old'])
    songs = ['One', 'Two', 'Old', 'Three']
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, songs, cancel_after=1))
    first = logic.Request(LIST)
    with pytest.raises(logic.Stopped) as stopped:
        logic.download(first, guard)
    rest = logic.proceed(first, stopped.value.result)
    assert rest.use_history and not rest.new_copy and rest.done == ('youtube One',)
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, songs))
    result = logic.download(rest, guard)
    assert [p.name for p in result.files] == ['Artist - Two.m4a', 'Artist - Three.m4a']
    assert (result.already, result.skipped) == (1, 1)       # One: done in the earlier run; Old: downloaded long ago


def test_a_cancelled_album_says_which_tracks_are_missing(guard, monkeypatch):
    token = CancelToken()

    def first_only(request, guard, **kw):
        if request.url.endswith('/1'):
            path = guard.folder(*request.folder) / '01 - one.m4a'
            path.write_bytes(b'song')
            item = logic.Item(id='1', title='one', status='Done', file=str(path))
            kw['on_update'](item)
            token.cancel()
            return logic.Result(request.url, items=[item], files=[path])
        raise Cancelled()
    monkeypatch.setattr(logic, 'download', first_only)
    monkeypatch.setattr(logic, 'tag_album_file', lambda *a, **kw: None)
    monkeypatch.setattr(logic.parallel, 'download_workers', lambda: 1)
    album = logic.Album('Mix', [logic.AlbumTrack(f'https://x/{n}', str(n)) for n in (1, 2, 3)])
    with pytest.raises(logic.Stopped) as stopped:
        logic.download_album(album, guard, cancel=token)
    result = stopped.value.result
    assert result.missing == [2, 3] and [p.name for p in result.files] == ['01 - one.m4a']
    assert logic.proceed(album, result).only == (2, 3)


# ---------- the page ----------

def cancellable(tmp_path, started, asked):
    """A fake download: the first song is saved at once, the second one needs a run that nobody cancels."""
    def download(request, guard, on_update, log, cancel):
        asked.append(request)
        result = logic.Result(request.url)
        for name in ('one', 'two'):
            if f'site {name}' in request.done:
                result.already += 1
                continue
            item = logic.Item(id=name, title=name, archive_id=f'site {name}', status='Downloading', progress=30.0)
            result.items.append(item)
            on_update(item)
            if name == 'two' and not request.done:
                started.set()
                while not cancel.cancelled:
                    time.sleep(0.01)
                raise logic.Stopped(result)
            path = tmp_path / f'{name}.m4a'
            path.write_bytes(b'song')
            item.file, item.status, item.progress = str(path), 'Done', 100.0
            result.files.append(path)
            on_update(item)
        return result
    return download


@pytest.mark.gui
def test_cancel_counts_the_saved_songs_and_continue_gets_the_rest(qtbot, tab, monkeypatch, tmp_path, isolated_settings):
    isolated_settings.set('parallel_downloads', 1)
    started, asked = threading.Event(), []
    monkeypatch.setattr(logic, 'download', cancellable(tmp_path, started, asked))
    tab.urls.setPlainText(f'{LIST}\nhttps://site/waiting')
    tab.start()
    qtbot.waitUntil(started.is_set, timeout=10000)
    assert tab.continue_button.isHidden()
    tab.cancel()
    wait(qtbot, tab)
    assert tab.summary.text() == '1 downloaded, 2 links not finished (cancelled).'
    assert tab.summary.property('role') == 'dim'                    # something was saved: not an error
    assert tab.table.item(tab.url_rows[0], 1).text() == '1 downloaded, then cancelled'
    assert tab.table.item(tab.url_rows[1], 1).text() == 'Cancelled'
    assert tab.send_button.isEnabled() and tab.result_paths()[0] == [tmp_path / 'one.m4a']
    assert tab.continue_button.text() == 'Continue cancelled (2)' and not tab.continue_button.isHidden()
    assert tab.retry_button.isHidden() and tab.force_button.isHidden()
    asked.clear()
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: asked.append(request) or logic.Result(request.url))
    tab.continue_cancelled()
    wait(qtbot, tab)
    assert [(r.url, r.done, r.use_history) for r in asked] == [(LIST, ('site one',), True), ('https://site/waiting', (), True)]
    assert tab.continue_button.isHidden() and not tab.unfinished_links


@pytest.mark.gui
def test_a_cancelled_album_that_was_complete_is_not_offered_again(tab):
    tab.batch_urls, tab.batch_kinds, tab.requests = ['Mix'], ['album'], {0: logic.Album('Mix', [])}
    tab.url_rows[0] = tab._add_row('Mix', 'Working…', bold=True)
    tab.run_links = range(1)
    tab._on_url_done(0, logic.Result('Mix', kind='album', cancelled=True))
    assert tab.run_done == {0}
    tab._on_url_done(0, logic.Result('Mix', kind='album', cancelled=True, missing=[2]))
    assert tab.table.item(0, 1).text() == 'Cancelled'


def test_cancelled_artwork_says_what_it_saved(guard, monkeypatch):
    from tools.downloader.tests.test_downloader import JPEG, sc_entry
    token = CancelToken()

    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        on_stdout(sc_entry(1, 'one'))
        while not list(guard.folder(safety.ARTWORK).rglob('*.jpg')):        # finished pictures are saved as tracks come in
            time.sleep(0.02)
            on_stdout(json.dumps({'id': 'x', 'title': 'no picture'}))
        token.cancel()
        raise Cancelled()
    monkeypatch.setattr(logic.proc, 'stream', stream)
    with pytest.raises(logic.Stopped) as stopped:
        logic.artwork('https://soundcloud.com/a/sets/b', guard, cancel=token, fetcher=lambda url, cancel=None: JPEG)
    assert len(stopped.value.result.files) == 1
