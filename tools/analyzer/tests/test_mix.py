"""PRODUCT-8: "Show songs that mix with this": which songs mix, and the bar that hides the others."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.analyzer import logic, texts, ui

# The Camelot wheel written out: each code and the four it mixes with.
WHEEL = '''1A 1A 1B 2A 12A | 2A 2A 2B 3A 1A | 3A 3A 3B 4A 2A | 4A 4A 4B 5A 3A | 5A 5A 5B 6A 4A | 6A 6A 6B 7A 5A
7A 7A 7B 8A 6A | 8A 8A 8B 9A 7A | 9A 9A 9B 10A 8A | 10A 10A 10B 11A 9A | 11A 11A 11B 12A 10A | 12A 12A 12B 1A 11A
1B 1B 1A 2B 12B | 2B 2B 2A 3B 1B | 3B 3B 3A 4B 2B | 4B 4B 4A 5B 3B | 5B 5B 5A 6B 4B | 6B 6B 6A 7B 5B
7B 7B 7A 8B 6B | 8B 8B 8A 9B 7B | 9B 9B 9A 10B 8B | 10B 10B 10A 11B 9B | 11B 11B 11A 12B 10B | 12B 12B 12A 1B 11B'''


def result(path, bpm=124.0, code='8A', **more):
    return logic.Result(Path(path), bpm=bpm, beat_strength=0.9, key='A minor', camelot=code, key_score=0.9,
                        key_margin=0.9, **more)


def test_every_code_mixes_with_four():
    rows = [row.split() for row in WHEEL.replace('\n', '|').split('|')]
    codes = {row[0] for row in rows}
    assert len(codes) == 24
    for code, *mixing in rows:
        assert {other for other in codes if logic.mixes(result('a', code=code), result('b', code=other))} == set(mixing)


@pytest.mark.parametrize('one, other, fits', [(100, 106, True), (106, 100, True), (100, 106.2, False), (87, 174, True),
                                              (174, 90, True), (85, 181, False), (128, 64, True), (120, 90, False)])
def test_speeds_mix_within_six_percent_also_at_half_or_double(one, other, fits):
    assert logic.mixes(result('a', one), result('b', other)) is fits


def test_songs_without_bpm_or_key_never_mix():
    whole = result('a')
    assert not logic.mixes(whole, result('b', None)) and not logic.mixes(result('b', code=''), whole)


SONGS = {'one/chosen.mp3': (124, '8A'), 'one/same.mp3': (124, '8A'), 'two/slow.mp3': (62, '9A'), 'two/fast.mp3': (150, '8A'),
         'three/other key.mp3': (124, '3B'), 'three/no key.mp3': (124, ''), 'one/letter.mp3': (128, '8B')}


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    monkeypatch.setattr(ui.AnalyzerTab, 'analyze', lambda self, ids, again=False: None)     # results are made up
    widget = ui.AnalyzerTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(960, 600)
    widget.show()
    for name in SONGS:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(b'RIFF')
    widget.load([tmp_path / 'one', tmp_path / 'two', tmp_path / 'three'])
    qtbot.waitUntil(lambda: not widget.busy() and len(widget.entries) == len(SONGS), timeout=20000)
    for entry in list(widget.entries.values()):
        bpm, code = SONGS[f'{entry.path.parent.name}/{entry.path.name}']
        widget._show_result(entry.id, result(entry.path, bpm, code))
    return widget


def entry(tab, name):
    return next(e for e in tab.entries.values() if e.path.name == name)


def shown(tab):
    return [song.text(ui.FILE) for song in tab.table.songs() if not song.isHidden()]


@pytest.mark.gui
def test_only_the_songs_that_mix_are_shown(tab):
    assert not tab.mix_bar.isVisible()
    folders = tab.table.groups()
    folders[2].setExpanded(True)
    tab.table.selectAll()
    tab.mix_bar.show_for(entry(tab, 'chosen.mp3'))
    assert sorted(shown(tab)) == ['chosen.mp3', 'letter.mp3', 'same.mp3', 'slow.mp3']
    assert tab.mix_bar.isVisible()
    assert tab.mix_bar.words.text() == texts.MIX_BAR.format(count=3, name='chosen.mp3', code='8A', bpm='124')
    assert [folder.isHidden() for folder in folders] == [False, False, True]
    assert folders[0].isExpanded() and folders[1].isExpanded()          # the songs can be seen
    assert 'fast.mp3' not in [tab.entries[i].path.name for i in tab._selected_ids()]

    # Copy, CSV, Play and Remove take what is shown, and say so; also after sorting.
    tab.table.sortByColumn(ui.BPM, Qt.SortOrder.DescendingOrder)
    assert len(shown(tab)) == 4 and tab.copy_button.text() in (texts.COPY_COUNT.format(count=4), f'{texts.COPY_SHORT} (4)')
    assert tab.scope.text() == texts.SCOPE_SHOWN.format(count=4) and tab.scope.isVisible()
    tab.copy_results()
    assert len(QApplication.clipboard().text().splitlines()) == 5 and texts.COPIED_SHOWN in tab.status.text()
    tab.table.clearSelection()
    folders[1].setSelected(True)                                        # a folder: only its songs that are shown
    tab.remove_selected()
    assert sorted(e.path.name for e in tab.entries.values()) == sorted(Path(n).name for n in SONGS if n != 'two/slow.mp3')
    assert tab.mix_bar.words.text() == texts.MIX_BAR.format(count=2, name='chosen.mp3', code='8A', bpm='124')

    tab.mix_bar.all_button.click()
    assert len(shown(tab)) == 6 and not tab.mix_bar.isVisible()
    assert [folder.isExpanded() for folder in tab.table.groups()] == [False, False, True]     # as they were
    assert not any(folder.isHidden() for folder in tab.table.groups())
    assert tab.copy_button.text() in (texts.COPY_COUNT.format(count=6), f'{texts.COPY_SHORT} (6)')


@pytest.mark.gui
def test_the_bar_follows_the_list(qtbot, tab, tmp_path):
    chosen = entry(tab, 'chosen.mp3')
    tab.mix_bar.show_for(chosen)
    tab.range_box.setCurrentIndex(tab.range_box.findData('60–120'))         # 124 is shown as 62: the same songs mix
    assert len(shown(tab)) == 4 and '62 BPM' in tab.mix_bar.words.text()
    entry(tab, 'fast.mp3').result = result('x', 126, '7A')                  # analyzed again
    tab._analyzed((1, 0), 1)
    assert 'fast.mp3' in shown(tab)
    (tmp_path / 'new.mp3').write_bytes(b'RIFF')
    tab.load([tmp_path / 'new.mp3'])                                        # added songs must be seen
    qtbot.waitUntil(lambda: not tab.busy() and len(tab.entries) == 8, timeout=20000)
    assert tab.mix_bar.entry is None and len(shown(tab)) == 8
    tab.mix_bar.show_for(chosen)
    tab.table.clearSelection()
    tab.table.song_for(chosen).setSelected(True)
    tab.remove_selected()                                                   # the chosen song itself goes
    assert tab.mix_bar.entry is None and len(shown(tab)) == 7
    tab.mix_bar.show_for(entry(tab, 'same.mp3'))
    tab.clear_list()
    assert tab.mix_bar.entry is None and not tab.mix_bar.isVisible()


@pytest.mark.gui
def test_menu_and_keyboard(tab):
    menu = QMenu()
    tab._mix_action(entry(tab, 'other key.mp3'), menu).trigger()
    assert shown(tab) == ['other key.mp3']
    assert tab.mix_bar.words.text() == texts.MIX_NONE.format(name='other key.mp3', code='3B', bpm='124')
    assert not tab._mix_action(entry(tab, 'no key.mp3'), menu).isEnabled()
    tab.toggle_mix()                    # the current row is a folder or none: every song again
    assert tab.mix_bar.entry is None
    tab.table.setCurrentItem(tab.table.song_for(entry(tab, 'no key.mp3')))
    tab.toggle_mix()
    assert tab.mix_bar.entry is None and tab.status.text() == texts.MIX_NEEDS
    tab.table.setCurrentItem(tab.table.song_for(entry(tab, 'same.mp3')))
    tab.toggle_mix()
    assert len(shown(tab)) == 4
    tab.toggle_mix()
    assert len(shown(tab)) == len(SONGS)


@pytest.mark.gui
def test_a_long_name_fits_the_bar(tab):
    chosen = entry(tab, 'chosen.mp3')
    chosen.path = chosen.path.with_name('A very long name ' * 12 + '(Extended Mix).mp3')
    tab.mix_bar.show_for(chosen)
    QApplication.processEvents()
    assert '(Extended Mix).mp3' in tab.mix_bar.words.text() and len(tab.mix_bar.words.text()) < 160
    button = tab.mix_bar.all_button
    assert button.width() >= button.sizeHint().width() and tab.mix_bar.width() <= tab.width()
