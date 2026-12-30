"""The whole way as a person goes it: songs that are really analyzed, a DJ set of them, and the Player playing it in order."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from app.window import MainWindow
from tools.analyzer import texts

pytestmark = pytest.mark.gui


def test_from_songs_to_a_playing_set(qtbot, isolated_settings, tmp_path, synth):
    folder = tmp_path / 'Music'
    folder.mkdir()
    for name, higher, bpm in (('third', 2, 126), ('first', 0, 120), ('second', 7, 123)):        # half-tones above A minor: 10A, 8A, 9A
        synth.write_wav(folder / f'{name}.wav', synth.song('A minor', bpm, 12, cents=100 * higher))
    before = {path: path.read_bytes() for path in folder.iterdir()}
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    page, player = window.tool_widgets['analyzer'], window.tool_widgets['player']
    window.show_tool('analyzer')
    page.load([folder])
    qtbot.waitUntil(lambda: not page.busy() and all(entry.result for entry in page.entries.values()) and len(page.entries) == 3, timeout=60000)
    assert page.status.text().endswith(texts.SET_INVITE)
    page.set_button.click()
    view = page.set_view
    qtbot.waitUntil(lambda: not view.busy, timeout=20000)
    assert [one.name for one in view.set.songs] == ['first', 'second', 'third'], [(one.name, one.found.bpm, one.found.camelot) for one in view.set.songs]
    view.table.setFocus()
    view.table.go_to([view.set.songs[2].id])
    QTest.keyClick(view.table, Qt.Key.Key_Up, Qt.KeyboardModifier.AltModifier)
    played = []
    player.play_track = player.play_row = lambda *a: played.append(a)           # (no sound in tests)
    player.queue.set_shuffle(True)
    view.play_button.click()
    qtbot.waitUntil(lambda: len(player.queue) == 3, timeout=20000)
    assert [track.path.stem for track in player.queue.tracks] == ['first', 'third', 'second'] and played
    assert [track.path.stem for track in player.queue.play_order()] == ['first', 'third', 'second']
    assert {path: path.read_bytes() for path in folder.iterdir()} == before     # nothing was written
    assert window.tabs.currentWidget() is page
