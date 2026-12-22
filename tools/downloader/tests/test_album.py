"""Download as album: listing links, the album folder, numbering, album tags and the album cover."""
import json
import shutil
from pathlib import Path

import pytest

from conftest import ffmpeg, snapshot
from core import media, safety, tags
from core.errors import Cancelled, MultitoolError
from core.proc import CancelToken
from tools.downloader import logic

SET = 'https://soundcloud.com/forss/sets/soulhack'


def flat(number, slug, title=None, uploader=None, playlist='Soulhack'):
    return json.dumps({'_type': 'url', 'id': str(number), 'title': title, 'url': f'https://soundcloud.com/forss/{slug}',
                       'webpage_url': f'https://soundcloud.com/forss/{slug}', 'uploader': uploader,
                       'playlist_title': playlist, 'playlist_index': number, 'n_entries': 3})


# ---------- listing ----------

def test_track_names_from_links():
    assert logic.title_from_link('https://soundcloud.com/forss/city-ports') == 'city ports'
    assert logic.title_from_link('https://soundcloud.com/forss/funk_for-nerds/') == 'funk for nerds'
    full = {'webpage_url': 'https://youtu.be/x', 'url': 'https://cdn/stream.m3u8', 'title': 'Song', 'channel': 'Ch',
            'duration': 61}
    track = logic.album_track(full, 'src')
    assert (track.url, track.title, track.artist, track.duration) == ('https://youtu.be/x', 'Song', 'Ch', 61.0)
    assert logic.album_track({'url': 'not a link'}, 'src') is None


def test_list_tracks_reads_a_set(monkeypatch):
    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None):
        assert '--flat-playlist' in args and '-j' in args and args[-2:] == ['--', SET]
        on_stdout('[soundcloud:set] Downloading set')
        on_stdout(flat(1, 'city-ports'))
        on_stdout(flat(2, 'soulhack', title='Soulhack', uploader='Forss'))
        on_stderr('ERROR: [soundcloud] 3: Unable to download JSON metadata: HTTP Error 404')
        return 1

    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    listing = logic.list_tracks(SET)
    assert listing.title == 'Soulhack'
    assert [(t.title, t.artist) for t in listing.tracks] == [('city ports', ''), ('Soulhack', 'Forss')]
    assert listing.errors == ['Not found (404)']


NUMBER = 'https://api-v2.soundcloud.com/tracks/{}'


def test_tracks_listed_only_as_a_number_get_their_names_read(monkeypatch):
    """v.8.10.0: SoundCloud names only the first five tracks of a set; the rest showed as "46364310"."""
    commands = []

    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None):
        commands.append(args)
        for url in args[args.index('--') + 1:]:
            number = url.rsplit('/', 1)[-1]
            if number == '103':
                on_stderr('ERROR: [soundcloud] 103: Not found')
                continue
            on_stdout(json.dumps({'id': number, 'title': f'Song {number}', 'uploader': 'Forss', 'duration': 60,
                                  'webpage_url': f'https://soundcloud.com/forss/{number}'}))
        return 1

    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    infos = [{'url': 'https://soundcloud.com/forss/city-ports', 'playlist_index': 1}]
    infos += [{'url': NUMBER.format(100 + n), 'playlist_index': n} for n in range(2, 8)]
    tracks = [logic.album_track(info, SET) for info in infos]
    assert [(t.title, t.named) for t in tracks][:3] == [('city ports', True), ('Track 2', False), ('Track 3', False)]
    found = {}
    logic.read_names(tracks, on_name=lambda track, new: found.__setitem__(track.title, new))
    assert sorted(found) == ['Track 2', 'Track 4', 'Track 5', 'Track 6', 'Track 7']      # one could not be read
    new = found['Track 2']
    assert (new.title, new.artist, new.url, new.named) == ('Song 102', 'Forss', NUMBER.format(102), True)
    assert len(commands) == 3 and all('-j' in c and '--ignore-errors' in c for c in commands)      # shared out, not six
    assert sorted(u for c in commands for u in c[c.index('--') + 1:]) == [NUMBER.format(100 + n) for n in range(2, 8)]
    commands.clear()
    logic.read_names(tracks[:1])
    assert not commands


def test_list_album_keeps_link_order_and_removes_repeats(monkeypatch):
    def fake_list(url, *, playlist=None, log=None, cancel=None):
        if 'broken' in url:
            raise MultitoolError('yt-dlp was not found')
        if 'list=' in url:
            assert playlist == logic.PLAYLIST_ALL
            return logic.Listing(url, 'Mix', [logic.AlbumTrack('https://y/1', 'One'),
                                              logic.AlbumTrack('https://y/2', 'Two')])
        return logic.Listing(url, '', [logic.AlbumTrack(url, 'Solo')])

    monkeypatch.setattr(logic, 'list_tracks', fake_list)
    urls = ['https://youtube.com/watch?v=a&list=PL1', 'https://y/2', 'https://y/3', 'https://broken/x']
    listings = logic.list_album(urls, playlist=logic.PLAYLIST_ASK)
    assert [l.url for l in listings] == urls
    assert [t.title for t in logic.album_tracks(listings)] == ['One', 'Two', 'Solo']
    assert listings[3].errors == ['yt-dlp was not found']
    assert logic.default_album_name(listings) == 'Mix'
    assert logic.default_album_name(listings[2:3]) == 'Solo'
    assert logic.default_album_name(listings[1:3]) == ''


def test_album_command(tmp_path):
    request = logic.Request('https://y/1', playlist=logic.PLAYLIST_VIDEO, use_history=False,
                            folder=('Albums', 'X'), template='03 - ' + logic.ALBUM_FILE, thumbnail=False)
    args = logic.build_command(request, tmp_path / 'home', tmp_path / 'temp', ytdlp='yt-dlp.exe', ffmpeg='ffmpeg.exe')
    assert args[args.index('-o') + 1] == 'song-%(autonumber)s/03 - %(artist,uploader&{:.80} - |)s%(title).140s.%(ext)s'
    assert '--embed-thumbnail' not in args and '--embed-metadata' in args and '--download-archive' not in args
    assert '--no-playlist' in args and '--no-overwrites' in args


# ---------- downloading an album ----------

@pytest.fixture
def fake_site(monkeypatch, sources):
    """download() replaced by a copy of a fixture song, named and recorded like yt-dlp's would be."""
    artists = {}
    calls = []

    def fake_download(request, guard, *, on_update, log, cancel):
        calls.append(request)
        result = logic.Result(request.url)
        if 'fail' in request.url:
            item = logic.Item(title='', status='Failed', error='Unavailable')
            result.items.append(item)
            result.errors.append('Unavailable')
            on_update(item)
            return result
        title = request.url.rsplit('/', 1)[-1]
        ext = 'mp3' if 'mp3' in title else 'm4a'
        folder = guard.folder(*request.folder)
        name = (request.template.replace(logic.ARTIST_NAME, artists.get(title, 'Fixture Artist') + ' - ')
                .replace(logic.TITLE_NAME, title).replace('%(ext)s', ext))
        with guard.workspace(*request.folder) as temp:
            copy = temp / f'x.{ext}'
            shutil.copy(sources / f'tone.{ext}', copy)
            tags.write_tags(copy, guard, {'title': title, 'artist': artists.get(title, 'Fixture Artist')})
            path = guard.finalize(copy, folder, name)
        item = logic.Item(id=title, title=title, status='Done', progress=100.0, file=str(path))
        result.items.append(item)
        result.files.append(path)
        on_update(item)
        return result

    monkeypatch.setattr(logic, 'download', fake_download)
    return artists, calls


def album(*titles, name='My Album', cover=None):
    return logic.Album(name, [logic.AlbumTrack(f'https://site/{t}', t) for t in titles], cover=cover)


def test_album_folder_numbering_and_tags(guard, fake_site, fixture_dir):
    _, calls = fake_site
    updates = []
    result = logic.download_album(album('first', 'second-mp3', 'third'), guard,
                                  on_update=lambda item: updates.append((item.title, item.status)))
    folder = guard.root / 'Albums' / 'My Album'
    assert [p.name for p in result.files] == ['01 - Fixture Artist - first.m4a',
                                              '02 - Fixture Artist - second-mp3.mp3',
                                              '03 - Fixture Artist - third.m4a']
    assert all(p.parent == folder for p in result.files) and not result.errors and result.kind == 'album'
    for number, path in enumerate(result.files, 1):
        info = tags.read_tags(path)
        assert info.fields['album'] == 'My Album' and info.fields['track'] == f'{number}/3'
        assert info.fields['album_artist'] == 'Fixture Artist' and guard.is_own(path)
    assert all(not r.use_history and r.playlist == logic.PLAYLIST_VIDEO and r.thumbnail for r in calls)
    assert ('first', 'Downloaded') in updates and ('first', 'Done') in updates
    assert [i.status for i in result.items] == ['Done'] * 3
    assert not [p for p in (guard.root / 'Albums').rglob('.multitool-*')]


def test_album_cover_goes_into_every_song(guard, fake_site, fixture_dir):
    _, calls = fake_site
    cover = (fixture_dir / 'red.jpg').read_bytes()
    result = logic.download_album(album('a', 'b-mp3', cover=cover), guard)
    assert not any(r.thumbnail for r in calls)            # the site's thumbnails aren't even fetched
    for path in result.files:
        assert tags.read_tags(path).cover_count == 1 and tags.read_cover(path)[0] == cover


def test_album_cover_in_another_image_format(guard, fake_site, tmp_path):
    bmp = tmp_path / 'cover.bmp'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=green:s=40x40', '-frames:v', 1, bmp)
    result = logic.download_album(album('a', cover=bmp.read_bytes()), guard)
    data, mime = tags.read_cover(result.files[0])
    assert mime == 'image/jpeg'
    with pytest.raises(MultitoolError):
        logic.download_album(album('b', cover=b'not an image at all'), guard)


def test_various_artists_and_failures(guard, fake_site):
    artists, _ = fake_site
    artists.update({'one': 'Band A', 'two': 'Band B'})
    result = logic.download_album(album('one', 'fail-me', 'two', name='Mixtape'), guard)
    assert [p.name for p in result.files] == ['01 - Band A - one.m4a', '03 - Band B - two.m4a']
    assert [tags.read_tags(p).fields['track'] for p in result.files] == ['1/3', '3/3']
    assert {tags.read_tags(p).fields['album_artist'] for p in result.files} == {'Various Artists'}
    assert result.errors == ['2. fail-me: Unavailable']
    failed = next(i for i in result.items if i.status == 'Failed')
    assert failed.title == 'fail-me' and failed.playlist_index == 2


def test_album_tags_failing_keeps_the_download(guard, fake_site, monkeypatch):
    def broken(path, guard, changes, cover, *, source=None, cancel=None):
        raise logic.TagError('disk full')

    monkeypatch.setattr(logic, 'tag_album_file', broken)
    result = logic.download_album(album('a'), guard)
    assert result.files[0].is_file() and 'album tags could not be written' in result.errors[0]
    assert result.items[0].status == 'Downloaded (album tags failed)'


def test_album_tagging_never_touches_the_audio(guard, fake_site):
    result = logic.download_album(album('a', 'b-mp3'), guard)
    for path in result.files:
        before = media.audio_fingerprint(path)
        logic.tag_album_file(path, guard, {'comment': 'again'}, None)
        assert media.audio_fingerprint(path) == before and tags.read_tags(path).fields['comment'] == 'again'


def test_an_album_song_changed_while_it_is_tagged_is_left_alone(guard, fake_site, monkeypatch):
    [path] = logic.download_album(album('a-mp3'), guard).files
    real = tags.write_tags

    def meanwhile(*args, **kwargs):
        path.write_bytes(path.read_bytes() + b'corrected elsewhere')
        return real(*args, **kwargs)
    monkeypatch.setattr(tags, 'write_tags', meanwhile)
    with pytest.raises(MultitoolError, match='changed by another program'):
        logic.tag_album_file(path, guard, {'comment': 'again'}, None)
    assert path.read_bytes().endswith(b'corrected elsewhere')


def test_album_name_folder_and_checks(guard, fake_site):
    result = logic.download_album(album('a', name='AC/DC: Live?'), guard)
    assert result.files[0].parent == guard.root / 'Albums' / 'AC_DC_ Live_'
    assert tags.read_tags(result.files[0]).fields['album'] == 'AC/DC: Live?'
    with pytest.raises(MultitoolError):
        logic.download_album(album('a', name='  '), guard)
    with pytest.raises(MultitoolError):
        logic.download_album(album(), guard)


def test_album_cancel(guard, fake_site):
    token = CancelToken()
    token.cancel()
    with pytest.raises(Cancelled):
        logic.download_album(album('a', 'b'), guard, cancel=token)
    assert not list((guard.root / 'Albums' / 'My Album').glob('*.m4a'))


def test_cancel_still_tags_the_finished_songs(guard, fake_site, monkeypatch):
    """v.8.10.0: they stay in the album folder, so they carry the album's name, number and cover."""
    token = CancelToken()
    real = logic.download

    def cancels_after_the_first(request, guard, **kw):
        if request.url.endswith('/b'):
            token.cancel()
            raise Cancelled()
        return real(request, guard, **kw)

    monkeypatch.setattr(logic, 'download', cancels_after_the_first)
    monkeypatch.setattr(logic.parallel, 'download_workers', lambda: 1)
    updates = []
    with pytest.raises(Cancelled):
        logic.download_album(album('a', 'b', 'c'), guard, cancel=token, on_update=lambda i: updates.append((i.title, i.status)))
    song, = (guard.root / 'Albums' / 'My Album').glob('*.m4a')
    fields = tags.read_tags(song).fields
    assert (fields['album'], fields['track'], fields['album_artist']) == ('My Album', '1/3', 'Fixture Artist')
    assert updates[-1] == ('a', 'Done') and not [u for u in updates if u[1] == 'Failed']


def test_an_album_retry_gets_only_the_missing_tracks_with_their_own_numbers(guard, fake_site):
    artists, calls = fake_site
    artists.update({'one': 'Band A', 'three': 'Band A', 'fail-me': 'Band B'})
    first = album('one', 'fail-me', 'three')
    result = logic.download_album(first, guard)
    assert result.missing == [2]
    before = snapshot(result.files[0].parent)
    again = logic.retry_album(first, result)
    calls.clear()
    again.tracks[1].url = 'https://site/two'                    # the site works again
    artists['two'] = 'Band B'
    second = logic.download_album(again, guard)
    assert [p.name for p in second.files] == ['02 - Band B - two.m4a'] and second.missing == [] and len(calls) == 1
    fields = tags.read_tags(second.files[0]).fields
    assert fields['track'] == '2/3' and fields['album_artist'] == 'Various Artists'     # that of the whole album
    assert before.items() <= snapshot(result.files[0].parent).items()                   # the others: untouched


def test_source_files_untouched(guard, fake_site, sources, fixture_dir):
    before = snapshot(sources)
    logic.download_album(album('a', 'b-mp3', cover=(fixture_dir / 'blue.png').read_bytes()), guard)
    assert snapshot(sources) == before


# ---------- the window ----------

@pytest.fixture
def tab(qtbot, isolated_settings):
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    widget = DownloaderTab(ctx)
    qtbot.addWidget(widget)
    return widget


def fake_listing(urls, *, playlist=None, log=None, cancel=None, report=None):
    return [logic.Listing(urls[0], 'Soulhack', [logic.AlbumTrack(f'https://soundcloud.com/forss/{s}', s)
                                                for s in ('one', 'two', 'three')])]


@pytest.mark.gui
def test_album_dialog(qtbot, tab, fixture_dir):
    from PySide6.QtCore import Qt
    from tools.downloader.album_ui import AlbumDialog
    dialog = AlbumDialog(tab, tab.ctx, [SET], lister=fake_listing)
    qtbot.addWidget(dialog)
    qtbot.waitUntil(lambda: dialog.tracks.count() == 3, timeout=10000)
    assert dialog.name.text() == 'Soulhack' and dialog.ok_button.isEnabled()
    assert dialog.name.accessibleName() == 'Album name' and dialog.tracks.accessibleName() == 'Tracks to include in the album'
    assert [b.accessibleName() for b in (dialog.up_button, dialog.down_button)] == [
        'Move the selected track up', 'Move the selected track down']                  # UX-08
    assert dialog.status.text() == '3 of 3 selected'
    assert str(tab.ctx.guard().root / 'Albums' / 'Soulhack') in dialog.where.text()
    dialog.tracks.item(1).setCheckState(Qt.CheckState.Unchecked)
    dialog.tracks.setCurrentRow(2)
    dialog._move(-1)
    assert [t.title for t in dialog.selected_tracks()] == ['one', 'three']
    assert [dialog.tracks.item(r).text() for r in range(3)] == ['01   one', '02   three', '—    two']
    assert not dialog.set_cover(b'nope') and dialog.cover is None
    assert dialog.set_cover((fixture_dir / 'red.jpg').read_bytes()) and dialog.remove_cover_button.isEnabled()
    dialog.name.clear()
    dialog._name_changed('')
    assert not dialog.ok_button.isEnabled()
    dialog.name.setText('Best of')
    dialog._name_changed('Best of')
    made = dialog.album()
    assert (made.name, [t.title for t in made.tracks]) == ('Best of', ['one', 'three']) and made.cover
    dialog._check_all(False)
    assert not dialog.ok_button.isEnabled()


@pytest.mark.gui
def test_album_dialog_fills_in_the_missing_names(qtbot, tab, in_language):
    import threading
    from tools.downloader import texts
    from tools.downloader.album_ui import AlbumDialog
    go = threading.Event()

    def listing(urls, **kw):
        infos = [{'url': NUMBER.format(n), 'playlist_index': n} for n in (1, 2)]
        return [logic.Listing(urls[0], 'Set', [logic.album_track(info, SET) for info in infos])]

    def namer(tracks, *, on_name, log, cancel):
        go.wait(10)
        on_name(tracks[0], logic.AlbumTrack(tracks[0].url, 'Dictum', 'Forss', 219))

    dialog = AlbumDialog(tab, tab.ctx, [SET], lister=listing, namer=namer)
    qtbot.addWidget(dialog)
    qtbot.waitUntil(lambda: dialog.tracks.count() == 2, timeout=10000)
    unnamed = texts.TRACK_UNNAMED.format(number=2)
    assert dialog.tracks.item(1).text() == '02   ' + texts.TRACK_NAME_LOADING.format(title=unnamed)
    assert dialog.ok_button.isEnabled()                     # nothing has to wait for the names
    dialog.tracks.setCurrentRow(1)
    dialog._move(-1)                                        # the order may change meanwhile
    go.set()
    qtbot.waitUntil(lambda: dialog.names_job is None, timeout=10000)
    assert [dialog.tracks.item(r).text() for r in range(2)] == ['01   ' + unnamed, '02   Dictum — Forss  (3:39)']


@pytest.mark.gui
def test_album_dialog_stops_waiting_when_the_names_cannot_be_read(qtbot, tab):
    from tools.downloader.album_ui import AlbumDialog

    def broken(tracks, **kw):
        raise MultitoolError('yt-dlp is missing')
    track = logic.album_track({'url': NUMBER.format(6), 'playlist_index': 6}, SET)
    dialog = AlbumDialog(tab, tab.ctx, [SET], lister=lambda *a, **kw: [logic.Listing(SET, 'Set', [track])], namer=broken)
    qtbot.addWidget(dialog)
    qtbot.waitUntil(lambda: dialog.tracks.count() == 1 and dialog.names_job is None, timeout=10000)
    assert dialog.tracks.item(0).text() == '01   Track 6'


@pytest.mark.gui
def test_album_button_runs_the_album(qtbot, tab, monkeypatch):
    from tools.downloader import ui
    seen = []

    class Accepting:
        def __init__(self, parent, ctx, urls, **kw):
            seen.append(urls)

        def exec(self):
            return ui.QDialog.DialogCode.Accepted

        def album(self):
            return logic.Album('Soulhack', [logic.AlbumTrack('https://x/1', 'one')])

    def fake_album(album, guard, on_update, log, cancel):
        item = logic.Item(id='1', title='one', status='Done', progress=100.0, playlist_index=1, n_entries=1)
        on_update(item)
        folder = guard.folder('Albums', album.name)
        path = folder / '01 - one.m4a'
        path.write_bytes(b'x')
        return logic.Result(album.name, items=[item], files=[path], kind='album')

    monkeypatch.setattr(ui, 'AlbumDialog', Accepting)
    monkeypatch.setattr(logic, 'download_album', fake_album)
    tab.start_album()
    assert 'Paste the album' in tab.summary.text() and not seen
    tab.urls.setPlainText(SET)
    tab.start_album()
    qtbot.waitUntil(lambda: tab.album_action.isEnabled() and tab.start_button.isEnabled(), timeout=10000)
    assert seen == [[SET]] and tab.urls.toPlainText() == ''
    assert tab.table.item(0, 0).text() == 'Soulhack' and tab.table.item(0, 1).text() == '1 downloaded'
    assert tab.table.item(0, 5).text() == str(Path('Albums', 'Soulhack'))     # the system's own separator
    assert len(tab.result_paths()[0]) == 1 and tab.send_button.isEnabled()


@pytest.mark.gui
def test_retry_failed_works_for_an_album(qtbot, tab, monkeypatch):
    asked = []

    def fake_album(album, guard, on_update, log, cancel):
        asked.append(album)
        if album.only:
            return logic.Result(album.name, files=[Path(__file__)], kind='album')
        return logic.Result(album.name, errors=['2. two: Unavailable', '1. one: album tags'], missing=[2], kind='album')

    monkeypatch.setattr(logic, 'download_album', fake_album)
    from tools.downloader import ui
    made = logic.Album('Soulhack', [logic.AlbumTrack(f'https://x/{n}', n) for n in ('one', 'two')])
    tab._run(['Soulhack'], [made], ui.fetch, 'Album', '')
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert not tab.retry_button.isHidden() and tab.retry_button.text() == 'Retry failed (1)'
    tab.retry_failed()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert asked[1].only == (2,) and asked[1].tracks == made.tracks and tab.retry_button.isHidden()
    assert tab.table.item(tab.url_rows[1], 0).text() == 'Soulhack'


@pytest.mark.gui
def test_open_folder_menu_opens_albums(tab, monkeypatch):
    from core.safety import current_guard
    from tools.downloader import ui
    opened = []
    monkeypatch.setattr(ui, 'open_folder', lambda path, parent=None: opened.append(path))
    next(a for a in tab.folder_button.menu.actions() if a.text() == 'Albums folder').trigger()
    albums = current_guard().root / safety.ALBUMS
    assert opened == [albums] and albums.is_dir()
