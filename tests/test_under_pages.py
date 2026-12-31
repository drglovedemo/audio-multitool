"""Smaller pages under a page in the sidebar (app/underpages.py, v.8.42.0): "DJ sets" under BPM & Key."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import programs, settings
from core.settings import SIDE_MENU_OPEN

pytestmark = pytest.mark.gui


@pytest.fixture
def open_window(in_language, qtbot, monkeypatch):
    from app.window import MainWindow
    monkeypatch.setattr(programs, 'missing', lambda *names: [])

    def make(**more):
        window = MainWindow(**more)
        qtbot.addWidget(window)
        window.resize(1280, 800)
        window.show()
        qtbot.waitExposed(window)
        QApplication.processEvents()
        return window
    return make


def parts(window):
    under = window.under_pages
    [row] = under.rows
    return under, row.button, under.arrows[row.index], window.tabs.buttons[row.index], row.index


def test_the_arrow_folds_and_unfolds_and_it_is_remembered(open_window):
    _under, button, arrow, page, index = parts(open_window())
    assert not button.isVisible() and arrow.isVisible() and arrow.toolTip()
    shown = page.window().tabs.currentIndex()
    QTest.mouseClick(arrow, Qt.MouseButton.LeftButton)
    assert button.isVisible() and settings.current().get(SIDE_MENU_OPEN) == ['analyzer']
    assert page.window().tabs.currentIndex() == shown                       # only unfolded: no other page opens
    assert button.y() > page.y() and button.x() > page.x()                  # under it, and further in
    _, again, arrow, _, _ = parts(open_window())
    assert again.isVisible()
    QTest.mouseClick(arrow, Qt.MouseButton.LeftButton)
    assert not again.isVisible() and settings.current().get(SIDE_MENU_OPEN) == []


def test_the_rows_open_their_pages_and_heading_and_mark_follow(open_window):
    window = open_window()
    under, button, _arrow, page, index = parts(window)
    under.fold(index, True)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    tool = window.tool_widgets['analyzer']
    assert window.tabs.currentIndex() == index and tool.shown_under() == 'dj_sets'
    assert window.page_title.text() == under.rows[0].title and button.isChecked() and not page.isChecked()
    QTest.mouseClick(page, Qt.MouseButton.LeftButton)
    assert tool.shown_under() == '' and window.page_title.text() == window.tabs.titles[index]
    assert page.isChecked() and not button.isChecked()
    window.show_tool('converter')
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)                     # from any page, in one click
    assert tool.shown_under() == 'dj_sets' and button.isChecked()
    window.show_tool('converter')
    assert not button.isChecked() and window.page_title.text() == window.tabs.titles[window.tabs.currentIndex()]


def test_folded_away_the_page_itself_is_marked(open_window):
    window = open_window()
    under, button, arrow, page, index = parts(window)
    under.open(index, 'dj_sets')
    assert button.isVisible() and button.isChecked()                        # it unfolds by itself: one sees where one is
    QTest.mouseClick(arrow, Qt.MouseButton.LeftButton)
    assert not button.isVisible() and page.isChecked() and window.page_title.text() == under.rows[0].title


def test_with_only_the_icons_it_is_always_there(open_window):
    window = open_window()
    _under, button, arrow, _page, _index = parts(window)
    window.tabs.set_narrow(True)
    QApplication.processEvents()
    assert button.isVisible() and not arrow.isVisible() and button.text() == '' and button.accessibleName()
    window.tabs.set_narrow(False)
    QApplication.processEvents()
    assert not button.isVisible() and arrow.isVisible()


def test_a_page_not_built_yet_opens_at_its_smaller_page(open_window):
    window = open_window(lazy=True)
    under, button, _arrow, _page, index = parts(window)
    under.fold(index, True)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    assert window.tool_widgets['analyzer'].shown_under() == 'dj_sets' and button.isChecked()


def test_the_heading_is_the_sets_name_with_a_menu_behind_it(qtbot, open_window):
    window = open_window()
    under, _button, _arrow, _page, index = parts(window)
    arrow = window.heading_menu.arrow
    window.show_tool('analyzer')
    assert not arrow.isVisible()
    under.open(index, 'dj_sets')
    view = window.tool_widgets['analyzer'].set_view
    assert arrow.isVisible() and window.page_title.text() == under.rows[0].title
    view.rename('Friday & Co')
    QApplication.processEvents()
    title = window.page_title
    assert title.text() == 'Friday & Co' and title.sizeHint().width() <= arrow.x() < title.sizeHint().width() + 20
    assert title.rect().contains(arrow.geometry().center())
    window.show_tool('converter')
    assert not arrow.isVisible() and title.text() == window.tabs.titles[window.tabs.currentIndex()]
    under.open(index, 'dj_sets')
    assert title.text() == 'Friday & Co' and arrow.isVisible()
    window.ctx.tours.start('analyzer')
    for _ in range(6):
        window.ctx.tours.guide.next()
    assert title.text() == under.rows[0].title                              # the tour's own example has no name
    window.ctx.tours.guide.card.close_button.click()


def test_the_tour_leaves_the_sidebar_as_it_was(open_window):
    window = open_window()
    _under, button, _arrow, page, _index = parts(window)
    window.show_tool('analyzer')
    window.ctx.tours.start('analyzer')
    guide = window.ctx.tours.guide
    for _ in range(6):
        guide.next()
    assert button.isVisible() and button.isChecked()                        # the set is shown there …
    assert settings.current().get(SIDE_MENU_OPEN) == []
    guide.card.close_button.click()
    assert not button.isVisible() and page.isChecked()                      # … and only for the tour
