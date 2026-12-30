"""A question before a link that would download very many songs, and a playlist file beside a playlist (DOWNLOAD-19)."""
import json
import threading

import pytest
from PySide6.QtWidgets import QMessageBox

from core import playlist
from core.bus import Bus
from core.errors import MultitoolError
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import large, logic, publish, texts, ui
from tools.downloader.unfinished import entry_of, request_of

YT = 'https://www.youtube.com/'
BIG, SMALL, SONG = YT + 'playlist?list=PLbig', 'https://soundcloud.com/a/sets/b', 'https://soundcloud.com/a/b'


@pytest.mark.parametrize('url, choice, many', [
    (BIG, None, True), (YT + '@name', None, True), (YT + 'channel/UC1/videos', None, True),
    (YT + 'watch?v=a&list=PL1', 'playlist', True), (YT + 'watch?v=a&list=PL1', 'video', False),
    (YT + 'watch?v=a', None, False), ('https://youtu.be/a', None, False), (YT + 'shorts/a', None, False),
    (SMALL, None, True), ('https://soundcloud.com/a', None, True), ('https://m.soundcloud.com/a/likes', None, True),
    (SONG, None, False), ('https://soundcloud.com/a/b/s-secret', None, False), ('https://a.bandcamp.com/album/b', None, False)])
def test_only_links_that_can_hold_many_are_counted(url, choice, many):
    assert large.may_be(logic.Request(url, playlist=choice)) is many


def listing(monkeypatch, pages):
    asked = []

    def stream(args, on_stdout=None, **kw):
        urls = args[args.index('--') + 1:]
        asked.append(urls)
        for url in urls:
            for entry in pages.get(url, []):
                on_stdout(json.dumps(entry))
        return 0
    monkeypatch.setattr(large.proc, 'stream', stream)
    return asked


def tracks(site, *numbers):
    return [{'id': str(n), 'ie_key': site, 'url': f'https://x/{n}'} for n in numbers]


def test_a_profile_is_counted_with_its_sets_and_each_song_once(isolated_settings, monkeypatch):
    profile, album = 'https://soundcloud.com/a', 'https://soundcloud.com/a/sets/one'
    asked = listing(monkeypatch, {profile: [*tracks('Soundcloud', 1, 2), {'_type': 'url', 'id': '9', 'url': album}],
                                  album: tracks('Soundcloud', 2, 3, 4)})
    assert large.count(logic.Request(profile)) == 4 and asked == [[profile], [album]]


def test_a_short_link_to_one_song_is_read_once(isolated_settings, monkeypatch):
    short = 'https://on.soundcloud.com/abc'
    asked = listing(monkeypatch, {short: [{'_type': 'video', 'id': '1', 'url': 'https://media/1.mp3'}]})
    assert large.count(logic.Request(short)) == 0 and asked == [[short]]


def test_songs_in_the_history_do_not_count(isolated_settings, monkeypatch):
    listing(monkeypatch, {BIG: tracks('Youtube', *range(250))})
    archive = logic.archive_path('audio')
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(''.join(f'youtube {n}\n' for n in range(100)).encode())
    assert large.count(logic.Request(BIG)) == 150
    assert large.count(logic.Request(BIG, use_history=False)) == 250


def test_counting_stops_when_it_is_clearly_many(isolated_settings, monkeypatch):
    seen = []
    listing(monkeypatch, {BIG: (seen.append(n) or tracks('Youtube', n)[0] for n in range(100_000))})
    assert large.count(logic.Request(BIG)) == large.COUNT_TO + 1 == len(seen)


def test_a_link_that_cannot_be_counted_downloads_without_a_question(isolated_settings, monkeypatch):
    def broken(*args, **kw):
        raise MultitoolError('no net')
    monkeypatch.setattr(large.proc, 'stream', broken)
    lines = []
    assert large.count_all([logic.Request(BIG)], lines.append) == [0]
    assert lines == [texts.COUNT_FAILED.format(url=BIG, reason='no net')]


# ---------- the page ----------

@pytest.fixture
def page(qtbot, isolated_settings, monkeypatch, in_language):
    tab = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    tab.asked, tab.answer, tab.got, tab.sizes = [], '', [], {BIG: 987}

    def answer(box):
        tab.asked.append((box.text(), [b.text() for b in box.buttons()]))
        box._clicked = next((b for b in box.buttons() if b.text() == tab.answer), None)
    monkeypatch.setattr(QMessageBox, 'exec', answer)
    monkeypatch.setattr(QMessageBox, 'clickedButton', lambda box: box._clicked)
    monkeypatch.setattr(large, 'count', lambda request, log=None, cancel=None, guard=None: tab.sizes.get(request.url, 5))
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: tab.got.append(request)
                        or logic.Result(request.url, playlist_note='Noted.' if request.playlist_file else ''))

    def go(*links):
        tab.urls.setPlainText('\n'.join(links))
        tab.start()
        qtbot.waitUntil(lambda: not tab._counting and not tab._busy, timeout=10000)
        return sorted(request.url for request in tab.got)
    tab.go = go
    return tab


@pytest.mark.gui
def test_a_small_playlist_and_a_song_start_without_a_question(page):
    assert page.go(SMALL, SONG) == sorted([SMALL, SONG]) and not page.asked
    page.sizes[SMALL] = large.MOST                                          # "more than" 200
    page.got.clear()
    assert page.go(SMALL) == [SMALL] and not page.asked


@pytest.mark.gui
def test_many_songs_are_asked_about_once_for_all_links(page):
    other = YT + '@name'
    page.sizes[other], page.answer = 300, texts.LARGE_ALL
    assert page.go(BIG, other, SONG) == sorted([BIG, other, SONG])
    [(text, buttons)] = page.asked
    assert '987 ' in text and '300 ' in text and SONG not in text and texts.LARGE_OTHERS in buttons
    page.sizes[BIG] = large.COUNT_TO + 1                                    # not counted to the end
    page.go(BIG)
    assert texts.LARGE_LINE_OVER.format(files='1,000', url=BIG) in page.asked[-1][0]


@pytest.mark.gui
def test_only_the_other_links_or_none(page):
    page.answer = texts.LARGE_OTHERS
    assert page.go(BIG, SONG) == [SONG] and page.urls.toPlainText() == ''
    page.got.clear()
    page.answer = ''                                                        # Cancel, Esc
    assert page.go(BIG) == [] and page.urls.toPlainText() == BIG
    assert page.summary.text() == texts.COUNT_CANCELLED and page.cancel_button.isHidden()
    assert texts.LARGE_OTHERS not in page.asked[-1][1]                      # there are no others


@pytest.mark.gui
def test_cancel_while_counting(page, qtbot, monkeypatch):
    started = threading.Event()

    def slow(request, log=None, cancel=None, guard=None):
        started.set()
        while True:
            cancel.check()
    monkeypatch.setattr(large, 'count', slow)
    page.urls.setPlainText(BIG)
    page.start()
    assert started.wait(5) and not page.cancel_button.isHidden() and page.summary.text() == texts.COUNTING
    assert [entry['url'] for entry in page._entries()] == [BIG]             # the app closes now: offered at the next start
    page.urls.setPlainText(BIG)
    page.start()                                                            # the same link again: not counted twice
    assert len(page._counting) == 1 and page.summary.text() == texts.ALREADY_UNDER_WAY.format(count=1)
    page.cancel()
    qtbot.waitUntil(lambda: not page._counting, timeout=10000)
    assert page.urls.toPlainText() == BIG and not page.got and not page.asked


# ---------- the playlist file ----------

def songs(folder, *names):
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(b'x')
    return [str(folder / name) for name in names]


def test_a_playlist_file_holds_the_songs_in_order_also_older_ones(guard, tmp_path):
    one, two = songs(tmp_path / 'music', 'One.m4a', 'Two.m4a')
    items = [logic.Item(there=one, playlist_index=1), logic.Item(playlist_index=2, status=texts.STATUS_FAILED),
             logic.Item(file=two, playlist_index=3, info={'playlist_title': 'Summer: 26'})]
    note = publish.save_playlist(items, guard)
    [saved] = (guard.root / 'Playlists').glob('*.m3u8')
    assert saved.stem.startswith('Summer') and note == texts.PLAYLIST_FILE_SAVED.format(name=saved.name, folder='Playlists')
    assert [str(path) for path in playlist.read(saved).files] == [one, two]
    publish.save_playlist(items, guard)
    assert len(list((guard.root / 'Playlists').glob('*.m3u8'))) == 2        # never over the first


def test_one_song_makes_no_playlist_file(guard, tmp_path):
    [one] = songs(tmp_path / 'music', 'One.m4a')
    assert publish.save_playlist([logic.Item(file=one)], guard) == ''
    assert not list(guard.root.rglob('*.m3u8'))


def test_a_playlist_file_that_cannot_be_saved_loses_no_songs(guard, tmp_path, monkeypatch):
    def full(*args):
        raise MultitoolError('disk full')
    monkeypatch.setattr(publish.playlist, 'save', full)
    [one] = songs(tmp_path / 'music', 'One.m4a')
    assert publish.save_playlist([logic.Item(file=one, playlist_index=1)], guard) == \
        texts.PLAYLIST_FILE_FAILED.format(reason='disk full')


@pytest.mark.parametrize('wanted', [True, False])
def test_the_download_saves_it_only_when_asked(guard, isolated_settings, tmp_path, monkeypatch, wanted):
    [one] = songs(tmp_path / 'music', 'One.m4a')
    monkeypatch.setattr(logic, '_split_plan', lambda *args: [])
    monkeypatch.setattr(logic, '_download_part', lambda request, *args: logic.Result(
        request.url, [logic.Item(file=one, playlist_index=1, info={'playlist_title': 'Mix'})], [one]))
    result = logic.download(logic.Request(BIG, playlist_file=wanted), guard)
    assert bool(result.playlist_note) is wanted and (guard.root / 'Playlists' / 'Mix.m3u8').is_file() is wanted


def test_an_unfinished_link_remembers_the_playlist_file():
    assert request_of(json.loads(json.dumps(entry_of(logic.Request(BIG, playlist_file=True))))).playlist_file


@pytest.mark.gui
def test_the_tick_is_off_and_remembered(page):
    assert not page.playlist_file.isChecked()
    page.go(SMALL)
    page.playlist_file.setChecked(True)
    assert logic.options()['playlist_file']
    page.go(SMALL)
    assert [request.playlist_file for request in page.got] == [False, True] and page.summary.text().endswith('Noted.')
