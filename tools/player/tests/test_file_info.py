"""File info (v.8.25.0): what the Player's right-click menu says about a song's file."""
import pytest

from conftest import ffmpeg, make_tone
from core import media
from tools.player import fileinfo, texts

from .test_ui import fill, make_tab    # noqa: F401  (a fixture)


def said(path):
    return {what: value for _name, lines in fileinfo.facts(path, media.probe(path)) for what, value in lines}


def test_an_mp3_with_a_cover(tmp_path):
    cover, plain, song = tmp_path / 'cover.png', tmp_path / 'plain.wav', tmp_path / 'song.mp3'
    ffmpeg('-f', 'lavfi', '-i', 'color=c=red:s=300x300', '-frames:v', 1, cover)
    make_tone(plain)
    ffmpeg('-i', plain, '-i', cover, '-map', '0:a', '-map', '1', '-c:a', 'libmp3lame', '-b:a', '192k', '-c:v', 'copy', '-disposition:v', 'attached_pic', song)
    found = said(song)
    assert found[texts.INFO_NAME] == 'song.mp3' and found[texts.INFO_FOLDER] == str(tmp_path)
    assert found[texts.INFO_CODEC] == 'MP3' and found[texts.INFO_BITRATE] == '192 kbps'
    assert found[texts.INFO_SAMPLE_RATE] == '44.1 kHz' and found[texts.INFO_CHANNELS] == texts.INFO_STEREO
    assert found[texts.INFO_QUALITY] == texts.INFO_LOSSY and texts.INFO_BIT_DEPTH not in found       # (an MP3 has none)
    assert found[texts.INFO_COVER] == '300 × 300 px, PNG' and found[texts.INFO_LENGTH] == '0:02'
    assert f'{song.stat().st_size:,}' in found[texts.INFO_SIZE]


def test_lossless_files_say_their_bit_depth(tmp_path):
    flac, wav = tmp_path / 'a.flac', tmp_path / 'b.wav'
    make_tone(flac, rate=96000, extra=('-sample_fmt', 's32', '-c:a', 'flac'))
    make_tone(wav, channels=1, extra=('-c:a', 'pcm_s16le'))
    one, other = said(flac), said(wav)
    assert one[texts.INFO_CODEC] == 'FLAC' and one[texts.INFO_BIT_DEPTH] == '24 bit' and one[texts.INFO_SAMPLE_RATE] == '96 kHz'
    assert one[texts.INFO_BITRATE].startswith('about ')                 # the file does not state it
    assert other[texts.INFO_CODEC] == 'PCM' and other[texts.INFO_BIT_DEPTH] == '16 bit' and other[texts.INFO_CHANNELS] == texts.INFO_MONO
    assert one[texts.INFO_QUALITY] == other[texts.INFO_QUALITY] == texts.INFO_LOSSLESS
    assert other[texts.INFO_COVER] == texts.INFO_NO_COVER


@pytest.mark.gui
def test_the_window_reads_shows_and_copies(qtbot, tmp_path):
    from PySide6.QtGui import QGuiApplication
    song = tmp_path / 'song.mp3'
    make_tone(song)
    window = fileinfo.FileInfo(None, song)
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: bool(window.found), timeout=10000)
    assert window.note.isHidden() and window.copy_button.isEnabled()
    window.copy()
    assert '44.1 kHz' in QGuiApplication.clipboard().text() and str(tmp_path) in QGuiApplication.clipboard().text()


@pytest.mark.gui
def test_a_long_folder_is_shown_whole(qtbot, tmp_path):
    from PySide6.QtWidgets import QLabel
    folder = tmp_path / ('a folder with a long name ' * 3).strip() / ('and another one ' * 3).strip()
    folder.mkdir(parents=True)
    make_tone(folder / 'song.mp3')
    window = fileinfo.FileInfo(None, folder / 'song.mp3')
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: bool(window.found), timeout=10000)
    for width in (540, 480):
        window.resize(width, 100)
        qtbot.wait(20)
        cut_off = [(shown.text(), shown.height(), shown.heightForWidth(shown.width())) for shown in window.findChildren(QLabel)
                   if shown.isVisible() and shown.height() < shown.heightForWidth(shown.width())]
        assert not cut_off, (width, window.size(), window.minimumSize())


@pytest.mark.gui
@pytest.mark.parametrize('content', (None, b'not a song'))
def test_a_missing_or_damaged_file_is_said_in_the_window(qtbot, tmp_path, content):
    path = tmp_path / 'gone.mp3'
    if content:
        path.write_bytes(content)
    window = fileinfo.FileInfo(None, path)
    qtbot.addWidget(window)
    qtbot.waitUntil(lambda: 'gone.mp3' in window.note.text(), timeout=10000)
    assert not window.copy_button.isEnabled()


@pytest.mark.gui
def test_the_menu_offers_it_for_one_song(qtbot, make_tab, monkeypatch):    # noqa: F811
    from PySide6.QtWidgets import QMenu
    tab, asked = make_tab(), []
    fill(tab, 'a.mp3', 'b.mp3')
    monkeypatch.setattr(fileinfo, 'show', lambda parent, path: asked.append(path.name))

    def entry():
        menu = QMenu(tab)
        tab.list_menu.fill(menu)
        return next(action for action in menu.actions() if action.text().startswith(texts.INFO_ACTION))
    tab.list_menu.select(tab.queue.tracks)
    assert not entry().isEnabled()
    tab.list_menu.select([tab.queue.tracks[1]])
    entry().trigger()
    assert asked == ['b.mp3']
