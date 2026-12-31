"""Opening every audio type with the app (app/openwith): what is asked, said and counted. Windows' own page is never opened here, and nothing is
changed in Windows or macOS."""
from __future__ import annotations

import os
import sys

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLabel

from app.openwith import beside, mac, standard, texts, windows
from core import language, media, system
from tests.test_skins import app_look          # noqa: F401 (a fixture)

real_windows = pytest.mark.skipif(not system.IS_WINDOWS, reason='Windows only')


def cut_off(window) -> list[str]:
    return [each.text() for each in window.findChildren(QLabel) if each.isVisible() and each.text() and (
        each.height() < each.heightForWidth(each.width()) if each.wordWrap() else each.width() < each.sizeHint().width())]


def now(*ours: str) -> standard.Now:
    every = standard.types()
    return standard.Now(tuple(e for e in every if e in ours), tuple(e for e in every if e not in ours))


def test_the_usual_types_come_first_and_none_is_left_out():
    assert standard.types()[:6] == ['.mp3', '.m4a', '.flac', '.wav', '.ogg', '.opus'] and set(standard.types()) == media.AUDIO_EXTENSIONS


@pytest.mark.parametrize('ours, said', [
    ((), 'No audio type opens with Audio Multitool yet.'), (('.wma',), 'WMA opens with Audio Multitool.'),
    (('.m4a', '.mp3'), 'MP3 and M4A open with Audio Multitool.'), (('.opus', '.mp3', '.wma'), 'MP3, Opus and 1 more type open with Audio Multitool.'),
    (tuple(standard.types()[:7]), 'MP3, M4A and 5 more types open with Audio Multitool.'),
    (tuple(standard.types()), 'All audio types open with Audio Multitool.')])
def test_how_things_are_in_one_sentence(ours, said):
    assert standard.sentence(now(*ours)) == said


@real_windows
def test_windows_answers_for_every_type_and_quickly():
    import time
    begun = time.monotonic()
    found = windows.opens_with([*standard.types(), '.amnosuchtype'])
    assert set(found) == {*standard.types(), '.amnosuchtype'} and found['.amnosuchtype'] == '' and time.monotonic() - begun < 2
    assert all(isinstance(name, str) for name in found.values())


@real_windows
def test_windows_own_name_for_the_app_counts_too(monkeypatch):
    monkeypatch.delenv('AUDIO_MULTITOOL_TRIAL')
    monkeypatch.setattr(windows, 'opens_with', lambda types: dict.fromkeys(types, 'VLC') | {
        '.mp3': 'AudioMultitool.AudioFile.1', '.flac': r'Applications\Audio Multitool.exe', '.wav': 'AudioMultitool.AudioFile.10'})
    assert standard.now().ours == ('.mp3', '.flac')


@pytest.mark.parametrize('page, room, expected', [
    (QRect(100, 50, 900, 800), QRect(0, 0, 1920, 1040), QPoint(1012, 50)),              # right of it
    (QRect(1000, 50, 900, 800), QRect(0, 0, 1920, 1040), QPoint(588, 50)),              # no room there: left of it
    (QRect(0, 0, 1920, 1040), QRect(0, 0, 1920, 1040), QPoint(1508, 628)),              # it fills the screen: in the corner
    (QRect(100, 900, 900, 100), QRect(0, 0, 1920, 1040), QPoint(1012, 628)),            # never below the screen
    (QRect(2020, 50, 900, 800), QRect(1920, 0, 1920, 1040), QPoint(2932, 50)),          # on the second screen
    (None, QRect(0, 0, 1920, 1040), QPoint(1508, 628))])
def test_where_the_window_stands(page, room, expected):
    size = QSize(400, 400)
    place = beside.beside(size, page, room)
    assert place == expected and room.contains(QRect(place, size))


def test_a_window_is_found_on_its_screen_at_any_scale():
    assert beside.on_screen((200, 100, 1200, 900), QRect(0, 0, 1280, 720), 1.5) == QRect(133, 67, 667, 533)
    assert beside.on_screen((3840, 0, 5840, 1000), QRect(0, 0, 2560, 1440), 1.5) is None
    assert beside.on_screen((3940, 100, 4940, 900), QRect(3840, 0, 1920, 1080), 1.0) == QRect(3940, 100, 1000, 800)


@pytest.fixture
def window(qtbot, app_look):
    said = {'now': now(), 'opened': 0}

    def opened():
        said['opened'] += 1
    made = beside.Beside(ask=lambda: said['now'], page=lambda: said.get('page'), open_page=opened)
    made.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
    qtbot.addWidget(made)
    return made, said


@pytest.mark.gui
def test_it_counts_along_and_closes_by_itself(qtbot, window, monkeypatch):
    made, said = window
    monkeypatch.setattr(beside, 'CLOSES_MS', 50)
    made.begin()
    total = len(media.AUDIO_EXTENSIONS)
    assert said['opened'] == 1 and made.isVisible() and made.count.text() == f'0 of {total}' and made.how.text() == texts.HOW
    assert made.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating) and made.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    said['now'] = now('.mp3', '.wav')
    made.asks.timeout.emit()
    assert made.count.text() == f'2 of {total}' and made.types['.mp3'].done and not made.types['.flac'].done
    assert made.types['.mp3'].accessibleName() == 'MP3: done' and not made.types['.mp3'].sign.pixmap().isNull() and made.types['.flac'].sign.pixmap().isNull()
    said['now'] = now(*standard.types())
    made.asks.timeout.emit()
    assert made.how.text() == texts.DONE and not made.asks.isActive()
    qtbot.waitUntil(lambda: not made.isVisible(), timeout=3000)
    assert not made.looks.isActive()


@pytest.mark.gui
def test_it_goes_beside_the_page_once_and_then_stays_where_it_is_put(qtbot, window):
    made, said = window
    made.begin()
    screen = made.screen()
    room, scale = screen.availableGeometry(), screen.devicePixelRatio()
    said['page'] = (0, 0, round(200 * scale), round(300 * scale))
    made.looks.timeout.emit()
    assert not made.looks.isActive() and made.pos() == beside.beside(made.frameGeometry().size(), QRect(0, 0, 200, 300), room)
    made.move(5, 5)
    made.asks.timeout.emit()
    assert made.pos() == QPoint(5, 5)
    made.again.click()
    assert said['opened'] == 2 and made.looks.isActive()
    made.close()


@pytest.mark.gui
def test_an_answer_that_fails_changes_nothing(window):
    made, _said = window

    def broken():
        raise OSError('no')
    made._ask = broken
    made.refresh()
    assert made.count.text().startswith('0 of')


@pytest.mark.gui
def test_nothing_is_cut_off_in_either_language(qtbot, in_language, app_look):
    made = beside.Beside(ask=now, page=lambda: None, open_page=lambda: None)
    qtbot.addWidget(made)
    made.begin()
    assert cut_off(made) == [] and made.height() < 480 and language.current() == in_language
    made.close()


# ----- macOS -----

class Mac:
    """macOS' answers: a type nobody has is given at once, for the others the person is asked."""

    def __init__(self, has: dict, says_no_at=None):
        self.has, self.no, self.asked = dict(has), says_no_at, []

    def opens(self, extension):
        return self.has.get(extension, '')

    def make(self, extension, app, stop=None):
        if self.opens(extension):
            self.asked.append(extension)
        if extension == self.no:
            return False
        self.has[extension] = str(app)
        if extension == '.mpeg':
            self.has['.mpg'] = str(app)                     # two names for one type
        return True


def test_a_mac_is_asked_one_after_the_other_and_a_no_ends_it(tmp_path):
    app = tmp_path / 'Audio Multitool.app'
    types = ['.mp4', '.mkv', '.mov', '.mpeg', '.mpg']
    everything = Mac(dict.fromkeys(('.mp4', '.mov', '.mpeg', '.mpg'), '/QuickTime.app'))
    assert mac.set_all(types, app, everything.make, everything.opens) == types and everything.asked == ['.mp4', '.mov', '.mpeg']
    refused = Mac(dict.fromkeys(('.mp4', '.mov'), '/QuickTime.app'), says_no_at='.mov')
    assert mac.set_all(types, app, refused.make, refused.opens) == ['.mp4', '.mkv', '.mpeg', '.mpg'] and refused.asked == ['.mp4', '.mov']
    again = Mac(dict.fromkeys(types, str(app)))
    assert mac.set_all(types, app, again.make, again.opens) == types and again.asked == []


@pytest.mark.skipif(sys.platform != 'darwin' or not os.environ.get('GITHUB_ACTIONS'), reason='it changes the Mac: only on the rented one')
def test_a_real_mac_gives_the_app_a_type_that_nobody_has():
    from pathlib import Path

    from app import fileassoc, shortcut
    from core import hidden
    home = Path.home() / 'Applications' / 'am-trial'            # macOS takes no app from a temporary folder for this
    home.mkdir(parents=True, exist_ok=True)
    app = shortcut.create_mac(home)
    hidden.run(['/usr/bin/codesign', '-s', '-', '--force', '--deep', str(app)], check=True, capture_output=True)
    assert mac.opens_with('.mp4').endswith('.app')
    fileassoc.set_up_mac(app)                                   # for a type that no other app wants, this can be enough
    if not mac.same(mac.opens_with('.mkv'), app):
        assert mac.make_standard('.mkv', app, seconds=20)
    assert mac.same(mac.opens_with('.mkv'), app)

