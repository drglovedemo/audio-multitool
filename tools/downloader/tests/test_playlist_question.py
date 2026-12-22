"""Links to a video inside a playlist: one question for all of them (DOWNLOAD-15, PRODUCT-5)."""
import pytest
from PySide6.QtWidgets import QMessageBox

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import large, logic, texts, ui

pytestmark = pytest.mark.gui
ONE, TWO = 'https://www.youtube.com/watch?v=one&list=PL1', 'https://www.youtube.com/watch?v=two&list=PL1'
THREE, PLAIN = 'https://youtu.be/three?list=PL2', 'https://soundcloud.com/a/b'


@pytest.fixture
def page(qtbot, isolated_settings, monkeypatch, in_language):
    """The page with a stand-in for the question: ``answers`` are the buttons to press, ``asked`` what it said."""
    tab = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    tab.asked, tab.answers, tab.got = [], [], []

    def answer(box):
        tab.asked.append(box.text())
        wanted = tab.answers.pop(0)
        box._clicked = next((b for b in box.buttons() if b.text() == wanted), None)
        box.checkBox().setChecked(getattr(tab, 'remember', False))
    monkeypatch.setattr(QMessageBox, 'exec', answer)
    monkeypatch.setattr(QMessageBox, 'clickedButton', lambda box: box._clicked)
    monkeypatch.setattr(large, 'count', lambda *args: 5)                    # (test_large.py)
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: tab.got.append((request.url, request.playlist))
                        or logic.Result(request.url))

    def go(*links):
        tab.urls.setPlainText('\n'.join(links))
        tab.start()
        qtbot.waitUntil(lambda: tab.start_button.isEnabled() and not tab._counting, timeout=10000)
        return sorted(tab.got)
    tab.go = go
    return tab


def test_one_link_asks_as_before(page):
    page.answers = [texts.PLAYLIST_WHOLE]
    assert page.go(ONE, PLAIN) == [(PLAIN, None), (ONE, 'playlist')]
    assert page.asked == [texts.PLAYLIST_ASK_TEXT.format(url=ONE)]


def test_several_links_ask_once_and_remember(page):
    page.answers, page.remember = [texts.PLAYLIST_JUST_VIDEOS], True
    assert page.go(ONE, TWO, THREE, PLAIN) == [(PLAIN, None), (ONE, 'video'), (TWO, 'video'), (THREE, 'video')]
    assert page.asked == [texts.PLAYLIST_ASK_MANY.format(count=3, total=4)]
    page.go(ONE, TWO)                                                       # remembered: no question
    assert len(page.asked) == 1 and logic.options()['playlist'] == 'video'


def test_the_same_playlist_behind_two_links_is_downloaded_once(page):
    page.answers = [texts.PLAYLIST_WHOLES]
    assert page.go(ONE, TWO, THREE, 'https://www.youtube.com/playlist?list=PL2') == [(ONE, 'playlist'), (THREE, 'playlist')]


def test_ask_for_each(page):
    page.answers = [texts.PLAYLIST_EACH, texts.PLAYLIST_JUST_VIDEO, texts.PLAYLIST_WHOLE]
    assert page.go(ONE, THREE) == [(ONE, 'video'), (THREE, 'playlist')] and len(page.asked) == 3


def test_cancel_leaves_the_links_in_the_box(page):
    page.answers = ['']
    assert page.go(ONE, TWO) == [] and page.urls.toPlainText() == f'{ONE}\n{TWO}'
    page.answers = [texts.PLAYLIST_EACH, texts.PLAYLIST_JUST_VIDEO, '']     # also at the last of several
    assert page.go(ONE, TWO) == [] and page.urls.toPlainText() == f'{ONE}\n{TWO}'
