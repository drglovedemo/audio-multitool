"""Songs stand under their link in the playlist's order; a link with one song is one row (DOWNLOAD-9, VIS-15)."""
import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QAbstractItemView

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui
from tools.downloader.tests.test_again import fake_ytdlp

SET, SONG, LAST = 'https://site/set', 'https://site/song', 'https://site/last'


@pytest.fixture
def tab(qtbot, isolated_settings, tmp_path):
    page = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    for index, url in enumerate((SET, SONG, LAST)):
        page.batch_urls.append(url)
        page.batch_kinds.append('download')
        page.url_rows[index] = page._add_row(url, texts.STATUS_WAITING, bold=True)
    page.folder, page.played = tmp_path, []
    page.ctx.bus.play.connect(lambda paths, now: page.played.append([Path(p).name for p in paths]))
    return page


def song(tab, number, name=None, **more):
    name = name or f'Song {number}'
    file = tab.folder / f'{name}.m4a'
    file.write_bytes(b'x')
    return logic.Item(id=f'id-{name}', title=name, status=texts.STATUS_DONE, progress=100.0, file=str(file),
                      playlist_index=number, n_entries=4 if number else None, **more)


def titles(tab):
    return [tab.table.item(row, 0).text().strip(' ↳') for row in range(tab.table.rowCount())]


@pytest.mark.gui
def test_songs_stand_under_their_link_in_the_playlists_order(tab):
    for number in (2, 4, 1):                                                # parts of a playlist end in any order
        tab._on_item(0, f's{number}', song(tab, number))
    tab._on_item(2, 'x', song(tab, 1, 'Other 1'))
    tab._on_item(0, 's3', song(tab, 3))
    assert titles(tab) == [SET, '1/4  Song 1', '2/4  Song 2', '3/4  Song 3', '4/4  Song 4', SONG, LAST, '1/4  Other 1']
    assert [tab.url_rows[i] for i in range(3)] == [0, 5, 6] and tab.rows[(0, 's3')] == 3 and tab.rows[(2, 'x')] == 7
    tab._on_item(0, 's4', song(tab, 4, error='Boom'))                       # a later change finds its row
    assert tab.table.item(4, 1).text() == 'Boom' and tab.table.item(7, 1).text() == texts.STATUS_DONE
    tab.play_row(0)
    assert tab.played == [['Song 1.m4a', 'Song 2.m4a', 'Song 3.m4a', 'Song 4.m4a']]
    tab.play_row(3)
    assert tab.played[-1] == ['Song 3.m4a']


@pytest.mark.gui
def test_a_link_with_one_song_is_one_row(tab):
    item = song(tab, None, 'Kerala')
    tab._on_item(1, 'k', item)
    tab._on_url_done(1, logic.Result(SONG, items=[item], files=[Path(item.file)]))
    assert titles(tab) == [SET, 'Kerala', LAST] and SONG in tab.table.item(1, 0).toolTip()
    assert tab.table.item(1, 1).text() == texts.STATUS_DONE and tab.table.item(1, 5).text() == 'Kerala.m4a'
    tab.play_row(1)
    assert tab.played == [['Kerala.m4a']] and [p.name for p in tab._row_files(1)] == ['Kerala.m4a']
    dialog = tab.show_row_details(1)
    assert dialog.text().startswith('Kerala') and SONG in dialog.text()
    dialog.close()


@pytest.mark.gui
def test_a_link_that_turns_out_to_have_more_songs_gets_its_own_row_back(tab):
    tab._on_item(1, 'a', song(tab, None, 'First'))
    tab._on_item(1, 'b', song(tab, None, 'Second'))
    assert titles(tab) == [SET, SONG, 'First', 'Second', LAST] and tab.table.item(1, 5).text() == ''
    assert tab.table.item(2, 1).text() == texts.STATUS_DONE and tab.table.item(2, 5).text() == 'First.m4a'
    tab.play_row(1)
    assert tab.played == [['First.m4a', 'Second.m4a']]


@pytest.mark.gui
def test_a_failed_link_keeps_its_address(tab):
    item = logic.Item(id='dQw4', title='dQw4', status=texts.STATUS_FAILED, error='Private video')
    tab._on_item(1, 'x', item)
    tab._on_url_done(1, logic.Result(SONG, items=[item], errors=['Private video']))
    assert titles(tab)[1] == SONG and tab.table.item(1, 1).text() == 'Failed: Private video'


@pytest.mark.gui
def test_songs_arriving_above_do_not_move_what_is_on_screen(qtbot, tab):
    tab.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerItem)
    for number in range(60):
        tab._on_item(2, number, song(tab, number + 1, f'Low {number}'))
    tab.resize(1000, 500)
    tab.show()
    qtbot.waitExposed(tab)
    tab.table.verticalScrollBar().setValue(20)
    before = tab.table.item(tab.table.rowAt(0), 0).text()
    tab._on_item(0, 'new', song(tab, 1))
    assert tab.table.item(tab.table.rowAt(0), 0).text() == before


def test_the_parts_of_a_playlist_are_put_in_its_order(guard, monkeypatch, fixture_dir, isolated_settings):
    isolated_settings.set('parallel_downloads', 3)
    names = [f'N{n}' for n in range(1, 8)]
    real = fake_ytdlp(fixture_dir, names)

    def with_numbers(args, on_stdout=None, **kw):
        def numbered(line):
            if line.startswith('MT_ITEM '):
                data = json.loads(line[8:])
                line = 'MT_ITEM ' + json.dumps({**data, 'playlist_index': names.index(data['id']) + 1, 'playlist_count': 7})
            on_stdout(line)
        return real(args, on_stdout=numbered, **kw)
    monkeypatch.setattr(logic.proc, 'stream', with_numbers)
    result = logic.download(logic.Request('https://www.youtube.com/playlist?list=PL1'), guard)
    assert [p.stem for p in result.files] == [f'Artist - {name}' for name in names]
    assert [item.title for item in result.items] == names


def test_a_skipped_or_failed_song_knows_its_place_in_the_playlist():
    result = logic.Result('u')
    parser = logic.OutputParser(result)
    parser.stdout('[download] Downloading item 3 of 9')
    parser.stdout('[download] abc: Old song has already been recorded in the archive')
    parser.stdout('[download] Downloading item 4 of 9')
    parser.stderr('ERROR: [youtube] xyz: Private video')
    assert [(i.playlist_index, i.n_entries) for i in result.items] == [(3, 9), (4, 9)]
    part = logic.OutputParser(logic.Result('u'), items='2::3')                  # songs 2, 5, 8…
    part.stdout('[download] Downloading item 3 of 3')
    part.stdout('[download] abc: Old song has already been recorded in the archive')
    assert [(i.playlist_index, i.n_entries) for i in part.result.items] == [(8, None)]
