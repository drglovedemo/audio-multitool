"""The small rounded covers beside the titles in the Player's list (v.8.11.0): only songs on screen are read, a missing
or broken cover is the quiet square, the corners are round in every skin, and the list stays quick."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QBuffer, QIODevice, QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from core import skins, theme
from tools.player import covers, logic

from .test_ui import make_tab    # noqa: F401  (a fixture)

pytestmark = pytest.mark.gui
RED = QColor('#d02020')


def picture(width=300, height=300, colour=RED) -> bytes:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(colour)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, 'PNG')
    return bytes(buffer.data())


def songs(count, has_cover=True):
    return [logic.PlayerTrack(Path(f'/m/{n}.mp3'), f'song {n}', 'A', 'B', 1.0, has_cover=has_cover) for n in range(count)]


@pytest.fixture
def reads(monkeypatch):
    """Stands in for reading covers from files: remembers which were read."""
    seen, data = [], picture()

    def read(path):
        seen.append((Path(path).name, threading.current_thread().name))
        return data, 'image/png'
    monkeypatch.setattr(covers.tags, 'read_cover', read)
    return seen


@pytest.fixture
def tab(qtbot, make_tab):    # noqa: F811
    tab = make_tab()
    tab.resize(900, 700)
    tab.show()
    qtbot.waitExposed(tab)
    return tab


def quiet(qtbot, tab):
    qtbot.waitUntil(lambda: (tab.table.viewport().grab(), not tab.thumbs._running and not tab.thumbs._coming)[1], timeout=10000)


def cover_pixels(tab, row):
    """The cover of this row as drawn."""
    cell = tab.table.visualItemRect(tab.table.songs()[row])
    side = tab.table.itemDelegateForColumn(0).cover_side()
    image = tab.table.viewport().grab().toImage()
    ratio = image.devicePixelRatio()
    top = cell.top() + (cell.height() - side) // 2
    left = next(x for x in range(cell.left(), cell.left() + 60)
                if QColor(image.pixel(round(x * ratio), round((top + side // 2) * ratio))).green() < 80)     # the red picture
    return image, left, top, side, ratio


def test_only_the_songs_on_screen_are_read_off_the_windows_thread(qtbot, tab, reads):
    tab._loaded((songs(2000), []))
    quiet(qtbot, tab)
    first = {name for name, _ in reads}
    assert '0.mp3' in first and 3 <= len(first) < 60 and len(reads) == len(first)
    assert {thread for _, thread in reads} == {'player-thumbs'}
    quiet(qtbot, tab)
    assert len(reads) == len(first)                             # kept, not read again
    tab.table.scrollToBottom()
    quiet(qtbot, tab)
    assert '1999.mp3' in {name for name, _ in reads} and len(reads) < 120
    assert '1000.mp3' not in {name for name, _ in reads}


def test_a_song_without_a_cover_is_not_read(qtbot, tab, reads):
    tab._loaded((songs(5, has_cover=False), []))
    quiet(qtbot, tab)
    assert reads == []


@pytest.mark.parametrize('broken', [b'not a picture', None])
def test_a_broken_cover_is_the_quiet_square_and_is_tried_once(qtbot, tab, monkeypatch, broken):
    asked = []

    def read(path):
        asked.append(path)
        if broken is None:
            raise OSError('gone')
        return broken, 'image/png'
    monkeypatch.setattr(covers.tags, 'read_cover', read)
    tab._loaded((songs(2), []))
    quiet(qtbot, tab)
    quiet(qtbot, tab)
    assert len(asked) == 2 and list(tab.thumbs._done.values()) == [None, None]


def test_the_picture_is_cut_to_its_middle_with_round_corners():
    image = QImage(400, 200, QImage.Format.Format_RGB32)
    image.fill(QColor('#0000ff'))
    painter = QPainter(image)
    painter.fillRect(QRectF(100, 0, 200, 200), RED)
    painter.end()
    for ratio in (1.0, 1.5, 2.0):
        made = covers.rounded(image, 24, ratio)
        size = round(24 * ratio)
        assert (made.width(), made.height(), made.devicePixelRatio()) == (size, size, ratio)
        for x, y in ((0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1)):
            assert made.pixelColor(x, y).alpha() == 0           # round
        assert made.pixelColor(size // 2, size // 2) == RED and made.pixelColor(2, size // 2).blue() < 60


@pytest.mark.parametrize('skin', [skin.key for skin in skins.available()])
def test_covers_and_bar_are_round_and_fit_the_rows_in_every_skin(qtbot, qapp, make_tab, reads, skin):    # noqa: F811
    old = qapp.styleSheet(), theme._state['skin']
    try:
        theme.apply('light', skin=skin)
        tab = make_tab()
        tab.resize(900, 700)
        tab.show()
        qtbot.waitExposed(tab)
        tab._loaded((songs(3), []))
        quiet(qtbot, tab)
        image, left, top, side, ratio = cover_pixels(tab, 1)
        row = tab.table.visualItemRect(tab.table.songs()[1])
        assert row.height() >= 30 - theme.skin().row_trim and side <= row.height() - 4      # (a Mac's words are taller)

        def at(x, y):
            return QColor(image.pixel(round(x * ratio), round(y * ratio)))
        assert at(left + side / 2, top + side / 2).green() < 80 and at(left, top).green() > 90      # the row shows through
        assert f'border-radius: {theme.SEARCH_HEIGHT // 2}px' in tab.styleSheet() and tab.finder.height() == theme.SEARCH_HEIGHT
    finally:
        theme.apply('light', skin=old[1])
        qapp.setStyleSheet(old[0])


def test_the_playing_songs_cover_is_darkened_under_white_marks(qtbot, tab, reads):
    tab._loaded((songs(3), []))
    quiet(qtbot, tab)
    image, left, top, side, ratio = cover_pixels(tab, 1)
    tab.queue.select(1)
    tab._mark_all()
    now = tab.table.viewport().grab().toImage()
    corner = QColor(now.pixel(round((left + 4) * ratio), round((top + 6) * ratio)))
    assert corner.red() < 140
    whites = sum(QColor(now.pixel(x, y)).green() > 200 for x in range(round(left * ratio), round((left + side) * ratio))
                 for y in range(round((top + 4) * ratio), round((top + side - 4) * ratio)))
    assert whites >= 10


def test_a_long_scroll_reads_what_is_in_view_first_and_forgets_the_rest(tab, monkeypatch):
    gate, seen = threading.Event(), []

    def read(path):
        gate.wait(10)
        seen.append(Path(path).stem)
        return None
    monkeypatch.setattr(covers.tags, 'read_cover', read)
    tracks = songs(500)
    for track in tracks:
        tab.thumbs.get(track, 24, 1.0)
    assert len(tab.thumbs._waiting) == covers.WAITING
    gate.set()
    for _ in range(500):
        if not tab.thumbs._running:
            break
        time.sleep(0.01)
    assert seen[1] == '499' and len(seen) == covers.WAITING + 1 and '100' not in seen


def test_drawing_and_scrolling_a_long_list_is_quick(qtbot, tab, reads):
    tab._loaded((songs(5000), []))
    quiet(qtbot, tab)
    bar, took = tab.table.verticalScrollBar(), []
    for step in range(40):
        began = time.perf_counter()
        bar.setValue(bar.maximum() * step // 40)
        tab.table.viewport().grab()
        took.append(time.perf_counter() - began)
    print(f'scrolling 5,000 songs: {sorted(took)[20] * 1000:.1f} ms a step, slowest {max(took) * 1000:.1f} ms')
    assert sorted(took)[20] < 0.2
