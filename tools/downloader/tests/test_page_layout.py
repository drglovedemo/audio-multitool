"""The Download page's layout (redesign step 5): Paste inside the link box, one row with Download and its ▾ menu,
More options folding out (remembered), the SoundCloud artwork window, one Open folder menu."""
import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QPushButton

from core import safety, theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui

pytestmark = pytest.mark.gui


def make_tab(qtbot, settings):
    widget = ui.DownloaderTab(Context(settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(900, 600)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


@pytest.fixture
def tab(qtbot, isolated_settings, in_language):          # every test runs in English and in Spanish
    return make_tab(qtbot, isolated_settings)


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def test_paste_sits_inside_the_link_boxs_top_right_corner_and_pastes(tab):
    box, paste = place(tab.urls, tab), place(tab.paste_button, tab)
    assert tab.paste_button.parent() is tab.urls and box.contains(paste)
    assert box.right() - paste.right() < 16 and paste.top() - box.top() < 16
    assert tab.urls.viewport().geometry().right() < tab.paste_button.geometry().left()   # links wrap before it
    QGuiApplication.clipboard().setText('look at https://soundcloud.com/a/b')
    tab.paste_button.click()
    assert tab.urls.toPlainText() == 'https://soundcloud.com/a/b'


def test_paste_fits_its_words_after_a_change_of_skin_as_after_a_fresh_start(qtbot, isolated_settings, qapp):
    """v.8.13.4: Paste is placed by hand; it kept the size of the skin before."""
    def places(tab):
        qapp.processEvents()
        return tab.paste_button.geometry(), tab.urls.viewport().geometry()
    try:
        theme.apply('light', skin='silver')
        switched = make_tab(qtbot, isolated_settings)
        narrow = switched.paste_button.width()
        theme.apply('light', skin='tracker')
        fresh = make_tab(qtbot, isolated_settings)
        assert switched.paste_button.size() == switched.paste_button.sizeHint() and switched.paste_button.width() != narrow
        assert places(switched) == places(fresh)
    finally:
        theme.apply('light', skin='silver')
        theme.plain()


def test_one_row_holds_the_choices_more_options_and_download(qtbot, tab):
    tab.resize(1400, 600)                # wide enough for the test machine's big off-screen font
    qtbot.wait(30)
    middle = [place(w, tab).center().y() for w in (tab.mode_switch, tab.rule, tab.more_button, tab.start_button,
                                                    tab.download_arrow)]
    assert max(middle) - min(middle) <= 2
    assert place(tab.start_button, tab).right() < place(tab.download_arrow, tab).left() + 2     # the ▾ on its right
    assert place(tab.download_arrow, tab).right() > tab.width() - 40                            # against the right edge
    assert tab.start_button.property('role') == 'primary' and tab.download_arrow.property('role') == 'primary'
    assert not hasattr(tab, 'album_button') and not hasattr(tab, 'albums_button')     # no second Download button


def test_the_download_arrow_menu_holds_download_as_album(tab):
    menu = tab.download_arrow.menu
    assert [a.text() for a in menu.actions()] == [texts.ALBUM_ACTION]
    assert menu.actions()[0].toolTip() == texts.ALBUM_ACTION_TIP
    tab.download_arrow.click()
    assert menu.isVisible()
    shown = QRect(menu.mapToGlobal(QPoint()), menu.size())
    arrow = QRect(tab.download_arrow.mapToGlobal(QPoint()), tab.download_arrow.size())
    screen = tab.screen().availableGeometry()                     # (a menu never leaves the screen)
    assert shown.top() >= arrow.bottom() and abs(shown.right() - min(arrow.right(), screen.right())) <= 2
    menu.close()
    tab.album_action.trigger()                                    # it is Download as album (no links yet: it says so)
    assert tab.summary.text() == texts.PASTE_ALBUM_FIRST


def test_more_options_folds_out_and_is_remembered(qtbot, tab, isolated_settings):
    assert not tab.more_panel.isVisible() and not tab.more_button.is_open()      # closed on the first start
    assert not tab.playlist.isVisible() and not tab.update_button.isVisible()
    tab.more_button.click()
    qtbot.waitUntil(lambda: tab.more_panel.isVisible() and tab.more_panel.height() > 30, timeout=2000)
    for widget in (tab.playlist, tab.artwork_button, tab.update_button):
        assert widget.isVisible() and place(tab.more_panel, tab).contains(place(widget, tab))
    assert tab.more_button.is_open() and logic.options()['more_open'] is True
    again = make_tab(qtbot, isolated_settings)                     # the next start opens it again
    assert again.more_panel.isVisible() and again.more_button.is_open()
    tab.more_button.click()
    qtbot.waitUntil(lambda: not tab.more_panel.isVisible(), timeout=2000)
    assert logic.options()['more_open'] is False


def test_get_soundcloud_artwork_opens_a_small_window(qtbot, tab, monkeypatch):
    assert tab._artwork is None                                    # made only when first needed
    tab.set_more_open(True)
    tab.artwork_button.click()
    dialog = tab._artwork
    qtbot.waitUntil(dialog.isVisible, timeout=2000)
    assert dialog.windowTitle() == texts.ARTWORK_WINDOW and tab.art_urls is dialog.urls
    dialog.urls.setText('https://youtu.be/x')                     # not SoundCloud: the window says why and stays
    dialog.get_button.click()
    assert dialog.isVisible() and 'SoundCloud' in dialog.note.text() and not dialog.note.isHidden()
    seen = []

    def fake_artwork(url, guard, on_update, log, cancel):
        seen.append(url)
        return logic.Result(url, kind='artwork')
    monkeypatch.setattr(logic, 'artwork', fake_artwork)
    dialog.urls.setText('https://soundcloud.com/a/b')
    dialog.get_button.click()                                     # starts, and the window closes
    assert not dialog.isVisible()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled() and bool(seen), timeout=10000)
    assert seen == ['https://soundcloud.com/a/b'] and dialog.get_button.isEnabled()
    opened = []
    monkeypatch.setattr(ui, 'open_folder', lambda path, parent=None: opened.append(path))
    tab.show_artwork()
    next(b for b in dialog.findChildren(QPushButton) if b.text() == texts.ARTWORK_OPEN_FOLDER).click()
    assert opened == [current_guard().root / safety.ARTWORK]
    dialog.close()


def test_one_open_folder_menu_under_the_list_and_clear_list_on_the_right(tab, monkeypatch):
    menu = tab.folder_button.menu
    assert tab.folder_button.text() == texts.OPEN_FOLDER
    assert [a.text() for a in menu.actions()] == [texts.OUTPUT_FOLDER, texts.ALBUMS_FOLDER]
    assert sum(1 for b in tab.findChildren(QPushButton) if b.text().startswith(texts.OPEN_FOLDER.split()[0])) == 1
    tab.folder_button.click()
    assert menu.isVisible()
    assert menu.mapToGlobal(QPoint()).y() + menu.height() <= tab.folder_button.mapToGlobal(QPoint()).y()  # opens up
    menu.close()
    opened = []
    monkeypatch.setattr(ui, 'open_folder', lambda path, parent=None: opened.append(path))
    menu.actions()[0].trigger()
    assert opened == [current_guard().root / safety.DOWNLOADS]
    table, folder, clear = (place(w, tab) for w in (tab.table, tab.folder_button, tab.clear_button))
    assert folder.top() > table.bottom() and clear.top() > table.bottom()
    assert clear.right() > tab.width() - 40 and folder.left() < 40
    assert tab.retry_button.isHidden() and tab.force_button.isHidden()       # only when something to retry or skip


def test_while_downloading_download_its_menu_and_clear_are_greyed_and_cancel_shows(tab):
    tab._set_busy(True)
    assert not tab.start_button.isEnabled() and not tab.download_arrow.isEnabled()
    assert not tab.album_action.isEnabled() and not tab.clear_button.isEnabled()
    assert tab.cancel_button.isVisible()
    tab._set_busy(False)
    assert tab.start_button.isEnabled() and tab.download_arrow.isEnabled() and tab.album_action.isEnabled()
    assert tab.cancel_button.isHidden()


def test_a_new_download_row_fades_in_with_its_progress_bar(qtbot, tab, monkeypatch):
    """v.8.2.0: a new row fades in (core.widgets.RowFadeIn); its progress bar, a widget of its own, fades with it."""
    from PySide6.QtCore import QObject
    from core import motion, widgets
    monkeypatch.setenv(motion.ENV, 'on')
    monkeypatch.setattr(widgets, 'ROW_FADE_QUIET', 0.0)
    [fade] = tab.table.findChildren(QObject, 'RowFadeIn')
    row = tab._add_row('https://example.com/song', texts.STATUS_WAITING, bold=True)
    assert motion.running(fade, 'rows') is not None and fade.opacity(row) == 0.0
    assert tab.table.viewport().children()[-1] is fade._veil      # above the row's progress bar
    motion.running(fade, 'rows').setCurrentTime(widgets.ROW_FADE_MS)
    assert fade.opacity(row) == 1.0 and fade._veil is None
