"""What a finished Download run says, and the Details of a failed row (UX-09 of the V3.85 UI audit).

yt-dlp is never run: ``logic.download`` (or the program's output) is replaced by a fake.
"""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMenu

from core import details
from core import texts as core_texts
from core.bus import Bus
from core.errors import MultitoolError
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui
from tools.downloader.album_ui import AlbumDialog


def locked() -> str:
    """The plain message for a locked browser sign-in database, in the language in use."""
    return texts.COOKIE_ERRORS['locked'].format(setting=texts.BROWSER_SETTING)

THIS_FILE = Path(__file__)          # a file that exists, standing in for a downloaded song


def test_run_summary_never_makes_failures_look_like_success():
    assert logic.run_summary(8, 3, 2) == '8 downloaded, 2 failed, 3 skipped (downloaded before).'
    assert logic.run_summary(0, 0, 2) == 'Nothing downloaded: 2 failed.'
    assert logic.run_summary(0, 4, 0) == 'Nothing downloaded: 4 skipped (downloaded before).'
    assert logic.run_summary(1, 0, 0) == '1 downloaded.'
    assert logic.run_summary(2, 1, 0, artwork=True) == '2 artwork images saved, 1 skipped (duplicate).'
    assert logic.run_summary(1, 0, 0, unfinished=2) == '1 downloaded, 2 links not finished (cancelled).'
    assert logic.run_summary(0, 0, 0) == 'Nothing was saved.'


def test_sign_in_problems_are_recognised_by_the_setting_they_name(in_language):
    messages = [logic.cookie_error(f'{first} {second}') for first, second, _key in logic.COOKIE_ERRORS]
    assert len(messages) == 6 and all(logic.is_sign_in_problem(message) for message in messages)
    assert not logic.is_sign_in_problem(texts.ERRORS['drm'])      # private, age… name the setting too (v.8.10.0)


@pytest.fixture
def tab(qtbot, isolated_settings):
    ctx = Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard)
    widget = ui.DownloaderTab(ctx)
    qtbot.addWidget(widget)
    yield widget
    for dialog in [w for w in QApplication.topLevelWidgets() if isinstance(w, details.DetailsDialog)]:
        dialog.close()


def run(qtbot, tab, urls):
    tab.urls.setPlainText('\n'.join(urls))
    tab.start()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)


@pytest.mark.gui
def test_a_mixed_run_counts_downloads_failures_and_skips(qtbot, tab, monkeypatch):
    outcomes = {
        'https://site/a': logic.Result('https://site/a', files=[THIS_FILE, THIS_FILE]),
        'https://site/b': logic.Result('https://site/b', errors=['Private video', locked()]),
        'https://site/c': logic.Result('https://site/c', skipped=3),
    }
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: outcomes[request.url])
    run(qtbot, tab, list(outcomes))
    assert tab.summary.text() == ('2 downloaded, 2 failed, 3 skipped (downloaded before). '
                                  'Right-click a row → Details… to see why.')
    assert tab.summary.property('role') == 'dim'          # something was saved: not shown as an error


@pytest.mark.gui
def test_a_run_where_everything_failed_is_shown_as_a_problem(qtbot, tab, monkeypatch):
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: logic.Result(request.url, errors=['Private video']))
    run(qtbot, tab, ['https://site/a'])
    assert tab.summary.text().startswith('Nothing downloaded: 1 failed.')
    assert tab.summary.property('role') == 'error'
    tab._say('Some ordinary note.')                       # the next ordinary message is not red any more
    assert tab.summary.property('role') == 'dim'


@pytest.mark.gui
def test_a_long_sign_in_error_is_readable_in_details_and_sign_in_data_stays_hidden(qtbot, tab, monkeypatch):
    """The real yt-dlp output parser, with a fake program printing a cookie and Chrome's locked-database error."""
    def fake_stream(args, on_stdout=None, on_stderr=None, cancel=None):
        on_stderr('[debug] Cookie: SID=secret-sign-in-value')
        on_stderr('ERROR: Could not copy Chrome cookie database. See https://github.com/yt-dlp/yt-dlp/issues/7271')
        return 1

    monkeypatch.setattr(logic.proc, 'stream', fake_stream)
    run(qtbot, tab, ['https://site/song'])
    dialog = tab.show_row_details(tab.url_rows[0])
    text = dialog.text()
    assert locked() in text                    # the whole message, no hovering or wider column needed
    assert 'https://site/song' in text
    assert dialog.action_button.text() == 'Open Settings'
    shown = []
    tab.ctx.bus.show_tool.connect(shown.append)
    dialog.action_button.click()
    assert shown == ['settings']
    summary, log = details.job_text(tab.job)              # the job's Details (Activity) keep the cookie hidden
    assert 'secret-sign-in-value' not in log + summary + text and '[hidden]' in log


@pytest.mark.gui
def test_details_key_opens_the_current_row(qtbot, tab, monkeypatch):
    from PySide6.QtCore import Qt
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: logic.Result(request.url, errors=['Private video']))
    run(qtbot, tab, ['https://site/a'])
    tab.show()
    tab.activateWindow()
    qtbot.waitExposed(tab)
    qtbot.waitUntil(tab.isActiveWindow)              # shortcuts only reach the active window
    tab.table.setCurrentCell(0, 0)
    tab.table.setFocus()
    qtbot.keyClick(tab.table, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyRelease(tab, Qt.Key.Key_Control)
    [dialog] = [w for w in QApplication.topLevelWidgets() if isinstance(w, details.DetailsDialog) and w.isVisible()]
    assert 'Private video' in dialog.text()


@pytest.mark.gui
def test_album_links_that_cannot_be_read_are_explained_inside_the_album_window(qtbot, tab):
    def failing(urls, **kw):
        kw['log']('yt-dlp said: HTTP Error 403')
        raise MultitoolError(f'The links could not be read. {locked()}')

    dialog = AlbumDialog(tab, tab.ctx, ['https://site/set'], lister=failing)
    qtbot.addWidget(dialog)
    qtbot.waitUntil(lambda: dialog.details_button.isVisibleTo(dialog), timeout=10000)
    assert dialog.status.text() == 'The links could not be read.' and 'Activity' not in dialog.status.text()
    assert locked() in dialog.problems.text()
    shown = dialog.show_problem_details()
    assert shown.parent() is dialog                       # on top of the album window, not behind it
    assert 'HTTP Error 403' in shown.text() and shown.action_button.text() == 'Open Settings'
    shown.close()


@pytest.mark.gui
def test_every_album_listing_problem_is_in_the_details(qtbot, tab):
    def partly(urls, **kw):
        return [logic.Listing(urls[0], 'Set', [logic.AlbumTrack('https://site/one', 'one')],
                              errors=[f'Track {n}: Private video' for n in range(9)])]

    dialog = AlbumDialog(tab, tab.ctx, ['https://site/set'], lister=partly)
    qtbot.addWidget(dialog)
    qtbot.waitUntil(lambda: dialog.tracks.count() == 1, timeout=10000)
    assert '9 problems' in dialog.problems.text() and '3 more (see Details)' in dialog.problems.text()
    shown = dialog.show_problem_details()
    assert all(f'Track {n}: Private video' in shown.text() for n in range(9)) and shown.action_button is None
    shown.close()


# ---------- UX-02 / UX-20: Send to Library follows the list; Clear waits for the downloads ----------

@pytest.mark.gui
def test_send_uses_only_rows_in_the_list_and_clear_resets_it(qtbot, tab, monkeypatch, tmp_path):
    made = {}

    def fake(request, guard, on_update, **kw):
        path = made.setdefault(request.url, tmp_path / f'{request.url[-1]}.m4a')
        path.write_bytes(b'song')
        item = logic.Item(id=request.url, title=request.url[-1], status='Done', progress=100.0, file=str(path))
        on_update(item)
        return logic.Result(request.url, items=[item], files=[path])

    monkeypatch.setattr(logic, 'download', fake)
    sent = []
    tab.ctx.bus.files.connect(lambda target, paths: sent.append(paths))
    run(qtbot, tab, ['https://site/a'])
    tab.clear_list()
    assert not tab.send_button.isEnabled() and tab.result_paths() == ([], False)
    run(qtbot, tab, ['https://site/b', 'https://site/c'])
    assert tab.send_button.text() == 'Send all to Library (2)'
    tab.send_to_library()
    assert sorted(sent[-1]) == [str(tmp_path / 'b.m4a'), str(tmp_path / 'c.m4a')]   # batch A never comes back
    song_row = next(r for r in tab.rows.values()      # links run in parallel: find c's song row by its file
                    if tab.table.item(r, 5).data(Qt.ItemDataRole.UserRole) == str(tmp_path / 'c.m4a'))
    tab.table.selectRow(song_row)
    assert tab.send_button.text() == 'Send selected to Library (1)'
    tab.send_to_library()
    assert sent[-1] == [str(tmp_path / 'c.m4a')]


@pytest.mark.gui
def test_the_right_click_menu_sends_the_files_of_the_selected_rows(qtbot, tab, monkeypatch, tmp_path):
    """"Send to" (core/sendto.py, PRODUCT-4): on a link's row and on a song's; a row without a file offers nothing."""
    def fake(request, guard, on_update, **kw):
        if request.url.endswith('bad'):
            return logic.Result(request.url, errors=['Private video'])
        path = tmp_path / f'{request.url[-1]}.m4a'
        path.write_bytes(b'song')
        on_update(logic.Item(id=request.url, title=request.url[-1], status='Done', progress=100.0, file=str(path)))
        return logic.Result(request.url, files=[path])

    shown, sent = [], []

    class Menu(QMenu):
        def exec(self, *_):
            shown.append(next((a.menu() for a in self.actions() if a.text() == core_texts.SEND_TO), None))

    monkeypatch.setattr(logic, 'download', fake)
    monkeypatch.setattr(ui, 'QMenu', Menu)
    run(qtbot, tab, ['https://site/a', 'https://site/b', 'https://site/bad'])
    tab.ctx.bus.files.connect(lambda target, paths: sent.append((target, paths)))
    song = next(r for r in tab.rows.values()
                if tab.table.item(r, 5).data(Qt.ItemDataRole.UserRole) == str(tmp_path / 'b.m4a'))
    for row in (song, tab.url_rows[0], tab.url_rows[2]):
        tab.table.selectRow(row)
        tab._context_menu(tab.table.visualItemRect(tab.table.item(row, 0)).center())
    assert shown[2] is None                                             # the failed link
    assert [a.text() for a in shown[0].actions()] == ['BPM && Key', 'Convert', 'Library && Tags']
    tab.table.selectRow(song)
    shown[0].actions()[0].trigger()
    tab.table.selectRow(tab.url_rows[0])
    shown[1].actions()[1].trigger()
    assert sent == [('analyzer', [str(tmp_path / 'b.m4a')]), ('converter', [str(tmp_path / 'a.m4a')])]
    assert tab.summary.text() == 'Sent 1 file to Convert.'


@pytest.mark.gui
def test_clear_list_is_greyed_out_while_downloading_and_a_busy_library_is_reported(qtbot, tab, monkeypatch, tmp_path):
    import threading
    release = threading.Event()

    def slow(request, guard, on_update, **kw):
        release.wait(5)
        path = tmp_path / 'song.m4a'
        path.write_bytes(b'song')
        return logic.Result(request.url, files=[path])

    monkeypatch.setattr(logic, 'download', slow)
    tab.urls.setPlainText('https://site/a')
    tab.start()
    assert not tab.clear_button.isEnabled()
    release.set()
    qtbot.waitUntil(lambda: tab.start_button.isEnabled(), timeout=10000)
    assert tab.clear_button.isEnabled()
    tab.ctx.bus.receiver = lambda target, paths: 'Library & Tags is busy. No files were added; try again when it finishes.'
    tab.send_to_library()
    assert tab.summary.text().startswith('Library & Tags is busy') and tab.summary.property('role') == 'error'


def test_the_summary_statuses_and_errors_follow_the_language(in_language):
    """English and Spanish: the same facts, in the language in use (the row statuses are the words the code compares)."""
    summary = logic.run_summary(8, 3, 2)
    assert summary == ('8 downloaded, 2 failed, 3 skipped (downloaded before).' if in_language == 'en'
                       else '8 descargadas, 2 fallidas, 3 omitidas (ya descargadas antes).')
    assert logic.Item().status == texts.STATUS_WAITING
    assert logic.friendly_error('ERROR: [youtube] x: Private video') == texts.ERRORS['private'].format(
        setting=texts.BROWSER_SETTING)
    assert texts.STATUS_SKIPPED_HISTORY.startswith(texts.STATUS_SKIPPED)
    assert texts.STATUS_DONE_SET_COVER.startswith(texts.STATUS_DONE) and texts.STATUS_SAME_COVER_AS.startswith(texts.STATUS_SAME_COVER)
    assert logic.run_summary(1, 0, 1) == texts.SUMMARY_DOWNLOADED.format(count=1) + ', ' + texts.SUMMARY_FAILED.format(count=1) + '.'
