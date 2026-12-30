"""Library & Tags logic: batch editing, ordering, saving copies, Apple Music and Spotify exports.

Covers what the old Audio Tagger's PowerShell checks covered (covers, clear art, clear
metadata, empty tags, genre, preview sort, reorder, Apple export and lengths, MP3 length)
plus the Spotify export. Every test proves the source files were not changed.
"""
import shutil
from pathlib import Path

import pytest
from mutagen import id3, mp4
from mutagen.flac import FLAC

from conftest import FORMATS, ffmpeg, snapshot
from core import media, safety, tags
from core.errors import TagError
from core.proc import CancelToken
from tools.library import logic, texts

ALL = list(FORMATS)


def track(path, **fields) -> logic.Track:
    t = logic.load_track(path)
    t.current.update(fields)
    return t


def fake(name, **fields) -> logic.Track:
    base = {key: '' for key in tags.FIELD_KEYS}
    base.update(fields)
    return logic.Track(path=Path(name), format='MP3', kind='id3', can_explicit=True,
                       original=dict(base), current=dict(base))


# ---------- loading ----------

def test_collect_expands_folders_and_skips_unsupported(sources, tmp_path):
    nested = sources / 'Album' / 'CD1'
    nested.mkdir(parents=True)
    shutil.copy(sources / 'tone.mp3', nested / '01 one.mp3')
    (sources / 'cover.txt').write_text('x')          # inside a folder: ignored silently
    (tmp_path / 'notes.txt').write_text('x')         # picked by name: reported
    files, skipped, from_folder = logic.collect([sources, sources / 'tone.flac', tmp_path / 'notes.txt',
                                                 tmp_path / 'missing.mp3'])
    names = [f.name for f in files]
    assert from_folder and '01 one.mp3' in names and names.count('tone.flac') == 1
    assert not any(n.endswith(('.jpg', '.png', '.txt')) for n in names)
    assert any('notes.txt' in s for s in skipped) and any('missing.mp3' in s for s in skipped)


@pytest.mark.parametrize('fmt', ALL)
def test_load_reads_every_format(sources, fmt):
    t = logic.load_track(sources / f'tone.{fmt}')
    assert t.format and not t.changed
    t.current['title'] = 'Changed'
    assert t.changed and t.changes() == {'title': 'Changed'}
    t.revert()
    assert not t.changed


# ---------- batch editing ----------

def test_keep_shows_for_differences_and_restores_each_value():
    a, b = fake('a.mp3', artist='A', album='Same'), fake('b.mp3', artist='B', album='Same')
    assert logic.shared_value([a, b], 'artist') == logic.KEEP_TEXT
    assert logic.shared_value([a, b], 'album') == 'Same'
    snap = {id(a): dict(a.current), id(b): dict(b.current)}
    logic.apply_edit([a, b], 'artist', 'Both', snap)
    assert a.current['artist'] == b.current['artist'] == 'Both'
    logic.apply_edit([a, b], 'artist', logic.KEEP_TEXT, snap)
    assert (a.current['artist'], b.current['artist']) == ('A', 'B')
    assert not a.changed and not b.changed


def test_explicit_skips_files_apple_music_does_not_read_it_from():
    m4a, mp3, wma = fake('a.m4a'), fake('b.mp3'), fake('c.wma')
    m4a.kind, wma.can_explicit = 'mp4', False
    logic.apply_edit([m4a, mp3, wma], 'explicit', 'Explicit', {})
    assert [t.current['explicit'] for t in (m4a, mp3, wma)] == ['Explicit', '', '']
    assert logic.shared_value([m4a], 'explicit') == 'Explicit'


def test_genre_preset_and_empty_value_removes_tag(sources, guard):
    t = track(sources / 'tone.mp3')
    logic.apply_edit([t], 'genre', logic.GENRES[0], {})
    logic.apply_edit([t], 'album', '', {})
    saved = logic.save_track(t, guard)
    assert saved.fields['genre'] == 'Hip-Hop/Rap' and saved.fields['album'] == ''
    assert saved.fields['title'] == 'Fixture Title'


# ---------- ordering ----------

def test_album_order_uses_tags_then_filename_numbers():
    tracks = [fake('x/10 ten.mp3', album='B'), fake('x/2 two.mp3', album='B'), fake('x/song.mp3', album='B'),
              fake('y.mp3', album='A', track='3/12'), fake('z.mp3', album='A', track='1/12'),
              fake('d2.mp3', album='A', disc='2', track='1')]
    order = [t.path.name for t in logic.album_order(tracks)]
    assert order == ['z.mp3', 'y.mp3', 'd2.mp3', '2 two.mp3', '10 ten.mp3', 'song.mp3']


def test_track_column_sorts_numerically():
    tracks = [fake('a.mp3', track='10'), fake('b.mp3', track='9/12'), fake('c.mp3', track='')]
    assert [t.path.name for t in sorted(tracks, key=logic.column_key('track'))] == ['b.mp3', 'a.mp3', 'c.mp3']
    assert [t.path.name for t in sorted(tracks, key=logic.column_key('file'))] == ['a.mp3', 'b.mp3', 'c.mp3']


def names(tracks):
    return [t.path.stem for t in tracks]


def test_file_names_sort_with_their_numbers_as_numbers():
    tracks = [fake(f'{n}.mp3') for n in ('Song 10', 'Song 2', 'song 1', 'x²3')]
    wanted = ['song 1', 'Song 2', 'Song 10', 'x²3']
    assert names(logic.sort_by_column(tracks, 'file')) == names(logic.album_order(tracks)) == wanted
    assert names(logic.sort_by_column(tracks, 'file', True)) == wanted[::-1]


def test_songs_without_a_value_come_last_in_both_directions():
    tracks = [fake('no.mp3'), fake('b.mp3', title='B', track='2'), fake('a.mp3', title='a', track='1')]
    for column in ('title', 'track'):
        assert names(logic.sort_by_column(tracks, column)) == ['a', 'b', 'no']
        assert names(logic.sort_by_column(tracks, column, True)) == ['b', 'a', 'no']


def test_sorting_by_track_keeps_the_discs_apart():
    tracks = [fake(f'{d}{n}.mp3', disc=f'{d}/2', track=f'{n}/12') for n in (1, 2) for d in (2, 1)]
    assert names(logic.sort_by_column(tracks, 'track')) == ['11', '12', '21', '22']


def test_reorder_moves_a_block_and_renumbers_per_album():
    a1, a2, a3 = (fake(f'a{i}.mp3', album='A', track=f'{i}/3') for i in (1, 2, 3))
    b1, b2 = fake('b1.mp3', album='B', track='1'), fake('b2.mp3', album='B', track='2')
    tracks = [a1, a2, a3, b1, b2]
    tracks = logic.move_block(tracks, [a3], 0)
    assert [t.path.stem for t in tracks] == ['a3', 'a1', 'a2', 'b1', 'b2']
    tracks = logic.move_block(tracks, [b1], len(tracks))
    changed = logic.renumber(tracks)
    assert [(t.path.stem, t.current['track']) for t in tracks] == [
        ('a3', '1/3'), ('a1', '2/3'), ('a2', '3/3'), ('b2', '1'), ('b1', '2')]
    assert set(map(id, changed)) == {id(a3), id(a1), id(a2), id(b2), id(b1)}


def test_renumbering_leaves_other_albums_and_unnumbered_singles_alone():
    """v.8.10.0: moving one song numbered every album and single in the list again."""
    a1, a2 = fake('a1.mp3', album='A', track='2/2'), fake('a2.mp3', album='A', track='1/2')
    b1, b2 = fake('b1.mp3', album='B', track='4/20'), fake('b2.mp3', album='B', track='9/20')
    single = fake('s.mp3')
    tracks = [a1, b1, a2, b2, single]
    assert logic.renumber(tracks, [a1]) == [a1, a2]
    assert [t.current.get('track', '') for t in tracks] == ['1/2', '4/20', '2/2', '9/20', '']
    s1, s2, s3 = fake('1.mp3', track='2'), fake('2.mp3'), fake('3.mp3', track='1')      # singles: only numbered ones count
    assert logic.renumber([s1, s2, s3], [s2]) == [s1, s3]
    assert [t.current.get('track', '') for t in (s1, s2, s3)] == ['1', '', '2']


def test_snapshot_keeps_the_keep_marker():
    t = fake('a.mp3')
    assert t.snapshot().cover is tags.KEEP and not t.snapshot().changed


def test_number_tracks_keeps_totals():
    tracks = [fake('a.mp3', track='7/9'), fake('b.mp3'), fake('c.mp3', track='x')]
    logic.number_tracks(tracks)
    assert [t.current['track'] for t in tracks] == ['1/9', '2', '3']


# ---------- saving ----------

@pytest.mark.parametrize('fmt', ALL)
def test_save_makes_a_tagged_copy_and_leaves_source_alone(sources, guard, fmt):
    before = snapshot(sources)
    source = sources / f'tone.{fmt}'
    audio = media.audio_fingerprint(source)
    t = track(source, title='New Title', artist='New Artist', track='4/10', explicit='Explicit')
    t.cover = (sources / 'red.jpg').read_bytes()
    saved = logic.save_track(t, guard)
    assert snapshot(sources) == before
    assert saved.path.parent == guard.root / safety.TAGGED and saved.path.name == source.name
    assert not saved.in_place and guard.is_own(saved.path)
    info = tags.read_tags(saved.path)
    assert info.fields['title'] == 'New Title' and info.fields['album'] == t.original['album']
    assert info.cover_count == 1
    if info.can_explicit:
        assert info.fields['explicit'] == 'Explicit'
    assert media.audio_fingerprint(saved.path) == audio

    # Later edits update that copy in place instead of making another one.
    logic.apply_saved(t, saved)
    t.current['title'] = 'Second'
    again = logic.save_track(t, guard)
    assert again.in_place and again.path == saved.path
    assert len(list((guard.root / safety.TAGGED).glob(f'*.{fmt}'))) == 1
    assert tags.read_tags(saved.path).fields['title'] == 'Second'


@pytest.mark.parametrize('fmt', ALL)
def test_clear_all_metadata_and_cover(sources, guard, fmt):
    source = sources / f'tone.{fmt}'
    t = track(source)
    t.cover = (sources / 'blue.png').read_bytes()
    first = logic.save_track(t, guard)
    assert first.cover_count == 1
    logic.apply_saved(t, first)
    logic.clear_metadata([t])
    assert t.changed
    cleared = logic.save_track(t, guard)
    assert cleared.cover_count == 0 and not any(cleared.fields.values())
    assert media.audio_fingerprint(cleared.path) == media.audio_fingerprint(source)


def test_remove_cover_only(sources, guard):
    t = track(sources / 'tone.flac')
    logic.set_cover([t], (sources / 'red.jpg').read_bytes())
    logic.apply_saved(t, logic.save_track(t, guard))
    assert logic.cover_label(t) == texts.COVER_YES
    logic.remove_cover([t])
    assert logic.cover_label(t) == texts.COVER_REMOVED and logic.preview_cover(t)[0] is None
    saved = logic.save_track(t, guard)
    assert saved.cover_count == 0 and saved.fields['title'] == 'Fixture Title'


def test_bad_values_and_images_are_refused(sources, guard):
    t = track(sources / 'tone.mp3', track='three')
    with pytest.raises(TagError):
        logic.save_track(t, guard)
    with pytest.raises(TagError):
        logic.set_cover([t], b'GIF89a not allowed')
    assert not list((guard.root / safety.TAGGED).glob('*.mp3'))


# ---------- exports ----------

def _apple_atoms(path):
    return mp4.MP4(path).tags


@pytest.mark.parametrize('fmt', ['flac', 'mp3', 'wav', 'ogg', 'opus', 'aiff', 'wma'])
def test_apple_export(sources, guard, fmt):
    before = snapshot(sources)
    t = track(sources / f'tone.{fmt}', title='Song', album_artist='Band', genre='Pop', explicit='')
    t.cover = (sources / 'red.jpg').read_bytes()
    result = logic.export_track(t, logic.APPLE, guard, explicit=True)
    assert snapshot(sources) == before
    assert result.path.parent == guard.root / safety.APPLE and result.path.suffix == '.m4a'
    stream = media.first_audio(media.probe(result.path))
    assert stream['codec_name'] == 'aac'
    atoms = _apple_atoms(result.path)
    assert atoms['rtng'] == [1] and atoms['\xa9nam'] == ['Song'] and atoms['aART'] == ['Band']
    assert len(atoms['covr']) == 1
    assert abs(media.decoded_samples(result.path) / int(stream['sample_rate']) - 2.0) < logic.LENGTH_TOLERANCE


def test_apple_export_copies_aac_and_respects_unticked_explicit(sources, guard):
    t = track(sources / 'tone.m4a', explicit='Clean')
    result = logic.export_track(t, logic.APPLE, guard, explicit=False)
    assert any('copied as-is' in n for n in result.notes)
    assert media.packet_fingerprint(result.path) == media.packet_fingerprint(sources / 'tone.m4a')
    assert tags.read_tags(result.path).fields['explicit'] == 'Clean'
    # No cover in the source and none set: none in the export.
    assert tags.read_tags(result.path).cover_count == 0


def test_spotify_export(sources, guard):
    # A wide PNG cover must come out as one square JPEG.
    wide = sources / 'wide.png'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=green:s=320x180', '-frames:v', 1, wide)
    t = track(sources / 'tone.flac', title='Track', artist='Artist', date='2024-05-31')
    t.cover = wide.read_bytes()
    before = snapshot(sources)
    result = logic.export_track(t, logic.SPOTIFY, guard, explicit=True)
    assert snapshot(sources) == before
    assert result.path.parent == guard.root / safety.SPOTIFY and result.path.suffix == '.mp3'
    stream = media.first_audio(media.probe(result.path))
    assert stream['codec_name'] == 'mp3' and int(stream['bit_rate']) == 320000
    tag = id3.ID3(result.path)
    assert tag.version[:2] == (2, 3)
    pictures = tag.getall('APIC')
    assert len(pictures) == 1 and pictures[0].mime == 'image/jpeg' and pictures[0].type == 3
    assert tag.getall('TXXX:ITUNESADVISORY')[0].text == ['1']
    assert tag['TIT2'].text == ['Track'] and str(tag['TDRC'].text[0]).startswith('2024')
    cover = result.path.parent / 'cover-check.jpg'
    cover.write_bytes(pictures[0].data)
    picture = media.probe(cover)['streams'][0]
    assert picture['width'] == picture['height'] == 180
    assert any('cropped' in n for n in result.notes)


def test_spotify_export_of_mp3_keeps_audio_bytes_and_leaves_one_cover(sources, guard):
    source = sources / 'tone.mp3'
    # Give the source two pictures; the export must keep exactly one.
    tag = id3.ID3(source)
    for kind in (3, 4):
        tag.add(id3.APIC(encoding=3, mime='image/jpeg', type=kind, desc=str(kind),
                         data=(sources / 'red.jpg').read_bytes()))
    tag.save(source)
    before = snapshot(sources)
    t = track(source)
    result = logic.export_track(t, logic.SPOTIFY, guard)
    assert snapshot(sources) == before
    assert media.audio_fingerprint(result.path) == media.audio_fingerprint(source)
    out = id3.ID3(result.path)
    assert len(out.getall('APIC')) == 1 and not out.getall('TXXX:ITUNESADVISORY')
    assert out['TIT2'].text == ['Fixture Title']


def test_export_uses_unsaved_edits_and_cleared_metadata(sources, guard):
    t = track(sources / 'tone.flac')
    logic.clear_metadata([t])
    t.current['title'] = 'Only this'
    result = logic.export_track(t, logic.APPLE, guard)
    info = tags.read_tags(result.path)
    assert info.fields['title'] == 'Only this' and info.fields['artist'] == '' and info.cover_count == 0


@pytest.mark.parametrize('value, number, year', [
    ('A1', '', ''), ('1 of 12', '1/12', ''), ('3/12', '3/12', ''), ('99999', '', ''), ('', '', ''), ('07', '07', ''), ('-3', '', '')])
def test_odd_track_numbers_are_simplified_for_an_export(value, number, year):
    for target in (logic.APPLE, logic.SPOTIFY):
        fields, notes = logic.export_fields({'track': value, 'title': 'T'}, target)
        assert fields.get('track', '') == number and fields['title'] == 'T' and bool(notes) == (value != number)


def test_odd_years_are_simplified_only_where_the_file_needs_it():
    def year(value, target):
        return logic.export_fields({'date': value}, target)[0].get('date', '')
    assert [year(v, logic.SPOTIFY) for v in ('unknown', 'c. 1998', '2024', '20240531')] == ['', '1998', '2024', '2024-05-31']
    assert [year(v, logic.APPLE) for v in ('unknown', 'c. 1998', '2024')] == ['unknown', 'c. 1998', '2024']


def test_a_plain_date_is_shown_and_exported_with_dashes(sources, guard):
    song = track(sources / 'tone.flac', date='20240531')
    song.original = dict(song.current)
    assert logic.shared_value([song], 'date') == '2024-05-31' and not song.changed
    assert logic.shared_value([song, fake('b.mp3', date='2024-05-31')], 'date') == '2024-05-31'     # the same day
    assert [logic.shown_date(v) for v in ('2024', '20241399', '123456789', '')] == ['2024', '20241399', '123456789', '']
    exported = logic.export_track(song, logic.APPLE, guard)
    assert tags.read_tags(exported.path).fields['date'] == '2024-05-31' and not exported.notes


def test_what_the_editor_says_about_a_value():
    mp3, m4a = fake('a.mp3'), fake('b.m4a')
    m4a.kind = 'mp4'
    assert logic.value_problem('genre', '80', [mp3]) and not logic.value_problem('genre', '80', [mp3], finished=False)
    assert not logic.value_problem('genre', '80', [m4a]) and not logic.value_problem('genre', '80s; Rock', [mp3, m4a])
    assert logic.value_problem('track', '70000', [mp3, m4a]) and not logic.value_problem('track', '70000', [mp3])


def test_a_genre_that_is_a_code_no_longer_stops_a_spotify_export(sources, guard):
    song = track(sources / 'tone.flac', genre='80')
    [spotify], report = logic.export_many([song], logic.SPOTIFY, guard)
    assert not spotify.error and tags.read_tags(spotify.path).fields['genre'] == ''
    assert 'Genre "80" left out' in report.read_text('utf-8')
    assert tags.read_tags(logic.export_track(song, logic.APPLE, guard).path).fields['genre'] == '80'


def test_several_artists_are_edited_together_and_stay_separate(sources, guard):
    """Songs with several artists in the file show "A; B"; editing them with others keeps them apart in their file."""
    file = FLAC(sources / 'tone.flac')
    file['artist'] = ['A', 'B']
    file.save()
    several, one = logic.load_track(sources / 'tone.flac'), logic.load_track(sources / 'tone.mp3')
    logic.apply_edit([one], 'artist', 'A; B', {})
    assert logic.shared_value([several, one], 'artist') == 'A; B' and not several.changed
    logic.apply_edit([several, one], 'artist', 'A;B; C', {})
    for song in (several, one):
        logic.apply_saved(song, logic.save_track(song, guard))
        assert not song.changed
    assert FLAC(several.path)['artist'] == ['A', 'B', 'C'] and several.current['artist'] == 'A; B; C'
    assert one.current['artist'] == 'A;B; C'                 # one text before, one text after
    logic.apply_edit([several, one], 'artist', '', {})
    assert logic.save_track(several, guard).fields['artist'] == ''


def test_a_vinyl_number_and_an_unknown_year_no_longer_stop_an_export(sources, guard):
    """v.8.10.0: values the owner never typed failed the whole song."""
    song = track(sources / 'tone.flac', track='A1', disc='1 of 2', date='unknown')
    results, report = logic.export_many([song], logic.SPOTIFY, guard)
    assert not results[0].error
    fields = tags.read_tags(results[0].path).fields
    assert (fields['track'], fields['disc'], fields['date']) == ('', '1/2', '')
    said = report.read_text('utf-8')
    assert 'Track "A1" left out' in said and 'Disc "1 of 2" written as 1/2.' in said and 'Year "unknown"' in said


def test_export_many_reports_failures_and_continues(sources, guard):
    broken = sources / 'broken.mp3'
    broken.write_bytes(b'ID3' + b'\x00' * 200)
    tracks = [track(sources / 'tone.flac'), logic.Track(path=broken, format='MP3', kind='id3', can_explicit=True,
                                                         original={}, current={}), track(sources / 'tone.wav')]
    results, report = logic.export_many(tracks, logic.SPOTIFY, guard, explicit=True)
    assert [bool(r.path) for r in results] == [True, False, True]
    text = report.read_text(encoding='utf-8')
    assert 'Exported: 2    Failed: 1' in text and 'broken.mp3' in text and 'does not show an E badge' in text
    assert report.parent == guard.root / safety.SPOTIFY


def test_export_cancel_stops_before_writing(sources, guard):
    token = CancelToken()
    token.cancel()
    results, report = logic.export_many([track(sources / 'tone.flac')], logic.APPLE, guard, cancel=token)
    assert results == [] and 'cancelled' in report.read_text(encoding='utf-8')
    assert not list((guard.root / safety.APPLE).glob('*.m4a'))


def test_export_into_a_named_folder_with_one_cover(sources, guard, fixture_dir):
    first, second = track(sources / 'tone.flac'), track(sources / 'tone.m4a')
    second.current['album'] = ''
    cover = (fixture_dir / 'blue.png').read_bytes()
    results, report = logic.export_many([first, second], logic.APPLE, guard, folder_name=' My EP ',
                                        album='My EP', cover=cover)
    folder = guard.root / safety.APPLE / 'My EP'
    assert [r.path.parent for r in results] == [folder, folder]
    # A filled-in Album tag is kept; an empty one gets the export's name. Both get the chosen cover.
    albums = [tags.read_tags(r.path).fields['album'] for r in results]
    assert albums == ['Fixture Album', 'My EP']
    assert all(tags.read_cover(r.path)[0] == tags.read_cover(results[0].path)[0] for r in results)
    assert 'Folder: Apple Export' in report.read_text(encoding='utf-8')
    # The same name again makes a new folder; a failed export leaves no empty folder behind.
    again, _ = logic.export_many([first], logic.APPLE, guard, folder_name='My EP')
    assert again[0].path.parent.name == 'My EP (1)'
    broken = sources / 'broken.mp3'
    broken.write_bytes(b'ID3' + b'\x00' * 200)
    bad = logic.Track(path=broken, format='MP3', kind='id3', can_explicit=True, original={}, current={})
    failed, _ = logic.export_many([bad], logic.APPLE, guard, folder_name='Nothing')
    assert failed[0].error and not (guard.root / safety.APPLE / 'Nothing').exists()
    with pytest.raises(logic.MultitoolError):
        logic.export_many([first], logic.APPLE, guard, folder_name='   ')


def test_output_rate_rules():
    assert logic.output_rate(logic.APPLE, 96000) == 48000
    assert logic.output_rate(logic.APPLE, 88200) == 44100
    assert logic.output_rate(logic.APPLE, 44100) == 44100
    assert logic.output_rate(logic.SPOTIFY, 37800) == 32000
    assert logic.output_rate(logic.SPOTIFY, 192000) == 48000


def test_real_samples_export_and_save(samples, guard):
    """Your own test songs (copies): exports keep their full length; saving keeps the audio."""
    before = snapshot(samples)
    files = [p for p in samples.iterdir() if p.suffix.lower() in ('.flac', '.mp3')]
    if not files:
        pytest.skip('no FLAC/MP3 samples')
    for path in files:
        t = logic.load_track(path)
        for target in (logic.APPLE, logic.SPOTIFY):
            result = logic.export_track(t, target, guard, explicit=True)
            assert tags.read_tags(result.path).fields['explicit'] == 'Explicit'
        t.current['comment'] = 'checked'
        saved = logic.save_track(t, guard)
        assert media.audio_fingerprint(saved.path) == media.audio_fingerprint(path)
    assert snapshot(samples) == before


# ---------- several files at once ----------

def test_save_many_matches_one_at_a_time(sources, guard):
    """Saving in parallel: every check still runs, results and names keep the list order."""
    for folder in ('a', 'b', 'c'):
        (sources / folder).mkdir()
        shutil.copy(sources / 'tone.mp3', sources / folder / 'tone.mp3')
    tracks = [track(sources / name, genre='Jazz') for name in
              ('a/tone.mp3', 'tone.flac', 'b/tone.mp3', 'tone.m4a', 'c/tone.mp3', 'tone.ogg', 'tone.wav')]
    outcomes = logic.save_many(tracks, guard, workers=4)
    assert all(isinstance(o, logic.Saved) for o in outcomes)
    assert [o.path.name for o in outcomes] == ['tone.mp3', 'tone.flac', 'tone (1).mp3', 'tone.m4a', 'tone (2).mp3',
                                               'tone.ogg', 'tone.wav']
    for t, saved in zip(tracks, outcomes):
        assert saved.fields['genre'] == 'Jazz' and saved.path.parent == guard.root / safety.TAGGED
        assert media.audio_fingerprint(saved.path) == media.audio_fingerprint(t.path)
    for name in ('a/tone.mp3', 'b/tone.mp3', 'tone.flac', 'tone.m4a', 'tone.ogg', 'tone.wav'):   # sources untouched
        assert tags.read_tags(sources / name).fields['genre'] == ''


def test_save_many_one_failure_does_not_stop_the_rest(sources, guard):
    good = track(sources / 'tone.flac', title='New')
    bad = track(sources / 'tone.mp3', track='not a number')
    gone = track(sources / 'tone.ogg', title='x')
    gone.path = sources / 'missing.ogg'
    logged = []
    outcomes = logic.save_many([good, bad, gone], guard, workers=3, log=logged.append)
    assert isinstance(outcomes[0], logic.Saved) and outcomes[0].fields['title'] == 'New'
    assert isinstance(outcomes[1], TagError) and isinstance(outcomes[2], TagError)
    assert len(logged) == 2 and not list((guard.root / safety.TAGGED).glob('tone.mp3'))


def test_save_many_cancel(sources, guard):
    token = CancelToken()
    token.cancel()
    outcomes = logic.save_many([track(sources / 'tone.flac', title='x')] * 3, guard, cancel=token, workers=2)
    assert all(o is logic.parallel.NOT_RUN for o in outcomes)
    assert not list((guard.root / safety.TAGGED).glob('*.flac'))


def test_parallel_export_keeps_order_and_names(sources, guard):
    (sources / 'again').mkdir()
    shutil.copy(sources / 'tone.flac', sources / 'again' / 'tone.flac')
    tracks = [track(sources / 'tone.flac', title='First'), track(sources / 'tone.wav'),
              track(sources / 'again' / 'tone.flac', title='Second')]
    results, report = logic.export_many(tracks, logic.APPLE, guard, workers=3)
    assert [r.path.name for r in results] == ['tone.m4a', 'tone (1).m4a', 'tone (2).m4a']
    assert tags.read_tags(results[0].path).fields['title'] == 'First'
    assert tags.read_tags(results[2].path).fields['title'] == 'Second'
    assert 'Exported: 3    Failed: 0' in report.read_text(encoding='utf-8')


# ---------- V3.1: disk problems and files changed outside the app ----------

def test_disk_full_while_saving_fails_only_that_file(sources, guard, monkeypatch):
    import errno
    real = safety.OutputGuard.copy_in

    def copy_in(self, source, workspace, cancel=None):
        if Path(source).suffix == '.flac':
            raise OSError(errno.ENOSPC, 'No space left on device', str(workspace / Path(source).name))
        return real(self, source, workspace, cancel)

    monkeypatch.setattr(safety.OutputGuard, 'copy_in', copy_in)
    before = snapshot(sources)
    tracks = [track(sources / f'tone.{fmt}', title='New') for fmt in ('mp3', 'flac', 'm4a')]
    outcomes = logic.save_many(tracks, guard, workers=2)
    assert isinstance(outcomes[0], logic.Saved) and isinstance(outcomes[2], logic.Saved)
    assert 'drive is full' in str(outcomes[1]) and 'Errno' not in str(outcomes[1])
    assert snapshot(sources) == before


def test_own_file_changed_by_another_program_is_not_replaced(sources, guard):
    first = logic.save_track(track(sources / 'tone.mp3', title='Mine'), guard)
    assert not first.in_place and guard.is_own(first.path)
    again = logic.save_track(track(first.path, title='Mine again'), guard)
    assert again.in_place and again.path == first.path            # unchanged: updated in place, as before

    # Another program changes the file (a player writing a tag, say) after the app made it.
    audio = id3.ID3(str(first.path))
    audio.add(id3.TPE1(encoding=3, text=['Someone else']))
    audio.save()
    changed = first.path.read_bytes()
    log = []
    third = logic.save_track(track(first.path, title='Third'), guard, log=log.append)
    assert not third.in_place and third.path != first.path and third.path.parent == guard.root / safety.TAGGED
    assert first.path.read_bytes() == changed                     # the changed file was left alone
    assert tags.read_tags(third.path).fields['title'] == 'Third'
    assert len(log) == 1 and 'changed by another program' in log[0]


def test_a_change_by_another_program_during_the_save_is_not_overwritten(sources, guard, monkeypatch):
    first = logic.save_track(track(sources / 'tone.mp3', title='Mine'), guard)
    mine = track(first.path, genre='Rock')
    real = media.audio_fingerprint

    def meanwhile(path, cancel=None):
        monkeypatch.setattr(media, 'audio_fingerprint', real)
        other = id3.ID3(str(first.path))
        other.add(id3.TIT2(encoding=3, text=['Corrected']))
        other.save()
        return real(path, cancel)
    monkeypatch.setattr(media, 'audio_fingerprint', meanwhile)
    copy = logic.save_track(mine, guard)                          # the edit goes into a copy of its own
    assert not copy.in_place and copy.path != first.path and copy.fields['genre'] == 'Rock'
    assert tags.read_tags(first.path).fields['title'] == 'Corrected'


# ---------- V3.2: tags outside the app's fields are listed, not copied ----------

EXTRA = {'lyrics': 'la la la', 'composer': 'Someone', 'REPLAYGAIN_TRACK_GAIN': '-3.2 dB'}


@pytest.mark.parametrize('fmt', ['mp3', 'm4a', 'flac', 'ogg', 'opus', 'wma'])
def test_other_tags_are_named(tmp_path, fmt):
    from conftest import make_tone
    path = make_tone(tmp_path / f'extra.{fmt}', seconds=1, metadata={'title': 'T', **EXTRA})
    names = tags.other_tags(path)
    assert {'lyrics', 'composer'} <= set(names)
    assert 'ReplayGain' in names or fmt == 'm4a'       # ffmpeg can't write ReplayGain into M4A
    assert not {'title', 'Title', 'encoder', 'TSSE', '\xa9too', 'WM/EncodingSettings'} & set(names)


def test_export_lists_tags_it_does_not_carry_over(tmp_path, guard):
    from conftest import make_tone
    source = make_tone(tmp_path / 'extra.flac', seconds=1, metadata={'title': 'T', **EXTRA})
    plain = make_tone(tmp_path / 'plain.flac', seconds=1, metadata={'title': 'P'})
    before = [source.read_bytes(), plain.read_bytes()]
    results, report = logic.export_many([logic.load_track(source), logic.load_track(plain)], logic.APPLE, guard)
    extra, ordinary = results
    assert 'Not carried over: composer, lyrics, ReplayGain' in extra.notes
    assert not [n for n in ordinary.notes if n.startswith('Not carried over')]
    assert tags.other_tags(extra.path) == []                       # nothing copied across formats
    assert 'note: Not carried over: composer, lyrics, ReplayGain' in report.read_text('utf-8')
    assert [source.read_bytes(), plain.read_bytes()] == before      # sources untouched


@pytest.mark.parametrize('target', [logic.APPLE, logic.SPOTIFY], ids=lambda t: t.key)
def test_exports_keep_bpm_and_key(tmp_path, guard, target):
    """v.8.10.0: they used to be left behind, with a "Not carried over" note."""
    from conftest import make_tone
    source = make_tone(tmp_path / 'song.flac', seconds=1, metadata={'title': 'T', 'BPM': '127.5', 'INITIALKEY': 'F#m'})
    facts = logic.export_facts(logic.load_track(source))
    assert facts.left_out == []
    [result], _report = logic.export_many([logic.load_track(source)], target, guard)
    assert result.error == '' and not [n for n in result.notes if n.startswith('Not carried over')]
    fields = tags.read_tags(result.path).fields
    assert fields['key'] == 'F#m' and fields['bpm'] == ('128' if target is logic.APPLE else '127.5')


# ---------- v.8.6.1: fewer program runs, same checks ----------

def test_an_album_cover_is_prepared_once_per_export(sources, guard, monkeypatch):
    made = []
    real = logic.prepare_cover
    monkeypatch.setattr(logic, 'prepare_cover', lambda image, *a, **kw: made.append(len(image)) or real(image, *a, **kw))
    wide = sources / 'wide.png'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=green:s=320x180', '-frames:v', 1, wide)
    tracks = [track(sources / f'tone.{fmt}') for fmt in ('flac', 'wav', 'ogg', 'm4a')]
    results, _ = logic.export_many(tracks, logic.SPOTIFY, guard, cover=wide.read_bytes(), workers=4)
    assert len(made) == 1 and all(r.path for r in results)
    covers = {tags.read_cover(r.path)[0] for r in results}
    assert len(covers) == 1 and all(tags.read_tags(r.path).cover_count == 1 for r in results)
    assert all(any('cropped' in n for n in r.notes) for r in results)      # every file's report says so


def test_a_cover_that_failed_is_tried_again_not_remembered(tmp_path, monkeypatch):
    tries = []
    real = logic.prepare_cover
    monkeypatch.setattr(logic, 'prepare_cover', lambda *a, **kw: tries.append(1) or real(*a, **kw))
    covers = logic.PreparedCovers()
    for _ in range(2):
        with pytest.raises(logic.MultitoolError):
            covers.prepare(b'not a picture at all', tmp_path, True)
    assert len(tries) == 2


@pytest.mark.parametrize('target', [logic.APPLE, logic.SPOTIFY])
def test_export_still_refuses_a_short_result_or_the_wrong_codec(sources, guard, monkeypatch, target):
    real = media.decoded_samples
    monkeypatch.setattr(media, 'decoded_samples', lambda path, cancel=None: real(path, cancel) * 2)  # source "longer"
    with pytest.raises(logic.ConversionError, match='length'):
        logic.export_track(track(sources / 'tone.flac'), target, guard)
    monkeypatch.setattr(media, 'decoded_samples', real)
    real_audio = media.decoded_audio
    monkeypatch.setattr(media, 'decoded_audio',
                        lambda path, cancel=None: (real_audio(path, cancel)[0], {'codec_name': 'pcm_s16le'}))
    with pytest.raises(logic.ConversionError, match='pcm_s16le'):
        logic.export_track(track(sources / 'tone.flac'), target, guard)
    assert not list((guard.root / target.subfolder).glob('*.' + target.extension))


def test_export_preview_facts_keep_the_order(sources):
    names = ['tone.flac', 'tone.mp3', 'tone.m4a', 'tone.wav']
    facts = logic.export_facts_many([track(sources / n) for n in names], workers=4)
    assert [f.codec for f in facts] == ['flac', 'mp3', 'aac', 'pcm_s16le']


def test_the_year_column_shows_only_the_year():
    assert [logic.year_of(v) for v in ('2019-05-31', '2019', '2019-05', '', '31.5.2019')] == \
        ['2019', '2019', '2019', '', '31.5.2019']
