"""File names from tags (v.8.10.0): Rename files… only ever renames files the app made; exports can be named the same way."""
import hashlib
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QMessageBox

from core import safety, tags
from core.bus import Bus
from core.jobs import JobManager
from core.proc import CancelToken
from core.toolkit import Context
from tools.library import logic, rename, texts, ui
from tools.library.rename_ui import RenameDialog


def fields(**values) -> dict:
    return {key: '' for key in logic.FIELD_KEYS} | values


def song(path: Path, **values) -> logic.Track:
    return logic.Track(path=path, format='MP3', kind='id3', can_explicit=True, original=fields(**values),
                       current=fields(**values))


@pytest.fixture
def make(guard):
    """A file the app made, in its list like a download or a saved copy."""
    def one(name: str, *parts: str, source='https://example.com/a') -> Path:
        with guard.workspace('Tagged') as workspace:
            temp = workspace / 'x.mp3'
            temp.write_bytes(name.encode() * 50)
            return guard.finalize(temp, guard.folder('Tagged', *parts), name, source=source, kind='tagged')
    return one


@pytest.mark.parametrize('pattern, values, wanted', [
    ('artist_title', dict(artist='Zoé', title='Soñé'), 'Zoé - Soñé.mp3'),
    ('track_title', dict(track='3', title='Luna'), '03 - Luna.mp3'),
    ('track_title', dict(track='3/12', title='Luna'), '03 - Luna.mp3'),
    ('track_title', dict(track='112', title='Luna'), '112 - Luna.mp3'),
    ('track_artist_title', dict(track='1', artist='Zoé', title='Luna'), '01 - Zoé - Luna.mp3'),
    ('artist_title', dict(artist='AC/DC', title='What? "Live": <1>*|'), "AC-DC - What 'Live' - (1)-.mp3"),
    ('artist_title', dict(artist='M.I.A.', title='  Bad   Girls ...'), 'M.I.A - Bad Girls.mp3'),
    ('artist_title', dict(artist='宇多田ヒカル', title='First Love'), '宇多田ヒカル - First Love.mp3'),
    # a tag it needs is empty, or holds nothing a name can have
    ('artist_title', dict(title='Luna'), ''), ('artist_title', dict(artist='Zoé', title='???'), ''),
    ('track_title', dict(title='Luna'), ''), ('track_title', dict(track='A1', title='Luna'), ''),
    ('track_title', dict(track='0', title='Luna'), ''),
])
def test_names_from_tags(pattern, values, wanted):
    assert rename.file_name(fields(**values), pattern, '.mp3', Path('C:/Music')) == wanted


def test_a_name_never_makes_the_path_too_long():
    folder = Path('C:/' + 'f' * 150)
    name = rename.file_name(fields(artist='A' * 150, title='T' * 150), 'artist_title', '.flac', folder)
    assert name.endswith('.flac') and len(str(folder / name)) <= rename.PATH_LENGTH


def test_the_plan_says_why_a_song_stays_and_numbers_equal_names(guard, make, tmp_path):
    own = tmp_path / 'original.mp3'
    own.write_bytes(b'mine')
    paths = [make('a.mp3'), make('b.mp3'), make('Zoé - Luna.mp3', 'EP'), make('d.mp3'), make('e.mp3'), make('gone.mp3')]
    same = dict(artist='Zoé', title='Luna')
    songs = [song(paths[0], **same), song(paths[1], **same), song(paths[2], **same), song(paths[3], artist='Zoé'),
             song(paths[4], **same), song(paths[5], **same), song(own, **same)]
    songs[4].current['title'] = 'Edited'
    paths[5].unlink()
    seen = rename.look([s.path for s in songs], guard)
    planned = rename.plan(songs, 'artist_title', seen)
    assert [(one.name, one.why) for one in planned] == [
        ('Zoé - Luna.mp3', ''), ('Zoé - Luna (1).mp3', ''), ('', texts.STAYS_NAMED),
        ('', texts.STAYS_MISSING.format(fields=texts.FIELD_LABELS['title'])), ('', texts.STAYS_UNSAVED),
        ('', texts.STAYS_GONE), ('', texts.STAYS_ORIGINAL)]
    assert paths[0].exists() and own.read_bytes() == b'mine'                    # nothing is renamed by looking


def test_a_numbered_name_next_to_its_twin_stays(guard, make):
    first, second = make('Zoé - Luna.mp3'), make('Zoé - Luna (1).mp3')
    songs = [song(second, artist='Zoé', title='Luna'), song(first, artist='zoé', title='Luna')]
    planned = rename.plan(songs, 'artist_title', rename.look([first, second], guard))
    assert [one.name for one in planned] == ['', 'zoé - Luna.mp3']              # only the capitals change: its own name


def test_renaming_keeps_the_sound_the_list_and_every_other_file(guard, make, tmp_path):
    first, second, third = make('a.mp3', source='https://example.com/one'), make('b.mp3'), make('c.mp3')
    stranger = first.with_name('Zoé - Luna.mp3')
    stranger.write_bytes(b'somebody put this here')
    own = tmp_path / 'original.mp3'
    own.write_bytes(b'mine')
    data = first.read_bytes()
    third.write_bytes(b'changed by another program')
    results = list(rename.rename_many([(first, 'Zoé - Luna.mp3'), (own, 'x.mp3'), (third, 'y.mp3'),
                                       (stranger, 'z.mp3'), (second, 'B.mp3'), (tmp_path / 'no.mp3', 'n.mp3')], guard))
    assert results[0] == first.with_name('Zoé - Luna (1).mp3') and results[0].read_bytes() == data and not first.exists()
    assert stranger.read_bytes() == b'somebody put this here' and own.read_bytes() == b'mine'
    assert third.read_bytes() == b'changed by another program' and third.exists()
    assert [isinstance(one, Path) for one in results] == [True, False, False, False, True, False]
    assert texts.STAYS_ORIGINAL in str(results[1]) and texts.STAYS_CHANGED in str(results[2])
    assert sorted(p.name for p in first.parent.iterdir()) == ['B.mp3', 'Zoé - Luna (1).mp3', 'Zoé - Luna.mp3', 'c.mp3']
    made = rename.made_by_app(guard)
    entry = made[rename.key_of(results[0])]
    assert entry['source'] == 'https://example.com/one' and entry['kind'] == 'tagged' and rename.key_of(first) not in made
    assert guard.unchanged_since_recorded(results[0]) and not guard.is_own(stranger)


def test_a_safety_copy_of_an_original_keeps_its_name(guard):
    with guard.workspace(safety.ORIGINALS) as workspace:
        temp = workspace / 'x.mp3'
        temp.write_bytes(b'old version')
        backup = guard.finalize(temp, guard.folder(safety.ORIGINALS), 'a.mp3', source='C:/Music/a.mp3', kind=rename.BACKUP)
    planned = rename.plan([song(backup, artist='Zoé', title='Luna')], 'artist_title', rename.look([backup], guard))
    assert (planned[0].name, planned[0].why) == ('', texts.STAYS_BACKUP)
    [result] = rename.rename_many([(backup, 'x.mp3')], guard)
    assert texts.STAYS_BACKUP in str(result) and backup.exists()
    # the kind is the one the guard really writes
    import inspect
    assert f"kind='{rename.BACKUP}'" in inspect.getsource(safety.OutputGuard._publish_backup)


def test_cancel_stops_between_two_files(guard, make):
    token, paths = CancelToken(), [make('a.mp3'), make('b.mp3')]
    done = []
    for result in rename.rename_many([(paths[0], 'x.mp3'), (paths[1], 'y.mp3')], guard, token):
        done.append(result)
        token.cancel()
    assert done == [paths[0].with_name('x.mp3')] and paths[1].exists()


@pytest.mark.skipif(sys.platform != 'win32', reason='only Windows refuses to remove a file another program has open')
def test_a_file_that_is_open_keeps_its_old_name_as_well(guard, make):
    path = make('a.mp3')
    with open(path, 'rb'):
        [new] = rename.rename_many([(path, 'x.mp3')], guard)
        assert new.exists() and path.exists()
    assert guard.is_own(new) and guard.is_own(path)


# ---------- the page ----------

@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch, guard):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(ui.LibraryTab, 'update_cover', lambda self, chosen: None)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, lambda: guard))
    qtbot.addWidget(widget)
    return widget


@pytest.mark.gui
def test_the_window_shows_every_name_first_and_the_list_follows_the_files(qtbot, tab, guard, make, tmp_path, monkeypatch):
    own = tmp_path / 'original.mp3'
    own.write_bytes(b'mine')
    before = hashlib.sha256(own.read_bytes()).digest()
    songs = [song(make('a.mp3'), track='1', artist='Zoé', title='Luna'), song(own, artist='Zoé', title='Mine'),
             song(make('b.mp3'), artist='Zoé', title='Soñé')]
    copy = song(make('copy.mp3', 'EP'), artist='Zoé')
    copy.source = songs[0].path                                 # an edited copy of the first
    tab.model.add([*songs, copy])
    with tab.editing(songs[:1], 'x'):
        songs[0].current['title'] = 'X'
    tab.undo()                                                  # a step to redo: it goes when the file is renamed
    shown = []

    def run(dialog):
        qtbot.waitUntil(lambda: dialog.seen is not None, timeout=10000)
        shown.extend((dialog.list.topLevelItem(row).text(0), dialog.list.topLevelItem(row).text(1))
                     for row in range(dialog.list.topLevelItemCount()))
        assert dialog.ok_button.isEnabled() and dialog.ok_button.text() == texts.RENAME_APPLY.format(count=2)
        dialog.pattern.setCurrentIndex(dialog.pattern.findData('track_title'))
        assert dialog.ok_button.text() == texts.RENAME_APPLY.format(count=1)
        dialog.pattern.setCurrentIndex(dialog.pattern.findData('artist_title'))
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(RenameDialog, 'exec', run)
    tab.rename_action.trigger()
    assert shown == [('a.mp3', 'Zoé - Luna.mp3'), ('original.mp3', texts.STAYS_ORIGINAL), ('b.mp3', 'Zoé - Soñé.mp3'),
                     ('copy.mp3', texts.STAYS_MISSING.format(fields=texts.FIELD_LABELS['title']))]
    assert tab.busy()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    assert [t.path.name for t in tab.model.tracks] == ['Zoé - Luna.mp3', 'original.mp3', 'Zoé - Soñé.mp3', 'copy.mp3']
    assert all(t.path.exists() for t in tab.model.tracks) and copy.source == songs[0].path
    assert tab.status.text() == texts.RENAMED.format(count=2) and not tab.redo_button.isEnabled()
    assert hashlib.sha256(own.read_bytes()).digest() == before
    file_cell = tab.model.data(tab.model.index_of(songs[0]), Qt.ItemDataRole.DisplayRole)
    assert file_cell == 'Zoé - Luna.mp3'


@pytest.mark.gui
def test_what_could_not_be_renamed_is_said(qtbot, tab, guard, make, monkeypatch):
    songs = [song(make('a.mp3'), artist='Zoé', title='Luna'), song(make('b.mp3'), artist='Zoé', title='Soñé')]
    tab.model.add(songs)
    told = []
    monkeypatch.setattr(ui, 'info', lambda parent, title, text: told.append(text))

    def run(dialog):
        qtbot.waitUntil(lambda: dialog.seen is not None, timeout=10000)
        songs[1].path.write_bytes(b'changed meanwhile')
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(RenameDialog, 'exec', run)
    tab.rename_action.trigger()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    assert [t.path.name for t in songs] == ['Zoé - Luna.mp3', 'b.mp3']
    assert texts.STAYS_CHANGED in told[0] and texts.RENAME_NOT.format(count=1) in tab.status.text()


# ---------- exports ----------

def test_an_export_is_named_from_the_tags(sources, guard):
    songs = [logic.load_track(sources / name) for name in ('tone.mp3', 'tone.flac', 'tone.m4a')]
    for one, values in zip(songs, (dict(track='2', title='Luna'), dict(track='2', title='Luna'), dict(track='', title='X'))):
        one.current.update(values)
    results, _report = logic.export_many(songs, logic.SPOTIFY, guard, folder_name='EP', names='track_title')
    assert [r.path.name for r in results] == ['02 - Luna.mp3', '02 - Luna (1).mp3', 'tone.mp3']
    assert tags.read_tags(results[0].path).fields['title'] == 'Luna'
    results, _report = logic.export_many(songs[:1], logic.SPOTIFY, guard, folder_name='EP')
    assert results[0].path.name == 'tone.mp3'                   # as before without the tick


@pytest.mark.gui
def test_the_export_window_asks_for_names(qtbot, tab, tmp_path):
    from tools.library.export_ui import ExportDialog
    track = song(tmp_path / 'a.mp3', title='Luna')
    dialog = ExportDialog(tab, tab.ctx, logic.APPLE, [track])
    qtbot.addWidget(dialog)
    assert dialog.choice().names == '' and not dialog.pattern.isEnabled()
    dialog.name_files.setChecked(True)
    dialog.pattern.setCurrentIndex(1)
    assert dialog.choice().names == 'track_title'
    again = ExportDialog(tab, tab.ctx, logic.APPLE, [track], names='track_title')
    qtbot.addWidget(again)
    assert again.name_files.isChecked() and again.choice().names == 'track_title'
