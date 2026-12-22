"""The Download list's columns: the title says which song it is, at every window size (VIS-2)."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QStyleOptionViewItem

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import columns, logic, texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(qtbot, isolated_settings, tmp_path):
    page = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    page.batch_urls.append('https://site/a')
    page.batch_kinds.append('download')
    page.url_rows[0] = page._add_row('https://site/a', texts.STATUS_WAITING, bold=True)
    page.show()
    return page


def test_the_title_gets_the_room_in_a_small_window(qtbot, tab):
    table = tab.table
    tab.resize(740, 560)                                    # the page in a 960x600 window
    qtbot.waitUntil(lambda: table.viewport().width() < 760, timeout=2000)
    assert table.isColumnHidden(columns.SPEED) and table.isColumnHidden(columns.FILE)
    assert table.columnWidth(columns.TITLE) >= 200
    assert sum(table.columnWidth(c) for c in range(7)) <= table.viewport().width()      # nothing to scroll sideways
    tab.resize(1300, 700)
    qtbot.waitUntil(lambda: table.viewport().width() > 1200, timeout=2000)
    assert not table.isColumnHidden(columns.SPEED) and not table.isColumnHidden(columns.FILE)
    assert table.columnWidth(columns.TITLE) > table.columnWidth(columns.FILE) > 200
    assert sum(table.columnWidth(c) for c in range(7)) <= table.viewport().width()


def test_the_play_buttons_words_fit(in_language, qtbot, tab, tmp_path):
    song = tmp_path / 'a.mp3'
    song.write_bytes(b'x')
    tab._on_item(0, 'a', logic.Item(id='a', title='A', status=texts.STATUS_DONE, progress=100, file=str(song)))
    play = tab.table.cellWidget(0, columns.PLAY)
    assert play.sizeHint().width() <= tab.table.columnWidth(columns.PLAY)


def test_a_link_shows_its_end_and_a_song_its_start(tab):
    def elide(row):
        option = QStyleOptionViewItem()
        tab.table.itemDelegateForColumn(0).initStyleOption(option, tab.table.model().index(row, 0))
        return option.textElideMode
    row = tab._add_row('A song', texts.STATUS_WAITING, indent=True)
    assert elide(0) == Qt.TextElideMode.ElideMiddle and elide(row) == Qt.TextElideMode.ElideRight


def test_the_speed_is_in_the_status_tooltip_too(tab):
    tab._on_item(0, 'a', logic.Item(id='a', title='A', status=texts.STATUS_DOWNLOADING, progress=5, speed='2 MiB/s'))
    assert '2 MiB/s' in tab.table.item(0, 1).toolTip()
