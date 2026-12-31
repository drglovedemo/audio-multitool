"""The Player page in a hidden window, with a fake sound card and fake decoder (no real sound)."""
from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QStyle, QStyleOptionSlider

from conftest import make_tone
from core.bus import Bus
from core.errors import MediaError
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from core.sound import output, texts as sound_texts
from tools.player import logic, texts, ui
from tools.player.eq_ui import BandSlider

pytestmark = pytest.mark.gui

ROOT = Path(__file__).resolve().parents[3]


class PickyDecoder:
    """Like the fake decoder, but a file called bad*.mp3 cannot be decoded."""

    def __init__(self, fakes):
        self.fakes = fakes

    def __call__(self, path, rate, start=0.0):
        decoder = self.fakes.FakeDecoder(path, rate, start)
        if Path(path).name.startswith('bad'):
            decoder.data, decoder.error = b'', MediaError(f'“{Path(path).name}” could not be played. ffmpeg said: broken')
        return decoder


@pytest.fixture
def make_tab(qtbot, isolated_settings, monkeypatch, fakes):
    made = []

    def build(seconds=1.0, speed=5.0, decoder=None):
        fakes.FakeDecoder.seconds = seconds
        ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
        tab = ui.PlayerTab(ctx)
        qtbot.addWidget(tab)
        backends = []

        def backend_factory(on_change):
            backends.append(fakes.FakeBackend(fakes.Clock(speed=speed), on_change=on_change))
            return backends[-1]

        monkeypatch.setattr(tab, '_create_output', lambda: output.AudioOutput(      # as the page makes it
            tab, backend_factory=backend_factory, decoder=decoder or fakes.FakeDecoder, preload_eq=False))
        tab.backends = backends
        made.append(tab)
        return tab

    yield build
    for tab in made:
        tab.shutdown()


def songs(*names):
    return [logic.PlayerTrack(Path(f'/music/{name}'), name.rsplit('.', 1)[0], 'Artist', 'Album', 1.0) for name in names]


def fill(tab, *names):
    tab.queue.add(songs(*names))
    tab._refill()


def titles(tab):
    return [song.text(ui.TITLE) for song in tab.table.songs()]


def playing_title(tab):
    return tab.queue.current.title if tab.queue.current else None


def failed(tab):
    return [track.title for track in tab.queue.tracks if track.problem]


def wait_state(qtbot, tab, state):
    def there():
        assert tab.state == state, (f'the page says {tab.state}, the engine {tab.audio and tab.audio.state}, '
                                    f'held {tab._held}, playing {playing_title(tab)}')
    qtbot.waitUntil(there, timeout=10000)


def test_added_files_show_their_tags_and_the_sources_are_untouched(qtbot, make_tab, tmp_path, fixture_dir):
    from conftest import snapshot
    folder = tmp_path / 'Music'
    folder.mkdir()
    make_tone(folder / 'one.mp3', seconds=2.0, metadata={'title': 'First', 'artist': 'Ann', 'album': 'Disc'})
    make_tone(folder / 'two.flac', seconds=3.0)
    before = snapshot(folder)
    tab = make_tab()
    tab.accept_files([folder, fixture_dir / 'red.jpg'])
    qtbot.waitUntil(lambda: len(tab.table.songs()) == 2, timeout=30000)
    assert titles(tab) == ['First', 'two']                   # no tags: the file name
    assert tab.table.songs()[0].text(ui.ARTIST) == 'Ann'
    assert tab.table.songs()[0].text(ui.LENGTH) == '0:02'
    qtbot.waitUntil(lambda: 'Not added' in tab.status.text(), timeout=5000)
    assert 'red.jpg' in tab.status.text()                    # a picture cannot be played: said plainly
    assert snapshot(folder) == before


def test_play_next_and_previous(qtbot, make_tab, fakes):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab.play_row(1)
    wait_state(qtbot, tab, 'playing')
    assert playing_title(tab) == 'b'
    assert tab.title_label.text() == 'b' and tab.detail_label.text() == 'Artist · Album'
    rows = tab.table.songs()
    assert rows[1].icon(ui.TITLE).isNull() is False and rows[0].icon(ui.TITLE).isNull()
    tab.next()
    assert playing_title(tab) == 'c'
    tab.previous()                                           # played under 3 s: the song before
    assert playing_title(tab) == 'b'
    tab.next()
    tab.next()                                               # past the last song: stays on it
    assert playing_title(tab) == 'c' and 'last song' in tab.status.text()


def test_play_button_pauses_and_resumes_and_space_does_the_same(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.toggle_play()
    assert 'first' in tab.status.text()                      # empty list: asks for songs
    fill(tab, 'a.mp3')
    tab.toggle_play()                                        # nothing chosen yet: starts the first song
    wait_state(qtbot, tab, 'playing')
    assert tab.play_button.accessibleName() == 'Pause'
    tab.toggle_play()
    wait_state(qtbot, tab, 'paused')
    assert tab.play_button.accessibleName() == 'Play'
    tab.toggle_play()
    wait_state(qtbot, tab, 'playing')


def test_every_quick_press_of_play_counts_before_the_sound_thread_has_answered(qtbot, make_tab):
    """v.8.14.0: a second press before the engine's answer repeated the first one, so it seemed to be lost."""
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    tab.toggle_play()
    tab.toggle_play()                                        # pressed again before the song could begin
    assert tab.play_button.accessibleName() == 'Play'
    wait_state(qtbot, tab, 'paused')
    for presses in (2, 3, 4, 5):
        was = tab.is_playing
        for _ in range(presses):
            tab.toggle_play()
        assert tab.is_playing == (was if presses % 2 == 0 else not was)
        shown = 'Pause' if tab.is_playing else 'Play'
        assert tab.play_button.accessibleName() == shown     # the button answers at once
        qtbot.waitUntil(lambda: tab._wanted is None, timeout=5000)
        wait_state(qtbot, tab, 'playing' if shown == 'Pause' else 'paused')
        assert tab.audio.state == tab.state and tab.play_button.accessibleName() == shown


def test_pause_while_the_output_is_connecting_pauses_instead_of_starting_again(qtbot, make_tab, fakes, monkeypatch):
    """A Bluetooth output can take ~2 s to open; the button shows Pause meanwhile (v.8.10.0)."""
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    may_open = threading.Event()
    slow_open = fakes.FakeBackend.open
    monkeypatch.setattr(fakes.FakeBackend, 'open', lambda *args: (may_open.wait(10), slow_open(*args))[1])
    try:
        tab.play_row(0)
        wait_state(qtbot, tab, 'connecting')
        assert tab.play_button.accessibleName() == 'Pause'
        tab.toggle_play()
    finally:
        may_open.set()
    wait_state(qtbot, tab, 'paused')
    assert len(fakes.FakeDecoder.made) == 1 and tab.audio.position < 0.5


def test_seeking_moves_the_position_and_the_labels(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    tab.queue.tracks[0].length = 30.0
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    assert tab.seek_slider.maximum() == 30000 and tab.total_label.text() == '0:30'
    tab.seek(20.0)
    qtbot.waitUntil(lambda: tab.audio.position >= 20.0, timeout=5000)
    assert tab.elapsed_label.text() == '0:20'
    tab.skip(5)
    qtbot.waitUntil(lambda: tab.audio.position >= 25.0, timeout=5000)
    tab.skip(-100)                                           # never before the start
    qtbot.waitUntil(lambda: tab.audio.position < 2.0, timeout=5000)
    tab.seek(999)                                            # never past the end
    qtbot.waitUntil(lambda: tab.audio.position >= 29.0, timeout=5000)


class Silence:
    """A very long song that costs nothing to make (a seek makes a new decoder)."""
    finished, error = False, None

    def __init__(self, path, rate, start=0.0):
        pass

    def start(self):
        return self

    def read(self, max_bytes):
        return bytes(max_bytes - max_bytes % 8)

    def stop(self):
        pass


def test_quick_and_held_arrow_keys_add_up_and_the_bar_never_jumps_back(qtbot, make_tab):
    tab = make_tab(speed=1.0, decoder=Silence)
    fill(tab, 'a.mp3')
    tab.queue.tracks[0].length = 300.0
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    shown = []
    tab.position_shown.connect(shown.append)
    for _ in range(3):
        tab.skip(5)                                          # three presses at once
    assert 15.0 <= tab._place() < 16.0
    for _ in range(20):                                      # a held key
        tab.skip(5)
        qtbot.wait(20)
    qtbot.waitUntil(lambda: tab._asked is None, timeout=5000)
    assert 115.0 <= tab.audio.position < 121.0
    assert shown == sorted(shown)


def test_a_song_that_ends_starts_the_next_and_the_last_one_stops(qtbot, make_tab):
    tab = make_tab(seconds=0.5, speed=10.0)
    fill(tab, 'a.mp3', 'b.mp3')
    tab.play_row(0)
    qtbot.waitUntil(lambda: playing_title(tab) == 'b', timeout=10000)
    qtbot.waitUntil(lambda: tab.state == 'stopped' and tab.elapsed_label.text() == '0:00', timeout=10000)
    assert playing_title(tab) == 'b'


def test_play_after_the_list_has_ended_plays_the_songs_added_since_or_starts_again(qtbot, make_tab, fakes):
    tab = make_tab(seconds=0.5, speed=10.0)

    def play_to_the_end():
        count = len(fakes.FakeDecoder.made)
        tab.toggle_play()
        qtbot.waitUntil(lambda: tab.queue.finished and tab.state == 'stopped', timeout=10000)
        return [Path(decoder.path).stem for decoder in fakes.FakeDecoder.made[count:]]

    fill(tab, 'a.mp3', 'b.mp3')
    assert play_to_the_end() == ['a', 'b']
    fill(tab, 'c.mp3')
    assert play_to_the_end() == ['c']                        # not b again
    assert play_to_the_end() == ['a', 'b', 'c']


def test_repeat_one_keeps_playing_the_same_song(qtbot, make_tab):
    tab = make_tab(seconds=0.5, speed=10.0)
    fill(tab, 'a.mp3', 'b.mp3')
    tab.cycle_repeat()
    tab.cycle_repeat()
    assert tab.queue.repeat == logic.REPEAT_ONE
    tab.play_row(0)
    qtbot.waitUntil(lambda: len([d for d in tab.audio._feeder._make_decoder.made if d.path.name == 'a.mp3']) >= 3,
                    timeout=10000)
    assert playing_title(tab) == 'a'


def test_a_song_that_cannot_be_decoded_is_said_plainly_and_the_next_one_plays(qtbot, make_tab, fakes):
    tab = make_tab(seconds=30.0, speed=1.0, decoder=PickyDecoder(fakes))
    fill(tab, 'bad1.mp3', 'good.mp3')
    tab.play_row(0)
    qtbot.waitUntil(lambda: playing_title(tab) == 'good' and tab.state == 'playing', timeout=10000)
    assert 'bad1.mp3' in tab.status.text() and 'could not be played' in tab.status.text()
    assert 'could not be played' in tab.table.songs()[0].toolTip(ui.TITLE)


def test_when_every_song_fails_it_stops_instead_of_looping(qtbot, make_tab, fakes):
    tab = make_tab(decoder=PickyDecoder(fakes))
    fill(tab, 'bad1.mp3', 'bad2.mp3')
    tab.cycle_repeat()                                       # repeat all would otherwise go round forever
    tab.play_row(0)
    qtbot.waitUntil(lambda: len(failed(tab)) == 2, timeout=10000)
    qtbot.wait(300)
    assert tab.state == 'stopped' and len(fakes.FakeDecoder.made) == 2


def test_a_failed_songs_mark_belongs_to_that_song_only(qtbot, make_tab, fakes):
    """v.8.10.0: the reasons were kept by memory address, which Python gives to new songs once the failed ones are gone:
    healthy songs turned red with another file's error."""
    tab = make_tab(decoder=PickyDecoder(fakes))
    for _ in range(5):
        tab.queue.add(songs(*(f'bad{n}.mp3' for n in range(40))))
        for track in tab.queue.tracks:
            tab.queue.select(tab.queue.tracks.index(track))
            tab._error(f'“{track.path.name}” could not be played.')
        assert len(failed(tab)) == 40
        track = None
        tab.queue.remove(range(40))
        tab._refill()
        tab.queue.add(songs(*(f'good{n}.mp3' for n in range(200))))
        tab._refill()
        assert not [s for s in tab.table.songs() if 'could not' in s.toolTip(ui.TITLE)]
        tab.clear_list()


def test_a_failed_song_that_plays_later_is_no_longer_red(qtbot, make_tab, fakes):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    tab.queue.tracks[0].problem = '“a.mp3” could not be found (moved or deleted).'
    tab._refill()
    assert 'could not be found' in tab.table.songs()[0].toolTip(ui.TITLE)
    tab.play_row(0)
    qtbot.waitUntil(lambda: not failed(tab), timeout=5000)
    assert 'could not' not in tab.table.songs()[0].toolTip(ui.TITLE)


def test_no_sound_output_is_a_plain_message_and_does_not_skip_songs(qtbot, make_tab, fakes, monkeypatch):
    tab = make_tab()
    fill(tab, 'a.mp3', 'b.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab._error(sound_texts.NO_OUTPUT)
    assert tab.status.text() == sound_texts.NO_OUTPUT
    assert playing_title(tab) == 'a' and not failed(tab)


def test_remove_and_clear(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab.play_row(1)
    wait_state(qtbot, tab, 'playing')
    tab.table.setCurrentItem(tab.table.songs()[0])
    tab.remove_selected()
    assert titles(tab) == ['b', 'c'] and playing_title(tab) == 'b'
    tab.table.setCurrentItem(tab.table.songs()[0])
    tab.remove_selected()                                    # the playing song: sound stops
    wait_state(qtbot, tab, 'stopped')
    assert titles(tab) == ['c'] and tab.title_label.text() == 'Nothing playing'
    tab.clear_list()
    assert tab.table.topLevelItemCount() == 0 and not tab.play_button.isEnabled()


def test_edit_tags_sends_the_song_to_library(qtbot, make_tab, tmp_path):
    tab = make_tab()
    sent = []
    tab.ctx.bus.files.connect(lambda target, paths: sent.append((target, paths)))
    assert not tab.edit_button.isEnabled()
    song = make_tone(tmp_path / 'x.mp3', seconds=1.0)
    tab.queue.add([logic.PlayerTrack(song, 'x')])
    tab._refill()
    tab.queue.select(0)
    tab._update_buttons()
    tab.edit_tags()
    assert sent == [('library', [str(song)])]
    song.unlink()
    tab.edit_tags()                                          # gone: a plain message, nothing sent
    assert len(sent) == 1 and 'not there any more' in tab.status.text()


def test_add_files_button_uses_the_file_dialog(qtbot, make_tab, monkeypatch, tmp_path):
    song = make_tone(tmp_path / 'y.wav', seconds=1.0)
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([str(song)], ''))
    tab = make_tab()
    tab.add_files_button.click()
    qtbot.waitUntil(lambda: len(tab.table.songs()) == 1, timeout=30000)


def test_volume_shuffle_and_repeat_are_remembered(qtbot, make_tab):
    tab = make_tab()
    tab.volume_slider.setValue(35)
    tab.toggle_shuffle()
    tab.cycle_repeat()
    qtbot.waitUntil(lambda: logic.options()['volume'] == 35, timeout=3000)
    assert logic.options() == {'volume': 35, 'shuffle': True, 'repeat': 'all', 'big_view': False, 'tall_list': False,
                               'mini_pos': None, **logic.COVER_SIZES, 'cover_place': 'centre', 'folder_rows': 'compact',
                               'row_cover': None, 'visualizer': True}
    other = make_tab()
    assert other.volume_slider.value() == 35 and other.queue.shuffle and other.queue.repeat == 'all'
    assert other.table.topLevelItemCount() == 0                       # the old list is not reopened


def test_next_with_shuffle_on_never_plays_the_next_song_of_the_list(qtbot, make_tab):
    """Owner's report (v.8.7.2): with shuffle on, Next played the next song in the list. Through the page's real ways
    in (songs opened from Explorer, in parts; the Play button; a double-click), Next never goes to the list's next."""
    logic.save_options(shuffle=True)
    names = [f'{c}.mp3' for c in 'abcdefghij']

    def list_steps(tab, presses=9):
        count = 0
        for _ in range(presses):
            here = tab.queue.current_index
            tab.next()
            count += tab.queue.current_index == here + 1
        return count

    tab = make_tab(seconds=30.0, speed=1.0)
    assert tab.queue.shuffle
    tab._loaded((songs(names[0]), []), play_now=True, opened='first')          # Explorer, in two parts
    tab._loaded((songs(*names[1:]), []), opened='more')
    assert list_steps(tab) == 0
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, *names)
    tab.toggle_play()
    assert list_steps(tab) == 0
    tab.play_row(3)
    assert list_steps(tab) == 0


def test_opening_a_song_already_in_the_list_plays_that_entry_instead_of_a_copy(qtbot, make_tab):
    """Owner's request (v.8.7.2): a double-click in Explorer on a song already in the Player plays the listed entry
    (the first one when it is listed twice); only songs not listed yet are added, after it."""
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab.play_row(0)
    listed_b = tab.queue.tracks[1]
    tab._loaded((songs('b.mp3'), []), play_now=True, opened='first')        # the same file, read again
    assert titles(tab) == ['a', 'b', 'c'] and tab.queue.current is listed_b
    assert 'already in the list' in tab.status.text()
    tab._loaded((songs('c.mp3', 'd.mp3'), []), play_now=True, opened='first')
    assert titles(tab) == ['a', 'b', 'c', 'd'] and playing_title(tab) == 'c'
    tab._loaded((songs('a.mp3', 'e.mp3'), []), opened='more')                # the rest of that selection
    assert titles(tab) == ['a', 'b', 'c', 'd', 'e'] and playing_title(tab) == 'c'
    tab._loaded((songs('a.mp3'), []), opened='more')                         # nothing new: nothing changes
    assert titles(tab) == ['a', 'b', 'c', 'd', 'e'] and playing_title(tab) == 'c'
    other = make_tab(seconds=30.0, speed=1.0)
    fill(other, 'x.mp3', 'x.mp3')                                            # listed twice: the first one plays
    other._loaded((songs('x.mp3'), []), play_now=True, opened='first')
    assert other.queue.current is other.queue.tracks[0] and len(other.queue) == 2


def test_volume_reaches_the_sound_output(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    tab.volume_slider.setValue(40)
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.volume_slider.setValue(25)
    qtbot.waitUntil(lambda: tab.audio.volume == pytest.approx(0.25), timeout=3000)


def test_controls_have_names_for_screen_readers(make_tab):
    tab = make_tab()
    for name in ('Play', 'Previous song', 'Next song', 'Volume', 'Position in the song', 'Songs to play',
                 'Shuffle, off', 'Repeat, off'):
        assert any(w.accessibleName() == name for w in tab.findChildren(object) if hasattr(w, 'accessibleName')), name
    tab.toggle_shuffle()
    tab.cycle_repeat()
    assert tab.shuffle_button.accessibleName() == 'Shuffle, on'
    assert tab.repeat_button.accessibleName() == 'Repeat, whole list'


def test_closing_stops_the_sound_and_ffmpeg(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    decoder = tab.audio._feeder._decoder
    tab.shutdown()
    assert not tab.audio._thread.isRunning()
    assert tab.backends[0].sink.closed and (decoder is None or decoder.stopped)


def test_the_page_costs_nothing_at_startup():
    """Building the whole window must not load the sound engine, Qt Multimedia or scipy."""
    code = ('import os, sys; os.environ["QT_QPA_PLATFORM"]="offscreen"\n'
            'from PySide6.QtWidgets import QApplication\n'
            'app = QApplication([])\n'
            'from app.window import MainWindow\n'
            'w = MainWindow()\n'
            'assert "player" in w.tool_widgets\n'
            'bad = [m for m in ("PySide6.QtMultimedia", "scipy", "core.sound.output", "tools.player.mini") if m in sys.modules]\n'
            'print("LOADED", bad)\n')
    done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, timeout=120,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert 'LOADED []' in done.stdout, done.stdout + done.stderr


def test_play_files_from_another_tool_plays_now_or_only_queues(qtbot, make_tab, tmp_path):
    folder = tmp_path / 'Music'
    folder.mkdir()
    for name in ('one.mp3', 'two.mp3', 'three.mp3'):
        make_tone(folder / name, seconds=1.0)
    tab = make_tab(seconds=5.0)
    tab.play_files([folder / 'one.mp3'], True)
    qtbot.waitUntil(lambda: playing_title(tab) == 'one', timeout=20000)
    tab.play_files([folder / 'two.mp3'], False)                  # Add to queue: the end, nothing interrupted
    qtbot.waitUntil(lambda: len(tab.queue) == 2, timeout=20000)
    assert titles(tab) == ['one', 'two'] and playing_title(tab) == 'one'
    tab.play_files([folder / 'three.mp3'], True)                 # Play: right after the playing song, and starts
    qtbot.waitUntil(lambda: playing_title(tab) == 'three', timeout=20000)
    assert titles(tab) == ['one', 'three', 'two']


def test_play_files_with_an_unreadable_file_says_so_and_changes_nothing(qtbot, make_tab, tmp_path):
    notes = tmp_path / 'notes.txt'
    notes.write_text('not music')
    tab = make_tab()
    tab.play_files([notes], True)
    qtbot.waitUntil(lambda: 'Nothing to play' in tab.status.text(), timeout=20000)
    assert len(tab.queue) == 0 and tab.queue.current is None


# ----- phase 6: the output going away, quick Next presses, long mixes, the log -----

def test_an_unplugged_output_pauses_with_a_message_and_play_carries_on(qtbot, make_tab, fakes):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    backend = tab.backends[0]
    backend.default, backend.gone = None, {fakes.SPEAKERS.id}
    backend.on_change()                                     # what QMediaDevices.audioOutputsChanged calls
    wait_state(qtbot, tab, 'paused')
    qtbot.waitUntil(lambda: 'was disconnected' in tab.status.text(), timeout=5000)
    assert tab.status.property('role') == 'error'
    assert playing_title(tab) == 'a' and not failed(tab)    # the song is fine: nothing marked, nothing skipped
    assert tab.play_button.accessibleName() == 'Play'
    backend.default = fakes.AIRPODS                         # headphones plugged in again
    tab.toggle_play()
    wait_state(qtbot, tab, 'playing')
    qtbot.waitUntil(lambda: tab.status.text() == '', timeout=5000)
    assert backend.opened[-1][0] is fakes.AIRPODS and playing_title(tab) == 'a'


def test_the_output_being_opened_is_named(make_tab):
    tab = make_tab()
    tab._state_changed('connecting')
    tab._device_changed('AirPods Pro')
    assert tab.status.text() == 'Connecting to “AirPods Pro”…'
    tab._state_changed('playing')
    assert tab.status.text() == ''
    tab._device_changed('Speakers')                         # not connecting: nothing to say
    assert tab.status.text() == ''


def test_pressing_next_twice_quickly_skips_exactly_two_songs(qtbot, make_tab, fakes):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3', 'd.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.next()
    tab.next()
    assert playing_title(tab) == 'c'
    qtbot.waitUntil(lambda: Path(fakes.FakeDecoder.made[-1].path).name == 'c.mp3', timeout=5000)
    qtbot.wait(200)
    assert playing_title(tab) == 'c' and tab.state == 'playing'
    assert [Path(d.path).name for d in fakes.FakeDecoder.made if not d.stopped] == ['c.mp3']   # one ffmpeg running


def test_an_older_songs_end_or_error_arriving_after_next_is_ignored(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    first = tab.queue.tracks[0]
    tab.next()
    tab._song_ended(first.path)                             # in flight from the sound thread when Next was pressed
    assert playing_title(tab) == 'b'
    tab._error('“a.mp3” could not be played. ffmpeg said: broken')
    assert playing_title(tab) == 'b' and not failed(tab)    # b is not blamed for a's problem
    assert 'a.mp3' in tab.status.text()


def test_a_three_hour_mix_shows_its_length_and_can_be_sought_to_the_end(make_tab):
    tab = make_tab()
    mix = logic.PlayerTrack(Path('/music/mix.mp3'), 'mix', '', '', 3 * 3600.0)
    tab.queue.add([mix])
    tab._refill()
    assert tab.table.songs()[0].text(ui.LENGTH) == '3:00:00'
    tab.queue.select(0)
    tab._show_now_playing(mix)
    assert tab.seek_slider.maximum() == 3 * 3600 * 1000 and tab.total_label.text() == '3:00:00'
    assert logic.time_text(3 * 3600 - 10) == '2:59:50'


def test_the_sound_engines_notes_reach_the_apps_log(qtbot, isolated_settings, monkeypatch):
    lines = []
    tab = ui.PlayerTab(Context(isolated_settings, JobManager(), Bus(), lines.append, current_guard))
    qtbot.addWidget(tab)
    made = {}
    monkeypatch.setattr(output, 'AudioOutput', lambda parent, **options: made.update(options) or 'engine')
    assert tab._create_output() == 'engine'
    made['log']('Sound dropout 1: the output ran dry (the computer was busy).')
    assert lines == ['Player: Sound dropout 1: the output ran dry (the computer was busy).']




# --- keyboard use (UX-07): Space, Left and Right keep working as playback keys, except while the control that has
# --- the focus uses that key itself (a button, a slider, a folder row); the seek bar's own keys; Enter on the queue.
# --- Keys are sent to the widget that has the focus, never to the real keyboard.

@pytest.fixture
def tab(qtbot, make_tab):
    page = make_tab()
    page.resize(900, 700)
    page.show()
    page.activateWindow()
    qtbot.waitExposed(page)
    page.skipped = []
    page.skip = page.skipped.append            # the Left / Right shortcuts call self.skip(±5)
    return page


def by_keyboard(widget):
    """Give a widget the focus the way the Tab key does."""
    widget.setFocus(Qt.FocusReason.TabFocusReason)
    widget.window().setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, True)


def by_mouse(widget):
    widget.setFocus(Qt.FocusReason.MouseFocusReason)
    widget.window().setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, False)


def test_space_presses_a_button_that_has_keyboard_focus(qtbot, tab, monkeypatch):
    opened = []
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: (opened.append(True) or [], ''))
    by_keyboard(tab.add_files_button)
    qtbot.keyClick(tab.add_files_button, Qt.Key.Key_Space)
    assert opened == [True]
    assert tab.status.text() == ''                          # and it did not also try to play


def test_space_still_plays_when_a_button_only_has_the_focus_from_the_mouse_or_the_window_opening(qtbot, tab,
                                                                                                  monkeypatch):
    opened = []
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: (opened.append(True) or [], ''))
    by_mouse(tab.add_files_button)
    qtbot.keyClick(tab.add_files_button, Qt.Key.Key_Space)
    assert opened == []
    assert tab.status.text() == texts.NO_SONGS                 # the Space shortcut ran


def handle_centre(slider) -> float:
    option = QStyleOptionSlider()
    slider.initStyleOption(option)
    return slider.style().subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle,
                                         slider).center().x()


def test_a_click_on_the_volume_slider_sets_the_volume_right_there(qtbot, tab):
    slider = tab.volume_slider
    slider.resize(110, slider.height())
    slider.setValue(50)
    middle = slider.height() // 2
    for x in (22, 95, 40):
        qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(x, middle))
        assert abs(handle_centre(slider) - x) <= 2, x               # the handle lands under the click, not a step away
    qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(0, 2))      # the strip's top edge counts too
    assert slider.value() == 0
    qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(slider.width() - 1, slider.height() - 2))
    assert slider.value() == 100
    assert slider.height() >= 24                                    # a roomy target, not just the thin line


def test_left_and_right_belong_to_the_volume_slider_while_it_has_the_focus(qtbot, tab):
    tab.volume_slider.setValue(50)
    by_mouse(tab.volume_slider)
    qtbot.keyClick(tab.volume_slider, Qt.Key.Key_Right)
    qtbot.keyClick(tab.volume_slider, Qt.Key.Key_Left)
    qtbot.keyClick(tab.volume_slider, Qt.Key.Key_Left)
    assert tab.volume_slider.value() == 49
    assert tab.skipped == []
    qtbot.keyClick(tab.volume_slider, Qt.Key.Key_Space)    # Space is not a slider key: it still plays and pauses
    assert tab.status.text() == texts.NO_SONGS


def test_left_and_right_belong_to_an_equalizer_band_while_it_has_the_focus(qtbot, tab):
    tab.eq_panel.toggle_button.click()
    band = tab.eq_panel.sliders[3]
    assert band.isVisible() and isinstance(band, BandSlider)
    by_keyboard(band)
    before = band.value()
    qtbot.keyClick(band, Qt.Key.Key_Right)
    qtbot.keyClick(band, Qt.Key.Key_Up)
    assert band.value() == before + 2 and tab.skipped == []


def test_arrows_open_and_close_a_folder_row_but_skip_on_a_song_row(qtbot, tab):
    folder = Path('/music/Album')
    tab.queue.add([logic.PlayerTrack(Path('/music/Album/a.mp3'), 'a', length=100.0, folder=folder),
                   logic.PlayerTrack(Path('/music/Album/b.mp3'), 'b', length=100.0, folder=folder),
                   logic.PlayerTrack(Path('/music/loose.mp3'), 'loose', length=100.0)])
    tab._refill()
    group = tab.table.groups()[0]
    assert not group.isExpanded()
    tab.table.setCurrentItem(group)
    by_keyboard(tab.table)
    qtbot.keyClick(tab.table, Qt.Key.Key_Right)
    assert group.isExpanded() and tab.skipped == []         # the arrow opened the folder
    qtbot.keyClick(tab.table, Qt.Key.Key_Left)
    assert not group.isExpanded() and tab.skipped == []
    tab.table.setCurrentItem(tab.table.songs()[2])          # the loose song: no folder to open
    qtbot.keyClick(tab.table, Qt.Key.Key_Right)
    qtbot.keyClick(tab.table, Qt.Key.Key_Left)
    assert tab.skipped == [ui.SKIP_SECONDS, -ui.SKIP_SECONDS]


def test_the_seek_bar_can_be_reached_with_tab_and_has_its_own_keys(qtbot, tab):
    seek = tab.seek_slider
    assert seek.focusPolicy() == Qt.FocusPolicy.TabFocus      # keyboard only: a click leaves no outline behind
    seek.setEnabled(True)
    seek.setRange(0, 100_000)
    seek.setValue(10_000)
    by_keyboard(seek)
    got = []
    seek.sought.connect(got.append)
    qtbot.keyClick(seek, Qt.Key.Key_Right)
    qtbot.keyClick(seek, Qt.Key.Key_Left)
    qtbot.keyClick(seek, Qt.Key.Key_Left)
    qtbot.keyClick(seek, Qt.Key.Key_PageUp)
    qtbot.keyClick(seek, Qt.Key.Key_PageDown)
    qtbot.keyClick(seek, Qt.Key.Key_Home)
    assert got == [15_000, 10_000, 5_000, 35_000, 5_000, 0]
    qtbot.keyClick(seek, Qt.Key.Key_End)                      # no jump past the last second
    assert got[-1] == 0 and tab.skipped == []


def test_the_seek_bar_tells_a_screen_reader_the_time_not_milliseconds(tab):
    seek = tab.seek_slider
    assert seek.accessibleDescription() == ''
    seek.setRange(0, 100_000)
    seek.setValue(65_000)
    assert seek.accessibleDescription() == '1:05 of 1:40'
    seek.setValue(65_400)                                     # still the same second: unchanged
    assert seek.accessibleDescription() == '1:05 of 1:40'
    seek.setRange(0, 0)
    assert seek.accessibleDescription() == ''


def test_enter_plays_the_focused_song_or_opens_the_focused_folder_and_a_double_click_still_plays(qtbot, tab):
    folder = Path('/music/Album')
    tab.queue.add([logic.PlayerTrack(Path('/music/Album/a.mp3'), 'a', length=100.0, folder=folder),
                   logic.PlayerTrack(Path('/music/b.mp3'), 'b', length=100.0)])
    tab._refill()
    played = []
    tab.play_track = played.append
    by_keyboard(tab.table)
    loose = tab.table.songs()[1]
    tab.table.setCurrentItem(loose)
    qtbot.keyClick(tab.table, Qt.Key.Key_Return)
    qtbot.keyClick(tab.table, Qt.Key.Key_Enter)             # the keypad's Enter too
    assert played == [loose.payload, loose.payload]
    played.clear()
    group = tab.table.groups()[0]
    tab.table.setCurrentItem(group)
    qtbot.keyClick(tab.table, Qt.Key.Key_Return)
    assert group.isExpanded() and played == []              # a folder row opens instead
    first = tab.table.songs()[0]
    tab.table.itemDoubleClicked.emit(first, 0)
    assert played == [first.payload]                        # a double-click still plays it, once


def test_removing_another_song_keeps_the_now_playing_display(qtbot, make_tab):
    """UX-04: removing B while A plays leaves A's title, length, seek range and playback alone."""
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3', 'b.mp3', 'c.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    before = (tab.title_label.text(), tab.total_label.text(), tab.seek_slider.maximum())
    shown = []
    tab.now_playing.connect(lambda title, playing: shown.append((title, playing)))
    tab.table.setCurrentItem(tab.table.songs()[1])
    tab.remove_selected()
    assert titles(tab) == ['a', 'c'] and playing_title(tab) == 'a' and tab.state == 'playing'
    assert (tab.title_label.text(), tab.total_label.text(), tab.seek_slider.maximum()) == before
    assert before[0] == 'a' and tab.seek_slider.isEnabled()
    assert ('', False) not in shown                       # the bottom-bar control is not told "nothing playing"
    tab.table.setCurrentItem(tab.table.songs()[0])
    tab.remove_selected()                                 # removing A itself still stops, as before
    wait_state(qtbot, tab, 'stopped')
    assert tab.title_label.text() == 'Nothing playing' and shown[-1] == ('', False)


def test_now_playing_tells_the_window_what_plays(qtbot, make_tab):
    tab = make_tab(seconds=30.0, speed=1.0)
    shown = []
    tab.now_playing.connect(lambda title, playing: shown.append((title, playing)))
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    assert shown[-1] == ('a', True)
    tab.toggle_play()
    wait_state(qtbot, tab, 'paused')
    assert shown[-1] == ('a', False)


def test_late_songs_join_the_selection_in_name_order_without_interrupting(qtbot, tmp_path, fixture_dir, make_tab):
    """V5.3: songs opened together from Explorer that reach the app in parts (a slow computer)."""
    tab = make_tab(seconds=30.0, speed=1.0)
    song = lambda n: tmp_path / f'{n} song.mp3'                 # noqa: E731
    for n in (1, 3, 5, 12):
        song(n).write_bytes((fixture_dir / 'tone.mp3').read_bytes())
    tab.open_files([str(song(3))])
    qtbot.waitUntil(lambda: tab.queue.current is not None, timeout=20000)
    playing = tab.queue.current
    tab.open_files([str(song(12)), str(song(1)), str(song(5))], more=True)
    qtbot.waitUntil(lambda: len(tab.queue) == 4, timeout=20000)
    assert tab.queue.current is playing                          # nothing was interrupted
    assert [t.path.name for t in tab.queue.tracks] == ['3 song.mp3', '1 song.mp3', '5 song.mp3', '12 song.mp3']


def test_open_batches_keep_their_order_while_the_first_is_still_being_read(make_tab, monkeypatch):
    tab = make_tab(seconds=30.0, speed=1.0)
    reads = []
    monkeypatch.setattr(tab.ctx.jobs, 'submit', lambda *args, on_done, **kwargs: reads.append(on_done))
    monkeypatch.setattr(tab, 'play_row', lambda row: tab.queue.select(row))

    tab.open_files(['3.mp3'])
    tab.open_files(['1.mp3'], more=True)
    tab.open_files(['new.mp3'])
    assert len(reads) == 1
    reads[0]((songs('3.mp3'), []))
    assert playing_title(tab) == '3' and len(reads) == 2
    reads[1]((songs('1.mp3'), []))
    assert playing_title(tab) == '3' and titles(tab) == ['3', '1'] and len(reads) == 3
    reads[2]((songs('new.mp3'), []))
    assert playing_title(tab) == 'new'


def test_next_song_can_start_if_the_first_read_failed_or_was_cancelled(make_tab, monkeypatch):
    tab = make_tab()
    reads = []
    monkeypatch.setattr(tab.ctx.jobs, 'submit', lambda *args, on_done, **kwargs: reads.append(on_done))
    monkeypatch.setattr(tab, 'play_row', lambda row: tab.queue.select(row))
    tab.open_files(['unreadable.mp3'])
    tab.open_files(['good.mp3'], more=True)
    reads[0](None)
    reads[1]((songs('good.mp3'), []))
    assert playing_title(tab) == 'good'


def test_a_failed_read_of_opened_songs_does_not_block_later_opens(make_tab, monkeypatch):
    tab = make_tab()
    reads = []
    monkeypatch.setattr(tab.ctx.jobs, 'submit',
                        lambda *args, on_done, on_failed, **kwargs: reads.append((on_done, on_failed)))
    monkeypatch.setattr(tab, 'play_row', lambda row: tab.queue.select(row))
    tab.open_files(['broken.mp3'])
    tab.open_files(['good.mp3'])
    assert len(reads) == 1
    reads[0][1](MediaError('could not read'))
    assert len(reads) == 2                                   # the next open is read, not stuck behind the failure
    reads[1][0]((songs('good.mp3'), []))
    assert playing_title(tab) == 'good'


def test_warm_up_starts_the_engine_without_opening_the_output(qtbot, make_tab, monkeypatch):
    """V6.05: the sound thread is ready before the first Play; no device is opened (Bluetooth
    headphones are not woken) and the equalizer's maths load early only while the EQ is on."""
    loads = []
    monkeypatch.setattr(output, '_preload_eq', lambda: loads.append('eq'))
    tab = make_tab()
    monkeypatch.setattr(tab.eq_panel, 'on', lambda: False)
    tab.warm_up()
    engine = tab.audio
    assert engine is not None
    qtbot.waitUntil(lambda: len(tab.backends) == 1)     # the sound thread made its backend
    qtbot.wait(50)
    assert tab.backends[0].opened == [] and tab.state == 'stopped'
    assert loads == []                                  # EQ off: numpy and scipy wait for the first Play
    fill(tab, 'a.mp3')
    tab.play_row(0)
    qtbot.waitUntil(lambda: tab.state == 'playing')
    assert tab.audio is engine and len(tab.backends) == 1
    qtbot.waitUntil(lambda: loads == ['eq'])            # from the first Play on, as before


def test_warm_up_loads_the_equalizer_early_when_it_is_on(qtbot, make_tab, monkeypatch):
    loads = []
    monkeypatch.setattr(output, '_preload_eq', lambda: loads.append('eq'))
    tab = make_tab()
    monkeypatch.setattr(tab.eq_panel, 'on', lambda: True)
    tab.warm_up()
    qtbot.waitUntil(lambda: loads == ['eq'])
    fill(tab, 'a.mp3')
    tab.play_row(0)
    qtbot.waitUntil(lambda: tab.state == 'playing')
    qtbot.wait(50)
    assert loads == ['eq']                              # once only


def test_the_engine_loads_the_equalizer_only_when_asked(qtbot, fakes, monkeypatch):
    loads = []
    monkeypatch.setattr(output, '_preload_eq', lambda: loads.append('eq'))
    engine = output.AudioOutput(backend_factory=lambda on_change: fakes.FakeBackend(fakes.Clock()),
                                decoder=fakes.FakeDecoder, preload_eq=False)
    try:
        qtbot.wait(50)
        assert loads == []
        engine.preload_eq()
        engine.preload_eq()
        qtbot.waitUntil(lambda: loads == ['eq'])
        qtbot.wait(50)
        assert loads == ['eq']
    finally:
        engine.close()


def _tree_snapshot(tab):
    """Every row as (text, open?, play mark?, children), in the order shown."""
    def rows(parent):
        out = []
        for i in range(parent.childCount()):
            item = parent.child(i)
            out.append((item.text(0), item.isExpanded(), not item.icon(0).isNull() and item.icon(0).cacheKey() != 0,
                        rows(item)))
        return out
    return rows(tab.table.invisibleRootItem())


def test_songs_added_at_the_end_get_the_rows_a_full_redraw_would_make(qtbot, make_tab):
    """V6.2: adding at the end adds rows instead of redrawing the whole list."""
    tab = make_tab()
    root, other = Path('/music/Root'), Path('/music/Other')

    def songs_in(folder, *names):
        return [logic.PlayerTrack(folder / name, Path(name).stem, 'A', 'B', 1.0, folder=folder) for name in names]

    tab._loaded((songs_in(root, 'Artist/Album/1.mp3', 'Artist/Album/2.mp3', 'x.mp3'), []))
    tab.queue.select(0)
    tab._mark_all()
    artist = next(group for group in tab._folder_rows if group.folder == root / 'Artist')
    artist.setExpanded(True)                                  # the person opened a folder: it stays open
    redraws = []
    original = tab._refill
    tab._refill = lambda: (redraws.append(1), original())
    tab._loaded((songs_in(root, 'Artist/Album/3.mp3', 'Artist/Other/4.mp3', 'y.mp3'), []))    # same run, new subfolder
    tab._loaded((songs_in(other, '5.mp3'), []))                                               # another folder
    tab._loaded(([logic.PlayerTrack(Path('/music/loose.mp3'), 'loose', 'A', 'B', 1.0)], []))   # a single file
    tab._loaded((songs_in(root, 'Artist/Album/6.mp3'), []))   # the first folder again: a new run, as _refill shows it
    assert redraws == []
    appended = _tree_snapshot(tab)
    original()
    assert _tree_snapshot(tab) == appended
    assert sorted(id(song.payload) for song in tab.table.songs()) == sorted(id(t) for t in tab.queue.tracks)
    assert len(tab.table.songs()) == 9 and len(tab._folder_rows) == 8


# --- the Player's own sound output (v.8.8.0) ------------------------------------------------------------------------

def menu_texts(tab):
    return [(a.text(), a.isChecked()) for a in tab.outputs_menu.actions() if not a.isSeparator()]


def test_the_speaker_lists_the_outputs_and_a_choice_moves_playback_and_is_remembered(qtbot, make_tab, fakes):
    tab = make_tab(seconds=30.0, speed=1.0)
    default = texts.OUTPUT_DEFAULT_LABEL.format(system=tab._system())
    assert tab.output_button.text() == default                      # v.8.8.1: the key says where the Player plays
    assert tab.output_button.accessibleName() == f'{texts.OUTPUT_NAME}: {default}'
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    tab.output_button.click()
    qtbot.waitUntil(lambda: tab._outputs is not None, timeout=3000)
    tab._fill_outputs_menu()
    assert menu_texts(tab) == [(texts.OUTPUT_DEFAULT.format(system=tab._system()), True), ('Speakers', False),
                               ('AirPods', False), ('Interface', False)]
    tab.outputs_menu.close()
    [interface] = [a for a in tab.outputs_menu.actions() if a.text() == 'Interface']
    interface.trigger()
    qtbot.waitUntil(lambda: tab.backends[0].opened[-1][0] is fakes.INTERFACE, timeout=3000)
    wait_state(qtbot, tab, 'playing')
    assert logic.output_choice() == (b'interface', 'Interface')
    assert 'Interface' in tab.output_button.toolTip()          # the status line said "Connecting to" meanwhile
    assert tab.output_button.text() == 'Interface'
    other = make_tab(seconds=30.0, speed=1.0)                       # the next start: the choice is used from the first song
    fill(other, 'b.mp3')
    other.play_row(0)
    wait_state(qtbot, other, 'playing')
    assert [device for device, _, _ in other.backends[0].opened] == [fakes.INTERFACE]
    other.choose_output(None)
    qtbot.waitUntil(lambda: other.backends[0].opened[-1][0] is fakes.SPEAKERS, timeout=3000)
    assert logic.output_choice() is None


def test_a_chosen_output_that_is_missing_stays_in_the_menu_and_the_page_says_so(qtbot, make_tab, fakes):
    logic.save_output_choice(b'gone', 'Old interface')
    tab = make_tab(seconds=30.0, speed=1.0)
    fill(tab, 'a.mp3')
    tab.play_row(0)
    wait_state(qtbot, tab, 'playing')
    assert tab.backends[0].opened[-1][0] is fakes.SPEAKERS
    qtbot.waitUntil(lambda: 'Old interface' in tab.status.text(), timeout=3000)
    assert tab.status.text() == sound_texts.CHOSEN_MISSING.format(name='Old interface', using='Speakers')
    tab.output_button.click()
    qtbot.waitUntil(lambda: tab._outputs is not None, timeout=3000)
    tab._fill_outputs_menu()
    assert menu_texts(tab)[-1] == (texts.OUTPUT_MISSING.format(name='Old interface'), True)
    assert tab.output_button.text() == texts.OUTPUT_MISSING.format(name='Old interface')
    tab.outputs_menu.close()
    assert logic.output_choice() == (b'gone', 'Old interface')        # never forgotten


@pytest.mark.parametrize('saved', [None, 'x', {'id': 'not hex', 'name': 'A'}, {'id': '', 'name': 'A'},
                                   {'id': 'ab', 'name': 5}, ['ab', 'A']])
def test_a_damaged_output_choice_means_the_system_default(saved):
    from core import settings
    settings.current().update_section('player', output=saved)
    assert logic.output_choice() is None


def test_an_output_name_with_an_ampersand_is_shown_whole(qtbot, make_tab):
    """Review of v.8.8.0: "Bang & Olufsen" lost its "&" (Qt reads it as a shortcut marker in a menu)."""
    tab = make_tab()
    tab._outputs = [(b'bo', 'Bang & Olufsen')]
    tab.outputs_menu = eq_ui_menu = ui.QMenu(tab)
    tab._fill_outputs_menu()
    [action] = [a for a in eq_ui_menu.actions() if a.text().startswith('Bang')]
    assert action.text() == 'Bang && Olufsen'                      # shown as "Bang & Olufsen"
    action.trigger()
    assert logic.output_choice() == (b'bo', 'Bang & Olufsen')       # the real name is kept


def test_a_long_or_ampersand_output_name_fits_the_key(make_tab):
    tab = make_tab()
    tab._outputs = [(b'long', 'Speakers (Realtek High Definition Audio with a very long name indeed)')]
    tab.choose_output(b'long', 'Speakers (Realtek High Definition Audio with a very long name indeed)')
    assert tab.output_button.text().endswith('…') and 'very long name indeed' in tab.output_button.toolTip()
    assert len(tab.output_button.text()) <= ui.OUTPUT_LABEL_CHARS     # the name is cut, never the words after it
    tab._outputs = [(b'bo', 'Bang & Olufsen')]
    tab.choose_output(b'bo', 'Bang & Olufsen')
    assert tab.output_button.text() == 'Bang && Olufsen'            # shows as "Bang & Olufsen", "&" is no shortcut


def test_a_dj_set_plays_in_order_and_takes_the_place_of_the_one_before(qtbot, make_tab, tmp_path):
    folder = tmp_path / 'Music'
    folder.mkdir()
    names = ['old', 'c', 'a', 'b', 'd']
    for name in names:
        make_tone(folder / f'{name}.mp3', seconds=1.0)
    files = {name: folder / f'{name}.mp3' for name in names}
    tab = make_tab(seconds=5.0)
    tab.play_files([files['old']], True)
    qtbot.waitUntil(lambda: playing_title(tab) == 'old', timeout=20000)
    tab.queue.set_shuffle(True)
    tab.play_set([files[name] for name in 'cab'])
    qtbot.waitUntil(lambda: playing_title(tab) == 'c', timeout=20000)
    assert titles(tab) == ['old', 'c', 'a', 'b']
    assert [track.title for track in tab.queue.play_order()] == ['c', 'a', 'b', 'old']
    tab.play_set([files[name] for name in 'dbc'])                # changed, and sent again: not in the list twice
    qtbot.waitUntil(lambda: playing_title(tab) == 'd', timeout=20000)
    assert titles(tab) == ['old', 'd', 'b', 'c']
    assert [track.title for track in tab.queue.play_order()] == ['d', 'b', 'c', 'old'] and tab.queue.shuffle


def test_other_pages_hear_which_song_plays(qtbot, make_tab):
    """The DJ set marks it (v.8.44.0)."""
    tab = make_tab()
    said = []
    tab.ctx.bus.playing.connect(lambda path, running: said.append((path and Path(path).name, running)))
    fill(tab, 'A', 'B')
    tab.play_button.click()
    wait_state(qtbot, tab, 'playing')
    first = tab.queue.current
    assert said[-1] == (Path(first.path).name, True) and tab.ctx.bus.playing_now == (str(first.path), True)
    tab.play_button.click()
    wait_state(qtbot, tab, 'paused')
    assert said[-1] == (Path(first.path).name, False)
    tab.next_button.click()
    qtbot.waitUntil(lambda: said[-1][0] == Path(tab.queue.current.path).name and tab.queue.current is not first, timeout=5000)
    tab.clear_list()
    qtbot.waitUntil(lambda: said[-1] == ('', False), timeout=5000)
