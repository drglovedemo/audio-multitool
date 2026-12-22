"""Convert's "Keep album folders" and "Car or phone (MP3 320)" (v.8.10.0)."""
import shutil
import types
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from conftest import snapshot
from core import media, safety
from core.bus import Bus
from core.errors import Cancelled
from core.jobs import JobManager
from core.proc import CancelToken
from core.safety import current_guard
from core.toolkit import Context
from tools.converter import cli, logic, ui


@pytest.fixture(scope='module')
def engine():
    return logic.get_engine()


@pytest.fixture
def albums(tmp_path, sources):
    """Two artists with an album of the same name, the second one with two CDs."""
    music = tmp_path / 'Music'
    for name in ('A/Hits/01 Intro.wav', 'B/Hits/CD1/01 Intro.wav', 'B/Hits/CD2/01 Intro.wav'):
        (music / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sources / 'tone.wav', music / name)
    return music


def added(folder, *more):
    """The files of an added folder (and single files), as the page keeps them."""
    folder_of = {}
    files, _skipped = logic.collect([folder], folder_of=folder_of)
    items, _failed = logic.inspect_many(files)
    for item in items:
        item.folder = folder_of[item.path]
    return items + [logic.inspect(path) for path in more]


def convert(items, guard, engine, **more):
    outputs = logic.convert_many(items, logic.build_settings(logic.Choice(preset='FLAC')), guard, engine=engine, **more)
    return [p and p.relative_to(guard.root / safety.CONVERTED).as_posix() for p in outputs]


def test_albums_keep_their_folders_and_the_same_name_gets_two(engine, albums, sources, guard):
    before = snapshot(albums)
    items = added(albums / 'A/Hits') + added(albums / 'B/Hits', sources / 'tone.mp3')
    assert convert(items, guard, engine, keep_folders=True) == [
        'Hits/01 Intro.flac', 'Hits (1)/CD1/01 Intro.flac', 'Hits (1)/CD2/01 Intro.flac', 'tone.flac']
    assert snapshot(albums) == before
    # Off (as before): everything in one folder.
    assert convert(items[:2], guard, engine) == ['01 Intro.flac', '01 Intro (1).flac']


def test_more_of_an_album_goes_where_the_rest_went(engine, albums, sources, guard):
    assert convert(added(albums / 'B/Hits')[:1], guard, engine, keep_folders=True) == ['Hits/CD1/01 Intro.flac']
    assert convert(added(albums / 'A/Hits'), guard, engine, keep_folders=True) == ['Hits (1)/01 Intro.flac']
    # Later, also after a restart: nothing but the record of made files knows it.
    guard = safety.OutputGuard(guard.root)
    assert convert(added(albums / 'B/Hits')[1:], guard, engine, keep_folders=True) == ['Hits/CD2/01 Intro.flac']
    # A folder of that name the app did not make is left alone.
    (guard.root / safety.CONVERTED / 'Mine').mkdir()
    (albums / 'Mine').mkdir()
    shutil.copyfile(sources / 'tone.wav', albums / 'Mine/x.wav')
    assert convert(added(albums / 'Mine'), guard, engine, keep_folders=True) == ['Mine (1)/x.flac']


def test_a_whole_drive_has_no_name_of_its_own(guard):
    drive = Path(Path.cwd().anchor)
    item = logic.Item(drive / 'Album' / 'song.wav', folder=drive)
    assert logic.album_folders([item], guard) == [('Album',)]


def test_same_names_in_one_folder_stay_in_list_order(engine, albums, sources, guard):
    shutil.copyfile(sources / 'tone.mp3', albums / 'A/Hits/01 Intro.mp3')
    items = added(albums / 'A/Hits')
    made = convert(items, guard, engine, keep_folders=True, workers=2)
    assert made == ['Hits/01 Intro.flac', 'Hits/01 Intro (1).flac']


def test_cancelling_leaves_no_empty_album_folders(engine, albums, guard):
    token = CancelToken()
    made = []
    with pytest.raises(Cancelled):
        convert(added(albums / 'B/Hits'), guard, engine, keep_folders=True, workers=1, cancel=token,
                on_output=lambda index, path: (made.append(path), token.cancel()))
    folders = [p.relative_to(guard.root / safety.CONVERTED).as_posix()
               for p in (guard.root / safety.CONVERTED).rglob('*') if p.is_dir()]
    assert len(made) == 1 and sorted(folders) == ['Hits', 'Hits/CD1']


def test_next_to_originals_does_not_use_album_folders(engine, albums, guard):
    [out] = logic.convert_many(added(albums / 'A/Hits'), logic.build_settings(logic.Choice(preset='FLAC')), guard,
                               engine=engine, beside=True, keep_folders=True)
    assert out == albums / 'A/Hits/01 Intro.flac'


def test_car_or_phone_is_mp3_320_whatever_the_hidden_fields_say(engine, sources, guard):
    choice = logic.Choice(preset=logic.CAR, rate='96000', channels='1', mode=logic.BITRATE_MODE, amount='nonsense')
    settings = logic.build_settings(choice)
    assert settings == logic.build_settings(logic.Choice(preset='MP3', mode=logic.BITRATE_MODE, amount='320'))
    assert '320 kbps' in logic.note_for(choice)
    [out] = logic.convert_many([logic.inspect(sources / 'tone.wav')], settings, guard, engine=engine)
    stream = media.first_audio(media.probe(out))
    assert (out.suffix, stream['codec_name'], stream['bit_rate']) == ('.mp3', 'mp3', '320000')
    without = types.SimpleNamespace(presets=lambda: {'FLAC': logic.PRESETS['FLAC']})
    assert logic.preset_names(engine)[0] == logic.CAR and logic.preset_names(without) == ['FLAC', logic.ADVANCED]


def test_the_command_line_can_keep_folders(albums, capsys, isolated_settings):
    assert cli.main([str(albums / 'A/Hits'), '--preset', logic.CAR, '--keep-folders']) == 0
    assert (current_guard().root / safety.CONVERTED / 'Hits/01 Intro.mp3').is_file()


# ---------- the page ----------

@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    widget = ui.ConverterTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    qtbot.waitUntil(lambda: widget.engine is not None and not widget.busy(), timeout=20000)
    return widget


@pytest.mark.gui
def test_the_page_offers_both(qtbot, tab, albums, monkeypatch):
    opened = []
    monkeypatch.setattr(ui, 'open_folder', lambda path, parent: opened.append(Path(path)))
    choose = tab.preset
    assert choose.itemText(0) == 'Car or phone (MP3 320)' and choose.currentText() == 'FLAC'
    choose.setCurrentIndex(0)
    choose.activated.emit(0)
    shown = {key for key, (holder, _name, _control) in tab.fields.items() if holder.isVisibleTo(tab)}
    assert shown == {'preset'} and tab.keep_folders.isVisibleTo(tab) and not tab.keep_folders.isChecked()

    tab.load([albums / 'A/Hits', albums / 'B/Hits'])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)
    tab.keep_folders.click()
    assert logic.options()['keep_folders'] and logic.options()['preset'] == logic.CAR
    tab.start()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)
    top = current_guard().root / safety.CONVERTED
    assert [item.output.relative_to(top).as_posix() for item in tab.items] == [
        'Hits/01 Intro.mp3', 'Hits (1)/CD1/01 Intro.mp3', 'Hits (1)/CD2/01 Intro.mp3']
    assert tab.start_button.text() == 'Convert' and tab.result_paths()[0] == [item.output for item in tab.items]
    tab.open_results_folder()
    assert opened == [top]
    tab.keep_folders.click()                    # they would go somewhere else now, so they are to be converted again
    assert tab.start_button.text() == 'Convert 3 files'
