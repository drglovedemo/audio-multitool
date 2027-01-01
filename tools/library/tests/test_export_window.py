"""The export window (v.8.10.0, VIS-23): room for the songs, one line each for the notes, and why Export is still grey."""
from pathlib import Path

import pytest

from core.bus import Bus
from core.jobs import JobManager
from core.toolkit import Context
from tools.library import logic, texts
from tools.library.export_ui import ExportDialog

pytestmark = pytest.mark.gui


def song(number: int, folder: Path) -> logic.Track:
    values = {key: '' for key in logic.FIELD_KEYS} | {'title': f'Song {number}', 'album': f'Album {number % 2}'}
    return logic.Track(path=folder / f'{number}.mp3', format='MP3', kind='id3', can_explicit=True, original=dict(values),
                       current=dict(values))


@pytest.fixture
def styled(qapp):
    from core import fonts, theme
    fonts.load()
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), 1.0))
    yield qapp
    qapp.setStyleSheet(old)


@pytest.mark.parametrize('target', [logic.APPLE, logic.SPOTIFY])
def test_it_shows_several_songs_and_says_what_is_missing(in_language, styled, qtbot, isolated_settings, guard, tmp_path,
                                                         target):
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, lambda: guard)
    dialog = ExportDialog(None, ctx, target, [song(n, tmp_path) for n in range(12)])
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitUntil(lambda: dialog.facts is not None, timeout=20000)
    qtbot.wait(30)
    assert dialog.height() <= 600 and dialog.width() <= 700
    rows = dialog.tracks.viewport().height() / dialog.tracks.visualItemRect(dialog.tracks.item(0)).height()
    assert rows >= 6, f'only {rows:.1f} songs in sight'
    note = dialog.cover_picker.note
    assert note.height() >= note.heightForWidth(note.width())           # its words are not cut off
    # the key is grey: the words beside it say why
    dialog.name.setText('')
    assert not dialog.ok_button.isEnabled() and dialog.hint.text() == texts.TYPE_A_NAME
    dialog.name.setText('EP')
    assert dialog.ok_button.isEnabled() and dialog.hint.text() == texts.FORMATS_SHORT[target.key]
    dialog._check_all(False)
    assert not dialog.ok_button.isEnabled() and dialog.hint.text() == texts.TICK_A_SONG


def test_a_long_path_loses_its_middle_not_its_end(styled, qtbot, isolated_settings, guard, tmp_path):
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, lambda: guard)
    dialog = ExportDialog(None, ctx, logic.APPLE, [song(1, tmp_path)])
    qtbot.addWidget(dialog)
    dialog.name.setText('A rather long album name ' * 3 + 'END')
    dialog.show()
    shown = super(type(dialog.where), dialog.where).text()
    assert '…' in shown and shown.endswith('END') and shown.startswith(texts.SAVED_IN.split('{')[0])
    assert str(guard.root) in dialog.where.text() and str(guard.root) in dialog.where.toolTip()
    assert dialog.where.fontMetrics().horizontalAdvance(shown) <= dialog.where.width()


@pytest.mark.parametrize('how', ['reject', 'accept', 'close'])
def test_closing_it_stops_looking_at_the_songs(qtbot, isolated_settings, guard, tmp_path, monkeypatch, how):
    """Before, ffprobe went on over every song of a long list after the window was gone."""
    import threading
    from core import media
    looked, begun, ended = [], threading.Event(), threading.Event()

    def probe(path, *, cancel=None, **_more):
        looked.append(path)
        begun.set()
        for _ in range(500):                        # a slow drive; ends at once when it is stopped
            if cancel is not None:
                cancel.check()
            threading.Event().wait(0.01)
        return {'streams': []}
    many = logic.export_facts_many

    def all_of_them(*args, **more):
        try:
            return many(*args, **more)
        finally:
            ended.set()
    monkeypatch.setattr(media, 'probe', probe)
    monkeypatch.setattr(logic, 'export_facts_many', all_of_them)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, lambda: guard)
    dialog = ExportDialog(None, ctx, logic.APPLE, [song(n, tmp_path) for n in range(60)])
    qtbot.addWidget(dialog)
    dialog.show()
    assert begun.wait(10)
    getattr(dialog, how)()
    assert ended.wait(4) and len(looked) < 60
    qtbot.wait(20)
    assert dialog.facts is None                     # what was found until then says nothing about the rest
