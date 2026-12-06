"""Playback from every page and accurate handoffs between tools (UX-18 of the V3.85 UI audit)."""
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from app.window import MainWindow
from core import safety

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    return win


def test_the_song_playing_can_be_paused_from_any_page(qtbot, window, monkeypatch):
    player, bar = window.tool_widgets['player'], window.bottom_bar
    pressed = []
    monkeypatch.setattr(player, 'toggle_play', lambda: pressed.append(True))
    bar.play_pause.disconnect()
    bar.play_pause.connect(player.toggle_play)
    window.show_tool('library')
    assert bar.playing.isHidden()                         # nothing plays: nothing shown
    player.now_playing.emit('Song title', True)
    assert not bar.playing.isHidden() and bar.playing_label.full == 'Song title'
    assert bar.playing_button.text() == 'Pause' and bar.playing_button.accessibleName() == 'Pause Song title'
    bar.playing_button.click()
    assert pressed == [True]
    player.now_playing.emit('Song title', False)
    assert bar.playing_button.text() == 'Play'
    window.show_tool('player')                            # the Player has its own controls
    assert bar.playing.isHidden()
    window.show_tool('converter')
    assert not bar.playing.isHidden()
    bar.open_player_button.click()
    assert window.stack.currentWidget() is player
    player.now_playing.emit('', False)
    window.show_tool('library')
    assert bar.playing.isHidden()


def wait_library(qtbot, library):
    qtbot.waitUntil(lambda: not library.busy(), timeout=20000)


def test_edit_tags_selects_exactly_that_song_even_when_it_is_already_in_the_list(qtbot, window, sources):
    library = window.tool_widgets['library']
    library.load([sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.wav'])
    wait_library(qtbot, library)
    assert library.selected() == []
    assert window.bus.send('library', [str(sources / 'tone.flac')]) is None     # what Edit tags in the Player does
    wait_library(qtbot, library)
    assert [t.path.name for t in library.selected()] == ['tone.flac']
    assert len(library.model.tracks) == 3 and window.stack.currentWidget() is library


def test_send_to_convert_never_drops_unsaved_edits_silently(qtbot, window, sources, monkeypatch):
    library, converter = window.tool_widgets['library'], window.tool_widgets['converter']
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)
    library.load([sources / 'tone.flac'])
    wait_library(qtbot, library)
    track = library.model.tracks[0]
    track.current['title'] = 'Edited'
    sent = []
    window.bus.files.connect(lambda target, paths: sent.append(paths))

    monkeypatch.setattr(library, 'ask_unsaved_for_convert', lambda count: None)        # Cancel
    library.send_to_convert()
    assert sent == [] and track.changed

    monkeypatch.setattr(library, 'ask_unsaved_for_convert', lambda count: 'as_is')     # Send saved files
    library.send_to_convert()
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)
    assert sent[-1] == [str(sources / 'tone.flac')] and track.changed
    assert library.status.text().endswith('1 unsaved edit not included.')

    converter.clear_list()
    window.show_tool('library')
    monkeypatch.setattr(library, 'ask_unsaved_for_convert', lambda count: 'save')      # Save edits and send
    library.send_to_convert()
    wait_library(qtbot, library)
    qtbot.waitUntil(lambda: len(sent) == 2, timeout=20000)
    tagged = window.ctx.guard().root / safety.TAGGED
    assert sent[-1] == [str(tagged / 'tone.flac')] and not track.changed
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)    # else closing the window asks about its job
