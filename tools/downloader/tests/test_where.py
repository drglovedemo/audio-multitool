"""A song that is skipped because it was downloaded before says where it is (DOWNLOAD-19)."""
import pytest
from PySide6.QtCore import Qt

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui
from tools.downloader.publish import Earlier
from tools.downloader.tests.test_publish import LIVE_A, Site, sounds     # noqa: F401 (a fixture)

SET = 'https://site/set/one'


@pytest.fixture
def site(sounds, monkeypatch):      # noqa: F811
    pages = Site({LIVE_A: [('song-a1', 'Live', sounds[0])],
                  SET: [('song-a1', 'Live', sounds[0], LIVE_A), ('song-c3', 'New', sounds[2], 'https://site/watch/song-c3')]})
    monkeypatch.setattr(logic.proc, 'stream', pages)
    return pages


def test_a_song_downloaded_before_names_its_file(guard, site):
    first = logic.download(logic.Request(LIVE_A), guard)
    again = logic.download(logic.Request(LIVE_A), guard)
    item = again.items[0]
    assert item.status == texts.STATUS_SKIPPED_HISTORY and item.there == str(first.files[0]) and item.file == ''
    assert logic.finished_songs(again) == [] and not again.files        # skipped, not downloaded: Retry relies on it
    in_a_set = logic.download(logic.Request(SET), guard)
    assert [bool(i.there) for i in in_a_set.items] == [True, False]
    first.files[0].unlink()
    assert logic.download(logic.Request(LIVE_A), guard).items[0].there == ''        # gone: nothing is claimed


def test_a_song_whose_file_is_there_names_it_too(guard, site):
    first = logic.download(logic.Request(LIVE_A, use_history=False), guard)
    again = logic.download(logic.Request(LIVE_A, use_history=False), guard)
    assert again.items[0].status == texts.STATUS_SKIPPED_EXISTS and again.items[0].there == str(first.files[0])


def test_uncertain_songs_are_not_named(guard, tmp_path):
    def made(folder, name, source, kind='download'):
        temp = guard.folder(folder) / f'~{name}'
        temp.write_bytes(name.encode())
        return guard.finalize(temp, guard.folder(folder), name, source=source, kind=kind)
    made('Downloads', 'a.mp3', 'https://site/page')
    made('Downloads', 'b.mp3', 'https://site/page')
    only = made('Downloads', 'c.mp3', 'https://www.site/single/')
    video = made('Videos', 'v.mp4', 'https://youtu.be/video-id-1')
    made('Converted', 'd.mp3', 'https://site/converted', kind='convert')
    audio, videos = Earlier(guard, audio=True), Earlier(guard, audio=False)
    assert audio.find('x', 'https://site/page') == ''                   # two songs came from that page
    assert audio.find('x', 'https://site/single') == str(only)
    assert audio.find('video-id-1') == '' and videos.find('video-id-1') == str(video)       # a video is not the song
    assert audio.find('x', 'https://site/converted') == '' and audio.find('x') == ''


@pytest.mark.gui
def test_the_row_shows_it_and_plays_it(qtbot, isolated_settings, monkeypatch, tmp_path):
    there = tmp_path / 'Live.m4a'
    there.write_bytes(b'x')
    tab = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    item = logic.Item(id='a1', title='Live', status=texts.STATUS_SKIPPED_HISTORY, progress=100.0, there=str(there))

    def download(request, guard, on_update, **kw):
        on_update(item)
        return logic.Result(request.url, items=[item], skipped=1)
    monkeypatch.setattr(logic, 'download', download)
    tab.urls.setPlainText(LIVE_A)
    tab.start()
    qtbot.waitUntil(lambda: not tab.running, timeout=5000)
    assert tab.table.item(0, 5).text() == 'Live.m4a' and str(there) in tab.table.item(0, 1).toolTip()
    played, shown = [], []
    tab.ctx.bus.play.connect(lambda paths, now: played.extend(paths))
    monkeypatch.setattr(ui, 'show_file', lambda path, parent: shown.append(path))
    tab.table.cellWidget(0, ui.PLAY_COLUMN).click()
    tab._reveal_row(tab.table.model().index(0, 1))
    assert [str(path) for path in played] == [str(there)] and shown == [str(there)]
    assert tab.run_counts['saved'] == 0 and tab.table.item(0, 5).data(Qt.ItemDataRole.UserRole) == str(there)
