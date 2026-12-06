"""Results that follow the list, and Cancel that keeps finished files (UX-02 and UX-03 of the V3.85 UI audit)."""
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from core import safety
from core.bus import Bus
from core.errors import Cancelled
from core.jobs import JobManager
from core.proc import CancelToken
from core.safety import current_guard
from core.toolkit import Context
from tools.converter import logic, ui


def test_each_finished_file_is_reported_before_a_cancel(guard, sources):
    """Real ffmpeg, one file at a time: Cancel right after the first file is published."""
    items = [logic.inspect(sources / 'tone.wav'), logic.inspect(sources / 'tone.flac')]
    token = CancelToken()
    made = []

    def finished(index, path):
        made.append((index, path))
        token.cancel()

    settings = logic.build_settings(logic.Choice(preset='MP3', encoder='libmp3lame', muxer='mp3', extension='mp3'))
    with pytest.raises(Cancelled):
        logic.convert_many(items, settings, guard, cancel=token, on_output=finished, workers=1)
    assert [index for index, _path in made] == [0] and made[0][1].is_file()
    assert made[0][1].parent == guard.root / safety.CONVERTED


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: None)
    widget = ui.ConverterTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    qtbot.waitUntil(lambda: widget.engine is not None and not widget.busy(), timeout=20000)
    widget.sent = []
    widget.ctx.bus.files.connect(lambda target, paths: widget.sent.append(paths))
    return widget


def wait(qtbot, tab):
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)


def add(qtbot, tab, paths):
    tab.load(paths)
    wait(qtbot, tab)


def fake_converter(monkeypatch, tmp_path, *, cancel_after: int, fail: tuple = ()):
    """convert_many that makes a small file per item, fails the items in ``fail``, and is cancelled after
    ``cancel_after`` items (the rest never start). Records which items each run was asked to convert."""
    runs = []
    plan = {'cancel_after': cancel_after, 'fail': fail}

    def convert_many(items, settings, guard, *, cancel=None, on_status, on_output, **_kw):
        runs.append([item.path.name for item in items])
        outputs = []
        for index, item in enumerate(items):
            if index == plan['cancel_after']:
                cancel.cancel()
                raise Cancelled()
            if item.path.name in plan['fail']:
                on_status(index, 'Failed: ffmpeg said: Invalid data found when processing input')
                outputs.append(None)
                continue
            path = guard.folder(safety.CONVERTED) / f'{item.path.stem}-{len(runs)}.mp3'
            path.write_bytes(b'converted')
            on_status(index, f'Done → {path.name}')
            on_output(index, path)
            outputs.append(path)
        return outputs

    monkeypatch.setattr(logic, 'convert_many', convert_many)
    return runs, plan


@pytest.mark.gui
def test_after_cancel_finished_rows_keep_play_send_and_the_summary_tells_each_case(qtbot, tab, sources, monkeypatch,
                                                                                    tmp_path):
    runs, plan = fake_converter(monkeypatch, tmp_path, cancel_after=2, fail=('tone.flac',))
    add(qtbot, tab, [sources / 'tone.wav', sources / 'tone.flac', sources / 'tone.ogg'])
    tab.start()
    wait(qtbot, tab)
    assert tab.status.text() == 'Cancelled: 1 saved, 1 failed, 1 not converted.'
    songs = tab.table.songs()
    assert songs[0].text(2).startswith('Done') and songs[1].text(2).startswith('Failed')
    assert songs[2].text(2) == 'Not converted (cancelled)'
    first = tab.items[0].output
    assert first.is_file() and tab.play_button.isEnabled() and tab.send_button.text() == 'Send all to Library (1)'
    tab.send_to_library()
    assert tab.sent == [[str(first)]]

    # Convert again with nothing selected: the finished file is left out, the others are tried again.
    plan.update(cancel_after=99, fail=())
    tab.start()
    wait(qtbot, tab)
    assert runs == [['tone.wav', 'tone.flac', 'tone.ogg'], ['tone.flac', 'tone.ogg']]
    assert all(item.output for item in tab.items) and tab.items[0].output == first


@pytest.mark.gui
def test_convert_again_skips_only_files_made_with_the_same_settings(qtbot, tab, sources, monkeypatch, tmp_path):
    runs, _plan = fake_converter(monkeypatch, tmp_path, cancel_after=99)
    add(qtbot, tab, [sources / 'tone.wav', sources / 'tone.flac'])
    tab.start()
    wait(qtbot, tab)
    tab.start()                                                   # everything is done with these settings
    assert runs == [['tone.wav', 'tone.flac']] and 'already converted with these settings' in tab.status.text()
    tab.table.setCurrentItem(tab.table.songs()[1])                # a selected file is converted again on request
    tab.start()
    wait(qtbot, tab)
    assert runs[-1] == ['tone.flac']
    tab.table.clearSelection()
    ui_choose = tab.preset.findText('WAV / PCM')
    tab.preset.setCurrentIndex(ui_choose)
    tab.preset.activated.emit(ui_choose)                          # other settings: both are converted again
    tab.start()
    wait(qtbot, tab)
    assert runs[-1] == ['tone.wav', 'tone.flac']


@pytest.mark.gui
def test_send_and_play_only_use_results_shown_in_the_list(qtbot, tab, sources, monkeypatch, tmp_path):
    fake_converter(monkeypatch, tmp_path, cancel_after=99)
    add(qtbot, tab, [sources / 'tone.wav'])
    tab.start()
    wait(qtbot, tab)
    old = tab.items[0].output
    tab.clear_list()
    assert not tab.send_button.isEnabled() and not tab.play_button.isEnabled()      # Clear resets the results
    assert tab.result_paths() == ([], False)
    add(qtbot, tab, [sources / 'tone.flac', sources / 'tone.ogg'])
    tab.start()
    wait(qtbot, tab)
    assert tab.send_button.text() == 'Send all to Library (2)'
    tab.send_to_library()
    assert old not in [Path(p) for p in tab.sent[-1]] and len(tab.sent[-1]) == 2     # batch A never comes back
    tab.table.setCurrentItem(tab.table.songs()[1])
    assert tab.send_button.text() == 'Send selected to Library (1)'
    tab.send_to_library()
    assert tab.sent[-1] == [str(tab.items[1].output)]
    tab.remove_selected()
    assert tab.send_button.text() == 'Send all to Library (1)'
