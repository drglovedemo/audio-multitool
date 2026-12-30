"""v.8.10.0: a file that is already there is never written to, two songs with one name are both saved, and the download
history lists a song only once its own file exists.

yt-dlp is never run: ``proc.stream`` is replaced by ``Site``, which behaves like the real one where it matters: it
reads and extends the history it is given, puts songs where ``-P``/``-o`` say, and, when a file with that name is
already there, says so and writes its own tags into that file (what the real yt-dlp does).
"""
import json
import shutil
import threading
from pathlib import Path

import pytest

from conftest import make_tone, snapshot
from core import media, safety, tags
from core.errors import Cancelled, FileProblem
from tools.downloader import logic, publish

LIVE_A, LIVE_B = 'https://site/watch/song-a1', 'https://site/watch/song-b2'


@pytest.fixture(scope='module')
def sounds(tmp_path_factory):
    folder = tmp_path_factory.mktemp('sounds')
    return [make_tone(folder / f'{hz}.m4a', seconds=1, frequency=hz) for hz in (300, 500, 700)]


class Site:
    """``pages``: link -> songs, each (id, title, sound file[, its own link]). ``cancel_after``: Cancel after so many songs."""

    def __init__(self, pages, cancel_after=None):
        self.pages, self.cancel_after = pages, cancel_after
        self.commands, self.histories, self.fetched = [], [], 0

    def __call__(self, args, on_stdout=None, on_stderr=None, cancel=None):
        self.commands.append(args)
        home = Path(args[args.index('-P') + 1].split(':', 1)[1])
        history = Path(args[args.index('--download-archive') + 1]) if '--download-archive' in args else None
        known = set(history.read_text('utf-8').splitlines()) if history and history.exists() else set()
        self.histories.append(known.copy())
        for number, (ident, title, sound, *own) in enumerate(self.pages[args[-1]], 1):
            if f'site {ident}' in known:
                on_stdout(f'[download] {ident}: {title} has already been recorded in the archive')
                continue
            link = own[0] if own else args[-1]
            on_stdout('MT_ITEM ' + json.dumps({'id': ident, 'title': title, 'extractor_key': 'Site', 'webpage_url': link}))
            name = (args[args.index('-o') + 1].replace('%(autonumber)s', f'{number:05d}')
                    .replace(logic.PLAYLIST_NAME, '.').replace(logic.ARTIST_NAME, 'Channel - ')
                    .replace(logic.TITLE_NAME, title).replace('%(ext)s', sound.suffix[1:]))
            target = home / name
            if target.exists():
                on_stdout(f'[download] {target} has already been downloaded')
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(sound, target)
                self.fetched += 1
            audio = tags._open(target)              # yt-dlp's own tagging, also of a file it found there
            audio.tags['\xa9cmt'], audio.tags['\xa9nam'] = link, title
            audio.save()
            on_stdout('MT_FILE ' + json.dumps(str(target)))
            if history:
                known.add(f'site {ident}')
                history.write_text('\n'.join(sorted(known)) + '\n', 'utf-8')
            if number == self.cancel_after:
                raise Cancelled()
        return 0


def history():
    path = logic.archive_path('audio')
    return path.read_text('utf-8').split('\n')[:-1] if path.exists() else []


def downloads(guard):
    return sorted(p.name for p in guard.folder('Downloads').rglob('*') if p.is_file())


@pytest.fixture
def two_songs(monkeypatch, sounds):
    site = Site({LIVE_A: [('song-a1', 'Live Set', sounds[0])], LIVE_B: [('song-b2', 'Live Set', sounds[1])]})
    monkeypatch.setattr(logic.proc, 'stream', site)
    return site


def edit_by_hand(guard, path):
    with guard.workspace('Downloads') as temp:
        copy = guard.copy_in(path, temp)
        tags.write_tags(copy, guard, {'title': 'My own title', 'artist': 'Real Artist'})
        shutil.copyfile(copy, path)


def test_two_songs_with_one_name_are_both_saved_and_known(guard, two_songs):
    first, second = (logic.download(logic.Request(link), guard) for link in (LIVE_A, LIVE_B))
    assert [p.name for p in first.files + second.files] == ['Channel - Live Set.m4a', 'Channel - Live Set (1).m4a']
    assert [i.status for r in (first, second) for i in r.items] == ['Done', 'Done']     # one row per song
    assert first.skipped == second.skipped == 0 and not first.errors + second.errors
    assert history() == ['site song-a1', 'site song-b2']
    assert {e['source'] for e in guard.entries()} == {LIVE_A, LIVE_B} and all(guard.is_own(p) for p in second.files)


def test_the_same_when_both_links_download_together(guard, two_songs):
    results = []
    threads = [threading.Thread(target=lambda link=link: results.append(logic.download(logic.Request(link), guard)))
               for link in (LIVE_A, LIVE_B)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert downloads(guard) == ['Channel - Live Set (1).m4a', 'Channel - Live Set.m4a']
    assert sorted(history()) == ['site song-a1', 'site song-b2'] and [len(r.files) for r in results] == [1, 1]


def test_a_file_corrected_by_hand_is_left_exactly_as_it_is(guard, two_songs):
    """The history is gone (another computer): the same song is skipped, another one with its name is saved beside it."""
    mine = logic.download(logic.Request(LIVE_A), guard).files[0]
    edit_by_hand(guard, mine)
    before = snapshot(mine.parent)
    logic.archive_path('audio').unlink()
    result = logic.download(logic.Request(LIVE_A), guard)
    assert snapshot(mine.parent) == before and tags.read_tags(mine).fields['title'] == 'My own title'
    assert result.skipped == 1 and not result.files and [i.status for i in result.items] == ['Skipped (file already exists)']
    assert history() == ['site song-a1']                             # its file is there: known again
    assert [p.name for p in logic.download(logic.Request(LIVE_B), guard).files] == ['Channel - Live Set (1).m4a']
    logic.archive_path('audio').unlink()                        # the second one is found again under its "(1)" name
    assert logic.download(logic.Request(LIVE_B), guard).skipped == 1
    assert {k: v for k, v in snapshot(mine.parent).items() if k == mine.name} == before


def test_an_owners_own_file_with_the_name_is_never_touched(guard, two_songs, sounds):
    mine = guard.folder('Downloads') / 'Channel - Live Set.m4a'
    mine.write_bytes(b'not even music')
    result = logic.download(logic.Request(LIVE_A), guard)
    assert mine.read_bytes() == b'not even music' and [p.name for p in result.files] == ['Channel - Live Set (1).m4a']


def test_ytdlp_gets_a_copy_of_the_history_never_the_real_one(guard, two_songs):
    logic.archive_path('audio').parent.mkdir(parents=True, exist_ok=True)
    logic.archive_path('audio').write_text('site old', 'utf-8')         # no line end, as an older file may have
    logic.download(logic.Request(LIVE_A), guard)
    used = two_songs.commands[0][two_songs.commands[0].index('--download-archive') + 1]
    assert '.multitool-' in used and two_songs.histories == [{'site old'}]
    assert history() == ['site old', 'site song-a1']
    result = logic.download(logic.Request(LIVE_A), guard)
    assert result.skipped == 1 and two_songs.fetched == 1


def test_a_song_that_could_not_be_saved_has_failed_and_is_not_in_the_history(guard, two_songs, monkeypatch):
    def full(*args, **kw):
        raise FileProblem('The disk is full.')
    with monkeypatch.context() as broken:
        broken.setattr(safety.OutputGuard, 'finalize', full)
        result = logic.download(logic.Request(LIVE_A), guard)
    assert result.errors == ['Downloaded, but it could not be saved: The disk is full.'] and not result.files
    assert result.items[0].status == 'Failed' and not result.items[0].file and history() == []
    again = logic.download(logic.retry(logic.Request(LIVE_A), result), guard)
    assert len(again.files) == 1 and history() == ['site song-a1']           # a retry that works is remembered too


def test_a_song_saved_but_not_listed_is_not_a_failure(guard, two_songs, monkeypatch):
    """The list cannot be changed just now (locked, drive full): the song is saved all the same, and listed later."""
    saving = safety.OutputGuard._save_list

    def locked(*args, **kw):
        raise FileProblem('The list is locked.')
    monkeypatch.setattr(safety.OutputGuard, '_save_list', locked)
    result = logic.download(logic.Request(LIVE_A), guard)
    assert [p.name for p in result.files] == ['Channel - Live Set.m4a'] and not result.errors
    monkeypatch.setattr(safety.OutputGuard, '_save_list', saving)
    listed = safety.OutputGuard(guard.root)
    assert listed.is_own(result.files[0])


def test_a_playlist_with_two_songs_of_one_name_and_one_listed_twice(guard, monkeypatch, sounds):
    page = 'https://site/list'
    songs = [('song-a1', 'Live Set', sounds[0], LIVE_A), ('song-b2', 'Live Set', sounds[1], LIVE_B), ('song-a1', 'Live Set', sounds[0], LIVE_A)]
    monkeypatch.setattr(logic.proc, 'stream', Site({page: songs}))
    result = logic.download(logic.Request(page), guard)
    assert len(result.files) == 2 and result.skipped == 1 and history() == ['site song-a1', 'site song-b2']
    before = snapshot(guard.folder('Downloads'))
    again = logic.download(logic.again(logic.Request(page)), guard)     # new copies, but each song once
    assert len(again.files) == 2 and again.skipped == 1
    after = snapshot(guard.folder('Downloads'))
    assert before.items() <= {**after, safety.MANIFEST: before.get(safety.MANIFEST)}.items() and len(downloads(guard)) == 4


def test_songs_of_one_page_with_one_name_are_told_apart_by_their_sound(guard, monkeypatch, sounds):
    """A post with several clips: one link, one title, different sounds."""
    page = 'https://site/post'
    monkeypatch.setattr(logic.proc, 'stream', Site({page: [('x', 'Clip', sounds[0]), ('y', 'Clip', sounds[1])]}))
    assert len(logic.download(logic.Request(page), guard).files) == 2
    logic.archive_path('audio').unlink()
    assert logic.download(logic.Request(page), guard).skipped == 2 and len(downloads(guard)) == 2


def test_cancel_keeps_the_finished_songs_and_only_they_are_in_the_history(guard, monkeypatch, sounds):
    page = 'https://site/list'
    songs = [(f's{n}', f'Song {n}', sound) for n, sound in enumerate(sounds)]
    monkeypatch.setattr(logic.proc, 'stream', Site({page: songs}, cancel_after=2))
    with pytest.raises(Cancelled):
        logic.download(logic.Request(page), guard)
    assert downloads(guard) == ['Channel - Song 0.m4a', 'Channel - Song 1.m4a'] and history() == ['site s0', 'site s1']


def test_a_finished_song_is_in_the_folder_before_the_next_one_starts(guard, monkeypatch, sounds):
    page = 'https://site/list'
    monkeypatch.setattr(logic.proc, 'stream', Site({page: [('a', 'One', sounds[0]), ('b', 'Two', sounds[1])]}))
    seen = []
    logic.download(logic.Request(page), guard, on_update=lambda item: seen.append((item.title, downloads(guard)))
                   if item.status == 'Downloading' else None)
    assert [len([n for n in names if 'multitool' not in n and n.startswith('Channel')]) for _, names in seen][1] >= 1


def test_an_album_folder_used_again_keeps_its_songs_as_they_are(guard, monkeypatch, sounds):
    site = Site({f'https://site/watch/{n}': [(n, f'Track {n}', sound)] for n, sound in zip('abc', sounds)})
    monkeypatch.setattr(logic.proc, 'stream', site)

    def album(names):
        return logic.Album('Mix', [logic.AlbumTrack(f'https://site/watch/{n}', n) for n in names])
    first = logic.download_album(album('ab'), guard).files
    assert [p.name for p in first] == ['01 - Channel - Track a.m4a', '02 - Channel - Track b.m4a']
    edit_by_hand(guard, first[0])
    before = snapshot(first[0].parent)
    second = logic.download_album(album('abc'), guard)
    assert [p.name for p in second.files] == ['03 - Channel - Track c.m4a'] and second.skipped == 2
    assert site.fetched == 3                                    # nothing downloaded just to be thrown away
    assert before.items() <= snapshot(first[0].parent).items()  # not one byte of the songs already there
    assert history() == []                                      # albums stay out of the history
    assert [i.status for i in second.items] == ['Skipped (file already exists)'] * 2 + ['Done']


def test_videos_with_one_name_are_only_the_same_with_the_same_bytes(guard, tmp_path):
    home = guard.folder('Videos')
    with guard.workspace('Videos') as temp:
        def save(content, link, ident):
            path = temp / 'song-00001' / 'Clip.mp4'
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(content)
            return publish.Publisher(guard, temp, home, link, audio=False, always_new=False).save(path, link, ident)
        assert save(b'one', 'https://x/p', '1').name == 'Clip.mp4'
        assert save(b'two', 'https://x/p', '2').name == 'Clip (1).mp4'
        assert save(b'one', 'https://x/p', '1') is None


def test_a_link_only_names_a_song_by_a_whole_id():
    assert publish._names('https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'dQw4w9WgXcQ')
    assert not publish._names('https://site/post/12345678?clip=1', '1')             # a page with several songs
    assert not publish._names('https://site/post/12345678', '234567') and not publish._names('', '')


def test_steps_of_the_whole_playlist_make_no_row_of_their_own():
    result = logic.Result('u')
    parser = logic.OutputParser(result)
    parser.stdout('MT_ITEM {"id": "1", "title": "Song"}')
    parser.stdout('MT_FILE "Song.m4a"')
    parser.stdout('MT_PP {"status": "started", "postprocessor": "MetadataParser"}')
    assert [i.title for i in result.items] == ['Song']


# ---------- which song an error belongs to (v.8.10.0) ----------

def error_while_saving(monkeypatch, sound, during_the_save):
    """yt-dlp goes on while the first song is tidied and saved: ``during_the_save(on_stdout, on_stderr)`` arrives then."""
    started, arrived = threading.Event(), threading.Event()
    in_time = []

    def slow(path, *args, **kwargs):
        started.set()
        in_time.append(arrived.wait(5))
        return path
    monkeypatch.setattr(logic.tidy, 'tidy_song', slow)

    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        home = Path(args[args.index('-P') + 1].split(':', 1)[1])

        def others():
            started.wait(5)
            during_the_save(on_stdout, on_stderr)
            arrived.set()
        helper = threading.Thread(target=others)
        helper.start()
        shutil.copy(sound, home / 'one.m4a')
        on_stdout('MT_ITEM ' + json.dumps({'id': 'aaaaaaaaaaa', 'title': 'First', 'extractor_key': 'Youtube'}))
        on_stdout('MT_FILE ' + json.dumps(str(home / 'one.m4a')))
        helper.join()
        return 1
    monkeypatch.setattr(logic.proc, 'stream', stream)
    return in_time


def test_an_error_during_a_save_is_not_put_on_the_song_being_saved(guard, monkeypatch, sounds):
    error_while_saving(monkeypatch, sounds[0], lambda out, err: (
        err('ERROR: [youtube] bbbbbbbbbbb: Private video. Sign in if you have been granted access'),
        out('MT_ITEM ' + json.dumps({'id': 'ccccccccccc', 'title': 'Third', 'extractor_key': 'Youtube'})),
        err('ERROR: unable to download video data: HTTP Error 403: Forbidden')))
    result = logic.download(logic.Request(LIVE_A, tidy=True), guard)
    assert [(i.title, i.status) for i in result.items] == [('First', 'Done'), ('bbbbbbbbbbb', 'Failed'), ('Third', 'Failed')]
    assert not result.items[0].error and result.items[1].error.startswith('Private video')
    assert len(result.files) == 1 and len(result.errors) == 2


def test_an_error_with_another_songs_name_gets_its_own_row():
    result = logic.Result('u')
    parser = logic.OutputParser(result)
    parser.stdout('MT_ITEM {"id": "aaaaaaaaaaa", "title": "First"}')
    parser.stderr('ERROR: unable to download video data: HTTP Error 403: Forbidden')
    first = result.items[0].error
    parser.stderr('ERROR: [youtube] bbbbbbbbbbb: Private video. Sign in if you have been granted access')
    assert [(i.title, i.status) for i in result.items] == [('First', 'Failed'), ('bbbbbbbbbbb', 'Failed')]
    assert result.items[0].error == first != result.items[1].error
    parser.stdout('MT_ITEM {"id": "ccccccccccc", "title": "Third"}')
    parser.stderr('ERROR: [youtube] ddddddddddd: Private video. Sign in if you have been granted access')
    parser.stdout('MT_FILE "C:/Out/Third.m4a"')
    assert [(i.title, i.status) for i in result.items[2:]] == [('Third', 'Done'), ('ddddddddddd', 'Failed')]


def test_a_song_saved_after_cancel_is_still_saved_and_a_fault_is_not_swallowed(guard, monkeypatch, sounds):
    def stream(args, on_stdout=None, on_stderr=None, cancel=None):
        home = Path(args[args.index('-P') + 1].split(':', 1)[1])
        shutil.copy(sounds[0], home / 'one.m4a')
        on_stdout('MT_ITEM ' + json.dumps({'id': 'a', 'title': 'First', 'extractor_key': 'Youtube'}))
        on_stdout('MT_FILE ' + json.dumps(str(home / 'one.m4a')))
        raise Cancelled()
    monkeypatch.setattr(logic.proc, 'stream', stream)
    with pytest.raises(Cancelled):
        logic.download(logic.Request(LIVE_A), guard)
    assert downloads(guard) == ['one.m4a'] and history() == ['youtube a']

    def odd(self, line):
        raise RuntimeError('a fault in the app')
    monkeypatch.setattr(logic.OutputParser, 'stdout', odd)
    monkeypatch.setattr(logic.proc, 'stream', lambda args, on_stdout, **kwargs: on_stdout('MT_ITEM {}') or 0)
    with pytest.raises(RuntimeError, match='a fault in the app'):
        logic._download_part(logic.Request(LIVE_A), guard, 'Downloads', guard.folder('Downloads'),
                             logic.archive_path('audio'), None, lambda item: None, lambda line: None, None)


# ----- another format is no repeat (v.8.38.0) -----

@pytest.mark.parametrize('link, ident', [('https://site/watch/kerala-1', 'kerala-1'), ('https://soundcloud.com/bonobo/kerala', '29300423')])
def test_the_same_song_in_another_format_downloads(guard, monkeypatch, tmp_path, link, ident):
    m4a, mp3 = make_tone(tmp_path / 'a.m4a', seconds=1), make_tone(tmp_path / 'a.mp3', seconds=1)
    site = Site({link: [(ident, 'Kerala', m4a)]})
    monkeypatch.setattr(logic.proc, 'stream', site)
    get = lambda rule: logic.download(logic.Request(link, audio_rule=rule), guard)
    assert len(get('m4a').files) == 1 and get('m4a').skipped == 1
    assert get('m4a_else_mp3').skipped == 1 and get('original').skipped == 1        # it has what these ask for
    get('mp3')
    assert f'site {ident}' not in site.histories[-1] and f'site {ident}' in history()


def test_a_wav_gets_the_picture_beside_it(guard, tmp_path):
    from tools.downloader import tidy
    with guard.workspace('Downloads') as work:
        song = make_tone(work / 'song.wav', seconds=1)
        before = media.audio_fingerprint(song)
        tidy.add_cover(song, guard)                             # no picture: nothing happens
        assert tags.read_tags(song).cover_count == 0
        from PySide6.QtGui import QImage
        image = QImage(40, 40, QImage.Format.Format_RGB32)
        image.fill(0x204080)
        assert image.save(str(work / 'song.jpg'))
        tidy.add_cover(song, guard)
        assert tags.read_tags(song).cover_count == 1
        assert media.audio_fingerprint(song) == before
        said = []
        (work / 'song.jpg').write_bytes(b'not a picture')
        size = song.stat().st_size
        tidy.add_cover(song, guard, log=said.append)
        assert song.stat().st_size == size and tags.read_tags(song).cover_count == 1
