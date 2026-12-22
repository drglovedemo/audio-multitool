"""The Download list's painted progress bars and its calmer progress reports (v.8.6.1, speed round)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from core import theme, widgets
from tools.downloader import logic, progress, texts


@pytest.fixture
def tab(qtbot, isolated_settings):
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    from tools.downloader.ui import DownloaderTab
    page = DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    page.resize(1100, 700)
    page.batch_urls.append('https://example.com/playlist')
    page.batch_kinds.append('download')
    page.url_rows[0] = page._add_row('https://example.com/playlist', texts.STATUS_WAITING, bold=True)
    return page


def song(key, status, value, **more):
    return logic.Item(id=key, title=f'Song {key}', status=status, progress=value, n_entries=4, **more)


def bar(page, row):
    return page.table.item(row, 2).data(progress.BAR_ROLE)


def test_rows_have_no_widgets_and_the_playlist_row_averages(tab):
    tab._on_report(0, 'a', song('a', texts.STATUS_DONE, 100.0))
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 40.0))
    tab._on_report(0, 'c', song('c', 'Extracting audio', None))
    rows = [tab.rows[(0, key)] for key in 'abc']
    assert all(tab.table.cellWidget(row, 2) is None for row in range(tab.table.rowCount()))
    assert [bar(tab, row) for row in rows] == [100, 40, progress.BUSY]
    assert bar(tab, tab.url_rows[0]) == (100 + 40 + 0) // 4          # 4 songs in the playlist, a busy one counts 0
    assert tab.table.item(rows[1], 2).data(Qt.ItemDataRole.AccessibleTextRole) == '40%'
    assert tab.table.item(rows[1], 2).text() == ''                     # Details and copying leave the bar out


def test_progress_reports_wait_but_results_show_at_once(tab, qtbot):
    shown = []
    real = tab._on_item
    tab._on_item = lambda *args: (shown.append(args[2].progress), real(*args))
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 1.0))       # a new song: its row comes at once
    for value in range(2, 60):
        tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, float(value)))
    row = tab.rows[(0, 'b')]
    assert shown == [1.0] and bar(tab, row) == 1                           # the rest waits...
    qtbot.waitUntil(lambda: bar(tab, row) == 59, timeout=2000)              # ...and only the newest shows
    assert shown == [1.0, 59.0]
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 80.0))
    tab._on_report(0, 'b', song('b', texts.STATUS_DONE, 100.0, file=__file__))   # done: at once, never overtaken
    assert bar(tab, row) == 100 and tab.table.item(row, 1).text() == texts.STATUS_DONE
    qtbot.wait(250)
    assert bar(tab, row) == 100 and shown[-1] == 100.0


def test_a_links_end_shows_its_waiting_progress_first(tab):
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 5.0))
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 70.0))
    tab._on_url_done(0, logic.Result('https://example.com/playlist'))
    assert bar(tab, tab.rows[(0, 'b')]) == 70 and not tab._waiting
    assert bar(tab, tab.url_rows[0]) == 100


def test_cancel_stops_busy_bars_as_qt_did(tab):
    tab._on_report(0, 'a', song('a', 'Extracting audio', None))           # busy from the start: stops at 0%
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 60.0))
    tab._on_report(0, 'b', song('b', 'Extracting audio', None))           # busy after a number: stops empty
    tab._mark_cancelled()
    assert bar(tab, tab.rows[(0, 'a')]) == 0
    assert bar(tab, tab.rows[(0, 'b')]) == progress.BLANK
    assert progress.bar_text(progress.BLANK) == ''


def test_clear_list_drops_waiting_reports(tab, qtbot):
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 5.0))
    tab._on_report(0, 'b', song('b', texts.STATUS_DOWNLOADING, 9.0))
    tab.clear_list()
    qtbot.wait(250)
    assert tab.table.rowCount() == 0 and not tab._waiting and not tab.song_progress


@pytest.fixture
def window(qtbot, isolated_settings):
    """The whole window on the Download page, then back to the plain state the other tests run in."""
    from app.window import MainWindow
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    win.show_tool('downloader')
    yield win
    theme.apply('light')
    theme.plain()               # also Qt's own font again (v.8.6.1: apply sets the app's font)


def _difference(a, b) -> int:
    """The largest difference of one colour channel between two pictures of the same size."""
    assert a.size() == b.size()
    worst = 0
    for y in range(a.height()):
        for x in range(a.width()):
            p, q = a.pixelColor(x, y), b.pixelColor(x, y)
            worst = max(worst, abs(p.red() - q.red()), abs(p.green() - q.green()), abs(p.blue() - q.blue()))
    return worst


def test_painted_bars_look_like_the_old_widgets_light_and_dark(window, qtbot):
    """Each painted bar beside the same bar as the old widget (rows of the same shade), in both looks."""
    page = window.tool_widgets['downloader']
    table = page.table
    page.batch_urls.append('https://example.com/playlist')
    page.batch_kinds.append('download')
    values = [0, 37, 64, 100]
    for value in values:                  # rows 0, 2, 4, 6 painted; 1, 3, 5, 7 the old widget on an empty cell
        for old in (False, True):
            row = page._add_row(f'{value} {old}', texts.STATUS_DOWNLOADING)
            if old:
                table.item(row, 2).setData(progress.BAR_ROLE, None)
                bar = widgets.CellProgress()
                bar.setValue(value)
                table.setCellWidget(row, 2, bar)
            else:
                progress.set_value(table.item(row, 2), value)
    for mode in ('light', 'dark'):
        theme.apply(mode)
        qtbot.wait(50)
        picture = table.viewport().grab().toImage()

        def cell(row):
            return picture.copy(table.visualRect(table.model().index(row, 2)))
        for number in range(len(values)):
            # the same picture; only the chunks' anti-aliased corners may round a few shades differently
            assert _difference(cell(2 * number), cell(2 * number + 1)) <= 6, (mode, values[number])


def test_busy_bars_slide_only_while_shown(window, qtbot):
    page = window.tool_widgets['downloader']
    table = page.table
    delegate = page.progress_delegate
    row = page._add_row('busy', texts.STATUS_WORKING)
    rect = table.visualRect(table.model().index(row, 2))
    progress.set_value(table.item(row, 2), None)
    qtbot.waitUntil(delegate.busy_running, timeout=2000)
    first = table.viewport().grab(rect).toImage()
    qtbot.waitUntil(lambda: table.viewport().grab(rect).toImage() != first, timeout=3000)     # it slides
    progress.set_value(table.item(row, 2), 50)
    qtbot.waitUntil(lambda: not delegate.busy_running(), timeout=2000)          # nothing busy: the timer stops
    progress.set_value(table.item(row, 2), None)
    window.show_tool('library')                                                  # off screen: it stops too
    qtbot.waitUntil(lambda: not delegate.busy_running(), timeout=2000)


def test_a_failed_link_has_no_full_bar(tab):
    """VIS-3: red "Failed" stood beside a full green 100 %."""
    failed = logic.Item(id='x', title='x', status=texts.STATUS_FAILED, error='Private video', progress=None)
    tab._on_item(0, 'x', song('x', texts.STATUS_DOWNLOADING, 40.0))
    tab._on_item(0, 'x', failed)
    assert bar(tab, tab.rows[(0, 'x')]) == 40
    tab._on_url_done(0, logic.Result('https://example.com/playlist', errors=['Private video']))
    assert bar(tab, tab.url_rows[0]) < 100
    tab._on_item(0, 'y', logic.Item(id='y', title='y', status=texts.STATUS_DOWNLOADING, progress=None))     # busy, then failed
    tab._on_item(0, 'y', failed)
    assert bar(tab, tab.rows[(0, 'y')]) == 0
