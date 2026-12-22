"""Playback from every page and accurate handoffs between tools (UX-18 of the V3.85 UI audit)."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QLabel, QMessageBox

from app.window import MainWindow
from core import safety, shown_version
from tools.player.logic import PlayerTrack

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


def test_sidebar_follows_the_page_and_playback(qtbot, window):
    player, panel = window.tool_widgets['player'], window.player_panel
    window.show_tool('library')
    assert panel.isHidden()
    track = PlayerTrack(Path('song.flac'), 'A long title ' * 20, 'Artist', length=120)
    player.queue.add([track])
    player.queue.select(0)
    player._show_now_playing(track)
    assert panel.isHidden()  # a stopped queue still has a current song
    player._state_changed('playing')
    assert panel.isVisible() and panel.play_button.accessibleName() == 'Pause'
    assert panel.title_label.full_text() == track.title.strip()
    assert panel.artist_label.full_text() == track.artist
    player._state_changed('paused')
    assert panel.play_button.accessibleName() == 'Play'
    for page in ('settings', 'converter', 'downloader', 'analyzer', 'library'):
        window.show_tool(page)
        assert panel.isVisible()
    version = next(label for label in window.tabs.buttons[-1].findChildren(QLabel)
                   if label.property('role') == 'version')
    settings_button = window.tabs.buttons[-1]                # beside the name, or in its tooltip when there is
    assert version.text() == shown_version() and (version.isVisible() or shown_version() in settings_button.toolTip())
    #                                                        # no room (the tests' font is very wide)
    for target in (panel.cover, panel.title_label):
        qtbot.waitUntil(lambda: panel.open_button.height() >= panel.cover.height())
        point = target.mapTo(panel.open_button, target.rect().center())
        assert panel.childAt(panel.open_button.mapTo(panel, point)) is panel.open_button
        qtbot.mouseClick(panel.open_button, Qt.MouseButton.LeftButton, pos=point)
        assert window.stack.currentWidget() is player and panel.isHidden()
        window.show_tool('library')
    player._state_changed('stopped')
    assert panel.isHidden()
    player._state_changed('playing')
    player.clear_list()
    assert panel.isHidden()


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

    monkeypatch.setattr(library, 'ask_unsaved_to_send', lambda count, target: None)        # Cancel
    library.send_to_convert()
    assert sent == [] and track.changed

    monkeypatch.setattr(library, 'ask_unsaved_to_send', lambda count, target: 'as_is')     # Send saved files
    library.send_to_convert()
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)
    assert sent[-1] == [str(sources / 'tone.flac')] and track.changed
    assert library.status.text().endswith('1 unsaved edit not included.')

    converter.clear_list()
    window.show_tool('library')
    monkeypatch.setattr(library, 'ask_unsaved_to_send', lambda count, target: 'save')      # Save edits and send
    library.send_to_convert()
    wait_library(qtbot, library)
    qtbot.waitUntil(lambda: len(sent) == 2, timeout=20000)
    tagged = window.ctx.guard().root / safety.TAGGED
    assert sent[-1] == [str(tagged / 'tone.flac')] and not track.changed
    qtbot.waitUntil(lambda: not converter.busy(), timeout=20000)    # else closing the window asks about its job
