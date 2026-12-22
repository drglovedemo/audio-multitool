"""Download again, Retry failed, Download skipped again (UX-10 of the V3.85 UI audit, with the owner's rule for V4.3:
an "again" download never skips a song; if its file is still there, the new one is saved next to it as "name (1)").

yt-dlp is never run: ``proc.stream`` is replaced by a fake that prints what yt-dlp would and writes the file.
"""
import json
from pathlib import Path

import pytest

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, ui

PLAYLIST = 'https://www.youtube.com/watch?v=aaa&list=PL1'


def fake_ytdlp(fixture_dir, songs, *, seen=None, cancel_after=None):
    """Prints MT_ITEM/MT_FILE for each song (``title``, or ``(title, error)`` for one that fails) and writes it into
    the folder yt-dlp was given. ``seen`` gets each command; ``cancel_after`` raises Cancelled after that many songs."""
    from core.errors import Cancelled

    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        if '--flat-playlist' in args:           # V6.4: the playlist is listed first (to download it in parts)
            for song in songs:
                title = song[0] if isinstance(song, tuple) else song
                on_stdout(json.dumps({'webpage_url': f'https://www.youtube.com/watch?v={title}', 'title': title,
                                      'playlist_title': 'List'}))
            return 0
        if seen is not None:
            seen.append(args)
        home = Path(args[args.index('-P') + 1].split(':', 1)[1])
        done = set()
        if '--download-archive' in args:
            archive = Path(args[args.index('--download-archive') + 1])
            done = set(archive.read_text().split('\n')) if archive.exists() else set()
        start, step = 1, 1
        if '--playlist-items' in args:          # "k::W": songs k, k+W, k+2W…
            start, _, step = (int(x) for x in args[args.index('--playlist-items') + 1].replace('::', ':0:').split(':'))
        for number, song in enumerate(songs):
            if number + 1 < start or (number + 1 - start) % step:
                continue
            title, error = song if isinstance(song, tuple) else (song, None)
            if f'youtube {title}' in done:
                on_stdout(f'[download] {title}: {title} has already been recorded in the archive')
                continue
            on_stdout('MT_ITEM ' + json.dumps({'id': title, 'title': title, 'extractor_key': 'Youtube'}))
            if error:
                on_stderr(f'ERROR: [youtube] {title}: {error}')
                continue
            target = home / f'Artist - {title}.m4a'
            target.write_bytes((fixture_dir / 'tone.m4a').read_bytes())
            on_stdout('MT_FILE ' + json.dumps(str(target)))
            if cancel_after is not None and number + 1 >= cancel_after:
                raise Cancelled()
        return 1 if any(isinstance(s, tuple) for s in songs) else 0
    return stream


def test_again_keeps_the_original_request_and_never_uses_the_history():
    first = logic.Request(PLAYLIST, 'audio', 'mp3', logic.PLAYLIST_ALL)
    again = logic.again(first)
    assert (again.url, again.mode, again.audio_rule, again.playlist) == (PLAYLIST, 'audio', 'mp3', logic.PLAYLIST_ALL)
    assert not again.use_history and again.new_copy and again.done == ()
    args = logic.build_command(again, Path('/home'), Path('/temp'), ytdlp='yt-dlp', ffmpeg='ffmpeg')
    assert '--yes-playlist' in args and '--download-archive' not in args       # the whole playlist, as first asked


def test_an_again_download_saves_a_new_copy_next_to_a_file_still_there(guard, monkeypatch, fixture_dir):
    old = guard.folder('Downloads') / 'Artist - Song.m4a'
    old.write_bytes(b'the old download')
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, ['Song']))
    updates = []
    result = logic.download(logic.again(logic.Request('https://site/song')), guard, on_update=updates.append)
    new = guard.folder('Downloads') / 'Artist - Song (1).m4a'
    assert result.files == [new] and new.is_file() and guard.is_own(new)
    assert old.read_bytes() == b'the old download'                              # never replaced
    assert result.skipped == 0 and not result.errors
    assert updates[-1].file == str(new)                                         # the row shows where it really is
    assert not [p for p in guard.folder('Downloads').iterdir() if p.name.startswith('.multitool-')]


def test_an_again_download_cancelled_midway_keeps_the_finished_song(guard, monkeypatch, fixture_dir):
    from core.errors import Cancelled
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, ['One', 'Two'], cancel_after=1))
    with pytest.raises(Cancelled):
        logic.download(logic.again(logic.Request('https://site/list')), guard)
    assert (guard.folder('Downloads') / 'Artist - One.m4a').is_file()          # published before the temp folder went


def test_a_normal_download_still_skips_a_file_that_is_there_and_counts_it(guard, monkeypatch):
    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        on_stdout('MT_ITEM ' + json.dumps({'id': 's', 'title': 'Song', 'extractor_key': 'Youtube'}))
        on_stdout('[download] /music/Artist - Song.m4a has already been downloaded')
        return 0
    monkeypatch.setattr(logic.proc, 'stream', stream)
    result = logic.download(logic.Request('https://site/song'), guard)
    assert result.skipped == 1 and result.items[0].status == 'Skipped (file already exists)'


def test_retry_leaves_out_only_the_songs_that_worked(guard, monkeypatch, fixture_dir):
    seen = []
    monkeypatch.setattr(logic.proc, 'stream',
                        fake_ytdlp(fixture_dir, ['One', ('Two', 'Video unavailable'), 'Three'], seen=seen))
    first = logic.Request(PLAYLIST, 'audio', 'mp3', logic.PLAYLIST_ALL)
    result = logic.download(first, guard)
    assert len(result.files) == 2 and len(result.errors) == 1
    again = logic.retry(first, result)
    assert set(again.done) == {'youtube One', 'youtube Three'} and again.playlist == logic.PLAYLIST_ALL

    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, ['One', 'Two', 'Three'], seen=seen))
    second = logic.download(again, guard)
    archive = Path(seen[-1][seen[-1].index('--download-archive') + 1])
    assert archive.name == 'finished-before.txt' and archive != logic.archive_path('audio')   # not the history
    assert [p.name for p in second.files] == ['Artist - Two.m4a']               # only the one that failed
    assert second.already == 2 and second.skipped == 0 and not second.errors   # left out, not "skipped"


# ---------- the page ----------

@pytest.fixture
def tab(qtbot, isolated_settings):
    widget = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    return widget


def wait(qtbot, tab):
    qtbot.waitUntil(lambda: tab.start_button.isEnabled() and not tab._counting, timeout=10000)


@pytest.mark.gui
def test_retry_failed_uses_the_first_request_even_after_the_controls_changed(qtbot, tab, monkeypatch, fixture_dir):
    asked = []
    real = logic.download

    def recording(request, guard, **kw):
        asked.append(request)
        return real(request, guard, **kw)

    monkeypatch.setattr(logic, 'download', recording)
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, ['One', ('Two', 'Video unavailable')]))
    tab.playlist.setCurrentIndex(tab.playlist.findData(logic.PLAYLIST_ALL))
    tab.urls.setPlainText(PLAYLIST)
    tab.start()
    wait(qtbot, tab)
    assert not tab.retry_button.isHidden()
    assert tab.retry_button.text() == 'Retry failed (1)'
    tab.mode_switch.buttons['video'].click()                    # the controls change before the retry
    tab.playlist.setCurrentIndex(tab.playlist.findData(logic.PLAYLIST_VIDEO))
    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, ['One', 'Two']))
    tab.retry_failed()
    wait(qtbot, tab)
    retried = asked[-1]
    assert (retried.url, retried.mode, retried.playlist) == (PLAYLIST, 'audio', logic.PLAYLIST_ALL)
    assert retried.done == ('youtube One',) and retried.new_copy and not retried.use_history
    assert tab.retry_button.isHidden()
    assert tab.table.item(tab.url_rows[1], 1).text() == '1 downloaded, 1 done in the earlier run'
    assert tab.summary.text() == '1 downloaded.'


@pytest.mark.gui
def test_download_skipped_again_gets_them_without_a_skip(qtbot, tab, monkeypatch, fixture_dir):
    asked = []

    def fake(request, guard, on_update, **kw):
        asked.append(request)
        if request.use_history:
            item = logic.Item(id='s', title='Song', status='Skipped: downloaded before', progress=100.0)
            on_update(item)
            return logic.Result(request.url, items=[item], skipped=1)
        return logic.Result(request.url, files=[Path(__file__)])

    monkeypatch.setattr(logic, 'download', fake)
    tab.urls.setPlainText('https://site/song')
    tab.start()
    wait(qtbot, tab)
    assert tab.force_button.text() == 'Download skipped again (1)' and tab.retry_button.isHidden()
    tab.force_download()
    wait(qtbot, tab)
    assert asked[-1].new_copy and not asked[-1].use_history and tab.force_button.isHidden()
    tab.clear_list()
    assert tab.requests == {} and tab.results == {}
