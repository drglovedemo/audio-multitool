"""Convert: "Convert next to originals" (v.8.8.0). New files go into each original's folder and never replace anything
there; a file already in the target format is replaced, its old version going to a stand-in Recycle Bin (no test
puts files in the real one)."""
import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from conftest import snapshot
from core import media, safety
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from core.encode import replaces_source
from tools.converter import logic, texts, ui


@pytest.fixture(scope='module')
def engine():
    return logic.get_engine()


@pytest.fixture
def bin_(tmp_path, monkeypatch):
    folder = tmp_path / 'Bin'
    folder.mkdir()
    moved = []

    def trash(path):
        where = folder / f'{len(moved)}-{Path(path).name}'
        os.replace(path, where)
        moved.append(where)
        return where

    monkeypatch.setattr(safety, 'move_to_trash', trash)
    return moved


def codec(path):
    return media.first_audio(media.probe(path))['codec_name']


def test_a_new_format_goes_next_to_the_original_and_never_replaces(engine, sources, guard, bin_):
    (sources / 'tone.flac').rename(sources / 'old.flac')      # keep the folder's own tone.flac out of the way
    (sources / 'tone.flac').write_bytes(b'someone else made this')   # the name is taken: never replaced
    before = snapshot(sources)
    items = [logic.inspect(sources / 'tone.wav')]
    [output] = logic.convert_many(items, logic.build_settings(logic.Choice(preset='FLAC')), guard, engine=engine,
                                  beside=True)
    assert output == sources / 'tone (1).flac' and codec(output) == 'flac'
    assert (sources / 'tone.flac').read_bytes() == b'someone else made this'
    after = snapshot(sources)
    assert {k: v for k, v in after.items() if k != 'tone (1).flac'} == before and bin_ == []
    assert not (guard.root / safety.CONVERTED).exists() or not any((guard.root / safety.CONVERTED).glob('*.flac'))
    assert guard.changes()[0]['path'] == str(output)


def test_the_same_format_replaces_the_original_and_the_old_one_goes_to_the_bin(engine, sources, guard, bin_):
    source = sources / 'tone.mp3'
    old_bytes = source.read_bytes()
    items = [logic.inspect(source)]
    settings = logic.build_settings(logic.Choice(preset='MP3'))
    [output] = logic.convert_many(items, settings, guard, engine=engine, beside=True)
    assert output == safety.resolve(source) and codec(output) == 'mp3'
    assert source.read_bytes() != old_bytes and [p.read_bytes() for p in bin_] == [old_bytes]
    assert [p.name for p in sources.iterdir() if p.name.startswith(safety.WORKSPACE_PREFIX)] == []


def test_a_replaced_original_keeps_its_tags_ratings_and_cue_points(engine, sources, guard, bin_):
    from mutagen import id3
    source = sources / 'tone.mp3'
    frames = id3.ID3(source)
    frames.add(id3.POPM(email='me', rating=196, count=7))
    frames.add(id3.GEOB(encoding=0, mime='application/octet-stream', filename='', desc='Serato Markers2', data=b'cues'))
    frames.add(id3.APIC(encoding=3, mime='image/jpeg', type=3, desc='', data=(sources / 'red.jpg').read_bytes()))
    frames.save()
    before = {key: frame.pprint() for key, frame in id3.ID3(source).items() if key != 'TSSE'}
    statuses = {}
    logic.convert_many([logic.inspect(source)], logic.build_settings(logic.Choice(preset='MP3')), guard, engine=engine,
                       beside=True, on_status=lambda i, t: statuses.__setitem__(i, t))
    assert {key: frame.pprint() for key, frame in id3.ID3(source).items() if key != 'TSSE'} == before
    assert len(bin_) == 1 and 'Not kept' not in statuses[0]


def test_an_original_whose_tag_would_be_lost_stays_with_a_warning(engine, sources, guard, bin_, monkeypatch):
    from core import tagcopy
    before = snapshot(sources)
    monkeypatch.setattr(tagcopy, 'write', lambda *a: ['rating'])
    statuses = {}
    [output] = logic.convert_many([logic.inspect(sources / 'tone.mp3')], logic.build_settings(logic.Choice(preset='MP3')),
                                  guard, engine=engine, beside=True, on_status=lambda i, t: statuses.__setitem__(i, t))
    assert statuses[0].startswith(texts.STATUS_WARNING) and 'not replaced' in statuses[0] and 'rating' in statuses[0]
    assert output == sources / 'tone (1).mp3' and bin_ == []
    assert {k: v for k, v in snapshot(sources).items() if k != output.name} == before


def test_a_source_changed_while_converting_is_not_replaced(engine, sources, guard, bin_, monkeypatch):
    source = sources / 'tone.mp3'
    real = media.decoded_audio

    def someone_saves_meanwhile(path, cancel=None):
        result = real(path, cancel)
        source.write_bytes(source.read_bytes() + b'more')
        return result

    monkeypatch.setattr(media, 'decoded_audio', someone_saves_meanwhile)
    statuses = {}
    outputs = logic.convert_many([logic.inspect(source)], logic.build_settings(logic.Choice(preset='MP3')), guard,
                                 engine=engine, beside=True, on_status=lambda i, t: statuses.__setitem__(i, t))
    assert outputs == [None] and 'changed by another program' in statuses[0] and bin_ == []
    assert source.read_bytes().endswith(b'more')


def test_the_normal_convert_still_goes_to_converted(engine, sources, guard, bin_):
    before = snapshot(sources)
    [output] = logic.convert_many([logic.inspect(sources / 'tone.mp3')],
                                  logic.build_settings(logic.Choice(preset='MP3')), guard, engine=engine)
    assert output.parent == guard.root / safety.CONVERTED and snapshot(sources) == before and bin_ == []


def test_letter_case_does_not_change_what_is_replaced():
    assert replaces_source(Path('/m/Song.MP3'), 'mp3') and replaces_source(Path('/m/song.mp3'), 'MP3')
    assert not replaces_source(Path('/m/song.flac'), 'mp3')


def test_an_upper_case_extension_is_replaced_and_keeps_its_name(engine, sources, guard, bin_):
    source = sources / 'Tone.MP3'
    (sources / 'tone.mp3').rename(source)
    [output] = logic.convert_many([logic.inspect(source)], logic.build_settings(logic.Choice(preset='MP3')), guard,
                                  engine=engine, beside=True)
    assert output.name == 'Tone.MP3' and len(bin_) == 1
    assert sorted(p.name for p in sources.iterdir() if p.suffix.lower() == '.mp3') == ['Tone.MP3']


def test_a_source_listed_twice_is_never_replaced(engine, sources, guard, bin_):
    source = sources / 'tone.mp3'
    old_bytes = source.read_bytes()
    items = [logic.inspect(source), logic.inspect(source)]
    outputs = logic.convert_many(items, logic.build_settings(logic.Choice(preset='MP3')), guard, engine=engine,
                                 beside=True)
    assert source.read_bytes() == old_bytes and bin_ == []
    assert sorted(o.name for o in outputs) == ['tone (1).mp3', 'tone (2).mp3']


# ---------- the page ----------
@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    widget = ui.ConverterTab(ctx)
    qtbot.addWidget(widget)
    qtbot.waitUntil(lambda: widget.engine is not None and not widget.busy(), timeout=20000)
    return widget


def loaded(qtbot, tab, paths):
    tab.load(paths)
    qtbot.waitUntil(lambda: len(tab.items) == len(paths) and not tab.busy(), timeout=30000)


@pytest.mark.gui
def test_the_button_asks_and_no_converts_nothing(qtbot, tab, sources, bin_, monkeypatch):
    asked = []
    monkeypatch.setattr(ui, 'confirm', lambda parent, title, text, **k: asked.append(text) or False)
    loaded(qtbot, tab, [sources / 'tone.mp3', sources / 'tone.wav'])
    index = tab.preset.findText('MP3')
    tab.preset.setCurrentIndex(index)
    tab.preset.activated.emit(index)
    before = snapshot(sources)
    assert tab.beside_button.isEnabled()
    tab.beside_button.click()
    assert asked and '2 files will be converted' in asked[0] and '1 of them already has this file type' in asked[0]
    assert not tab.busy() and snapshot(sources) == before and bin_ == []


@pytest.mark.gui
def test_yes_converts_next_to_the_originals(qtbot, tab, sources, bin_, monkeypatch):
    monkeypatch.setattr(ui, 'confirm', lambda *a, **k: True)
    loaded(qtbot, tab, [sources / 'tone.wav'])
    tab.beside_button.click()                                           # FLAC, the default preset
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)
    assert tab.items[0].output is not None and tab.items[0].output.parent == safety.resolve(sources)
    assert tab.status.text().startswith(texts.CONVERTED_BESIDE.format(count=1))
