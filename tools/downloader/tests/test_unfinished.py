"""Links that were not finished are remembered, and offered (never started) at the next start (DOWNLOAD-6)."""
import json
import threading
import time
from pathlib import Path

import pytest

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui, unfinished

SET, SONG = 'https://site/set', 'https://site/song'


def file() -> Path:
    return logic.config_dir() / unfinished.NAME


def kept() -> list[dict]:
    for _ in range(20):
        try:
            return json.loads(file().read_text('utf-8'))
        except FileNotFoundError:
            return []
        except PermissionError:         # Windows, just as the page replaces or removes it
            time.sleep(0.01)
    raise AssertionError('the file stays locked')


def wait_until_written(qtbot, tab):
    """The file is written a moment later, on a thread of its own: slow on a busy computer."""
    qtbot.waitUntil(lambda: not tab._keep_timer.isActive() and not any(
        thread.name == 'save-settings unfinished downloads' for thread in threading.enumerate()), timeout=5000)


# ---------- the file ----------

def test_requests_come_back_as_they_were():
    single = logic.Request(SONG, 'video', 'mp3', logic.PLAYLIST_ALL, use_history=False, new_copy=True,
                           done=('youtube a', 'youtube b'), tidy=True)
    album = logic.Album('Mix', [logic.AlbumTrack(SONG, 'Kerala', 'Bonobo', 240.0)], 'mp3', cover=b'\x89PNG', tidy=True, only=(3,))
    entries = json.loads(json.dumps([unfinished.entry_of(single), unfinished.entry_of(album)]))
    first, second = map(unfinished.request_of, entries)
    assert first == single and second.cover is None and entries[1]['cover'] is True
    assert (second.name, second.tracks, second.audio_rule, second.tidy, second.only) == ('Mix', album.tracks, 'mp3', True, (3,))


@pytest.mark.parametrize('text', ['', '{', '{}', '[1, null, {"url": 5}, {"url": "file:///c:/x"}, {"tracks": []}]',
                                  '[{"url": "https://a/b", "mode": "x"}, {"url": "https://a/b", "audio_rule": "gone"}]'])
def test_a_damaged_file_offers_nothing(text):
    file().parent.mkdir(parents=True, exist_ok=True)
    file().write_text(text, 'utf-8')
    assert unfinished.UnfinishedFile(file().parent).read() == []


# ---------- the page ----------

@pytest.fixture
def make_tab(qtbot, isolated_settings, monkeypatch):
    """Pages whose downloads save one song and then wait for ``let_go``."""
    def download(request, guard, on_update, log, cancel):
        make.asked.append(request)
        item = logic.Item(id='1', title='One', archive_id='site 1', status='Done', progress=100.0, file=__file__,
                          playlist_index=1, n_entries=2)
        on_update(item)
        while not make.let_go.wait(0.02):
            if cancel.cancelled:
                raise logic.Stopped(logic.Result(request.url, items=[item], files=[Path(__file__)]))
        return logic.Result(request.url, items=[item], files=[Path(__file__)])
    monkeypatch.setattr(logic, 'download', download)
    monkeypatch.setattr(ui, 'KEEP_LINKS_MS', 20)

    def make():
        page = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
        qtbot.addWidget(page)
        page.show()
        return page
    make.asked, make.let_go = [], threading.Event()
    yield make
    make.let_go.set()


@pytest.mark.gui
def test_after_a_crash_the_links_are_offered_and_continue_without_the_saved_songs(in_language, qtbot, make_tab, isolated_settings):
    isolated_settings.set('parallel_downloads', 1)
    tab = make_tab()
    assert tab.left_over.isHidden()
    tab.urls.setPlainText(f'{SET} {SONG}')
    tab.start()
    qtbot.waitUntil(lambda: [e['done'] for e in kept()] == [['site 1'], []], timeout=5000)      # while it runs
    crashed = file().read_bytes()
    make_tab.let_go.set()
    qtbot.waitUntil(lambda: not tab.running and not file().exists(), timeout=5000)              # finished: nothing left
    file().write_bytes(crashed)
    make_tab.asked.clear()
    again = make_tab()                                                      # the next start
    assert not again.left_over.isHidden() and again.left_over.text.text() == texts.LEFT_OVER.format(count=2)
    assert SET in again.left_over.text.toolTip()
    qtbot.wait(60)
    assert make_tab.asked == [] and again.table.rowCount() == 0             # never by itself
    again.left_over.do_button.click()
    qtbot.waitUntil(lambda: not again.running and not file().exists(), timeout=5000)
    assert [(r.url, r.done) for r in make_tab.asked] == [(SET, ('site 1',)), (SONG, ())] and again.left_over.isHidden()


@pytest.mark.gui
def test_closing_keeps_the_links_and_other_downloads_do_not_lose_the_offer(qtbot, make_tab):
    tab = make_tab()
    tab.urls.setPlainText(SET)
    tab.start()
    qtbot.waitUntil(lambda: bool(tab.saved_ids), timeout=5000)
    tab.shutdown()
    assert [(e['url'], e['done']) for e in kept()] == [(SET, ['site 1'])]
    tab.cancel()
    again = make_tab()
    again.urls.setPlainText(SONG)                                           # something else first: the offer stays
    again.start()
    qtbot.waitUntil(lambda: {e['url'] for e in kept()} == {SET, SONG}, timeout=5000)
    make_tab.let_go.set()
    qtbot.waitUntil(lambda: [e['url'] for e in kept()] == [SET], timeout=5000)
    assert not again.left_over.isHidden()


@pytest.mark.gui
def test_the_offer_can_be_forgotten(qtbot, make_tab, monkeypatch):
    unfinished.UnfinishedFile(file().parent).write([unfinished.entry_of(logic.Request(SET))])
    tab = make_tab()
    answers = [False, True]
    monkeypatch.setattr(ui, 'confirm', lambda *a, **kw: answers.pop(0))
    tab.left_over.drop_button.click()
    assert not tab.left_over.isHidden() and len(kept()) == 1
    tab.left_over.drop_button.click()
    assert tab.left_over.isHidden()
    qtbot.waitUntil(lambda: not file().exists(), timeout=5000)


@pytest.mark.gui
def test_cancelled_links_are_kept_until_the_list_is_cleared(qtbot, make_tab):
    tab = make_tab()
    tab.urls.setPlainText(SET)
    tab.start()
    qtbot.waitUntil(lambda: bool(tab.saved_ids), timeout=5000)
    tab.cancel()
    qtbot.waitUntil(lambda: not tab.running, timeout=5000)
    wait_until_written(qtbot, tab)
    assert [(e['url'], e['done']) for e in kept()] == [(SET, ['site 1'])]
    tab.clear_list()
    qtbot.waitUntil(lambda: not file().exists(), timeout=5000)


@pytest.mark.gui
def test_an_album_without_its_cover_says_so(qtbot, make_tab, monkeypatch):
    asked = []
    monkeypatch.setattr(logic, 'download_album', lambda album, guard, **kw: asked.append(album) or logic.Result(album.name, kind='album'))
    album = logic.Album('Mix', [logic.AlbumTrack(SONG, 'one')], cover=b'x')
    unfinished.UnfinishedFile(file().parent).write([unfinished.entry_of(album)])
    tab = make_tab()
    tab.left_over.do_button.click()
    assert texts.LEFT_OVER_COVER in tab.summary.text() and tab.table.item(0, 0).text() == 'Mix'
    qtbot.waitUntil(lambda: not tab.running, timeout=5000)
    assert asked[0].name == 'Mix' and asked[0].tracks == album.tracks


def test_a_file_that_is_in_use_for_a_moment_is_tried_again(monkeypatch):
    keeper, tries = unfinished.UnfinishedFile(file().parent), []
    real = unfinished.os.replace

    def replace(*args):
        tries.append(1)
        if len(tries) < 3:
            raise PermissionError(13, 'in use')
        real(*args)
    monkeypatch.setattr(unfinished.os, 'replace', replace)
    keeper.write([unfinished.entry_of(logic.Request(SET))])
    assert [entry['url'] for entry in kept()] == [SET] and len(tries) == 3


@pytest.fixture
def in_use(monkeypatch):
    """A virus scanner has the file open while ``in_use.now``: it can be neither read nor replaced nor removed."""
    real = {name: getattr(Path, name) for name in ('read_text', 'unlink')}
    replace = unfinished.os.replace

    def blocked(name):
        def call(path, *args, **kw):
            if state.now and path.name == unfinished.NAME:
                raise PermissionError(13, 'in use')
            return real[name](path, *args, **kw)
        return call

    def put(source, target):
        if state.now and Path(target).name == unfinished.NAME:
            raise PermissionError(13, 'in use')
        replace(source, target)

    class state:
        now = True
    for name in real:
        monkeypatch.setattr(Path, name, blocked(name))
    monkeypatch.setattr(unfinished.os, 'replace', put)
    return state


@pytest.mark.gui
def test_a_file_in_use_at_the_start_is_offered_a_moment_later(qtbot, make_tab, in_use):
    in_use.now = False
    unfinished.UnfinishedFile(file().parent).write([unfinished.entry_of(logic.Request(SET))])
    in_use.now = True
    tab = make_tab()
    assert tab.left_over.isHidden() and tab._left_over is None
    in_use.now = False
    qtbot.waitUntil(lambda: not tab.left_over.isHidden(), timeout=5000)
    tab.shutdown()
    assert [entry['url'] for entry in kept()] == [SET]


@pytest.mark.gui
def test_a_file_in_use_until_the_app_closes_is_not_removed_or_written_over(qtbot, make_tab, in_use):
    in_use.now = False
    unfinished.UnfinishedFile(file().parent).write([unfinished.entry_of(logic.Request(SET))])
    in_use.now = True
    tab = make_tab()
    tab.urls.setPlainText(SONG)
    tab.start()
    qtbot.waitUntil(lambda: bool(tab.saved_ids), timeout=5000)
    qtbot.wait(60)
    busy = make_tab()
    busy.shutdown()                                                 # still in use: left as it is
    in_use.now = False
    assert [entry['url'] for entry in kept()] == [SET]
    tab.shutdown()                                                  # free again: the old links and the new one
    assert [entry['url'] for entry in kept()] == [SET, SONG]
