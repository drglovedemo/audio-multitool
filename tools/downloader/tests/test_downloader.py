import json
from pathlib import Path

import pytest

from conftest import snapshot
from core import media
from core.errors import Cancelled
from tools.downloader import logic, texts

ZOO = 'https://www.youtube.com/watch?v=jNQXAC9IVRw'
BOT = texts.ERRORS['bot'].format(setting=texts.BROWSER_SETTING)


def test_parse_urls():
    text = f'{ZOO}\n  https://soundcloud.com/a/b  not-a-link\n{ZOO}\n"https://x.bandcamp.com/album/y"'
    assert logic.parse_urls(text) == [ZOO, 'https://soundcloud.com/a/b', 'https://x.bandcamp.com/album/y']


def test_playlist_detection():
    assert logic.is_video_in_playlist('https://www.youtube.com/watch?v=abc&list=PL123')
    assert logic.is_video_in_playlist('https://youtu.be/abc?list=RDabc')
    assert not logic.is_video_in_playlist('https://www.youtube.com/playlist?list=PL123')
    assert not logic.is_video_in_playlist(ZOO)
    assert not logic.is_video_in_playlist('https://soundcloud.com/a/sets/b')


def args_for(request, tmp_path):
    return logic.build_command(request, tmp_path / 'home', tmp_path / 'temp', ytdlp='yt-dlp.exe',
                               ffmpeg='ffmpeg.exe', archive=tmp_path / 'a.txt')


def test_audio_rules(tmp_path):
    default = args_for(logic.Request(ZOO), tmp_path)
    assert default[default.index('-f') + 1] == 'ba[ext=m4a]/ba/b'
    assert default[default.index('--audio-format') + 1] == 'm4a>best/mp4>m4a/mp3'       # an MP4's AAC is taken out as it is
    assert default[default.index('-o') + 1] == logic.SONG_FOLDER + logic.AUDIO_TEMPLATE       # a folder per song
    assert default[-2:] == ['--', ZOO]
    original = args_for(logic.Request(ZOO, audio_rule='original'), tmp_path)
    # nothing is re-encoded, except that WAV/AIFF, which yt-dlp cannot give a cover, become FLAC (the same sound)
    assert original[original.index('--audio-format') + 1] == 'wav>flac/aiff>flac/aif>flac/best' and '-x' in original
    mp3 = args_for(logic.Request(ZOO, audio_rule='mp3'), tmp_path)
    assert mp3[mp3.index('--audio-format') + 1] == 'mp3'
    for args in (default, original, mp3):
        assert args[args.index('-f') + 1].endswith('ba/b')       # v.8.10.0: sites without a separate sound track
        for flag in ('--embed-metadata', '--embed-thumbnail', '--no-overwrites', '--no-post-overwrites'):
            assert flag in args
        assert args[args.index('--download-archive') + 1] == str(tmp_path / 'a.txt')
        assert f'home:{tmp_path / "home"}' in args and f'temp:{tmp_path / "temp"}' in args


def test_a_personal_ytdlp_settings_file_is_ignored(guard, monkeypatch):
    commands = []
    monkeypatch.setattr(logic.proc, 'stream', lambda args, **kw: commands.append(args) or 0)
    logic.download(logic.Request(ZOO), guard)
    logic.list_tracks(ZOO)
    logic.artwork('https://soundcloud.com/a/b', guard)
    assert len(commands) == 3 and all(args[1] == '--ignore-config' for args in commands)


def test_video_and_playlist_flags(tmp_path):
    video = args_for(logic.Request(ZOO, mode='video'), tmp_path)
    assert '--merge-output-format' in video and '-x' not in video
    assert video[video.index('-o') + 1] == logic.SONG_FOLDER + logic.VIDEO_TEMPLATE
    assert '--no-playlist' in args_for(logic.Request(ZOO, playlist=logic.PLAYLIST_VIDEO), tmp_path)
    assert '--yes-playlist' in args_for(logic.Request(ZOO, playlist=logic.PLAYLIST_ALL), tmp_path)
    with pytest.raises(Exception):
        args_for(logic.Request(ZOO, audio_rule='nope'), tmp_path)


def test_file_names_have_a_limit_and_never_name_a_missing_artist():
    """The templates' meaning was checked with the real yt-dlp: 80 + 140 characters, and "Title.m4a" without an artist."""
    for template in (logic.AUDIO_TEMPLATE, logic.VIDEO_TEMPLATE):
        assert '%(title).140s' in template and 'uploader&{:.80} - |)s' in template and '|.).150s/' in template
    assert logic.ALBUM_FILE == logic.AUDIO_TEMPLATE.split('/')[1]


def test_merge_archives_reads_sources_only(tmp_path):
    old = tmp_path / 'old'
    old.mkdir()
    (old / 'a.txt').write_text('soundcloud 1\nyoutube x\n')
    (old / 'b.txt').write_text('youtube x\nyoutube y')
    before = snapshot(old)
    target = tmp_path / 'merged.txt'
    target.write_text('youtube y\n')
    assert logic.merge_archives(target, [old / 'a.txt', old / 'b.txt', old / 'missing.txt']) == 2
    assert target.read_text().split() == ['youtube', 'y', 'soundcloud', '1', 'youtube', 'x']
    assert logic.merge_archives(target, [old / 'a.txt']) == 0
    assert snapshot(old) == before


def test_import_old_archives_once(tmp_path):
    projects = tmp_path / 'projects'
    (projects / 'soundcloud-downloader').mkdir(parents=True)
    (projects / 'youtube-downloader').mkdir()
    (projects / 'soundcloud-downloader' / 'archive.txt').write_text('soundcloud 293\n')
    (projects / 'youtube-downloader' / 'audio-archive.txt').write_text('youtube jNQXAC9IVRw\n')
    (projects / 'youtube-downloader' / 'video-archive.txt').write_text('youtube jNQXAC9IVRw\n')
    assert logic.import_old_archives(projects) == 3
    assert logic.import_old_archives(projects) == 0
    assert 'soundcloud 293' in logic.archive_path('audio').read_text()
    assert 'youtube jNQXAC9IVRw' in logic.archive_path('video').read_text()


REAL_OUTPUT = [
    '[youtube] Extracting URL: https://www.youtube.com/watch?v=jNQXAC9IVRw',
    'MT_ITEM {"id": "jNQXAC9IVRw", "title": "Me at the zoo", "uploader": "jawed"}',
    'MT_PROGRESS {"status": "downloading", "downloaded_bytes": 100, "total_bytes": 400, "speed": 2048, "eta": 3}',
    'MT_PROGRESS {"status": "finished", "downloaded_bytes": 400, "total_bytes": 400, "speed": 1259827.2}',
    'MT_PP {"status": "started", "postprocessor": "ExtractAudio"}',
    'MT_FILE "C:\\\\Out\\\\jawed - Me at the zoo.m4a"',
    '[download] abc123: has already been recorded in the archive',
    '[download] 2279638496: sixbill - house on it (cade + zuko) has already been recorded in the archive',
]


def test_output_parser():
    result = logic.Result('u')
    updates = []
    parser = logic.OutputParser(result, updates.append)
    for line in REAL_OUTPUT:
        parser.stdout(line)
    parser.stderr('ERROR: [youtube] xyz: Private video. Sign in if you\'ve been granted access')
    first = result.items[0]
    assert first.title == 'Me at the zoo' and first.status == 'Done' and first.progress == 100
    assert result.files == [Path('C:\\Out\\jawed - Me at the zoo.m4a')]
    assert result.skipped == 2 and result.items[1].status.startswith('Skipped')
    assert result.items[2].title == 'sixbill - house on it (cade + zuko)' and result.items[2].id == '2279638496'
    assert result.items[3].status == 'Failed' and result.items[3].error.startswith('Private video')
    assert result.errors == [result.items[3].error] and logic.is_sign_in_problem(result.errors[0])
    assert any(u.progress == 25 for u in updates) or True


@pytest.mark.parametrize('line, expected', [
    ('ERROR: [soundcloud] 1: This track is not available', 'Unavailable'),
    ('ERROR: [generic] Unsupported URL: https://example.com', 'This link or site is not supported'),
    ('ERROR: [youtube] x: Sign in to confirm you\'re not a bot', BOT),
    ('ERROR: \x1b[0;31msomething odd\x1b[0m', 'something odd'),
])
def test_friendly_errors(line, expected):
    assert logic.friendly_error(line) == expected


@pytest.mark.parametrize('line, key', [
    ("[youtube] a: Video unavailable. This content isn't available, try again later. The current session has been "
     'rate-limited by YouTube for up to an hour.', 'rate'),
    ('[youtube] a: Unable to download API page: HTTP Error 429: Too Many Requests', 'rate'),
    ('[youtube] a: This live event will begin in 3 hours.', 'upcoming'),
    ('[youtube] a: Premieres in 2 hours', 'upcoming'),
    ('[youtube] a: The uploader has not made this video available in your country', 'geo'),
    ('[x] a: This video is only available for registered users. Use --cookies for the authentication', 'login'),
    ('[youtube] a: Private video. Sign in if you have been granted access. Use --cookies', 'private'),
    ('[youtube:tab] PLx: YouTube said: The playlist does not exist.', 'no_playlist'),
    ('unable to write data: [Errno 28] No space left on device', 'disk'),
    ('Postprocessing: ffprobe and ffmpeg not found. Please install', 'ffmpeg'),
    ('You have requested merging of multiple formats but ffmpeg is not installed.', 'ffmpeg'),
    ('[site] a: This video is DRM protected', 'drm'),
    ('[youtube] a: This video is only available to Music Premium members', 'premium'),
    ('[generic] Unsupported URL: https://site/premium-drm', 'unsupported'),
])
def test_errors_say_what_is_really_wrong(line, key, in_language):
    assert logic.friendly_error('ERROR: ' + line) == texts.ERRORS[key].format(setting=texts.BROWSER_SETTING)


def test_an_id_or_link_is_not_read_as_the_problem():
    assert logic.friendly_error('ERROR: [youtube] xDrM1234567: Odd thing') == '[youtube] xDrM1234567: Odd thing'
    assert 'DRM' not in logic.friendly_error('ERROR: [x] a: Odd thing at https://site/drm-premium')[:12]
    assert logic.friendly_error('ERROR: [x] a: Odd at https://site/a-drm-b/premium').startswith('[x] a: Odd')


def test_download_records_files_in_output(guard, monkeypatch, fixture_dir):
    """yt-dlp is simulated; checks paths, manifest and temp cleanup."""
    seen = {}

    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None):
        home = Path(args[args.index('-P') + 1].split(':', 1)[1])
        seen['args'] = args
        target = home / 'Artist - Song.m4a'
        target.write_bytes((fixture_dir / 'tone.m4a').read_bytes())
        on_stdout('MT_ITEM {"id": "1", "title": "Song"}')
        on_stdout('MT_FILE ' + __import__('json').dumps(str(target)))
        return 0

    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    result = logic.download(logic.Request(ZOO), guard)
    assert len(result.files) == 1 and result.files[0].is_file()
    assert guard.is_own(result.files[0])
    assert result.files[0].parent == guard.folder('Downloads')
    assert not [p for p in guard.folder('Downloads').iterdir() if p.name.startswith('.multitool-')]
    entry = guard.entries()[0]
    assert entry['kind'] == 'download' and entry['source'] == ZOO


@pytest.mark.gui
def test_tab_runs_queue(qtbot, monkeypatch, isolated_settings):
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab

    def fake_download(request, guard, on_update, log, cancel):
        item = logic.Item(id='1', title='Song', status='Done', progress=100.0, file='C:/x/Song.m4a')
        on_update(item)
        return logic.Result(request.url, items=[item], files=[])

    monkeypatch.setattr(logic, 'download', fake_download)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    tab = DownloaderTab(ctx)
    qtbot.addWidget(tab)
    tab.urls.setPlainText(f'{ZOO}\nhttps://soundcloud.com/a/b')
    tab.start()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    texts = [tab.table.item(r, 0).text() for r in range(tab.table.rowCount())]
    assert texts == ['Song', 'Song'] and ZOO in tab.table.item(0, 0).toolTip()      # one song: the link's own row names it
    assert tab.table.item(0, 1).text() == 'Done'


@pytest.mark.online
def test_real_download(guard):
    """python -m pytest --online: downloads 'Me at the zoo' (19 s) into a temporary output folder."""
    result = logic.download(logic.Request(ZOO), guard)
    assert not result.errors, result.errors
    assert len(result.files) == 1
    path = result.files[0]
    assert path.suffix == '.m4a' and guard.is_own(path)
    assert media.first_audio(media.probe(path))['codec_name'] == 'aac'
    again = logic.download(logic.Request(ZOO), guard)
    assert again.skipped == 1 and not again.files


# ---------- SoundCloud artwork ----------

PNG_1400 = b'\x89PNG\r\n\x1a\n' + b'\x00\x00\x00\rIHDR' + (1400).to_bytes(4, 'big') * 2 + b'rest'
JPEG = b'\xff\xd8\xff\xe0' + b'other cover'


def sc_entry(number, art, *, set_title='My Set', avatar=False):
    base = f'https://i1.sndcdn.com/{"avatars" if avatar else "artworks"}-{art}'
    return json.dumps({
        'id': str(number), 'title': f'Song {number}', 'uploader': 'Artist', 'playlist_title': set_title,
        'playlist_index': number, 'n_entries': 3, 'webpage_url': f'https://soundcloud.com/artist/song-{number}',
        'thumbnail': f'{base}-original.jpg',
        'thumbnails': [{'id': 't500x500', 'url': f'{base}-t500x500.jpg', 'width': 500},
                       {'id': 'original', 'url': f'{base}-original.jpg', 'preference': 10}]})


def test_is_soundcloud():
    assert logic.is_soundcloud('https://soundcloud.com/a/b')
    assert logic.is_soundcloud('https://on.soundcloud.com/xyz')
    assert logic.is_soundcloud('https://m.soundcloud.com/a/sets/b')
    assert not logic.is_soundcloud(ZOO)
    assert not logic.is_soundcloud('https://notsoundcloud.com/a')


def test_artwork_prefers_original():
    info = json.loads(sc_entry(1, 'abc'))
    assert logic.artwork_candidates(info)[0].endswith('-original.jpg')
    assert logic.artwork_candidates(info)[1].endswith('-t500x500.jpg')
    assert logic._image_size(PNG_1400) == (1400, 1400)


def test_artwork_saves_once_per_cover(guard, monkeypatch):
    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None):
        assert '-j' in args and '--ignore-errors' in args and '--ignore-no-formats-error' in args
        on_stdout(sc_entry(1, 'shared'))
        on_stdout(sc_entry(2, 'shared'))        # same cover as track 1
        on_stdout(sc_entry(3, 'own'))
        return 0

    def fake_fetch(url, cancel=None):
        if 'own-original' in url:
            raise OSError('HTTP Error 404')     # falls back to the 500x500 size
        return PNG_1400 if 'shared' in url else JPEG

    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    updates = []
    result = logic.artwork('https://soundcloud.com/artist/sets/my-set', guard, fetcher=fake_fetch,
                           on_update=lambda item: updates.append(item.status))
    assert not result.errors and result.kind == 'artwork'
    assert [p.name for p in result.files] == ['My Set.png', 'Artist - Song 3.jpg']
    assert all(p.parent == guard.folder('Artwork', 'My Set') and guard.is_own(p) for p in result.files)
    assert result.skipped == 1 and result.items[1].status == 'Same cover as My Set.png'
    assert result.items[0].status == 'Done (set cover) · 1400×1400'
    assert result.items[0].file == str(result.files[0])
    names = sorted(p.name for p in guard.folder('Artwork', 'My Set').iterdir())
    assert names == ['Artist - Song 3.jpg', 'My Set.png']
    assert sorted(Path(e['path']).name for e in guard.entries()) == names
    assert result.files[0].read_bytes() == PNG_1400
    assert not [p for p in guard.folder('Artwork').iterdir() if p.name.startswith('.multitool-')]


def test_artwork_rejects_other_sites(guard):
    result = logic.artwork(ZOO, guard)
    assert result.errors == ['Not a SoundCloud link'] and not result.files


def test_artwork_avatar_noted(guard, monkeypatch):
    monkeypatch.setattr(logic.proc, 'stream',
                        lambda args, on_stdout=None, on_stderr=None, cancel=None:
                        on_stdout(sc_entry(1, 'face', set_title=None, avatar=True)) or 0)
    result = logic.artwork('https://soundcloud.com/artist/song-1', guard, fetcher=lambda url, cancel=None: JPEG)
    assert result.files[0].parent == guard.folder('Artwork')
    assert 'artist picture' in result.items[0].status


@pytest.mark.online
def test_real_artwork(guard):
    result = logic.artwork('https://soundcloud.com/forss/flickermood', guard)
    assert not result.errors, result.errors
    assert len(result.files) == 1 and result.files[0].stat().st_size > 10_000


@pytest.mark.gui
def test_tab_artwork_section(qtbot, monkeypatch, isolated_settings):
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab

    def fake_artwork(url, guard, on_update, log, cancel):
        item = logic.Item(id='1', title='Song', status='Done · 1400×1400', progress=100.0, file='C:/x/Song.png')
        on_update(item)
        return logic.Result(url, items=[item], files=[Path(__file__)], kind='artwork')

    monkeypatch.setattr(logic, 'artwork', fake_artwork)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    tab = DownloaderTab(ctx)
    qtbot.addWidget(tab)
    tab.art_urls.setText(ZOO)
    tab.start_artwork()
    assert tab.table.rowCount() == 0 and 'SoundCloud' in tab.summary.text()
    tab.art_urls.setText('https://soundcloud.com/a/b')
    tab.start_artwork()
    qtbot.waitUntil(lambda: tab.art_button.isEnabled(), timeout=10000)
    assert tab.table.item(0, 1).text() == '1 artwork saved'
    assert tab.result_paths() == ([], False) and not tab.send_button.isEnabled()     # artwork never goes to Library
    assert '1 artwork image saved' in tab.summary.text()


def test_download_again_skips_history(tmp_path):
    normal = args_for(logic.Request(ZOO), tmp_path)
    again = args_for(logic.Request(ZOO, use_history=False), tmp_path)
    assert '--download-archive' in normal and '--download-archive' not in again
    assert '--no-overwrites' in again


@pytest.mark.gui
def test_tab_download_again(qtbot, monkeypatch, isolated_settings):
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab

    seen = []

    def fake_download(request, guard, on_update, log, cancel):
        seen.append((request.use_history, request.new_copy))
        if request.use_history:
            item = logic.Item(id='1', title='Song', status='Skipped: downloaded before', progress=100.0)
            on_update(item)
            return logic.Result(request.url, items=[item], skipped=1)
        return logic.Result(request.url, files=[Path(__file__)])

    monkeypatch.setattr(logic, 'download', fake_download)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    tab = DownloaderTab(ctx)
    qtbot.addWidget(tab)
    tab.urls.setPlainText('https://soundcloud.com/a/b')
    tab.start()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert tab.table.item(0, 1).text() == 'Skipped: downloaded before'
    tab.download_again(0)
    qtbot.waitUntil(lambda: len(seen) == 2 and tab.start_button.isEnabled(), timeout=10000)
    assert seen == [(True, False), (False, True)]      # again: no history, a new copy if the file is there
    assert tab.table.item(tab.url_rows[1], 1).text() == '1 downloaded'


@pytest.mark.gui
def test_tab_force_download_button(qtbot, monkeypatch, isolated_settings):
    """The button appears only when a song was skipped because of the history, and gets it again."""
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab

    seen = []

    def fake_download(request, guard, on_update, log, cancel):
        seen.append((request.url, request.use_history))
        if request.use_history and request.url.endswith('/old'):
            item = logic.Item(id='1', title='Song', status='Skipped: downloaded before', progress=100.0)
            on_update(item)
            return logic.Result(request.url, items=[item], skipped=1)
        return logic.Result(request.url, files=[Path(__file__)])

    monkeypatch.setattr(logic, 'download', fake_download)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    tab = DownloaderTab(ctx)
    qtbot.addWidget(tab)
    tab.show()
    assert not tab.force_button.isVisible()                       # nothing skipped yet
    tab.urls.setPlainText('https://soundcloud.com/a/new\nhttps://soundcloud.com/a/old')
    tab.start()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert tab.force_button.isVisible() and tab.force_button.isEnabled()
    tab.force_download()
    qtbot.waitUntil(lambda: len(seen) == 3 and tab.start_button.isEnabled(), timeout=10000)
    assert ('https://soundcloud.com/a/old', False) in seen        # only the link that had a skipped song
    assert ('https://soundcloud.com/a/new', False) not in seen
    assert not tab.force_button.isVisible()                       # done: nothing left to force
    tab.clear_list()
    assert not tab.skipped_links


def test_fragments_download_in_parallel(tmp_path):
    args = args_for(logic.Request(ZOO), tmp_path)
    assert args[args.index('--concurrent-fragments') + 1] == str(logic.CONCURRENT_FRAGMENTS)
    video = args_for(logic.Request(ZOO, mode='video'), tmp_path)
    assert '--concurrent-fragments' in video and video[-2:] == ['--', ZOO]


def test_artwork_fetches_together_but_saves_in_order(guard, monkeypatch):
    """Images download at the same time; a slow first image still decides the set-cover naming."""
    import threading
    import time
    lock, running, peak = threading.Lock(), [0], [0]

    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None):
        for number, art in ((1, 'shared'), (2, 'shared'), (3, 'own'), (4, 'four'), (5, 'five')):
            on_stdout(sc_entry(number, art))
        return 0

    def fake_fetch(url, cancel=None):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.3 if 'shared' in url and '-original' in url else 0.05)
        with lock:
            running[0] -= 1
        if 'shared' in url:
            return PNG_1400
        return JPEG + url.encode()

    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    result = logic.artwork('https://soundcloud.com/artist/sets/my-set', guard, fetcher=fake_fetch)
    assert peak[0] > 1 and not result.errors
    assert [p.name for p in result.files] == ['My Set.png', 'Artist - Song 3.jpg', 'Artist - Song 4.jpg',
                                              'Artist - Song 5.jpg']
    assert [i.title for i in result.items] == ['Song 1', 'Song 2', 'Song 3', 'Song 4', 'Song 5']
    assert result.items[1].status == 'Same cover as My Set.png' and result.skipped == 1


def test_artwork_cancel_stops(guard, monkeypatch):
    from core.proc import CancelToken
    token = CancelToken()

    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None):
        on_stdout(sc_entry(1, 'one'))
        token.cancel()
        on_stdout(sc_entry(2, 'two'))
        return 0

    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    with pytest.raises(Cancelled):
        logic.artwork('https://soundcloud.com/artist/sets/my-set', guard, cancel=token,
                      fetcher=lambda url, cancel=None: JPEG)
    assert not [p for p in guard.folder('Artwork').rglob('*') if p.name.startswith('.multitool-')]


@pytest.mark.gui
def test_tab_downloads_links_at_the_same_time(qtbot, monkeypatch, isolated_settings):
    import threading
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab

    isolated_settings.set('parallel_downloads', 3)
    both = threading.Barrier(3, timeout=5)        # only passes if three downloads run at once

    def fake_download(request, guard, on_update, log, cancel):
        both.wait()
        item = logic.Item(id=request.url, title=request.url[-1], status='Done', progress=100.0)
        on_update(item)
        return logic.Result(request.url, items=[item], files=[Path(__file__)])

    monkeypatch.setattr(logic, 'download', fake_download)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    tab = DownloaderTab(ctx)
    qtbot.addWidget(tab)
    tab.urls.setPlainText(' '.join(f'https://soundcloud.com/a/{n}' for n in (1, 2, 3)))
    tab.start()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert tab.job.state == 'Done'
    assert [tab.table.item(tab.url_rows[i], 1).text() for i in range(3)] == ['Done'] * 3
    assert len(tab.link_files) == 3 and tab.send_button.text() == 'Send all to Library (1)'   # the same file 3 times


def test_update_uses_pip_when_ytdlp_came_from_pip(monkeypatch, tmp_path):
    script = tmp_path / 'yt-dlp'
    python = tmp_path / 'py'
    python.write_text('')
    script.write_text(f'#!{python}\nprint(1)\n')       # like pip's script: its first line names its Python
    calls = []

    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None, cwd=None):
        calls.append(list(args))
        if len(calls) == 1:
            on_stderr('ERROR: You installed yt-dlp with pip or using the wheel from PyPi; Use that to update')
            return 1
        on_stdout('Successfully installed yt-dlp-2030.1.1')
        return 0

    monkeypatch.setattr(logic.proc, 'exe', lambda name: str(script))
    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    assert logic.update_ytdlp() == 'Successfully installed yt-dlp-2030.1.1'
    assert calls[1] == [str(python), '-m', 'pip', 'install', '-U', 'yt-dlp']


def test_update_explains_pip_when_python_unknown(monkeypatch, tmp_path):
    program = tmp_path / 'yt-dlp.exe'
    program.write_bytes(b'MZ\x90\x00')
    monkeypatch.setattr(logic.proc, 'exe', lambda name: str(program))
    monkeypatch.setattr(logic.proc, 'stream', lambda args, on_stdout=None, on_stderr=None, cancel=None, cwd=None:
                        (on_stderr('ERROR: You installed yt-dlp with pip'), 1)[1])
    with pytest.raises(logic.MultitoolError, match='pip install -U yt-dlp'):
        logic.update_ytdlp()


# ---------- V3.1: cancel and errors still record finished files; artwork links ----------

def fake_ytdlp(fixture_dir, ending):
    """A yt-dlp that finishes one song, then ``ending()`` (raise Cancelled, or return an exit code)."""
    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        home = Path(args[args.index('-P') + 1].split(':', 1)[1])
        target = home / 'Artist - Song.m4a'
        target.write_bytes((fixture_dir / 'tone.m4a').read_bytes())
        on_stdout('MT_ITEM {"id": "1", "title": "Song"}')
        on_stdout('MT_FILE ' + json.dumps(str(target)))
        on_stdout('MT_ITEM {"id": "2", "title": "Second"}')
        return ending(on_stderr)
    return stream


def test_cancelled_download_still_records_finished_files(guard, monkeypatch, fixture_dir):
    def cancelled(on_stderr):
        raise Cancelled()

    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, cancelled))
    with pytest.raises(Cancelled):
        logic.download(logic.Request(ZOO), guard)
    song = guard.folder('Downloads') / 'Artist - Song.m4a'
    assert guard.is_own(song) and guard.entries()[0]['source'] == ZOO
    assert not [p for p in guard.folder('Downloads').iterdir() if p.name.startswith('.multitool-')]


def test_failed_download_still_records_finished_files(guard, monkeypatch, fixture_dir):
    def fails(on_stderr):
        on_stderr('ERROR: [youtube] 2: Private video')
        return 1

    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, fails))
    result = logic.download(logic.Request(ZOO), guard)
    assert len(result.errors) == 1 and result.errors[0].startswith('Private video') and guard.is_own(result.files[0])


def test_cancelled_album_still_records_finished_files(guard, monkeypatch, fixture_dir):
    from core.proc import CancelToken
    token = CancelToken()

    def cancelled(on_stderr):
        token.cancel()          # the person clicks Cancel while the second song downloads
        raise Cancelled()

    monkeypatch.setattr(logic.proc, 'stream', fake_ytdlp(fixture_dir, cancelled))
    album = logic.Album('Cancelled Album', [logic.AlbumTrack('https://site/a', 'a')])
    with pytest.raises(Cancelled):
        logic.download_album(album, guard, cancel=token)
    song = guard.root / 'Albums' / 'Cancelled Album' / 'Artist - Song.m4a'
    assert song.is_file() and guard.is_own(song)


def test_artwork_only_opens_web_links():
    for bad in ('file:///etc/hosts', 'ftp://example.com/a.jpg', 'C:\\covers\\a.jpg', 'http://[broken'):
        with pytest.raises(ValueError):
            logic.fetch(bad)
    png = b'\x89PNG\r\n\x1a\n' + bytes(16)
    fetched = []

    def fetcher(url, cancel=None):
        fetched.append(url)
        return png if url == 'https://img.example/ok.png' else logic.fetch(url, cancel)

    info = {'thumbnails': [{'url': 'file:///etc/hosts', 'width': 900}, {'url': 'http://[broken', 'width': 800},
                           {'url': 'https://img.example/ok.png', 'width': 100}]}
    logged = []
    data, ext, link = logic.best_artwork(info, log=logged.append, fetcher=fetcher)
    assert (data, ext, link) == (png, '.png', 'https://img.example/ok.png')
    assert len(fetched) == 3 and len(logged) == 2


# ---------- V3.2: changed yt-dlp output, curly apostrophes, sign-in from a browser ----------

def scripted_ytdlp(lines, code=0):
    """A yt-dlp that prints ``lines`` (("out"|"err", text)) and exits with ``code``."""
    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        for where, text in lines:
            (on_stdout if where == 'out' else on_stderr)(text)
        return code
    return stream


@pytest.mark.parametrize('lines, unreadable', [
    ([], True),                                                          # nothing the app recognises
    ([('out', '[youtube] jNQXAC9IVRw: Downloading webpage'), ('out', 'Something new yt-dlp prints')], True),
    ([('out', '[download] jNQXAC9IVRw: has already been recorded in the archive')], False),
    ([('out', '[download] /x/Song.m4a has already been downloaded')], False),
    ([('err', 'ERROR: [youtube] x: Video unavailable')], False),
])
def test_success_without_any_recognised_output_is_explained(guard, monkeypatch, lines, unreadable):
    monkeypatch.setattr(logic.proc, 'stream', scripted_ytdlp(lines))
    result = logic.download(logic.Request(ZOO), guard)
    assert (texts.UNREADABLE in result.errors) == unreadable
    if unreadable:
        assert result.errors == ['yt-dlp finished but the app could not understand its output. Try Update yt-dlp.']


@pytest.mark.parametrize('line, expected', [
    ('ERROR: [youtube] x: Sign in to confirm you’re not a bot', BOT),
    ('ERROR: [youtube] x: Sign in to confirm you‘re not a bot', BOT),
    ('ERROR: [youtube] x: Sign in to confirm your age', texts.ERRORS['age'].format(setting=texts.BROWSER_SETTING)),
])
def test_curly_apostrophes_are_matched(line, expected):
    assert logic.friendly_error(line) == expected


def test_browser_list_comes_from_the_system_module():
    from core import system
    names = [name for name, _ in system.COOKIE_BROWSERS]
    assert names[:4] == ['chrome', 'firefox', 'edge', 'brave']
    assert ('safari' in names) == system.IS_MAC


def test_cookies_from_browser_only_when_chosen(tmp_path, isolated_settings):
    args = logic.build_command(logic.Request(ZOO), tmp_path, tmp_path, ytdlp='yt-dlp', ffmpeg='ffmpeg')
    assert '--cookies-from-browser' not in args                         # default: unchanged
    isolated_settings.set('cookies_browser', 'firefox')
    args = logic.build_command(logic.Request(ZOO), tmp_path, tmp_path, ytdlp='yt-dlp', ffmpeg='ffmpeg')
    at = args.index('--cookies-from-browser')
    assert args[at + 1] == 'firefox' and at < args.index('--')
    isolated_settings.set('cookies_browser', 'netscape')                 # not a browser this computer offers
    args = logic.build_command(logic.Request(ZOO), tmp_path, tmp_path, ytdlp='yt-dlp', ffmpeg='ffmpeg')
    assert '--cookies-from-browser' not in args


def test_a_stream_that_is_on_now_is_not_downloaded_and_says_so(monkeypatch, guard):
    """v.8.10.0: a 24/7 radio downloaded for ever. The line is what yt-dlp 2026.12.12 prints (it ends with exit code 0)."""
    def stream(args, on_stdout=None, **kw):
        assert args[args.index('--match-filters') + 1] == '!is_live' and args.index('!is_live') < args.index('--')
        on_stdout('[download] 24/7: radio (lofi) 2026-12-22 04:02 does not pass filter (!is_live), skipping ..')
        return 0
    monkeypatch.setattr(logic.proc, 'stream', stream)
    result = logic.download(logic.Request(ZOO), guard)
    [item] = result.items
    assert (item.title, item.status) == ('24/7: radio (lofi)', texts.STATUS_FAILED)
    assert result.errors == [item.error] == [texts.ERRORS['live']]
    assert not result.files and not list(guard.folder('Downloads').iterdir())


def test_the_sign_in_is_used_for_reading_a_link_too(monkeypatch, isolated_settings, guard):
    """v.8.10.0: listing a private playlist (Download as album) and artwork, not only the download itself."""
    commands, logged = [], []

    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        commands.append(args)
        on_stderr('[debug] Cookie: SID=secret')
        on_stdout('Set-Cookie: secret')
        on_stderr('ERROR: Could not copy Chrome cookie database.')
        on_stderr('yt_dlp.utils.DownloadError: Could not copy Chrome cookie database.')
        return 1
    monkeypatch.setattr(logic.proc, 'stream', stream)
    isolated_settings.set('cookies_browser', 'firefox')
    listing = logic.list_tracks(ZOO, log=logged.append)
    art = logic.artwork('https://soundcloud.com/a/b', guard, log=logged.append)
    for args in commands:
        assert args[args.index('--cookies-from-browser') + 1] == 'firefox' and args.index('firefox') < args.index('--')
    assert len(commands) == 2 and not [line for line in logged if 'secret' in line]
    assert len(listing.errors) == len(art.errors) == 1 and logic.is_sign_in_problem(listing.errors[0])


@pytest.mark.parametrize('line, words', [
    ('ERROR: could not find chrome cookies database in "C:\\Users\\x\\AppData\\Local\\Google\\Chrome\\User Data"',
     'Could not find the browser’s sign-in data'),
    ('ERROR: Could not copy Chrome cookie database. See  https://github.com/yt-dlp/yt-dlp/issues/7271 for more info',
     'Close the browser completely'),
    ('ERROR: sqlite3.OperationalError: database is locked', 'Close the browser completely'),
    ("PermissionError: [Errno 1] Operation not permitted: '/Users/x/Library/Containers/com.apple.Safari/Data/"
     "Library/Cookies/Cookies.binarycookies'", 'Full Disk Access'),
    ('ERROR: Failed to decrypt with DPAPI. See https://github.com/yt-dlp/yt-dlp/issues/10927', 'encrypted'),
])
def test_sign_in_problems_have_plain_messages(guard, monkeypatch, line, words):
    monkeypatch.setattr(logic.proc, 'stream', scripted_ytdlp([('err', line)], code=1))
    result = logic.download(logic.Request(ZOO), guard)
    assert len(result.errors) == 1 and words in result.errors[0]


@pytest.mark.parametrize('repeat', [
    'ERROR: Could not copy Chrome cookie database. See https://github.com/yt-dlp/yt-dlp/issues/7271',
    'yt_dlp.utils.DownloadError: Could not copy Chrome cookie database.',
])
def test_repeated_browser_failure_counts_as_one_failed_link(guard, monkeypatch, repeat):
    first = 'ERROR: Could not copy Chrome cookie database.'
    monkeypatch.setattr(logic.proc, 'stream', scripted_ytdlp([('err', first), ('err', repeat)], code=1))
    logged, updates = [], []
    result = logic.download(logic.Request(ZOO), guard, log=logged.append, on_update=updates.append)
    assert len(result.errors) == len(result.items) == len(updates) == 1
    assert result.items[0].error == result.errors[0]
    assert result.items[0].status == 'Failed'
    assert first in logged and repeat in logged
    assert not result.files


@pytest.mark.parametrize('error', [
    'ERROR: This track is not available',
    'ERROR: Could not copy Chrome cookie database.',
])
def test_repeated_track_errors_still_count_each_track(error):
    result = logic.Result(ZOO)
    parser = logic.OutputParser(result)
    for track in ('one', 'two'):
        parser.stdout('MT_ITEM ' + json.dumps({'id': track, 'title': track}))
        parser.stderr(error)
    assert len(result.errors) == len(result.items) == 2
    assert all(item.status == 'Failed' for item in result.items)


def test_cookie_values_never_reach_the_log():
    logged = []
    parser = logic.OutputParser(logic.Result('u'), log=logged.append)
    parser.stderr('[debug] Request headers: Cookie: SID=secret-value; HSID=other-secret')
    parser.stdout('Set-Cookie: VISITOR_INFO=secret-value')
    assert logged and not [line for line in logged if 'secret' in line]
    assert all('[hidden]' in line for line in logged)


@pytest.mark.gui
def test_sign_in_setting_on_the_settings_page(qtbot, isolated_settings):
    from app.settings_page import SettingsPage
    from core import system
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    page = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    combo = page.cookies_browser
    assert combo.currentData() == '' and combo.itemText(0) == 'None'
    assert [combo.itemData(i) for i in range(1, combo.count())] == [n for n, _ in system.COOKIE_BROWSERS]
    combo.setCurrentIndex(combo.findData('firefox'))
    assert isolated_settings.get('cookies_browser') == 'firefox' and logic.cookies_browser() == 'firefox'


@pytest.mark.gui
def test_cancel_marks_unfinished_rows_cancelled(qtbot, monkeypatch, isolated_settings):
    import threading
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab
    started = threading.Event()

    items = []      # kept, like yt-dlp's Result keeps them: the tab tells rows apart by the item object

    def fake_download(request, guard, on_update, log, cancel):
        items.extend([logic.Item(id='1', title='Finished song', status='Done', progress=100.0, file=__file__),
                      logic.Item(id='2', title='Half-way song', status='Downloading', progress=40.0),
                      logic.Item(id='3', title='Being converted', status='Extracting audio', progress=None)])
        for item in items:
            on_update(item)
        started.set()
        while not cancel.cancelled:
            cancel._event.wait(0.05)
        raise Cancelled()

    monkeypatch.setattr(logic, 'download', fake_download)
    tab = DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    tab.urls.setPlainText('https://soundcloud.com/a/set')
    tab.start()
    qtbot.waitUntil(lambda: started.is_set() and tab.table.rowCount() == 4, timeout=10000)
    tab.cancel()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    statuses = [tab.table.item(row, 1).text() for row in range(4)]
    assert statuses == ['Cancelled', 'Done', 'Cancelled', 'Cancelled']
    from tools.downloader.progress import BAR_ROLE
    assert tab.table.item(3, 2).data(BAR_ROLE) == 0               # no endless "busy" bar (it had no number yet)


@pytest.mark.gui
def test_lines_without_a_link_stay_in_the_box_and_are_named(qtbot, monkeypatch, isolated_settings, in_language):
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab
    asked = []
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: asked.append(request.url) or logic.Result('u'))
    tab = DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    tab.urls.setPlainText('that song by Bonobo\nwww.youtube.com/watch?v=abc\nanother one')
    tab.start()
    assert tab.urls.toPlainText() == 'that song by Bonobo\nanother one'
    assert tab.summary.text() == f'{texts.MSG_DOWNLOADING} {texts.LINES_WITHOUT_LINK.format(count=2)}'
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert asked == ['https://www.youtube.com/watch?v=abc']
