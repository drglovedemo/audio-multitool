"""v.8.10.0: a message too long for the bottom bar ends in "…", its tooltip and screen readers have all of it, and a
click on it opens Activity. Off-screen windows only."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QGuiApplication, QImage
from PySide6.QtWidgets import QMenu

from app import texts
from app.window import MainWindow
from core import jobs

pytestmark = pytest.mark.gui

LONG = ('Your settings file was damaged, so Audio Multitool started with the standard settings. The old file was kept as '
        '“settings.broken-20261222-031500.json” in the same folder. <b>Not bold</b>')


@pytest.fixture
def window(qtbot, qapp):
    from core import fonts, theme
    fonts.load()
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1000, 700)
    win.show()
    qtbot.waitExposed(win)
    qtbot.waitUntil(lambda: not win.jobs.active(), timeout=15000)
    # ... and the start-up check of the programs has said its words: they would replace a test's own (seen on GitHub's Mac)
    qtbot.waitUntil(lambda: win._programs_missing is not None, timeout=15000)
    win.bottom_bar.setStyleSheet(theme.QSS)
    return win


def painted_right_edge(widget) -> int:
    """The last column of the widget that has words on it."""
    picture = widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    empty = picture.pixel(picture.width() - 1, 0)
    return max((x for x in range(picture.width()) for y in range(0, picture.height(), 2)
                if picture.pixel(x, y) != empty), default=0)


def test_a_long_message_ends_in_an_ellipsis_and_is_kept_whole(qtbot, window):
    bar = window.bottom_bar
    bar.show_message(LONG, error=True)
    assert bar.currentMessage() == LONG and bar.text.is_cut()
    assert bar.text.shown_text().endswith('…') and LONG.startswith(bar.text.shown_text()[:-1].rstrip())
    assert 'settings.broken-20261222-031500.json' in bar.text.tip() and '&lt;b&gt;' in bar.text.tip()
    assert QAccessible.queryAccessibleInterface(bar.text).text(QAccessible.Text.Name) == LONG
    edge = painted_right_edge(bar.text)
    assert bar.text.width() // 2 < edge < bar.text.width()          # painted, and nothing is cut at the edge
    # more room: more words; a short message is whole and its tooltip only says what a click does
    fewer = len(bar.text.shown_text())
    window.resize(1500, 700)
    qtbot.waitUntil(lambda: len(bar.text.shown_text()) > fewer)
    bar.show_message('Saved 2 songs')
    assert not bar.text.is_cut() and bar.text.shown_text() == 'Saved 2 songs'
    assert 'Saved' not in bar.text.tip() and texts.MESSAGE_TIP in bar.text.tip()


def test_a_click_on_a_failed_jobs_words_opens_activity_on_that_job(qtbot, window):
    def fail(_job):
        raise RuntimeError('a long reason')
    failed = window.jobs.submit('Convert 3 files', 'converter', fail)
    qtbot.waitUntil(lambda: 'a long reason' in window.bottom_bar.currentMessage())
    window.drawer.tabs.setCurrentIndex(1)
    qtbot.mouseClick(window.bottom_bar.text, Qt.MouseButton.LeftButton)
    assert window.drawer.isVisible() and window.drawer.tabs.currentWidget() is window.drawer.panel
    assert window.drawer.tree.currentItem() is window.drawer.panel.items[failed]
    qtbot.mouseClick(window.bottom_bar.text, Qt.MouseButton.LeftButton)
    assert window.drawer.isVisible()                                # a second click never closes it
    window.bottom_bar.show_message('Saved 2 songs')
    assert window.bottom_bar.job is None


def test_a_running_jobs_words_lead_to_it_too(qtbot, window):
    job = window.jobs.submit('Analyze 12 songs', 'analyzer', lambda _job: None, start=False, ask_before_close=False)
    job.state = jobs.RUNNING
    job.changed.emit()
    assert window.bottom_bar.job is job
    job.state = jobs.DONE
    job.changed.emit()


def test_the_words_can_still_be_copied(qtbot, window, monkeypatch):
    copied = []
    monkeypatch.setattr(QMenu, 'popup', lambda menu, _pos: menu.actions()[0].trigger())
    monkeypatch.setattr(QGuiApplication, 'clipboard',
                        staticmethod(lambda: type('Clip', (), {'setText': lambda self, text: copied.append(text)})()))
    window.bottom_bar.show_message(LONG)
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QContextMenuEvent
    window.bottom_bar.text.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(5, 5), QPoint(5, 5)))
    assert copied == [LONG]


@pytest.mark.parametrize('width', [750, 1070, 1700])
@pytest.mark.parametrize('in_language', ['en', 'es-MX'], indirect=True)
def test_nothing_in_the_strip_is_cut_by_its_neighbour(qtbot, qapp, in_language, width):
    """960 px wide in Spanish, a job running and a new version out: "Nueva versión 8.11." and "1 en cur" were cut off."""
    from app.activity import BottomBar
    from app.update import texts as update_texts
    manager = jobs.JobManager()
    bar = BottomBar(manager)
    qtbot.addWidget(bar)
    bar.resize(width, bar.height())
    bar.show()
    note = update_texts.NOTE_AVAILABLE.format(version='8.11.0')
    bar.show_note(note, 'tip')
    assert bar.note.text() == note                                      # room enough while nothing runs
    job = manager.submit('Read song names', 'Download', lambda job: None, start=False)
    job.state, job.progress = jobs.RUNNING, 0
    bar.refresh()
    qapp.processEvents()
    parts = [bar.text, bar.bar, bar.percent, bar.note, bar.button]
    for left, right in zip(parts, parts[1:]):
        assert left.geometry().right() < right.geometry().left()
    assert bar.button.geometry().right() <= bar.width() and bar.text.width() >= 60
    for button in (bar.note, bar.button):
        assert button.width() >= button.sizeHint().width()
    assert bar.note.accessibleName() == note and (width < 1000 or bar.bar.width() == 180)
    job.state = jobs.DONE
    bar.refresh()
    assert bar.note.text() == note                                      # its words are back
