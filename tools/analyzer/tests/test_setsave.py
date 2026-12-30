"""Saving a DJ set as a folder (setsave.py): numbered copies in order, tags, playlist and track list; the songs untouched."""
from __future__ import annotations

import errno
import hashlib
import shutil

import pytest

from core import media, playlist, proc, safety, tags
from core.errors import Cancelled, MultitoolError
from core.safety import OutputGuard
from tools.analyzer import logic, setlist, setsave, tagging, texts


@pytest.fixture
def guard(tmp_path):
    return OutputGuard(tmp_path / 'Output')


@pytest.fixture
def crate(tmp_path, fixture_dir):
    """crate('mp3', 'flac', …): a song of each kind as in a set, with title and artist."""
    folder = tmp_path / 'My music'
    folder.mkdir()

    def make(*kinds, **more):
        songs = []
        for number, kind in enumerate(kinds, 1):
            path = folder / f'original {number}.{kind}'
            shutil.copy(fixture_dir / f'tone.{kind}', path)
            found = logic.Result(path, bpm=118.0 + 2 * number, camelot=f'{number}A', key='A minor', beat_strength=0.9, key_score=0.9, key_margin=0.9)
            songs.append(setlist.song(path, found, title=f'Title {number}', artist='Somebody', seconds=2.0, **more))
        return songs
    return make


def snapshot(songs):
    return {song.path: (hashlib.sha256(song.path.read_bytes()).hexdigest(), song.path.stat().st_mtime_ns) for song in songs}


def test_the_folder_of_a_set(guard, crate):
    songs = crate('mp3', 'flac', 'm4a', 'wav')
    before = snapshot(songs)
    saved = setsave.save(setsave.plan(songs).items, 'Saturday', guard)
    assert saved.folder == guard.root / safety.DJ_SETS / 'Saturday' and not saved.failed
    assert sorted(path.name for path in saved.folder.iterdir()) == [
        '01 - 1A - 120 - Somebody - Title 1.mp3', '02 - 2A - 122 - Somebody - Title 2.flac', '03 - 3A - 124 - Somebody - Title 3.m4a',
        '04 - 4A - 126 - Somebody - Title 4.wav', 'Saturday.m3u8', f'{texts.SETSAVE_TRACK_LIST}.html']
    for number, (song, path) in enumerate(saved.files, 1):
        fields = tags.read_tags(path).fields
        assert (fields['bpm'], fields['key']) == (str(118 + 2 * number), 'Am')
        assert tags.split_number(fields['track']) == (number, 4)
        assert media.audio_fingerprint(path) == media.audio_fingerprint(song.path)
        assert guard.is_own(path) and guard.unchanged_since_recorded(path)
    assert snapshot(songs) == before                                    # the originals: not a byte, not a date
    assert not [p for p in (guard.root / safety.DJ_SETS).iterdir() if p.name.startswith(safety.WORKSPACE_PREFIX)]


def test_the_playlist_works_wherever_the_folder_goes(guard, crate, tmp_path):
    saved = setsave.save(setsave.plan(crate('mp3', 'flac')).items, 'Set', guard)
    stick = tmp_path / 'USB stick' / 'Sets'
    shutil.copytree(saved.folder, stick)
    lines = [line for line in (stick / 'Set.m3u8').read_text('utf-8').splitlines() if not line.startswith('#')]
    assert lines == [path.name for _song, path in saved.files]          # names only: no folder, no drive
    assert playlist.read(stick / 'Set.m3u8').files == [stick / name for name in lines]


def test_the_files_are_written_in_the_order_of_the_set(guard, crate, monkeypatch):
    names, real = [], OutputGuard.finalize
    monkeypatch.setattr(OutputGuard, 'finalize', lambda self, temp, folder, name, **more: names.append(name) or real(self, temp, folder, name, **more))
    setsave.save(setsave.plan(crate(*['mp3'] * 12)).items, 'Set', guard, workers=4)
    assert [name[:2] for name in names[:12]] == [f'{n:02}' for n in range(1, 13)]


def test_the_key_as_a_camelot_code(guard, crate):
    saved = setsave.save(setsave.plan(crate('mp3')).items, 'Set', guard, key_style=tagging.CAMELOT)
    assert tags.read_tags(saved.files[0][1]).fields['key'] == '1A'


def test_never_over_another_set(guard, crate):
    songs = crate('mp3')
    first = setsave.save(setsave.plan(songs).items, 'Set', guard)
    second = setsave.save(setsave.plan(songs).items, 'Set', guard)
    assert (first.folder.name, second.folder.name) == ('Set', 'Set (1)') and (second.folder / 'Set (1).m3u8').is_file()


@pytest.mark.parametrize('name', ['CON', '../../elsewhere', 'a/b:c*?', '   ', '..', 'x' * 400])
def test_any_name_stays_inside_the_output_folder(guard, crate, name):
    saved = setsave.save(setsave.plan(crate('mp3')).items, name, guard)
    assert saved.folder.parent == guard.root / safety.DJ_SETS and saved.folder.is_dir()


def test_names_of_songs():
    def song(title, artist='', bpm=128.0, code='8A'):
        return setlist.song('x.mp3', logic.Result('x.mp3', bpm=bpm, camelot=code, key='A minor'), title=title, artist=artist)
    assert setsave.file_name(1, 9, song('One', 'Me'), '.mp3') == '01 - 8A - 128 - Me - One.mp3'
    assert setsave.file_name(7, 120, song('One', bpm=127.5), '.flac') == '007 - 8A - 127.5 - One.flac'
    assert setsave.file_name(2, 9, song('AC/DC: "Live"?', bpm=None, code=''), '.mp3') == '02 - AC_DC_ _Live__.mp3'
    assert len(setsave.file_name(1, 9, song('x' * 500, 'y' * 300), '.mp3')) <= setsave.LONGEST_NAME + 4
    assert setsave.file_name(1, 9, song('Nueve Lunas ñ é 夜に', 'Ana'), '.mp3') == '01 - 8A - 128 - Ana - Nueve Lunas ñ é 夜に.mp3'


def test_what_is_gone_is_left_out_and_the_numbers_close_up(guard, crate):
    songs = crate('mp3', 'mp3', 'mp3')
    songs[1].path.unlink()
    plan = setsave.plan(songs, root=guard.root.parent)
    assert plan.missing == [songs[1]] and [item.number for item in plan.items] == [1, 2] and plan.items[1].name.startswith('02 - 3A')
    assert plan.fits and plan.bytes == sum(song.path.stat().st_size for song in (songs[0], songs[2]))


def test_a_drive_without_room_is_seen_before(guard, crate, monkeypatch):
    songs = crate('mp3')
    monkeypatch.setattr(setsave.shutil, 'disk_usage', lambda _path: type('Usage', (), {'free': 1000})())
    assert not setsave.plan(songs, root=guard.root.parent).fits


def test_files_that_players_may_not_open_can_become_mp3s(guard, crate):
    songs = crate('opus', 'mp3')
    before = snapshot(songs)
    assert setsave.plan(songs).unusual == 1 and setsave.plan(songs).items[0].name.endswith('.opus')
    saved = setsave.save(setsave.plan(songs, to_mp3=True).items, 'Set', guard)
    made = saved.files[0][1]
    assert made.name == '01 - 1A - 120 - Somebody - Title 1.mp3'
    info = media.probe(made)
    assert media.audio_streams(info)[0]['codec_name'] == 'mp3' and abs(media.duration(info) - media.duration(media.probe(songs[0].path))) < 0.2
    assert tags.read_tags(made).fields['bpm'] == '120' and any(texts.SETSAVE_AS_MP3 in note for note in saved.notes)
    assert snapshot(songs) == before


def test_one_damaged_song_does_not_stop_the_others(guard, crate, monkeypatch):
    songs = crate('mp3', 'flac', 'mp3')
    real = OutputGuard.copy_in

    def copy(self, source, *more):
        if source == songs[1].path:
            raise PermissionError(errno.EACCES, 'in use', str(source))
        return real(self, source, *more)
    monkeypatch.setattr(OutputGuard, 'copy_in', copy)
    saved = setsave.save(setsave.plan(songs).items, 'Set', guard)
    assert [song for song, _path in saved.files] == [songs[0], songs[2]]
    assert saved.failed[0][0] is songs[1] and saved.failed[0][1]


def test_tags_that_cannot_be_written_leave_an_untouched_copy(guard, crate, monkeypatch):
    songs = crate('mp3')

    def refuse(*_a, **_k):
        raise MultitoolError('no')
    monkeypatch.setattr(setsave, 'edit_copy', refuse)
    saved = setsave.save(setsave.plan(songs).items, 'Set', guard)
    assert saved.files[0][1].read_bytes() == songs[0].path.read_bytes() and 'no' in saved.notes[0]


def test_a_full_drive_leaves_no_folder(guard, crate, monkeypatch):
    songs = crate('mp3', 'mp3')

    def full(self, source, *more):
        raise OSError(errno.ENOSPC, 'full', str(source))
    monkeypatch.setattr(OutputGuard, 'copy_in', full)
    with pytest.raises(MultitoolError):
        setsave.save(setsave.plan(songs).items, 'Set', guard)
    assert list((guard.root / safety.DJ_SETS).iterdir()) == []


def test_cancel_leaves_nothing(guard, crate):
    token = proc.CancelToken()
    with pytest.raises(Cancelled):
        setsave.save(setsave.plan(crate(*['mp3'] * 6)).items, 'Set', guard, cancel=token, workers=1,
                     progress=lambda done, total, name: done == 2 and token.cancel())
    assert list((guard.root / safety.DJ_SETS).iterdir()) == []


def test_the_track_list(in_language, crate):
    songs = crate('mp3', 'mp3')
    from dataclasses import replace
    songs[0] = replace(songs[0], title='<b>One</b> & "Two"')
    page = setsave.track_list('My <set>', [(song, song.path) for song in songs])
    assert '&lt;b&gt;One&lt;/b&gt; &amp; &quot;Two&quot;' in page and '<b>One' not in page and '<title>My &lt;set&gt;</title>' in page
    assert texts.CHANGE_WORDS['good'] in page and logic.short_key('A minor') in page and '0:02' in page
    assert 'http' not in page.replace('<!DOCTYPE html>', '')            # nothing from the internet


# ----- found by a review before v.8.27.0 -----

def test_a_drive_that_fills_up_while_the_folder_is_filled_leaves_nothing(guard, crate, monkeypatch):
    real, count = OutputGuard.finalize, []

    def fills(self, temp, folder, name, **more):
        count.append(name)
        if len(count) == 3:
            raise OSError(errno.ENOSPC, 'full', name)
        return real(self, temp, folder, name, **more)
    monkeypatch.setattr(OutputGuard, 'finalize', fills)
    with pytest.raises(OSError):
        setsave.save(setsave.plan(crate(*['mp3'] * 4)).items, 'Set', guard)
    assert list((guard.root / safety.DJ_SETS).iterdir()) == [] and guard.entries() == []


def test_cancel_while_the_folder_is_filled_leaves_nothing(guard, crate, monkeypatch):
    token, real = proc.CancelToken(), OutputGuard.finalize
    monkeypatch.setattr(OutputGuard, 'finalize', lambda self, *a, **k: (real(self, *a, **k), token.cancel())[0])
    with pytest.raises(Cancelled):
        setsave.save(setsave.plan(crate('mp3', 'mp3')).items, 'Set', guard, cancel=token)
    assert list((guard.root / safety.DJ_SETS).iterdir()) == []


def test_somebody_elses_file_in_the_folder_is_not_deleted(guard, crate, monkeypatch):
    real = setsave._write

    def write(guard_, work, folder, *more):
        (folder / 'mine.txt').write_text('keep')
        raise OSError(errno.EACCES, 'no')
    monkeypatch.setattr(setsave, '_write', write)
    with pytest.raises(OSError):
        setsave.save(setsave.plan(crate('mp3')).items, 'Set', guard)
    assert [path.name for path in (guard.root / safety.DJ_SETS / 'Set').iterdir()] == ['mine.txt'] and real


def test_a_read_only_song_is_saved_with_its_tags(guard, crate):
    songs = crate('mp3')
    songs[0].path.chmod(0o444)
    try:
        saved = setsave.save(setsave.plan(songs).items, 'Set', guard)
    finally:
        songs[0].path.chmod(0o644)
    assert not saved.failed and not saved.notes and tags.read_tags(saved.files[0][1]).fields['bpm'] == '120'


def test_a_name_with_a_broken_letter(guard, crate):
    from dataclasses import replace
    songs = [replace(crate('mp3')[0], title='odd \ud800 name')]
    saved = setsave.save(setsave.plan(songs).items, 'Set', guard)
    assert len(list(saved.folder.iterdir())) == 3
