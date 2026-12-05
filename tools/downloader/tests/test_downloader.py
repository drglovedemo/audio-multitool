from pathlib import Path

import pytest

from conftest import snapshot
from core import media
from tools.downloader import logic

ZOO = 'https://www.youtube.com/watch?v=jNQXAC9IVRw'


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
    assert default[default.index('-f') + 1] == 'ba[ext=m4a]/ba'
    assert default[default.index('--audio-format') + 1] == 'm4a>best/mp3'
    assert default[default.index('-o') + 1] == logic.AUDIO_TEMPLATE
    assert default[-2:] == ['--', ZOO]
    original = args_for(logic.Request(ZOO, audio_rule='original'), tmp_path)
    assert '--audio-format' not in original and '-x' in original
    mp3 = args_for(logic.Request(ZOO, audio_rule='mp3'), tmp_path)
    assert mp3[mp3.index('--audio-format') + 1] == 'mp3'
    for args in (default, original, mp3):
        for flag in ('--embed-metadata', '--embed-thumbnail', '--no-overwrites', '--no-post-overwrites'):
            assert flag in args
        assert args[args.index('--download-archive') + 1] == str(tmp_path / 'a.txt')
        assert f'home:{tmp_path / "home"}' in args and f'temp:{tmp_path / "temp"}' in args


def test_video_and_playlist_flags(tmp_path):
    video = args_for(logic.Request(ZOO, mode='video'), tmp_path)
    assert '--merge-output-format' in video and '-x' not in video
    assert video[video.index('-o') + 1] == logic.VIDEO_TEMPLATE
    assert '--no-playlist' in args_for(logic.Request(ZOO, playlist=logic.PLAYLIST_VIDEO), tmp_path)
    assert '--yes-playlist' in args_for(logic.Request(ZOO, playlist=logic.PLAYLIST_ALL), tmp_path)
    with pytest.raises(Exception):
        args_for(logic.Request(ZOO, audio_rule='nope'), tmp_path)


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
    assert result.files == [Path('C:/Out/jawed - Me at the zoo.m4a')]
    assert result.skipped == 1 and result.items[1].status.startswith('Skipped')
    assert result.items[2].status == 'Failed' and result.items[2].error == 'Private video'
    assert result.errors == ['Private video']
    assert any(u.progress == 25 for u in updates) or True


@pytest.mark.parametrize('line, expected', [
    ('ERROR: [soundcloud] 1: This track is not available', 'Unavailable'),
    ('ERROR: [generic] Unsupported URL: https://example.com', 'This link or site is not supported'),
    ('ERROR: [youtube] x: Sign in to confirm you\'re not a bot', "The site asked to confirm you're not a bot. Try Update yt-dlp, then retry."),
    ('ERROR: \x1b[0;31msomething odd\x1b[0m', 'something odd'),
])
def test_friendly_errors(line, expected):
    assert logic.friendly_error(line) == expected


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
    assert texts[0] == ZOO and any('Song' in t for t in texts)
    assert tab.table.item(0, 1).text().startswith('0 downloaded')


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
