"""An empty link box offers the link on the clipboard, and never takes it by itself."""
import pytest
from PySide6.QtGui import QGuiApplication

from core import system
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui

pytestmark = pytest.mark.gui
A = 'https://site/a'


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch):
    monkeypatch.setattr(system, 'IS_MAC', False)
    page = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    yield page
    QGuiApplication.clipboard().clear()


def test_the_box_names_the_link_and_paste_takes_it(in_language, tab):
    QGuiApplication.clipboard().setText(f'look: {A}')
    tab.show()
    assert A in tab.urls.placeholderText() and tab.urls.toPlainText() == '' and tab.table.rowCount() == 0
    QGuiApplication.clipboard().setText(f'{A} https://site/b')
    tab._offer_clipboard()
    assert texts.ON_CLIPBOARD.format(count=2, link=A) in tab.urls.placeholderText()
    tab.paste_button.click()
    assert A in tab.urls.toPlainText()


def test_nothing_is_offered_without_a_new_link(qtbot, tab, monkeypatch):
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: logic.Result(request.url))
    QGuiApplication.clipboard().setText('just words')
    tab.show()
    assert tab.urls.placeholderText() == texts.LINKS_PLACEHOLDER
    QGuiApplication.clipboard().setText(A)
    tab.urls.setPlainText(A)
    tab.start()                                                             # now it is in the list
    qtbot.waitUntil(lambda: not tab.running, timeout=5000)
    assert tab.urls.placeholderText() == texts.LINKS_PLACEHOLDER
    tab.clear_list()
    monkeypatch.setattr(system, 'IS_MAC', True)                             # macOS would ask for permission
    tab._offer_clipboard()
    assert tab.urls.placeholderText() == texts.LINKS_PLACEHOLDER
