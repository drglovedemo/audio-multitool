"""Download page: Play buttons on finished songs (no real downloads, no sound)."""
from pathlib import Path

import pytest

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(qtbot, isolated_settings):
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    widget = ui.DownloaderTab(ctx)
    qtbot.addWidget(widget)
    widget.got = []
    ctx.bus.play.connect(lambda paths, now: widget.got.append((paths, now)))
    return widget


def playlist(tab, files):
    """A playlist row (link 0) with one song row per file; an empty name means "not downloaded yet"."""
    tab.batch_urls, tab.batch_kinds = ['https://example.com/list'], ['download']
    tab.url_rows[0] = tab._add_row('https://example.com/list', 'Working…', bold=True)
    for number, file in enumerate(files):
        tab._on_item(0, number, logic.Item(id=str(number), title=f'Song {number}', status='Done',
                                           progress=100, file=str(file) if file else ''))


def test_play_button_appears_only_once_the_file_exists(tab, tmp_path):
    song = tmp_path / 'one.mp3'
    song.write_bytes(b'x')
    playlist(tab, [song, None])
    song_row, waiting_row = tab.url_rows[0] + 1, tab.url_rows[0] + 2
    assert tab.table.cellWidget(song_row, ui.PLAY_COLUMN) is not None
    assert tab.table.cellWidget(waiting_row, ui.PLAY_COLUMN) is None
    assert tab.table.cellWidget(tab.url_rows[0], ui.PLAY_COLUMN) is not None     # the playlist's own row too
    tab.table.cellWidget(song_row, ui.PLAY_COLUMN).click()
    assert tab.got == [([str(song)], True)]


def test_playlist_row_plays_all_its_songs_and_add_to_queue(tab, tmp_path):
    files = []
    for name in ('a.mp3', 'b.mp3'):
        (tmp_path / name).write_bytes(b'x')
        files.append(tmp_path / name)
    playlist(tab, files)
    tab.play_row(tab.url_rows[0], now=False)
    assert tab.got == [([str(f) for f in files], False)]
    assert 'Added 2 songs' in tab.summary.text()


def test_album_row_plays_its_folder(tab, tmp_path):
    folder = tmp_path / 'Albums' / 'Best of'
    folder.mkdir(parents=True)
    (folder / '01 - One.mp3').write_bytes(b'x')
    tab.batch_urls, tab.batch_kinds = ['https://example.com/set'], ['album']
    tab.url_rows[0] = tab._add_row('https://example.com/set', 'Working…', bold=True)
    tab._on_url_done(0, logic.Result('https://example.com/set', files=[folder / '01 - One.mp3'], kind='album'))
    assert tab.table.cellWidget(tab.url_rows[0], ui.PLAY_COLUMN) is not None
    tab.play_row(tab.url_rows[0])
    assert tab.got == [([str(folder)], True)]


def test_a_deleted_song_gives_a_plain_message(tab, tmp_path):
    song = tmp_path / 'one.mp3'
    song.write_bytes(b'x')
    playlist(tab, [song])
    song.unlink()
    tab.table.cellWidget(tab.url_rows[0], ui.PLAY_COLUMN).click()        # (a link with one song shows it in its own row)
    assert tab.got == [] and 'not on disk' in tab.summary.text()


def test_artwork_rows_have_no_play_button(tab, tmp_path):
    cover = tmp_path / 'cover.jpg'
    cover.write_bytes(b'x')
    tab.batch_urls, tab.batch_kinds = ['https://example.com/a'], ['artwork']
    tab.url_rows[0] = tab._add_row('https://example.com/a', 'Working…', bold=True)
    tab._on_url_done(0, logic.Result('https://example.com/a', files=[cover], kind='artwork'))
    assert tab.table.cellWidget(tab.url_rows[0], ui.PLAY_COLUMN) is None


def test_artwork_image_rows_have_no_play_button(tab, tmp_path):
    """The saved images listed under an artwork link (not just the link's own row) must not offer Play."""
    cover = tmp_path / 'cover.jpg'
    cover.write_bytes(b'x')
    tab.batch_urls, tab.batch_kinds = ['https://example.com/a'], ['artwork']
    tab.url_rows[0] = tab._add_row('https://example.com/a', 'Working…', bold=True)
    tab._on_item(0, 'x', logic.Item(id='x', title='Cover', status='Done', progress=100, file=str(cover)))
    image_row = tab.url_rows[0] + 1
    assert tab.table.cellWidget(image_row, ui.PLAY_COLUMN) is None
    assert tab._playable(image_row) == []


def test_a_finished_song_does_not_look_for_the_earlier_ones_on_disk(tab, tmp_path, monkeypatch):
    """DOWNLOAD-10: every finished song checked all the songs before it, so long playlists stuttered."""
    files = [tmp_path / f'{n}.mp3' for n in range(20)]
    for file in files:
        file.write_bytes(b'x')
    looked = []
    real = Path.exists
    monkeypatch.setattr(ui.Path, 'exists', lambda self, **kw: looked.append(self) or real(self, **kw))
    playlist(tab, files)
    assert looked == [] and tab.table.cellWidget(tab.url_rows[0], ui.PLAY_COLUMN) is not None
    tab.play_row(tab.url_rows[0])
    assert len(tab.got[0][0]) == 20 and len(looked) == 20
