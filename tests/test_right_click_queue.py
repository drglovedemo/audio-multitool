"""v.8.7.0: right-click → "Add to Audio Multitool queue" (Windows): the --queue hand-over from other copies, gathering a selection in order, the
Player adding without playing, and the switch setup offers. What is written for Explorer: tests/test_right_click.py."""
from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from app import fileassoc, single

pytestmark = pytest.mark.gui
ROOT = Path(__file__).resolve().parents[1]
PATHS = (Path(r'C:\Tools\Python\pythonw.exe'), Path(r'C:\Apps\Audio Multitool\run.pyw'), Path(r'C:\icon.ico'))
QUEUE_COPY = ('import sys\nfrom app import handover\n'
              'print("SENT" if handover.send(sys.argv[1:], queue=True) else "NOT SENT")\n')


# ----- gathering and handing over -----

def test_queued_items_are_gathered_in_order_and_never_play(qtbot):
    incoming = single.Incoming()
    incoming._queue_timer.setInterval(50)
    played, queued = [], []
    incoming.ready.connect(lambda paths, more: played.append(paths))
    incoming.queued.connect(queued.append)
    for path in ('/m/10 c.mp3', '/m/2 b.mp3', '/m/Album'):     # Explorer: one copy per selected item
        incoming.add([path], started=1.0, queue=True)
    qtbot.waitUntil(lambda: bool(queued), timeout=3000)
    assert queued == [['/m/2 b.mp3', '/m/10 c.mp3', '/m/Album']] and played == []


def test_queued_items_wait_while_held(qtbot):
    incoming = single.Incoming(held=True)
    incoming._queue_timer.setInterval(0)
    queued = []
    incoming.queued.connect(queued.append)
    incoming.add(['/m/a.mp3'], queue=True)
    qtbot.wait(50)
    assert queued == []
    incoming.release()
    qtbot.waitUntil(lambda: queued == [['/m/a.mp3']], timeout=3000)


def test_another_copy_hands_over_with_queue(qtbot, monkeypatch):
    monkeypatch.setenv(single.NAME_ENV, f'amt-test-{uuid.uuid4().hex[:10]}')
    handed, server = single.claim([])
    incoming = single.Incoming(server)
    incoming._queue_timer.setInterval(50)
    played, queued = [], []
    incoming.ready.connect(lambda paths, more: played.append(paths))
    incoming.queued.connect(queued.append)
    copy = subprocess.Popen([sys.executable, '-c', QUEUE_COPY, '/music/x song.mp3'], cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ),
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    qtbot.waitUntil(lambda: copy.poll() is not None and bool(queued), timeout=30000)
    assert copy.stdout.read().strip() == 'SENT'
    assert queued == [['/music/x song.mp3']] and played == []
    server.close()


# ----- the window and the Player -----

def test_the_window_adds_to_the_player_without_playing(qtbot, monkeypatch):
    from app.window import MainWindow
    window = MainWindow()
    qtbot.addWidget(window)
    player = window.tool_widgets['player']
    loads = []
    monkeypatch.setattr(player, 'load', lambda paths, play_now=False, opened=None: loads.append((paths, play_now)))
    window.queue_paths(['/m/a.mp3', '/m/Album'])
    assert loads == [(['/m/a.mp3', '/m/Album'], False)]


# ----- Settings -----

def test_the_settings_switch_turns_it_on_and_off(qtbot, isolated_settings, fake_run_registry, monkeypatch):
    from app.settings_page import SettingsPage
    from core.bus import Bus
    from core.jobs import JobManager
    from core.safety import current_guard
    from core.toolkit import Context
    monkeypatch.setattr(fileassoc, 'windows_paths', lambda: PATHS)
    page = SettingsPage(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    page.right_click_row._here = True            # (on a Mac the row is hidden and asks nothing)
    assert not page.right_click.isChecked()
    page.right_click.setChecked(True)
    assert fake_run_registry.get(r'Software\Classes\Directory\shell\AudioMultitool.Queue\command', '')
    page.right_click.setChecked(False)
    assert not any('AudioMultitool.Queue' in key for key, _ in fake_run_registry.values)
