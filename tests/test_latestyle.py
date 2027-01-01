"""Another skin is on what is seen at once, and on the hidden pages right after (core/latestyle.py, v.9.1.1)."""
import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from core import latestyle, theme

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, isolated_settings):
    from app.window import MainWindow
    theme.apply('dark', skin='mono')
    made = MainWindow()
    qtbot.addWidget(made)
    made.resize(1200, 800)
    made.show()
    for name in made.tool_widgets:              # every page is built
        made.show_tool(name)
        QApplication.processEvents()
    made.tabs.setCurrentIndex(made.tabs.count() - 1)
    latestyle.finish()
    yield made
    latestyle.finish()
    theme.plain()


def look(widget) -> QImage:
    QApplication.processEvents()
    return widget.grab().toImage()


def test_a_page_that_waited_looks_as_if_it_had_not(window, monkeypatch):
    pages = range(window.tabs.count())
    for before, skin, mode in (('silver', 'tracker', 'dark'), ('pocket', 'mono', 'light')):
        seen = []
        for wait in (False, True):
            with monkeypatch.context() as patch:
                if not wait:
                    patch.setattr(latestyle, 'waiting', lambda app: [])
                window.tabs.setCurrentIndex(pages[-1])
                theme.apply('dark', skin=before)
                theme.apply(mode, skin=skin)
                assert bool(latestyle.later().pages) is wait
                seen.append([])
                for page in pages:              # opened before its turn came
                    window.tabs.setCurrentIndex(page)
                    assert window.tabs.currentWidget() not in latestyle.later().pages
                    seen[-1].append(look(window))
                latestyle.finish()
                assert not latestyle.later().pages
        for page in pages:
            assert seen[0][page] == seen[1][page], (skin, page)


def test_the_rest_follows_by_itself(window, qtbot):
    theme.apply('light', skin='silver')
    assert latestyle.later().pages
    qtbot.waitUntil(lambda: not latestyle.later().pages, timeout=5000)


def test_a_closed_part_of_the_open_page_is_done_as_it_opens(qtbot, isolated_settings):
    theme.apply('dark', skin='mono')
    page = QWidget()
    qtbot.addWidget(page)
    part = QWidget(page)
    labels = [QLabel(str(n), part) for n in range(latestyle.LEAST)]
    page.show()
    part.hide()
    told = []
    labels[0].retheme = lambda: told.append(theme.PALETTE['text'])
    try:
        for mode in ('light', 'dark', 'light'):
            theme.apply(mode, skin='mono')
        assert part in latestyle.later().pages and not told
        part.show()
        assert part not in latestyle.later().pages and told == [theme.PALETTE['text']]
        assert all(label.palette().windowText().color().name() == theme.PALETTE['text'] for label in labels)
    finally:
        latestyle.finish()
        theme.plain()
