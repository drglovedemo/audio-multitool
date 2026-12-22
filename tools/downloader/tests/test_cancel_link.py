"""Cancel one link while the others go on (DOWNLOAD-19). yt-dlp is never run."""
import subprocess

import pytest
from PySide6.QtWidgets import QMenu

from core import proc
from core.proc import CancelToken
from tools.downloader import logic, texts, ui
from tools.downloader.run import LinkToken, Run
from tools.downloader.tests.test_adding import A, B, C, add, finish, tab     # noqa: F401 (a fixture)


def test_a_link_stops_alone_or_with_its_run(monkeypatch):
    killed = []
    monkeypatch.setattr(proc, 'kill_tree', killed.append)
    monkeypatch.setattr(proc, 'KILL_IS_SLOW', False)
    run, one, other = CancelToken(), LinkToken(), LinkToken()
    one.run = other.run = run
    first, second = object.__new__(subprocess.Popen), object.__new__(subprocess.Popen)
    first.returncode = second.returncode = 0
    one.attach(first)
    other.attach(second)
    one.cancel()
    assert one.cancelled and not other.cancelled and not run.cancelled and killed == [first]
    run.cancel()
    assert other.cancelled and second in killed
    with pytest.raises(proc.Cancelled):
        other.check()
    assert not LinkToken().cancelled


def test_a_waiting_link_can_be_dropped():
    run = Run()
    run.add([1, 2])
    done = []
    assert run.drop(2) and not run.drop(2)
    run.work(done.append, CancelToken())
    assert done == [1] and run.finished()[1] == 1


@pytest.mark.gui
def test_one_link_is_cancelled_and_the_others_go_on(qtbot, tab):     # noqa: F811
    add(tab, A, B, C)
    qtbot.waitUntil(lambda: len(tab.asked) == 1, timeout=5000)
    tab.cancel_link(1)                                              # still waiting: it goes at once
    assert tab.table.item(1, 1).text() == texts.STATUS_CANCELLED and tab.unfinished_links == {1}
    tab.cancel_link(0)                                              # running: the next one gets its place
    qtbot.waitUntil(lambda: len(tab.asked) == 2, timeout=5000)
    qtbot.waitUntil(lambda: tab.table.item(0, 1).text() == texts.STATUS_CANCELLED, timeout=5000)
    assert tab.running
    add(tab, B)                                                     # wanted after all
    assert tab.table.rowCount() == 4
    finish(qtbot, tab)
    assert [r.url for r in tab.asked] == [A, C, B]
    assert tab.summary.text() == '2 downloaded, 2 links not finished (cancelled).'
    assert tab.unfinished_links == {0, 1} and not tab.continue_button.isHidden()
    tab.cancel_link(2)                                              # it has ended: nothing happens
    assert tab.table.item(2, 1).text() != texts.STATUS_CANCELLED


@pytest.mark.gui
def test_the_menu_offers_it_only_while_the_link_is_under_way(qtbot, tab, monkeypatch):     # noqa: F811
    shown = []

    class Menu(QMenu):
        def exec(self, *_):
            shown.append([action.text() for action in self.actions()])
    monkeypatch.setattr(ui, 'QMenu', Menu)
    add(tab, A)
    point = tab.table.visualItemRect(tab.table.item(0, 1)).center()
    tab._context_menu(point)
    finish(qtbot, tab)
    tab._context_menu(point)
    assert texts.MENU_CANCEL_LINK in shown[0] and texts.MENU_CANCEL_LINK not in shown[1]


def test_a_stopped_link_hands_over_what_it_saved():
    assert logic.Stopped(logic.Result('u')).result.cancelled
