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


def where(window, one: QImage, other: QImage) -> str:
    """What differs: the place and the part that is there."""
    if one.size() != other.size():
        return f'{one.size()} {other.size()}'
    spots = [(x, y) for y in range(one.height()) for x in range(one.width()) if one.pixel(x, y) != other.pixel(x, y)]
    if not spots:
        return 'nothing'
    left, top, right, bottom = min(x for x, _ in spots), min(y for _, y in spots), max(x for x, _ in spots), max(y for _, y in spots)
    part = window.childAt(*spots[0])
    return f'{len(spots)} dots in {left},{top} to {right},{bottom}, first at {type(part).__name__} {part.objectName() if part else ""}'


def test_a_page_that_waited_looks_as_if_it_had_not(window, monkeypatch):
    pages = range(window.tabs.count())
    for before, skin, mode in (('silver', 'tracker', 'dark'), ('pocket', 'mono', 'light')):
        seen = []
        for wait in (False, False, True):       # (the very first switch into a skin may leave a dot elsewhere than a later one, also without waiting)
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
            assert seen[1][page] == seen[2][page], (skin, page, where(window, seen[1][page], seen[2][page]), 'twice without waiting:', where(window, seen[0][page], seen[1][page]))


def test_every_part_wears_the_new_look_before_one_is_told(qtbot, isolated_settings):
    """A list measures its columns by its header's letters as soon as it is told (the Mac's columns came out otherwise)."""
    theme.apply('dark', skin='mono')
    page, seen = QWidget(), []
    qtbot.addWidget(page)
    part = QWidget(page)

    class First(QLabel):
        def changeEvent(self, event):       # noqa: N802
            if event.type() == event.Type.StyleChange and labels:
                seen.append({label.palette().windowText().color().name() for label in labels})
    labels = []
    First('first', part)
    labels += [QLabel(str(n), part) for n in range(latestyle.LEAST)]
    page.show()
    part.hide()
    try:
        theme.apply('light', skin='mono')
        seen.clear()
        latestyle.finish()
        assert seen and seen[0] == {theme.PALETTE['text']}
    finally:
        latestyle.finish()
        theme.plain()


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
