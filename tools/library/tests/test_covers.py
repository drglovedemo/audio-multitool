"""Covers that are pasted, dropped or cut to a square (v.8.10.0)."""
import base64
from pathlib import Path

import mutagen
import pytest
from mutagen import flac, id3
from PySide6.QtCore import QBuffer, QIODevice, QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage
from PySide6.QtWidgets import QMessageBox

from conftest import make_tone
from core import tagcopy, tags
from core.bus import Bus
from core.jobs import JobManager
from core.toolkit import Context
from tools.library import logic, pictures, texts, ui


def image(width=320, height=180, colour=0xff3366, alpha=False) -> QImage:
    made = QImage(width, height, QImage.Format.Format_ARGB32 if alpha else QImage.Format.Format_RGB32)
    made.fill(colour)
    return made


def encoded(made: QImage, form='PNG') -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert made.save(buffer, form)
    return bytes(buffer.data().data())


def size(data: bytes) -> tuple[int, int]:
    return ui.picture_size(data)


# ---------- what was copied or dragged ----------

def test_a_copied_picture_is_kept_as_it_was_or_written_small():
    mime = QMimeData()
    assert pictures.picture_in(mime) is None and not pictures.has_picture(mime)
    jpeg = encoded(image(), 'JPEG')
    mime.setData('image/jpeg', jpeg)
    mime.setImageData(image(10, 10))
    assert pictures.picture_in(mime) == jpeg                                    # the page's own bytes, not made anew
    mime = QMimeData()
    mime.setImageData(image())
    assert pictures.picture_in(mime).startswith(b'\x89PNG') and size(pictures.picture_in(mime)) == (320, 180)
    mime.setImageData(image(3000, 2000))
    assert pictures.picture_in(mime).startswith(b'\xff\xd8') and size(pictures.picture_in(mime)) == (3000, 2000)
    mime.setData('image/png', b'\x89PNG\r\n broken')
    assert size(pictures.picture_in(mime)) == (3000, 2000)                      # broken bytes: the picture itself


def test_one_picture_file_counts_songs_and_words_do_not(tmp_path):
    path, other = tmp_path / 'c.PNG', tmp_path / 'a.mp3'
    path.write_bytes(encoded(image()))
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    assert pictures.picture_in(mime) == path.read_bytes()
    for urls in ([str(other)], [str(path), str(path)]):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(url) for url in urls])
        assert not pictures.has_picture(mime) and pictures.picture_in(mime) is None
    mime = QMimeData()
    mime.setText('https://example.com/a')
    assert not pictures.has_picture(mime)


# ---------- the crop ----------

def song(name='a.mp3', cover=logic.KEEP) -> logic.Track:
    values = {key: '' for key in logic.FIELD_KEYS}
    return logic.Track(path=Path('Music', name), format='MP3', kind='id3', can_explicit=True, original=dict(values),
                       current=dict(values), cover=cover)


def test_each_cover_is_cut_to_its_own_square_at_full_size(guard, sources):
    wide, tall, square = encoded(image(1600, 900), 'JPEG'), encoded(image(300, 500)), encoded(image(400, 400))
    in_file = logic.load_track(sources / 'tone.mp3')
    own = tags.read_cover(in_file.path)
    songs = [song(cover=wide), song(cover=tall), song(cover=square), song(cover=None), song(), song(cover=wide),
             song(cover=b'no picture'), in_file]
    made = logic.crop_covers(songs, guard)
    assert size(made[0]) == (900, 900) and size(made[1]) == (300, 300) and made[5] == made[0]
    assert made[2] is made[3] is made[4] is None and isinstance(made[6], logic.MultitoolError)
    width, height = size(own[0]) if own else (1, 1)
    assert (made[7] is None) == (width == height)
    assert songs[0].cover is wide                                               # the caller decides what to change


@pytest.mark.parametrize('square, wanted', [(False, (640, 360)), (True, (360, 360))])
def test_the_apple_export_can_crop(sources, guard, square, wanted):
    track = logic.load_track(sources / 'tone.flac')
    track.cover = encoded(image(640, 360), 'JPEG')
    results, _report = logic.export_many([track], logic.APPLE, guard, square=square)
    assert size(tags.read_cover(results[0].path)[0]) == wanted


def test_a_large_square_stays_large_for_apple_and_small_for_spotify(guard):
    with guard.workspace('Tagged') as workspace:
        wide = encoded(image(2400, 1500), 'JPEG')
        assert size(logic.prepare_cover(wide, workspace, True, limit=None)[0]) == (1500, 1500)
        assert size(logic.prepare_cover(wide, workspace, True)[0]) == (1000, 1000)
        png = encoded(image(1500, 1500))
        assert logic.prepare_cover(png, workspace, True, limit=None) == (png, [])


# ---------- the page ----------

@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch, guard):
    monkeypatch.setattr(QMessageBox, 'exec', lambda self: 0)
    widget = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, lambda: guard))
    qtbot.addWidget(widget)
    widget.resize(1300, 900)
    widget.model.add([song('a.mp3', encoded(image(640, 360))), song('b.mp3', encoded(image(200, 100))),
                      song('c.mp3', encoded(image(50, 50)))])
    widget.update_editor()
    return widget


def copied(monkeypatch, tab, made: QImage | None):
    mime = QMimeData()
    if made is not None:
        mime.setImageData(made)
    monkeypatch.setattr(tab, 'copied', lambda: mime)


@pytest.mark.gui
def test_paste_gives_the_selected_songs_the_picture_and_undo_takes_it_back(qtbot, tab, monkeypatch):
    first, second, third = tab.model.tracks
    before = first.cover
    copied(monkeypatch, tab, image(33, 33))
    tab.paste_cover()
    assert tab.status.text() == texts.SELECT_FOR_COVER and not tab.cover_more.isEnabled()
    tab.view.select_nodes([first, second])
    tab.paste_cover()
    qtbot.waitUntil(lambda: size(second.cover) == (33, 33))
    assert first.cover == second.cover and size(third.cover) == (50, 50)
    tab.undo()
    assert first.cover == before
    copied(monkeypatch, tab, None)
    tab.paste_cover()
    assert tab.status.text() == texts.NO_PICTURE_COPIED and first.cover == before


@pytest.mark.gui
def test_ctrl_v_in_the_list_pastes_the_picture_and_in_a_box_words(qtbot, tab, monkeypatch):
    asked = []
    monkeypatch.setattr(tab, 'copied', lambda: asked.append(1) or QMimeData())
    tab.show()
    tab.activateWindow()
    qtbot.waitUntil(tab.isActiveWindow, timeout=5000)
    tab.view.select_nodes(tab.model.tracks[:1])
    tab.view.setFocus()
    qtbot.keyClick(tab.view, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert asked == [1]
    tab.boxes['title'].setFocus()
    qtbot.keyClick(tab.boxes['title'], Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert asked == [1]


@pytest.mark.gui
def test_only_a_picture_can_be_dropped_on_the_cover(qtbot, tab, tmp_path):
    first = tab.model.tracks[0]
    path = tmp_path / 'c.png'
    path.write_bytes(encoded(image(77, 77)))

    def drag(name):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(tmp_path / name))])
        event = QDragEnterEvent(QPointF(5, 5).toPoint(), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                                Qt.KeyboardModifier.NoModifier)
        tab.cover_preview.dragEnterEvent(event)
        return event.isAccepted(), mime
    assert not drag('c.png')[0]                                 # nothing selected: the window's drop, as before
    tab.view.select_nodes([first])
    assert not drag('song.mp3')[0]
    accepted, mime = drag('c.png')
    assert accepted
    tab.cover_preview.dropEvent(QDropEvent(QPointF(5, 5), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                                           Qt.KeyboardModifier.NoModifier))
    qtbot.waitUntil(lambda: first.cover == path.read_bytes())


@pytest.mark.gui
def test_crop_is_one_edit_for_songs_with_different_covers(qtbot, tab):
    first, second, third = tab.model.tracks
    before = [t.cover for t in tab.model.tracks]
    tab.view.select_nodes(tab.model.tracks)
    tab.crop_cover()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    assert size(first.cover) == (360, 360) and size(second.cover) == (100, 100) and third.cover == before[2]
    assert tab.status.text() == texts.CROPPED.format(count=2)
    tab.undo()
    assert [t.cover for t in tab.model.tracks] == before
    tab.view.select_nodes([third])
    tab.crop_cover()
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    assert tab.status.text() == texts.NOTHING_TO_CROP


@pytest.mark.gui
def test_the_tick_is_only_in_the_apple_window_and_the_preview_follows(qtbot, tab):
    from tools.library.export_ui import ExportDialog
    apple = ExportDialog(tab, tab.ctx, logic.APPLE, tab.model.tracks)
    spotify = ExportDialog(tab, tab.ctx, logic.SPOTIFY, tab.model.tracks)
    for dialog in (apple, spotify):
        qtbot.addWidget(dialog)
    assert spotify.square.isHidden() and not spotify.choice().square and not apple.square.isHidden()
    apple.cover_picker.set_cover(encoded(image(3000, 1500)))
    assert not apple.choice().square and apple.cover_picker.message.isHidden()
    apple.square.setChecked(True)
    assert apple.choice().square and '1500 × 1500' in apple.cover_picker.message.text()
    assert '1000' not in apple.cover_picker.message.text()      # Apple's is not made smaller


# ---------- only the cover is replaced: a back cover and booklet pages stay ----------

MUXERS = {'mp3': 'mp3', 'm4a': 'ipod', 'flac': 'flac', 'wav': 'wav', 'ogg': 'ogg', 'opus': 'opus', 'wma': 'asf',
          'aiff': 'aiff', 'aac': 'aac', 'wv': 'wv'}


def with_pictures(path, guard, *kinds) -> list[tagcopy.Picture]:
    """Give the file at ``path`` pictures of these kinds (3 front, 4 back...), in this order; returns them."""
    made = [tagcopy.Picture(encoded(image(400 + 10 * n, 200, colour), 'JPEG' if n % 2 else 'PNG'), kind, '', f'picture {n}')
            for n, (kind, colour) in enumerate(zip(kinds, (0xff0000, 0x00ff00, 0x0000ff)))]
    with guard.workspace('Made') as workspace:
        copy = guard.copy_in(path, workspace)
        if path.suffix == '.aac':
            tag = id3.ID3()
            for one in made:
                tag.add(id3.APIC(3, tags.image_mime(one.data), one.type, one.desc, one.data))
            tag.save(copy, v1=0)
        else:
            assert tagcopy.write(copy, tagcopy.Tags(pictures=made), MUXERS[path.suffix[1:]]) == []
        path.write_bytes(copy.read_bytes())
    return made


def pictures_in(path) -> list[tuple[int, bytes]]:
    return sorted((one.type, one.data) for one in tagcopy.read(path).pictures)


@pytest.mark.parametrize('fmt', list(MUXERS))
@pytest.mark.parametrize('kinds', [(3, 4, 6), (4, 3, 0), (4, 0, 3), (4, 0), (4, 6), (3, 3), (0,), ()])
def test_a_cropped_or_new_cover_leaves_the_other_pictures(sources, guard, fmt, kinds):
    path = sources / f'tone.{fmt}'
    if fmt == 'wv':
        make_tone(path)
        kinds = {0: (), 1: (3,), 2: (4,), 3: (4, 3)}[len(kinds)]                # it has only those two, once each
    if kinds:
        with_pictures(path, guard, *kinds)
    else:
        with_pictures(path, guard, 3)
        with guard.workspace('Made') as workspace:
            copy = guard.copy_in(path, workspace)
            tags.write_tags(copy, guard, cover=None)
            path.write_bytes(copy.read_bytes())
    before, shown = pictures_in(path), tags.read_cover(path)
    assert len(before) == len(kinds)
    track = logic.load_track(path)
    made = logic.crop_covers([track], guard)[0] if kinds else encoded(image(50, 50))
    logic.set_cover([track], made)
    saved = logic.save_track(track, guard)
    after = pictures_in(saved.path)
    assert tags.read_cover(saved.path)[0] == made and size(made)[0] == size(made)[1]
    # Only a back cover or a booklet page: that is not the cover, so nothing is replaced.
    joins = fmt not in ('m4a', 'wma') and not {0, 3} & set(kinds)
    left = [data for _kind, data in before if joins or data != shown[0]]
    assert sorted(data for _kind, data in after) == sorted([made, *left]) and saved.cover_count == len(left) + 1
    assert len(left) == max(len(kinds) - (not joins), 0)
    if fmt not in ('m4a', 'wma') and kinds != (3, 3):           # those two have no kinds
        assert (3, made) in after and all(one in before for one in after if one != (3, made))
    logic.apply_saved(track, saved)                             # and again, in the app's own file
    logic.set_cover([track], other := encoded(image(60, 60)))
    again = logic.save_track(track, guard)
    assert again.in_place and sorted(data for _k, data in pictures_in(again.path)) == sorted([other, *left])


def test_a_new_cover_after_clear_all_is_the_only_picture(sources, guard):
    with_pictures(sources / 'tone.mp3', guard, 3, 4, 6)
    track = logic.load_track(sources / 'tone.mp3')
    logic.clear_metadata([track])
    logic.set_cover([track], made := encoded(image(50, 50)))
    assert pictures_in(logic.save_track(track, guard).path) == [(3, made)]


@pytest.mark.parametrize('fmt', ['ogg', 'flac'])
def test_an_old_style_cover_of_a_vorbis_file_is_the_one_replaced(sources, guard, fmt):
    """COVERART (just a picture, its kind beside it) with a back cover in the usual form."""
    path = sources / f'tone.{fmt}'
    back = with_pictures(path, guard, 4)[0]
    audio = mutagen.File(path)
    front = encoded(image(300, 200))
    audio['COVERART'], audio['COVERARTMIME'] = base64.b64encode(front).decode(), 'image/png'
    audio.save()
    track = logic.load_track(path)
    assert track.cover_count == 2 and tags.read_cover(path)[0] == front
    logic.set_cover([track], made := logic.crop_covers([track], guard)[0])
    saved = logic.save_track(track, guard)
    assert pictures_in(saved.path) == [(3, made), (4, back.data)] and 'coverartmime' not in mutagen.File(saved.path)


def test_the_picture_is_described_as_it_is_and_a_second_one_never_shares_its_name(sources, guard):
    path = sources / 'tone.flac'
    with_pictures(path, guard, 3, 4)
    audio = flac.FLAC(path)
    audio.pictures[0].width, audio.pictures[0].height = 400, 200
    audio.save()
    track = logic.load_track(path)
    logic.set_cover([track], encoded(image(50, 50)))
    front = flac.FLAC(logic.save_track(track, guard).path).pictures[0]
    assert front.mime == 'image/png' and (front.width, front.height) in ((0, 0), (50, 50))
    song_ = sources / 'tone.mp3'
    tag = id3.ID3(song_)
    tag.delall('APIC')
    for kind in (4, 6):                                          # no front cover, and one page is called "Cover"
        tag.add(id3.APIC(3, 'image/png', kind, 'Cover' * (kind == 6), encoded(image(20, 10 + kind))))
    tag.save(song_)
    track = logic.load_track(song_)
    logic.set_cover([track], encoded(image(50, 50)))
    assert logic.save_track(track, guard).cover_count == 3
