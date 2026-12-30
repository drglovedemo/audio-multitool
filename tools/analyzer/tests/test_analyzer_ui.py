"""BPM & Key tab in a hidden window."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from conftest import snapshot, two_look_alikes
from core import safety
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.analyzer import logic, texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    logic.save_options(set_made=True)           # (the invitation to a first DJ set: test_setview.py)
    widget = ui.AnalyzerTab(ctx)
    qtbot.addWidget(widget)
    return widget


@pytest.fixture
def songs(tmp_path, synth):
    folder = tmp_path / 'Music'
    folder.mkdir()
    synth.write_wav(folder / 'b.wav', synth.song('E major', 110, 12))
    synth.write_wav(folder / 'a.wav', synth.song('A minor', 128, 12))
    return folder


def wait(qtbot, tab):
    qtbot.waitUntil(lambda: not tab.busy(), timeout=60000)


def column(tab, number):
    return [song.text(number) for song in tab.table.songs()]


def test_added_songs_are_analyzed(qtbot, tab, songs, fixture_dir):
    before = snapshot(songs)
    tab.accept_files([songs / 'b.wav', songs / 'a.wav', fixture_dir / 'red.jpg'])
    wait(qtbot, tab)
    assert column(tab, ui.FILE) == ['b.wav', 'a.wav', 'red.jpg']         # the order they were added
    assert column(tab, ui.BPM)[:2] == ['110', '128']
    assert column(tab, ui.KEY)[:2] == ['E major', 'A minor']
    assert column(tab, ui.CAMELOT)[:2] == ['12B', '8A']
    assert column(tab, ui.NOTES)[2] == 'This file has no audio.'
    assert 'Analyzed 2 songs. 1 could not be read' in tab.status.text()
    assert snapshot(songs) == before

    tab.accept_files([songs])                       # already in the list: not added twice
    wait(qtbot, tab)
    assert len(tab.table.songs()) == 3


def test_range_sorting_copy_and_csv(qtbot, tab, songs):
    tab.accept_files([songs])
    wait(qtbot, tab)
    assert column(tab, ui.BPM) == ['128', '110']    # folder order: a.wav, b.wav
    tab.range_box.setCurrentText('60–120')          # shown again at once, no new analysis
    assert column(tab, ui.BPM) == ['64', '110']
    assert logic.options()['bpm_range'] == '60–120'
    tab.table.sortByColumn(ui.BPM, Qt.SortOrder.DescendingOrder)
    assert column(tab, ui.FILE) == ['b.wav', 'a.wav']
    tab.table.sortByColumn(ui.CAMELOT, Qt.SortOrder.AscendingOrder)
    assert column(tab, ui.CAMELOT) == ['8A', '12B']

    tab.copy_results()
    lines = QApplication.clipboard().text().splitlines()
    assert lines[0].split('\t') == list(texts.CSV_HEADER) and lines[1].split('\t')[:4] == ['a.wav', '64', 'A minor', '8A']

    tab.save_csv()
    wait(qtbot, tab)
    saved = list((current_guard().root / safety.REPORTS).glob('*.csv'))
    assert len(saved) == 1 and saved[0].name in tab.status.text()
    assert '\n'.join(saved[0].read_text(encoding='utf-8-sig').splitlines()[1:]).count(',64,') == 1


def test_analyze_again_remove_and_clear(qtbot, tab, songs):
    tab.accept_files([songs])
    wait(qtbot, tab)
    tab.start()                                     # nothing left without a result
    assert 'Everything is analyzed' in tab.status.text()
    tab.table.setCurrentItem(tab.table.songs()[0])
    tab.start()                                     # the selected song again
    wait(qtbot, tab)
    assert column(tab, ui.BPM) == ['128', '110']
    tab.table.setCurrentItem(tab.table.songs()[0])
    tab.remove_selected()
    assert column(tab, ui.FILE) == ['b.wav'] and len(tab.entries) == 1
    tab.clear_list()
    assert tab.table.topLevelItemCount() == 0 and not tab.copy_button.isEnabled()


def test_songs_known_from_before_show_their_result_at_once(qtbot, tab, songs, monkeypatch):
    """PRODUCT-10: after Clear (or a restart) the same songs are not analyzed again, unless they are selected."""
    tab.accept_files([songs / 'a.wav'])
    wait(qtbot, tab)
    done = []
    real = logic.analyze
    monkeypatch.setattr(logic, 'analyze', lambda path, **k: done.append(path.name) or real(path, **k))
    tab.clear_list()
    tab.accept_files([songs])
    wait(qtbot, tab)
    assert done == ['b.wav'] and column(tab, ui.BPM) == ['128', '110']
    assert tab.status.text() == 'Analyzed 1 song. 1 was known from before.'
    tab.clear_list()
    tab.accept_files([songs])
    wait(qtbot, tab)
    assert done == ['b.wav'] and column(tab, ui.CAMELOT) == ['8A', '12B']
    assert tab.status.text().startswith('These 2 songs were analyzed before')
    tab.table.setCurrentItem(tab.table.songs()[0])
    tab.start()
    wait(qtbot, tab)
    assert done == ['b.wav', 'a.wav'] and tab.status.text() == 'Analyzed 1 song.'


def test_play_sends_the_selected_songs_to_the_player(qtbot, tab, songs):
    tab.accept_files([songs / 'b.wav', songs / 'a.wav'])
    wait(qtbot, tab)
    got = []
    tab.ctx.bus.play.connect(lambda paths, now: got.append((paths, now)))
    tab.play_selected()
    assert got == [] and 'Select the songs' in tab.status.text()
    tab.table.setCurrentItem(tab.table.songs()[1])
    tab.play_selected(True)
    tab.play_selected(False)
    assert got == [([str(songs / 'a.wav')], True), ([str(songs / 'a.wav')], False)]
    assert 'Added 1 song to the Player' in tab.status.text()


def test_play_a_song_that_was_deleted_says_so(qtbot, tab, songs):
    tab.accept_files([songs / 'b.wav'])
    wait(qtbot, tab)
    (songs / 'b.wav').unlink()
    got = []
    tab.ctx.bus.play.connect(lambda paths, now: got.append(paths))
    tab.table.setCurrentItem(tab.table.songs()[0])
    tab.play_selected()
    assert got == [] and 'b.wav could not be found' in tab.status.text()


def test_a_song_that_could_not_be_analyzed_has_its_reason_in_details(qtbot, tab, fixture_dir):
    """UX-09: right-click → Details… (or ⌘I / Ctrl+I) shows the whole reason, without hovering."""
    tab.accept_files([fixture_dir / 'red.jpg'])
    wait(qtbot, tab)
    dialog = tab.show_row_details(tab.table.songs()[0])
    assert dialog.summary.text() == 'red.jpg: could not be analyzed'
    assert 'Notes: This file has no audio.' in dialog.text() and str(fixture_dir / 'red.jpg') in dialog.text()
    dialog.close()


def test_bpm_buttons_say_what_they_will_do_and_what_copy_leaves_out(qtbot, tab, fixture_dir, tmp_path, synth):
    """UX-16: Analyze says selected or remaining, and Copy/CSV say how many results they hold and what is left out."""
    song = tmp_path / 'song.wav'
    synth.write_wav(song, synth.song('A minor', 128, 8))
    tab.accept_files([song, fixture_dir / 'red.jpg'])
    wait(qtbot, tab)
    assert tab.copy_button.text() == 'Copy results (1)' and tab.save_button.text() == 'Save as CSV (1)'
    assert tab.start_button.text() == 'Analyze 1 song'             # the one that could not be read
    assert tab.scope.text() == 'Copy and CSV include the 1 song with a result; 1 that could not be analyzed is left out.'
    tab.table.setCurrentItem(tab.table.songs()[0])
    assert tab.start_button.text() == 'Analyze 1 selected song'
    tab.copy_results()
    assert tab.status.text().startswith('Copied 1 result (1 without a result left out)')


def test_songs_with_names_that_only_look_alike_are_both_listed(qtbot, tab, songs):
    pair = two_look_alikes(songs, (songs / 'b.wav').read_bytes(), '.wav')
    for path in pair:
        tab.accept_files([path])
        wait(qtbot, tab)
    assert [e.path for e in tab.entries.values()] == pair
