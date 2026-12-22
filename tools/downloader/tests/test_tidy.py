"""Tidy names and covers (v.8.10.0): only what is certain is corrected, the sound never changes, and a song is never lost
over its looks."""
import dataclasses
import json
import shutil
from pathlib import Path

import pytest

from conftest import ffmpeg
from core import media, tags
from core.bus import Bus
from core.errors import TagError
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import cli, logic, tidy, ui


@pytest.mark.parametrize('title, clean', [
    ('One More Time (Official Video)', 'One More Time'),
    ('Song [Official Music Video] [HD]', 'Song'),
    ('Song (Official Video) (4K Remaster)', 'Song (4K Remaster)'),
    ('Canción (Video Oficial)', 'Canción'),
    ('Song (Lyrics)', 'Song'),
    ('Song (M/V)', 'Song'),
    ('Song (feat. X) [Official Audio]', 'Song (feat. X)'),
    # everything that says something about the recording stays
    ('Song (Official Remix)', 'Song (Official Remix)'),
    ('Song (Live)', 'Song (Live)'),
    ('Song (Official Live Video)', 'Song (Official Live Video)'),
    ('Song (2011 Remaster)', 'Song (2011 Remaster)'),
    ('Song [Extended Mix]', 'Song [Extended Mix]'),
    ('Song (Radio Edit)', 'Song (Radio Edit)'),
    ('Song (Official)', 'Song (Official)'),
    ('Song (Music)', 'Song (Music)'),
    ('Song ()', 'Song ()'),
    ('(Official Video)', '(Official Video)'),           # nothing would be left
])
def test_only_advertising_leaves_a_title(title, clean):
    assert tidy.clean_title(title) == clean


@pytest.mark.parametrize('title, channel, found', [
    ('Daft Punk - One More Time', 'DaftPunkVEVO', ('Daft Punk', 'One More Time')),
    ('Daft Punk – Around the World - Live', 'Daft Punk', ('Daft Punk', 'Around the World - Live')),
    ('Daft Punk feat. Pharrell - Get Lucky', 'Daft Punk', ('Daft Punk feat. Pharrell', 'Get Lucky')),
    ('Beyoncé - Halo', 'beyonceVEVO', ('Beyoncé', 'Halo')),
    ('Café Tacvba y Zoé - Eres', 'Café Tacvba Oficial', ('Café Tacvba y Zoé', 'Eres')),
    # not certain: nothing is taken for an artist
    ('Interview with Daft Punk - Part 1', 'Daft Punk', ('', 'Interview with Daft Punk - Part 1')),
    ('Part 1 - Intro', 'Some Radio', ('', 'Part 1 - Intro')),
    ('One More Time - Daft Punk', 'Daft Punk', ('', 'One More Time - Daft Punk')),
    ('Artist - Song', 'A Label', ('', 'Artist - Song')),
    ('Jay-Z', 'Jay', ('', 'Jay-Z')),
    ('- Song', '', ('', '- Song')),
])
def test_the_artist_comes_out_of_the_title_only_when_the_channel_has_that_name(title, channel, found):
    assert tidy.split_title(title, (channel,)) == found


def test_names_and_dates_from_what_the_site_says():
    song = tidy.names({'title': 'Daft Punk - One More Time (Official Video)', 'uploader': 'DaftPunkVEVO'})
    assert (song.artist, song.title) == ('Daft Punk', 'One More Time')
    assert song.changes == {'artist': 'Daft Punk', 'title': 'One More Time'} and song.renamed
    # YouTube Music: the site names artist, song and release date itself
    song = tidy.names({'title': 'Never Gonna Give You Up', 'track': 'Never Gonna Give You Up', 'artist': 'Rick Astley',
                       'uploader': 'Rick Astley', 'release_date': '19871112'})
    assert song.changes == {'date': '1987-11-12'} and not song.renamed
    assert tidy.names({'title': 'S', 'uploader': 'U', 'release_year': 1987}).changes == {'date': '1987'}
    assert tidy.names({'title': 'Song', 'uploader': 'Zoé - Topic'}).changes == {'artist': 'Zoé'}
    guest = tidy.names({'title': 'Daft Punk feat. Pharrell - Get Lucky (Official Audio)', 'artist': 'Daft Punk'})
    assert (guest.artist, guest.title) == ('Daft Punk', 'Daft Punk feat. Pharrell - Get Lucky')      # the guest stays
    label = tidy.names({'title': 'Artist - Song', 'uploader': 'A Label', 'upload_date': '20210101'})
    assert not label.changes and not label.renamed
    assert tidy.file_name(song, '01 - ', '.m4a') == '01 - Rick Astley - Never Gonna Give You Up.m4a'
    assert tidy.file_name(tidy.Tidied('A/B', 'What? "x"'), '', '.mp3') == 'A⧸B - What？ ＂x＂.mp3'


INFO = {'title': 'Daft Punk - One More Time (Official Video)', 'uploader': 'DaftPunkVEVO', 'extractor_key': 'Youtube',
        'categories': ['Music']}


@pytest.fixture
def song(guard, fixture_dir, tmp_path):
    """make(size, ext): a song with a cover of that size, as yt-dlp leaves it in the temp folder."""
    with guard.workspace('Downloads') as temp:
        def make(size='1280x720', ext='m4a'):
            picture = tmp_path / f'{size}.jpg'
            ffmpeg('-f', 'lavfi', '-i', f'color=c=red:s={size}', '-frames:v', 1, picture)
            path = temp / f'x-{size}-{ext}' / f'DaftPunkVEVO - Daft Punk - One More Time (Official Video).{ext}'
            path.parent.mkdir()
            shutil.copy(fixture_dir / f'tone.{ext}', path)
            tags.write_tags(path, guard, {'title': INFO['title'], 'artist': 'DaftPunkVEVO', 'comment': 'https://y/x',
                                          'date': '20210506'}, cover=picture.read_bytes())
            return path
        yield make


@pytest.mark.parametrize('ext', ['m4a', 'mp3', 'flac', 'opus'])
def test_a_music_video_gets_its_names_and_a_square_cover(guard, song, ext):
    path = song(ext=ext)
    sound = media.audio_fingerprint(path)
    done = tidy.tidy_song(path, {**INFO, 'release_date': '20001113'}, guard)
    assert done.name == f'Daft Punk - One More Time.{ext}' and done.parent == path.parent
    info = tags.read_tags(done)
    assert (info.fields['artist'], info.fields['title']) == ('Daft Punk', 'One More Time')
    assert info.fields['date'].replace('-', '') == '20001113' and info.fields['comment'] == 'https://y/x'
    assert logic._image_size(tags.read_cover(done)[0]) == (720, 720) and info.cover_count == 1
    assert media.audio_fingerprint(done) == sound


@pytest.mark.parametrize('size, change', [
    ('720x720', {}), ('640x480', {}),                                   # not a 16:9 picture
    ('1280x720', {'categories': ['Education']}),                        # not music
    ('1280x720', {'extractor_key': 'Vimeo'}),
])
def test_other_covers_stay_as_they_are(guard, song, size, change):
    path = song(size)
    before = tags.read_cover(path)
    assert tags.read_cover(tidy.tidy_song(path, {**INFO, **change}, guard)) == before


def test_an_albums_chosen_cover_is_not_looked_at_and_its_number_stays(guard, song):
    done = tidy.tidy_song(song(), INFO, guard, prefix='03 - ', cover=False)
    assert done.name == '03 - Daft Punk - One More Time.m4a'
    assert logic._image_size(tags.read_cover(done)[0]) == (1280, 720)


def test_nothing_to_correct_means_the_same_bytes_and_name(guard, song):
    path = song('720x720')
    before = path.read_bytes()
    done = tidy.tidy_song(path, {'title': 'Whatever', 'uploader': 'Someone'}, guard)
    assert done == path and path.read_bytes() == before
    assert tidy.tidy_song(path, {}, guard) == path


def test_a_failing_step_leaves_the_song_as_it_came(guard, song, monkeypatch):
    path, logged = song(), []
    before = path.read_bytes()

    def broken(*args, **kw):
        raise TagError('odd file')
    monkeypatch.setattr(tidy.tags, 'write_tags', broken)
    assert tidy.tidy_song(path, INFO, guard, log=logged.append) == path
    assert path.read_bytes() == before and 'odd file' in logged[0]


# ---------- in a download ----------

def test_a_download_is_tidied_only_when_asked_and_only_for_songs(guard, monkeypatch, fixture_dir):
    def stream(args, on_stdout=None, **kw):
        target = Path(args[args.index('-P') + 1].split(':', 1)[1]) / 'ArtistVEVO - Artist - One (Official Video).m4a'
        on_stdout('MT_ITEM ' + json.dumps({'id': 'one', 'title': 'Artist - One (Official Video)',
                                           'uploader': 'ArtistVEVO', 'extractor_key': 'Youtube'}))
        shutil.copy(fixture_dir / 'tone.m4a', target)
        on_stdout('MT_FILE ' + json.dumps(str(target)))
        return 0
    monkeypatch.setattr(logic.proc, 'stream', stream)
    plain = logic.Request('https://site/a', use_history=False, new_copy=True)
    names = [logic.download(dataclasses.replace(plain, **change), guard).files[0].name
             for change in ({}, {'tidy': True}, {'tidy': True, 'mode': 'video'})]
    raw = 'ArtistVEVO - Artist - One (Official Video)'
    assert names == [f'{raw}.m4a', 'Artist - One.m4a', f'{raw}.m4a']       # (videos have their own folder)
    done = guard.folder('Downloads') / names[1]
    assert tags.read_tags(done).fields['title'] == 'One' and tags.read_tags(done).fields['artist'] == 'Artist'


def test_a_song_saved_under_its_old_name_is_still_found(guard, monkeypatch, fixture_dir):
    """Saved before tidying existed (or with it off), and the history is gone: not saved a second time."""
    from tools.downloader.publish import Publisher
    link = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
    old = guard.folder('Downloads') / 'VEVO - Song (Official Video).m4a'
    shutil.copy(fixture_dir / 'tone.m4a', old)
    guard.record(old, source=link)
    with guard.workspace('Downloads') as temp:
        path = temp / 'Song.m4a'
        shutil.copy(fixture_dir / 'tone.m4a', path)
        publisher = Publisher(guard, temp, guard.folder('Downloads'), link, audio=True, always_new=False)
        assert publisher.save(path, link, 'dQw4w9WgXcQ', untidied=old.name) is None


def test_the_command_line_has_the_same_choice(monkeypatch, isolated_settings):
    asked = []
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: asked.append(request.tidy) or logic.Result('u'))
    cli.main(['https://site/a'])
    cli.main(['--no-tidy', 'https://site/a'])
    logic.save_options(tidy=False)
    cli.main(['https://site/a'])
    assert asked == [True, False, False]


@pytest.mark.gui
def test_the_page_has_the_choice_and_remembers_it(qtbot, isolated_settings, monkeypatch, in_language):
    def make_tab():
        widget = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
        qtbot.addWidget(widget)
        return widget
    tab = make_tab()
    asked = []
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: asked.append(request.tidy) or logic.Result('u'))
    assert tab.tidy.isChecked()                             # on at first
    for wanted in (True, False):
        tab.tidy.setChecked(wanted)
        tab.urls.setPlainText('https://site/a')
        tab.start()
        qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert asked == [True, False] and make_tab().tidy.isChecked() is False
    tab.mode_switch.buttons['video'].click()
    assert not tab.tidy.isEnabled()                         # songs only


def test_a_song_that_cannot_get_its_tidied_name_keeps_the_old_one(guard, song, monkeypatch):
    """A virus scanner holds the new file for a moment, and only its name was to change."""
    path, logged = song('720x720'), []

    def held(self, target):
        raise PermissionError(13, 'in use', str(self))
    monkeypatch.setattr(tidy.Path, 'rename', held)
    info = {'title': 'One: Two', 'uploader': 'Someone'}
    monkeypatch.setattr(tidy, 'names', lambda info: tidy.Tidied('Someone', 'One', {}, True))
    assert tidy.tidy_song(path, info, guard, log=logged.append) == path
    assert path.is_file() and 'in use' in logged[0]
