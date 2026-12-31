"""Explorer's right-click menu (v.8.42.0, app/rightclick.py, rightclick_row.py): a line per page on the files it can use and on folders, any
combination, together or on their own, never a trace left behind; and what happens with the files that are sent. The registry is a fake one."""
from __future__ import annotations

import itertools
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from app import fileassoc, handover, launch, rightclick, single, texts
from app.rightclick_row import RightClickRow
from conftest import FakeRegistry
from core import language, media, tags

pytestmark = pytest.mark.gui
ROOT = Path(__file__).resolve().parents[1]
CLASSES = 'Software\\Classes\\'
PROGRAM, SCRIPT, ICON = Path(r'C:\Apps\Audio Multitool\Audio Multitool.exe'), None, Path(r'C:\Apps\Audio Multitool\Audio Multitool.exe')
IDS = ['queue', 'play', 'library', 'converter', 'analyzer']          # as in the sidebar
FILES = {'queue': media.AUDIO_EXTENSIONS, 'play': media.AUDIO_EXTENSIONS, 'library': set(tags.SUPPORTED_EXTENSIONS), 'converter': media.MEDIA_EXTENSIONS,
         'analyzer': media.MEDIA_EXTENSIONS}


class Stops(Exception):
    pass


@pytest.fixture(autouse=True)
def packaged(monkeypatch):
    monkeypatch.setattr(launch, 'program', lambda: (PROGRAM, SCRIPT))
    monkeypatch.setattr(fileassoc, 'windows_paths', lambda: (PROGRAM, SCRIPT, ICON))


@pytest.fixture
def reg(fake_run_registry):
    return fake_run_registry


def commands(reg) -> dict[str, str]:
    """key below Classes -> its command"""
    return {key.removeprefix(CLASSES).removesuffix(r'\command'): data for (key, name), data in reg.values.items() if key.endswith(r'\command')}


def lines_on(reg, place) -> list[tuple[str, str]]:
    """What somebody sees who right-clicks: (words, command) in Explorer's order (by the keys' names); a submenu's lines after its own name."""
    start, found = f'{CLASSES}{place}\\shell\\', []
    for key in sorted({key[len(start):] for key, _ in reg.values if key.startswith(start)}):
        command = reg.get(f'{start}{key}\\command', '')
        if command is not None:
            found.append((reg.get(start + key, ''), command))
    return found


def on(extension: str) -> str:
    return rf'SystemFileAssociations\{extension}'


# ---------- what is written ----------

def test_the_lines_are_those_of_the_pages_in_the_order_of_the_sidebar_and_download_has_none():
    assert [entry.id for entry in rightclick.entries()] == IDS


@pytest.mark.parametrize('entry', IDS)
def test_each_line_is_on_the_files_its_page_can_use_and_on_folders_and_nowhere_else(reg, entry):
    rightclick.turn_on(entry=entry)
    places = {key.split('\\shell\\')[0] for key in commands(reg)}
    assert places == {on(extension) for extension in FILES[entry]} | {'Directory'}
    for key, command in commands(reg).items():
        assert reg.get(CLASSES + key, 'MultiSelectModel') == 'Player' and reg.get(CLASSES + key, 'Icon') == f'{ICON},0'
        asked = {'queue': '--queue ', 'play': '--to=play ' if key.startswith('Directory') else ''}.get(entry, f'--to={entry} ')
        assert command == f'"{PROGRAM}" {asked}"%1"'
    assert rightclick.states() == {each: 'on' if each == entry else 'off' for each in IDS}


def test_the_queue_of_an_earlier_version_stays_on_and_no_second_one_appears(reg):
    for place in [*(on(extension) for extension in media.AUDIO_EXTENSIONS), 'Directory']:        # as v.8.7.0 to v.8.41.0 wrote it
        key = rf'{CLASSES}{place}\shell\AudioMultitool.Queue'
        for name, data in (('', 'Add to Audio Multitool queue'), ('Icon', f'{ICON},0'), ('MultiSelectModel', 'Player')):
            reg.set(fileassoc.Value(key, name, data))
        reg.set(fileassoc.Value(key + r'\command', '', f'"{PROGRAM}" --queue "%1"'))
    before = dict(reg.values)
    assert rightclick.states()['queue'] == 'on' and rightclick.state() == 'on'
    assert rightclick.keep_up() is False and reg.values == before
    rightclick.turn_on(entry='converter')
    assert [words for words, _ in lines_on(reg, on('.mp3'))] == ['Add to Audio Multitool queue', 'Convert with Audio Multitool']
    rightclick.turn_on(entry='library')                                                     # three: together now
    assert [words for words, _ in lines_on(reg, on('.mp3'))] == ['Add to queue', 'Library && Tags', 'Convert']
    assert not [key for key in commands(reg) if 'AudioMultitool.Queue' in key]
    rightclick.turn_off()
    assert reg.values == {}


def test_from_source_it_starts_run_pyw(monkeypatch, reg):
    monkeypatch.setattr(launch, 'program', lambda: (Path(r'C:\py\pythonw.exe'), Path(r'C:\app\run.pyw')))
    rightclick.turn_on(entry='library')
    assert set(commands(reg).values()) == {r'"C:\py\pythonw.exe" "C:\app\run.pyw" --to=library "%1"'}


def test_more_than_two_stand_together_with_short_names(reg, isolated_settings):
    for entry in IDS[:3]:
        rightclick.turn_on(entry=entry)
    menu = rf'{CLASSES}{on(".mp3")}\shell\AudioMultitool.Menu'
    assert reg.get(menu, 'MUIVerb') == 'Audio Multitool' and reg.get(menu, 'ExtendedSubCommandsKey') == menu.removeprefix(CLASSES)
    assert [words for words, _ in lines_on(reg, on('.mp3'))] == ['Add to queue', 'Play', 'Library && Tags']
    assert lines_on(reg, on('.mka')) == [('Add to queue', f'"{PROGRAM}" --queue "%1"'), ('Play', f'"{PROGRAM}" "%1"')]      # no tags in those
    rightclick.turn_off(entry='play')
    assert not [key for key, _ in reg.values if 'Menu' in key]                                # two again: each on its own
    assert [words for words, _ in lines_on(reg, on('.mp3'))] == ['Add to Audio Multitool queue', 'Edit tags with Audio Multitool']


ALL = [set(chosen) for count in range(len(IDS) + 1) for chosen in itertools.combinations(IDS, count)]


@pytest.mark.parametrize('together', [True, False, None])
def test_any_combination_works_and_leaves_nothing(reg, isolated_settings, together):
    isolated_settings.set(rightclick.GROUP, together)
    other = fileassoc.Value(rf'{CLASSES}Directory\shell\OtherApp', '', 'Other')
    reg.set(other)
    for chosen in ALL:
        for entry in IDS:
            rightclick.turn_on(entry=entry) if entry in chosen else rightclick.turn_off(entry=entry)
        assert {entry for entry, state in rightclick.states().items() if state == 'on'} == chosen
        for extension in ('.mp3', '.mp4', '.mkv', '.ape'):
            wanted = [entry for entry in IDS if entry in chosen and extension in FILES[entry]]
            assert len(lines_on(reg, on(extension))) == len(wanted), (chosen, extension)
        assert len(lines_on(reg, 'Directory')) == len(chosen)
    rightclick.turn_all_on()
    assert set(rightclick.states().values()) == {'on'}
    rightclick.turn_off()
    assert reg.values == {(other.key, ''): 'Other'}


@pytest.mark.parametrize('together', [True, False])
@pytest.mark.parametrize('change', ['on', 'off', 'all off'])
def test_a_change_that_is_cut_short_is_finished_at_the_next_start(isolated_settings, together, change):
    """The app is closed, or the power goes, after any single write."""
    isolated_settings.set(rightclick.GROUP, together)

    def start():
        reg = FakeRegistry()
        for entry in ('queue', 'library'):
            rightclick.turn_on(reg, entry=entry)
        return reg

    def do(reg):
        {'on': lambda: rightclick.turn_on(reg, entry='converter'), 'off': lambda: rightclick.turn_off(reg, entry='library'),
         'all off': lambda: rightclick.turn_off(reg)}[change]()
    done = start()
    do(done)
    ends = {'on': ({'queue', 'library'}, {'queue', 'library', 'converter'}), 'off': ({'queue', 'library'}, {'queue'}), 'all off': ({'queue', 'library'}, set())}
    count = 0
    for stop in itertools.chain(range(1, 12), range(12, 400, 23)):
        reg, left = start(), [stop]

        def limited(call):
            def one(*args):
                left[0] -= 1
                if left[0] < 0:
                    raise Stops
                return call(*args)
            return one
        real = reg.set, reg.delete_value, reg.delete_tree
        reg.set, reg.delete_value, reg.delete_tree = map(limited, real)
        try:
            do(reg)
        except Stops:
            count += 1
        reg.set, reg.delete_value, reg.delete_tree = real
        rightclick.keep_up(reg)
        states = rightclick.states(reg)
        assert {entry for entry, state in states.items() if state != 'off'} in ends[change] and 'moved' not in states.values(), stop
        rightclick.turn_off(reg)
        assert reg.values == {}, stop
    assert count > 5


def test_after_a_move_it_says_so_and_one_call_puts_all_right(reg, monkeypatch):
    for entry in ('queue', 'play', 'converter'):
        rightclick.turn_on(entry=entry)
    before = dict(reg.values)
    monkeypatch.setattr(launch, 'program', lambda: (Path(r'D:\New\Audio Multitool.exe'), None))
    assert rightclick.state() == 'moved' and rightclick.states()['library'] == 'off'
    assert rightclick.keep_up() is False and reg.values == before       # another copy's lines are left alone
    rightclick.write_again()
    assert rightclick.states() == {'queue': 'on', 'play': 'on', 'library': 'off', 'converter': 'on', 'analyzer': 'off'}
    assert all(command.startswith(r'"D:\New') for command in commands(reg).values())


def test_a_new_language_changes_the_words_and_switches_nothing_on(reg, monkeypatch):
    from core.toolkit import Line
    rightclick.turn_on(entry='converter')
    spanish = [rightclick.Entry(Line(entry.id, 'Convertir', 'Convertir con Audio Multitool', entry.line.extensions), entry.extensions) if entry.id == 'converter'
               else entry for entry in rightclick.entries()]
    monkeypatch.setattr(rightclick, 'entries', lambda: spanish)
    assert rightclick.keep_up() is True and rightclick.keep_up() is False
    assert lines_on(reg, on('.mp3')) == [('Convertir con Audio Multitool', f'"{PROGRAM}" --to=converter "%1"')]


@pytest.mark.parametrize('code', ['en', 'es-MX'])
def test_no_two_lines_read_alike(code):
    from tools.analyzer import texts as analyzer
    from tools.converter import texts as converter
    from tools.library import texts as library
    from tools.player import texts as player
    language.use(code)
    alone = [player.EXPLORER_QUEUE_ALONE, player.EXPLORER_PLAY_ALONE, library.EXPLORER_ALONE, converter.EXPLORER_ALONE, analyzer.EXPLORER_ALONE]
    assert len(set(alone)) == 5 and all('Audio Multitool' in words for words in alone)


# ---------- the row in Settings ----------

@pytest.fixture
def row(qtbot, reg, isolated_settings):
    made = RightClickRow(isolated_settings, True)
    qtbot.addWidget(made)
    made.placed()
    made.show()
    return made


def test_the_row_opens_to_a_switch_for_each(row, reg):
    assert list(row.switches) == IDS and row.on() == [] and row.summary.text() == texts.RIGHT_CLICK_OFF
    assert not row.is_open() and not row.all_off.isEnabled()
    row.toggle()
    QApplication.processEvents()
    assert all(switch.isVisible() for switch in row.switches.values()) and row.all_on.isVisible() and row.group.isVisible()
    row.switches['play'].click()
    row.switches['analyzer'].click()
    assert rightclick.states()['play'] == rightclick.states()['analyzer'] == 'on' and row.summary.text() == texts.RIGHT_CLICK_ON.format(count=2)


def test_all_on_all_off_and_the_submenu(row, reg, isolated_settings):
    assert not row.group.isChecked()
    row.all_on.click()
    assert row.on() == IDS and not row.all_on.isEnabled() and row.group.isChecked()          # many: together, until somebody chooses
    row.group.click()
    assert isolated_settings.get(rightclick.GROUP) is False and not [key for key, _ in reg.values if 'Menu' in key]
    assert row.on() == IDS and len(lines_on(reg, on('.mp3'))) == 5
    row.all_off.click()
    assert row.on() == [] and reg.values == {} and row.all_on.isEnabled()
    row.group.click()
    row.switches['library'].click()
    assert [key for key, _ in reg.values if 'Menu' in key]                                   # chosen: also a single one


def test_after_a_move_the_row_offers_to_put_it_right(row, reg, monkeypatch):
    row.switches['library'].click()
    monkeypatch.setattr(launch, 'program', lambda: (Path(r'D:\New\Audio Multitool.exe'), None))
    row.read()
    assert row.again.isVisible() and row.note.text() == texts.RIGHT_CLICK_MOVED and row.on() == ['library']
    row.again.click()
    assert not row.again.isVisible() and not row.note.isVisible() and rightclick.state() == 'on'


def test_what_windows_refuses_is_said_and_the_switch_shows_how_it_is(row, reg, monkeypatch):
    def refuse(_value):
        raise PermissionError('denied')
    monkeypatch.setattr(reg, 'set', refuse)
    row.switches['play'].click()
    assert row.on() == [] and row.note.isVisible() and row.note.text() == texts.RIGHT_CLICK_FAILED.format(error='denied')


# ---------- what is sent ----------

COPY = 'import sys\nfrom app import handover\nprint("SENT" if handover.first(sys.argv[1:]) else "NOT SENT")\n'


def test_a_selection_for_a_page_arrives_together_and_in_order(qtbot, monkeypatch, tmp_path):
    monkeypatch.setenv(single.NAME_ENV, f'amt-test-{uuid.uuid4().hex[:10]}')
    _handed, server = single.claim([])
    incoming = single.Incoming(server)
    played, queued, sent = [], [], []
    incoming.ready.connect(lambda paths, more: played.append(paths))
    incoming.queued.connect(queued.append)
    incoming.sent.connect(lambda page, paths: sent.append((page, paths)))
    files = [tmp_path / name for name in ('10 c.mp3', '2 b.mp3', 'Album')]
    for file in files:
        file.mkdir() if not file.suffix else file.write_bytes(b'x')
    copies = [subprocess.Popen([sys.executable, '-c', COPY, '--to=converter', str(file)], cwd=ROOT, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, env=dict(os.environ), creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) for file in files]
    qtbot.waitUntil(lambda: all(copy.poll() is not None for copy in copies) and sum(len(paths) for _, paths in sent) == 3, timeout=30000)
    assert [copy.stdout.read().strip() for copy in copies] == ['SENT'] * 3 and played == queued == []
    assert {page for page, _ in sent} == {'converter'}
    if len(sent) == 1:                          # (a very slow computer may need two goes)
        assert [Path(path).name for path in sent[0][1]] == ['2 b.mp3', '10 c.mp3', 'Album']
    server.close()


def test_a_hundred_files_for_two_pages_are_kept_apart(qtbot):
    incoming, sent = single.Incoming(), {}
    incoming._queue_timer.setInterval(20)
    incoming.sent.connect(lambda page, paths: sent.setdefault(page, []).extend(paths))
    for number in range(100):
        incoming.add([f'/m/{number}.mp3'], started=1.0, to='library')
    incoming.add(['/m/x.mp4'], started=1.0, to='converter')
    qtbot.waitUntil(lambda: len(sent) == 2, timeout=3000)
    assert sent['library'] == [f'/m/{number}.mp3' for number in range(100)] and sent['converter'] == ['/m/x.mp4']


def test_an_older_message_without_a_page_is_understood():
    import json
    assert json.loads(handover.message(['a.mp3']))['files'] == ['a.mp3'] and 'to' not in json.loads(handover.message(['a.mp3']))
    assert json.loads(handover.message(['a.mp3'], to='library'))['to'] == 'library'
    assert handover.asked_page(['--to=library', 'x']) == 'library' and handover.asked_page(['x', '--queue']) == ''


@pytest.fixture
def window(qtbot, monkeypatch):
    from app.window import MainWindow
    made = MainWindow()
    qtbot.addWidget(made)
    made.fronts = []
    monkeypatch.setattr(made, 'bring_forward', lambda: made.fronts.append(1))
    return made


@pytest.mark.parametrize('page', ['library', 'converter', 'analyzer'])
def test_the_files_go_to_the_page_and_it_comes_to_the_front(window, monkeypatch, page):
    taken = []
    monkeypatch.setattr(window.tool_widgets[page], 'accept_files', lambda paths: taken.append(paths) or None)
    window.send_paths(page, ['/m/a.mp3', '/m/Album'])
    assert taken == [['/m/a.mp3', '/m/Album']] and window.tabs.currentWidget() is window.tool_widgets[page] and window.fronts == [1]


def test_a_busy_page_says_so(window, monkeypatch):
    monkeypatch.setattr(window.tool_widgets['converter'], 'accept_files', lambda paths: 'Convert is busy.')
    window.send_paths('converter', ['/m/a.mp3'])
    assert window.bottom_bar.currentMessage() == 'Convert is busy.' and window.tabs.currentWidget() is window.tool_widgets['converter']


def test_play_on_a_folder_plays_it(window, monkeypatch):
    loads = []
    monkeypatch.setattr(window.tool_widgets['player'], 'load', lambda paths, play_now=False, **more: loads.append((paths, play_now)))
    window.send_paths('play', ['/m/Album'])
    assert loads == [(['/m/Album'], True)] and window.tabs.currentWidget() is window.tool_widgets['player']


def test_an_unknown_page_does_nothing_bad(window):
    window.send_paths('nonsense', ['/m/a.mp3'])
    assert window.bottom_bar.currentMessage()
