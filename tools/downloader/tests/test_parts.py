"""V6.4: a YouTube playlist or album downloads in parts at the same time (part k: songs k, k+W, k+2W…), within
"Downloads at once" for the whole app, with the same files, numbers and records as in one go.

yt-dlp is never run: ``proc.stream`` is replaced by a fake that lists the playlist, honours ``--playlist-items`` and
writes the songs into the folder yt-dlp was given.
"""
import json
import threading
import time
from pathlib import Path

import pytest

from core import settings
from core.errors import Cancelled
from core.proc import CancelToken
from tools.downloader import logic

PL = 'https://www.youtube.com/playlist?list=PLabc'
ALBUM = 'https://music.youtube.com/playlist?list=OLAK5uy_xyz'


class FakeYtdlp:
    """A playlist of ``titles``. ``commands``: every download command; ``most``: the most running at once."""

    def __init__(self, fixture_dir, titles, *, list_error=None, cancel_at=None, token=None, pause=0.05):
        self.fixture_dir, self.titles, self.list_error = fixture_dir, list(titles), list_error
        self.cancel_at, self.token, self.pause = cancel_at, token, pause
        self.commands, self.running, self.most = [], 0, 0
        self.lock = threading.Lock()

    def __call__(self, args, on_stdout=None, on_stderr=None, cancel=None):
        with self.lock:
            self.running += 1
            self.most = max(self.most, self.running)
        try:
            if '--flat-playlist' in args:
                if self.list_error:
                    on_stderr(f'ERROR: {self.list_error}')
                    return 1
                for number, title in enumerate(self.titles):
                    on_stdout(json.dumps({'webpage_url': f'https://www.youtube.com/watch?v=v{number}', 'title': title,
                                          'playlist_title': 'Mix Tape'}))
                return 0
            with self.lock:
                self.commands.append(args)
            home = Path(args[args.index('-P') + 1].split(':', 1)[1])
            start, step = 1, 1
            if '--playlist-items' in args:
                start, _, step = (int(x) for x in
                                  args[args.index('--playlist-items') + 1].replace('::', ':0:').split(':'))
            count = len(self.titles)
            for number in range(start, count + 1, step):
                title = self.titles[number - 1]
                time.sleep(self.pause)
                on_stdout('MT_ITEM ' + json.dumps({'id': f'v{number}', 'title': title, 'extractor_key': 'Youtube',
                                                   'playlist_index': number, 'playlist_count': count,
                                                   'n_entries': len(range(start, count + 1, step))}))
                if self.cancel_at == number:
                    self.token.cancel()
                    raise Cancelled()
                folder = home / 'Mix Tape'
                folder.mkdir(exist_ok=True)
                target = folder / f'Artist - {title}.m4a'
                target.write_bytes((self.fixture_dir / 'tone.m4a').read_bytes())
                on_stdout('MT_FILE ' + json.dumps(str(target)))
            return 0
        finally:
            with self.lock:
                self.running -= 1


def titles(n):
    return [f'Song {number}' for number in range(1, n + 1)]


def items_of(command):
    return command[command.index('--playlist-items') + 1] if '--playlist-items' in command else None


# ----- which links, how many parts -----

@pytest.mark.parametrize('url, choice, split', [
    (PL, None, True),
    (ALBUM, None, True),
    ('https://youtube.com/playlist?list=OLAK5uy_a&si=share', None, True),
    ('https://www.youtube.com/watch?v=a&list=PLabc', logic.PLAYLIST_ALL, True),
    ('https://www.youtube.com/watch?v=a&list=PLabc', None, False),       # not chosen as a whole playlist
    ('https://youtu.be/a?list=PLabc', logic.PLAYLIST_ALL, True),
    (PL, logic.PLAYLIST_VIDEO, False),
    ('https://www.youtube.com/watch?v=a&list=RDabc', logic.PLAYLIST_ALL, False),   # a Mix changes every time
    ('https://www.youtube.com/@artist/videos', None, False),            # a channel may gain a song meanwhile
    ('https://www.youtube.com/watch?v=a', None, False),
    ('https://soundcloud.com/forss/sets/soulhack', None, False),
    ('https://notyoutube.com/playlist?list=PLabc', None, False),
    ('https://youtube.com.example.org/playlist?list=PLabc', None, False),
])
def test_only_youtube_playlists_and_albums_are_split(url, choice, split):
    assert logic.split_candidate(logic.Request(url, playlist=choice)) == split


def test_parts_take_every_wth_song_and_never_more_parts_than_songs():
    def listing(names, errors=()):
        return logic.Listing(PL, 'Mix', [logic.AlbumTrack(f'https://y/{n}', n) for n in names], list(errors))

    assert logic.split_parts(listing(titles(16)), 3) == ['1::3', '2::3', '3::3']
    assert logic.split_parts(listing(titles(2)), 3) == ['1::2', '2::2']
    assert logic.split_parts(listing(titles(1)), 3) == []
    assert logic.split_parts(listing(titles(16)), 1) == []
    assert logic.split_parts(listing(['Intro', 'Song', 'intro ']), 3) == []      # the same title twice
    assert logic.split_parts(listing(titles(5), ['Video unavailable']), 3) == []


def test_the_part_is_given_to_ytdlp(tmp_path):
    args = logic.build_command(logic.Request(PL), tmp_path, tmp_path, ytdlp='yt-dlp', ffmpeg='ffmpeg',
                               archive=tmp_path / 'a.txt', items='2::3')
    assert args[args.index('--playlist-items') + 1] == '2::3' and args[-2:] == ['--', PL]
    assert '--playlist-items' not in logic.build_command(logic.Request(PL), tmp_path, tmp_path, ytdlp='yt-dlp',
                                                         ffmpeg='ffmpeg', archive=tmp_path / 'a.txt')


def test_songs_are_numbered_out_of_the_whole_playlist():
    result = logic.Result(PL)
    parser = logic.OutputParser(result)
    parser.stdout('MT_ITEM ' + json.dumps({'id': 'x', 'title': 'Two', 'playlist_index': 2, 'n_entries': 6,
                                           'playlist_count': 16}))
    assert (result.items[0].playlist_index, result.items[0].n_entries) == (2, 16)     # "2/16", not "2/6"
    parser.stdout('MT_ITEM ' + json.dumps({'id': 'y', 'title': 'Old', 'playlist_index': 1, 'n_entries': 4}))
    assert result.items[1].n_entries == 4                                             # older yt-dlp output


# ----- downloading in parts -----

def test_a_playlist_downloads_in_parts_each_song_once_and_all_are_recorded(guard, monkeypatch, fixture_dir):
    fake = FakeYtdlp(fixture_dir, titles(7), pause=0.4)              # long enough to overlap on a busy computer too
    monkeypatch.setattr(logic.proc, 'stream', fake)
    seen = []
    result = logic.download(logic.Request(PL), guard, on_update=lambda item: seen.append(item))
    assert sorted(items_of(c) for c in fake.commands) == ['1::3', '2::3', '3::3']
    assert fake.most == 3                                            # the parts ran at the same time
    names = sorted(p.name for p in result.files)
    assert names == sorted(f'Artist - Song {n}.m4a' for n in range(1, 8))     # every song, once
    assert all(guard.is_own(p) for p in result.files)
    assert all(p.parent.name == 'Mix Tape' for p in result.files)
    assert not result.errors and result.exit_code == 0
    assert {item.n_entries for item in seen} == {7}
    temps = [p for p in guard.folder('Downloads').iterdir() if p.name.startswith('.multitool-')]
    assert temps == []                                               # every part's temp folder is gone
    homes = {c[c.index('-P') + 1] for c in fake.commands}
    # v.8.10.0: no yt-dlp writes into the real folder; each part finishes its songs in a temp folder of its own
    assert len(homes) == 3 and all('.multitool-' in home for home in homes)
    assert len({p.parent for p in result.files}) == 1                # and the app saves them all in the same folder
    temp_folders = {c[c.index('-P') + 3] for c in fake.commands}
    assert len(temp_folders) == 3                                    # but each builds in a temp folder of its own


def test_downloads_at_once_caps_parts_and_links_together(guard, monkeypatch, fixture_dir):
    settings.current().set('parallel_downloads', 2)
    fake = FakeYtdlp(fixture_dir, titles(6))
    monkeypatch.setattr(logic.proc, 'stream', fake)
    outcomes = []
    threads = [threading.Thread(target=lambda: outcomes.append(logic.download(logic.Request(url), guard)))
               for url in (PL, ALBUM)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(120)                                             # a limit for a hang, not a speed test
    assert len(outcomes) == 2 and fake.most <= 2                     # two playlists, two parts each: never 4 at once
    assert sorted(items_of(c) for c in fake.commands) == ['1::2', '1::2', '2::2', '2::2']


def test_one_at_a_time_means_no_parts(guard, monkeypatch, fixture_dir):
    settings.current().set('parallel_downloads', 1)
    fake = FakeYtdlp(fixture_dir, titles(4))
    monkeypatch.setattr(logic.proc, 'stream', fake)
    result = logic.download(logic.Request(PL), guard)
    assert [items_of(c) for c in fake.commands] == [None] and len(result.files) == 4


@pytest.mark.parametrize('names, list_error', [
    (['Intro', 'Song', 'Intro'], None),                              # the same title twice
    (titles(4), 'Unable to download API page'),                      # listing failed
])
def test_otherwise_the_playlist_downloads_in_one_go_as_before(guard, monkeypatch, fixture_dir, names, list_error):
    fake = FakeYtdlp(fixture_dir, names if list_error is None else titles(4), list_error=list_error)
    monkeypatch.setattr(logic.proc, 'stream', fake)
    logged = []
    logic.download(logic.Request(PL), guard, log=logged.append)
    assert [items_of(c) for c in fake.commands] == [None]
    assert any('downloads in one go' in line for line in logged)


def test_a_single_song_is_never_listed_first(guard, monkeypatch, fixture_dir):
    fake = FakeYtdlp(fixture_dir, ['Only'])
    calls = []
    monkeypatch.setattr(logic.proc, 'stream', lambda args, **kw: (calls.append(args), fake(args, **kw))[1])
    logic.download(logic.Request('https://www.youtube.com/watch?v=abc'), guard)
    assert not any('--flat-playlist' in c for c in calls) and len(calls) == 1


def test_cancel_stops_every_part_and_keeps_what_finished(guard, monkeypatch, fixture_dir):
    token = CancelToken()
    fake = FakeYtdlp(fixture_dir, titles(9), cancel_at=5, token=token, pause=0.1)
    monkeypatch.setattr(logic.proc, 'stream', fake)
    with pytest.raises(Cancelled):
        logic.download(logic.Request(PL), guard, cancel=token)
    downloads = guard.folder('Downloads')
    finished = [p for p in (downloads / 'Mix Tape').iterdir()] if (downloads / 'Mix Tape').exists() else []
    assert finished and all(guard.is_own(p) for p in finished)       # songs done before Cancel are recorded
    assert not [p for p in downloads.iterdir() if p.name.startswith('.multitool-')]
