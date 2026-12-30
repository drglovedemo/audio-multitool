"""The Player page with big lists and covers (v.8.6.1, speed round): the play command goes out before the list is
redrawn, a song change touches only the rows whose marks change, songs added at the end get rows instead of a redraw,
and covers are decoded on their own thread without holding up the sound thread. Every shortcut must leave the list
exactly as a full redraw would."""
from __future__ import annotations

import gc
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QBuffer, QIODevice, QItemSelectionModel
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter

from tools.player import logic, look, ui
from tools.player.levels import LEVEL_ROLE

from .test_ui import make_tab    # noqa: F401  (a fixture)

pytestmark = pytest.mark.gui

ROOT, OTHER = Path('/music/Root'), Path('/music/Other')


class Engine:
    """Stands in for the sound engine: remembers the commands, plays nothing."""

    def __init__(self, log):
        self.log, self.position = log, 0.0

    def play(self, path, start=0.0):
        self.log.append(('play', Path(path).name))

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def songs_in(folder, *names):
    return [logic.PlayerTrack(folder / name, Path(name).stem, 'A', 'B', 1.0, folder=folder) for name in names]


def loose(*names):
    return [logic.PlayerTrack(Path('/loose') / name, Path(name).stem, 'A', 'B', 1.0) for name in names]


@pytest.fixture
def tab(make_tab):    # noqa: F811
    tab = make_tab()
    tab.log = []
    tab.audio = Engine(tab.log)
    tab._loaded((songs_in(ROOT, 'Artist/Album/1.mp3', 'Artist/Album/2.mp3', 'Artist/Other/3.mp3', 'x.mp3')
                 + songs_in(OTHER, 'Disc/4.mp3', '5.mp3') + loose('6.mp3'), []))
    for group in tab._folder_rows[:2]:
        group.setExpanded(True)                     # the person opened some folders: they stay open
    return tab


def snapshot(tab):
    """Every row as it looks: text, open?, which icon (play mark, folder, marks, none), bold, colour, tooltip."""
    play = ui.icon('play', look.TEAL, 14).pixmap(14).toImage()

    def kind(item):
        if item.icon(0).isNull():
            return None
        if isinstance(item, ui.GroupItem):
            return 'play' if item.icon(0).pixmap(14).toImage() == play else 'folder'
        return 'marks'

    def rows(parent):
        out = []
        for i in range(parent.childCount()):
            item = parent.child(i)
            out.append((item.text(0), item.isExpanded(), kind(item), item.font(0).bold(), item.data(0, LEVEL_ROLE),
                        tuple(item.foreground(column).color().name() for column in range(4)), item.toolTip(0),
                        rows(item)))
        return out
    return rows(tab.table.invisibleRootItem())


def same_as_a_redraw(tab):
    shown = snapshot(tab)
    tab._refill()
    return snapshot(tab) == shown


def test_a_song_change_moves_the_marks_like_a_full_redraw(tab):
    touched = []
    original = tab._mark_song
    tab._mark_song = lambda song, track, *args, **kwargs: (touched.append(track),
                                                           original(song, track, *args, **kwargs))
    for row in (0, 1, 2, 4, 6, 3, 0):               # inside a folder, a subfolder, another folder, a loose song, back
        touched.clear()
        tab.play_row(row)
        assert len(touched) <= 2                    # only the song that had the marks and the one that gets them
        assert same_as_a_redraw(tab)
    tab._error(f'“{tab.queue.current.path.name}” could not be played. ffmpeg said: broken')     # red, then the next
    assert tab.table.song_for(tab.queue.tracks[0]).foreground(ui.TITLE).color() == QColor(ui.theme.ERROR)
    assert same_as_a_redraw(tab)
    tab.retheme()                                   # a theme switch redraws every mark
    assert same_as_a_redraw(tab)


def test_the_play_command_goes_out_before_the_list_is_redrawn(tab):
    tab.play_row(2)
    for name in ('_refill', '_append_rows'):
        original = getattr(tab, name)
        setattr(tab, name, lambda *args, original=original, name=name: (tab.log.append(('list', name)),
                                                                       original(*args)))
    tab.log.clear()
    tab._loaded((loose('opened.mp3'), []), play_now=True, opened='first')     # above the playing song's folder: a redraw
    assert tab.log == [('play', 'opened.mp3'), ('list', '_refill')]
    assert tab.queue.current.title == 'opened' and tab.queue.tracks[0] is tab.queue.current
    assert same_as_a_redraw(tab)


def test_songs_that_go_in_at_the_end_get_rows_without_a_redraw(tab):
    redraws = []
    original = tab._refill
    tab._refill = lambda: (redraws.append(1), original())
    tab.play_row(len(tab.queue) - 1)                                           # the last song plays
    tab._open_requests.append(([], False))
    tab._loaded((loose('b.mp3', 'd.mp3'), []), play_now=True, opened='first')  # opened from Explorer: at the end
    tab._loaded((loose('e.mp3'), []), opened='more')                           # the rest of that selection, late
    tab._loaded((songs_in(ROOT, 'Artist/Album/7.mp3', 'Artist/New/8.mp3'), []))   # Add files: the end, a new run
    tab._loaded((songs_in(ROOT, 'Artist/Album/9.mp3'), []))                    # joins that run's folder rows
    assert redraws == []
    assert tab.queue.current.title == 'b'
    assert same_as_a_redraw(tab)
    redraws.clear()
    tab._loaded((loose('a.mp3', 'c.mp3'), []), opened='more')                  # sorts in among b, d, e: a redraw
    assert redraws == [1]
    names = [track.title for track in tab.queue.tracks]
    assert names[names.index('6'):names.index('6') + 6] == ['6', 'b', 'a', 'c', 'd', 'e']
    assert same_as_a_redraw(tab)


def select(tab, *titles):
    tab.table.clearSelection()
    for song in tab.table.songs():
        if song.text(0) in titles:
            tab.table.setCurrentItem(song, 0, QItemSelectionModel.SelectionFlag.Select
                                     | QItemSelectionModel.SelectionFlag.Rows)


def selected(tab):
    return [item.text(0) for item in tab.table.selectedItems()]


def test_removing_songs_takes_only_their_rows_and_leaves_the_list_as_a_redraw_would(tab):
    redraws = []
    original = tab._refill
    tab._refill = lambda: (redraws.append(1), original())
    tab.play_row(3)                                 # x
    for title in ('2', '4', '6', '3'):              # one of two, a folder's only song, a loose one, a subfolder's only
        select(tab, title)
        tab.remove_selected()
        assert redraws == [] and title not in [track.title for track in tab.queue.tracks]
        assert same_as_a_redraw(tab)
        redraws.clear()
    tab._loaded((songs_in(OTHER, 'Disc/7.mp3', '8.mp3'), []))       # joins the last folder row, as after a redraw
    assert redraws == [] and same_as_a_redraw(tab)
    redraws.clear()
    select(tab, 'x')                                # the playing song: its marks go with it
    tab.remove_selected()
    assert redraws == [] and same_as_a_redraw(tab)


def test_rows_that_would_be_arranged_differently_are_redrawn(tab):
    tab._loaded((loose('between.mp3') + songs_in(ROOT, 'Artist/Album/7.mp3', 'Artist/Other/8.mp3', 'Artist/Album/9.mp3'),
                 []))
    select(tab, '7')                                # Album's first song: Other now comes first
    tab.remove_selected()
    assert same_as_a_redraw(tab)
    for title in ('4', '5', '6', 'between'):        # nothing left between the two runs of Root: one folder row
        select(tab, title)
        tab.remove_selected()
    assert [item.folder for item in tab.table.groups()] == [ROOT] and same_as_a_redraw(tab)


def test_removing_a_song_selects_its_neighbour_so_delete_can_be_pressed_again(tab):
    for group in tab._folder_rows:
        group.setExpanded(True)
    select(tab, '1')
    tab.remove_selected()
    assert selected(tab) == ['2']                   # the next one in the same folder
    tab.remove_selected()
    assert selected(tab) == ['3']                   # that folder is gone: the next song
    select(tab, '5')
    tab.remove_selected()
    assert selected(tab) == ['6']
    tab._folder_rows[-1].setExpanded(False)
    tab.remove_selected()                           # only a closed folder is near: the place, but not selected
    assert selected(tab) == [] and isinstance(tab.table.currentItem(), ui.GroupItem)
    count = len(tab.queue)
    tab.remove_selected()
    assert len(tab.queue) == count
    tab.table.setCurrentItem(tab._folder_rows[0])   # a whole folder: the next folder row is selected
    tab._folder_rows[0].setExpanded(False)
    tab.remove_selected()
    assert len(selected(tab)) == 1


def test_a_big_list_is_left_out_of_pythons_memory_checks(tab):
    """A check over every song and row held the sound thread longer than the output's 40 ms: a tick in the music."""
    gc.unfreeze()
    try:
        tab._loaded((loose('one.mp3', 'two.mp3'), []))
        assert gc.get_freeze_count() == 0                    # not worth it for a few songs
        tab._loaded((loose(*(f'{n}.mp3' for n in range(ui.BIG_LOAD))), []))
        many = gc.get_freeze_count()
        assert many > ui.BIG_LOAD
        tab.clear_list()
        assert gc.get_freeze_count() < many - ui.BIG_LOAD    # cleared songs are freed all the same
    finally:
        gc.unfreeze()


# ----- covers -----

def picture_bytes(width, height, fmt='PNG', alpha=False):
    image = QImage(width, height, QImage.Format.Format_ARGB32 if alpha else QImage.Format.Format_RGB32)
    image.fill(QColor(0, 0, 0, 0) if alpha else QColor('#204060'))
    painter = QPainter(image)
    gradient = QLinearGradient(0, 0, width, height)
    gradient.setColorAt(0, QColor('#c04020'))
    gradient.setColorAt(1, QColor('#20c0a0'))
    painter.fillRect(0, 0, width, height // 2, gradient)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, fmt)
    return bytes(buffer.data())


def test_covers_are_decoded_at_most_the_size_shown():
    big = ui.decode_cover(picture_bytes(3000, 2000, 'JPG'), 1024)
    assert big.width() == 1024 and big.height() in (682, 683) and big.format() == QImage.Format.Format_RGB32
    small = ui.decode_cover(picture_bytes(40, 30, 'PNG', alpha=True), 1024)
    assert (small.width(), small.height()) == (40, 30)
    assert small.format() == QImage.Format.Format_ARGB32_Premultiplied
    assert ui.decode_cover(b'not a picture', 1024).isNull() and ui.decode_cover(None, 1024).isNull()
    assert ui.cover_limit() >= ui.COVER_LIMIT


def test_the_cover_is_read_and_decoded_off_the_windows_thread(qtbot, make_tab, monkeypatch):    # noqa: F811
    tab = make_tab()
    tab.audio = Engine([])
    data = picture_bytes(2400, 2400, 'JPG')
    threads = []
    decode = ui.decode_cover
    monkeypatch.setattr(ui.tags, 'read_cover', lambda path: (data, 'image/jpeg'))
    monkeypatch.setattr(ui, 'decode_cover', lambda *args: (threads.append(threading.current_thread().name),
                                                           decode(*args))[1])
    track = logic.PlayerTrack(Path('/music/a.mp3'), 'a', 'A', 'B', 1.0, has_cover=True)
    tab._loaded(([track], []))
    tab.play_row(0)
    qtbot.waitUntil(lambda: not tab.cover_image.isNull(), timeout=5000)
    assert threads == ['player-cover']
    assert max(tab.cover_image.width(), tab.cover_image.height()) == min(2400, ui.cover_limit())
    assert tab.cover.has_image() and tab.big_cover.has_image()


def ticks_while(work) -> tuple[int, float]:
    """How often a thread sleeping 5 ms at a time (like the sound thread) got to run while ``work`` ran elsewhere."""
    ticks, stop = [0], threading.Event()

    def ticker():
        while not stop.is_set():
            time.sleep(0.005)
            ticks[0] += 1
    ticking = threading.Thread(target=ticker)
    ticking.start()
    start = time.perf_counter()
    worker = threading.Thread(target=work)
    worker.start()
    worker.join()
    took = time.perf_counter() - start
    stop.set()
    ticking.join()
    return ticks[0], took


def test_decoding_a_cover_lets_the_sound_thread_run():
    """QImage.fromData holds Python's lock while it decodes, so the sound thread stalls for the whole decode;
    decode_cover must not. Counted against the same thread with nothing else running (measured on Windows: about 90%
    of the idle count with decode_cover, about 10% with fromData). Skipped on a computer too fast to tell."""
    data = picture_bytes(3000, 3000, 'PNG')
    start = time.perf_counter()
    ui.decode_cover(data, 1024)
    alone = time.perf_counter() - start
    if alone < 0.04:
        pytest.skip(f'decoding took only {alone * 1000:.0f} ms here')
    seen = []
    for _ in range(3):                      # other programs on a shared computer can spoil one try, a held lock spoils all
        busy, took = ticks_while(lambda: [ui.decode_cover(data, 1024) for _ in range(5)])
        idle, _ = ticks_while(lambda: time.sleep(took))
        if busy >= idle * 0.5:
            return
        seen.append(f'{busy} ticks while decoding, {idle} with nothing to do ({took * 1000:.0f} ms)')
    pytest.fail('; '.join(seen))
