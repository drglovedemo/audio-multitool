"""Links are found in ordinary text (DOWNLOAD-5), and text without one is not accepted as a drop (CROSS-13)."""
import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent

from core import links

A, B = 'https://a.com/x', 'https://b.com/y'


@pytest.mark.parametrize('text, found', [
    ('www.youtube.com/watch?v=abc', ['https://www.youtube.com/watch?v=abc']),
    ('this one: youtube.com/watch?v=abc.', ['https://youtube.com/watch?v=abc']),
    ('artist.bandcamp.com/album/z', ['https://artist.bandcamp.com/album/z']),
    (f'({A})', [A]),
    (f'[song]({A}) and [{B}]({B})', [A, B]),                                     # Markdown
    (f'Link:{A}', [A]),
    (f'“{A}”, «{B}»', [A, B]),
    (f'{A},{B}', [A, B]),
    (f'{A}, {B};', [A, B]),
    (f'<a href="{A}">x</a>', [A]),
    (f'**{A}**!', [A]),
    ('https://en.wikipedia.org/wiki/Song_(album)', ['https://en.wikipedia.org/wiki/Song_(album)']),       # its own brackets
    ('(see https://en.wikipedia.org/wiki/Song_(album)).', ['https://en.wikipedia.org/wiki/Song_(album)']),
    ('https://web.archive.org/web/2020/https://x.com/y', ['https://web.archive.org/web/2020/https://x.com/y']),
    ('https://a.com/?q=1,2,3', ['https://a.com/?q=1,2,3']),
    ('https://youtu.be/abc_-', ['https://youtu.be/abc_-']),                      # an id may end in _ or -
    ('me@youtube.com/x, notyoutube.com/x, https://, https://[, www.', []),
    ('', []), (None, []),
])
def test_links_are_found_in_ordinary_text(text, found):
    assert links.find(text).urls == found


def test_one_video_behind_several_links_counts_once():
    text = '''https://youtu.be/dQw4w9WgXcQ?si=share
        https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10s  https://music.youtube.com/watch?v=dQw4w9WgXcQ
        https://www.youtube.com/shorts/dQw4w9WgXcQ
        https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1&index=2  https://youtu.be/dQw4w9WgXcQ?list=PL1
        https://www.youtube.com/watch?v=other
        https://soundcloud.com/a/b?si=1&utm_source=x  http://soundcloud.com/a/b/
        https://site/x?id=1  https://site/x?id=2  https://notyoutube.com/watch?v=dQw4w9WgXcQ'''
    assert links.find(text).urls == [
        'https://youtu.be/dQw4w9WgXcQ?si=share', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1&index=2',
        'https://www.youtube.com/watch?v=other', 'https://soundcloud.com/a/b?si=1&utm_source=x',
        'https://site/x?id=1', 'https://site/x?id=2', 'https://notyoutube.com/watch?v=dQw4w9WgXcQ']


def test_lines_without_a_link_are_kept_apart():
    found = links.find(f'My list\n\n1. {A}\n  that song by Bonobo \n{B}')
    assert found.urls == [A, B] and found.others == ['My list', 'that song by Bonobo']


# ---------- dropping on the window ----------

@pytest.mark.gui
def test_only_text_with_a_link_can_be_dropped(qtbot, isolated_settings):
    from app.window import MainWindow
    window = MainWindow()
    qtbot.addWidget(window)

    def accepted(text):
        data = QMimeData()
        data.setText(text)
        enter = QDragEnterEvent(QPoint(10, 10), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton,
                                Qt.KeyboardModifier.NoModifier)
        enter.ignore()
        window.dragEnterEvent(enter)
        if enter.isAccepted():
            window.dropEvent(QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton,
                                        Qt.KeyboardModifier.NoModifier))
        return enter.isAccepted()
    assert not accepted('just some words')
    assert accepted(f'listen: www.youtube.com/watch?v=abc ({A})')
    assert window.tool_widgets['downloader'].urls.toPlainText() == f'https://www.youtube.com/watch?v=abc\n{A}'
