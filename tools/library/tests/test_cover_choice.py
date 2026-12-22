"""Choosing a cover in Library & Tags: any picture, large ones, and what the preview shows (v.8.10.0)."""
import random
import threading

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core import tags
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui


def picture(width: int, height: int, form: str, noisy: bool = False) -> bytes:
    if noisy:                                       # noise does not compress, so the file gets large
        image = QImage(random.Random(1).randbytes(width * height * 4), width, height, QImage.Format.Format_RGB32).copy()
    else:
        image = QImage(width, height, QImage.Format.Format_RGB32)
        image.fill(0xff3366)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, form)
    return bytes(buffer.data())


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch, sources):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.load([sources / 'tone.mp3', sources / 'tone.flac'])
    qtbot.waitUntil(lambda: not widget.busy() and len(widget.model.tracks) == 2, timeout=20000)
    widget.view.selectAll()
    return widget


def choose(qtbot, tab, monkeypatch, path):
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a, **k: (str(path), ''))
    tab.set_cover()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=30000)


@pytest.mark.gui
def test_a_bmp_becomes_a_jpeg_cover_for_every_selected_song(qtbot, tab, tmp_path, monkeypatch):
    path = tmp_path / 'cover.bmp'
    path.write_bytes(picture(300, 200, 'BMP'))
    choose(qtbot, tab, monkeypatch, path)
    covers = [t.cover for t in tab.model.tracks]
    assert covers[0] is covers[1] and tags.image_mime(covers[0]) == 'image/jpeg'
    assert ui.picture_size(covers[0]) == (300, 200)
    assert tab.status.text() == texts.COVER_QUEUED.format(count=2) and tab.selected() == tab.model.tracks
    tab.undo()
    assert not any(t.changed for t in tab.model.tracks)


@pytest.mark.gui
def test_a_file_that_is_no_picture_changes_nothing_and_says_so(qtbot, tab, tmp_path, monkeypatch):
    warned = []
    monkeypatch.setattr(QMessageBox, 'warning', lambda parent, title, text, *a: warned.append(text))
    path = tmp_path / 'cover.webp'
    path.write_bytes(b'this is not a picture')
    choose(qtbot, tab, monkeypatch, path)
    assert warned == [texts.COVER_UNREADABLE] and not any(t.changed for t in tab.model.tracks)


@pytest.mark.gui
@pytest.mark.parametrize('answer', ['smaller', 'as_is', None])
def test_a_very_large_picture_is_offered_to_be_made_smaller(qtbot, tab, tmp_path, monkeypatch, answer):
    image = picture(2000, 1000, 'PNG', noisy=True)
    assert len(image) > logic.COVER_LARGE
    asked = []
    monkeypatch.setattr(tab, 'ask_large_cover', lambda image, count: asked.append(count) or answer)
    path = tmp_path / 'cover.png'
    path.write_bytes(image)
    choose(qtbot, tab, monkeypatch, path)
    cover = tab.model.tracks[0].cover
    assert asked == [2]
    if answer == 'smaller':
        assert ui.picture_size(cover) == (logic.COVER_SIDE, logic.COVER_SIDE // 2)
        assert tags.image_mime(cover) == 'image/jpeg'
    else:
        assert cover == (image if answer == 'as_is' else logic.KEEP)


def test_a_huge_cover_is_read_small():
    image = picture(9000, 9000, 'PNG')              # more than Qt agrees to hold in full (256 MB)
    shown, facts = ui.cover_view(image, 120, 1.5)
    assert (shown.width(), shown.height(), shown.devicePixelRatio()) == (180, 180, 1.5)
    assert shown.pixelColor(90, 90).name() == '#ff3366' and facts.startswith('9000 × 9000, ')
    assert ui.cover_view(None, 120, 1) == (None, '')
    assert ui.cover_view(b'no picture', 120, 1)[0].isNull()


@pytest.mark.gui
def test_a_large_new_cover_is_read_off_the_windows_thread(qtbot, tab, monkeypatch):
    seen = []
    real = ui.cover_view
    monkeypatch.setattr(ui, 'cover_view', lambda *a: seen.append(threading.current_thread()) or real(*a))
    logic.set_cover(tab.selected(), picture(700, 700, 'PNG', noisy=True))
    tab.update_cover(tab.selected())
    assert tab.cover_caption.text() == texts.READING_COVER
    qtbot.waitUntil(lambda: not tab.cover_facts.isHidden(), timeout=10000)
    assert tab.cover_facts.text().startswith('700 × 700, ') and not tab.cover_preview.pixmap().isNull()
    assert seen and threading.main_thread() not in seen


@pytest.mark.gui
def test_the_question_about_a_large_picture_can_be_cancelled(tab):
    assert tab.ask_large_cover(picture(100, 50, 'PNG'), 200) is None        # the window closed without an answer
