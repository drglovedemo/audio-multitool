"""After a failed download an old yt-dlp is mentioned, with its Update button (APP-3 b). yt-dlp is never run."""
from datetime import date, timedelta
from pathlib import Path

import pytest

from core import proc, programs
from core.bus import Bus
from core.errors import Cancelled, ProcessFailed
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui


def released(days: int) -> str:
    return (date.today() - timedelta(days=days)).strftime('%Y.%m.%d')


def message(key: str) -> str:
    return texts.ERRORS[key].format(setting=texts.BROWSER_SETTING)


def test_only_problems_an_update_can_solve_count(in_language):
    for line, helps in (('ERROR: [youtube] a: Requested format is not available', True),
                        ('ERROR: [youtube] a: Unable to extract player response; please report this issue on …', True),
                        ('ERROR: unable to download video data: HTTP Error 403: Forbidden', True),
                        ('ERROR: [youtube] a: Private video. Sign in', False),
                        ('ERROR: [youtube] a: Too many requests', False),
                        ('ERROR: unable to write data: [Errno 28] No space left on device', False),
                        ('ERROR: Could not copy Chrome cookie database', False)):
        assert logic.update_may_help([logic.friendly_error(line)]) is helps, line
    assert not logic.update_may_help([])


@pytest.fixture
def tab(qtbot, isolated_settings, monkeypatch, tmp_path):
    """A page with a pretend yt-dlp of ``tab.age`` days, whose downloads fail with ``tab.problem``."""
    program = tmp_path / 'yt-dlp.exe'
    program.write_bytes(b'x')
    page = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(page)
    page.age, page.problem, page.asked, page.updated = 200, message('format'), [], []
    monkeypatch.setattr(programs, 'find', lambda name: str(program))
    monkeypatch.setattr(proc, 'version', lambda name: page.asked.append(name) or released(page.age))
    monkeypatch.setattr(logic, 'update_ytdlp', lambda **kw: page.updated.append(1) or 'Updated yt-dlp')
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: logic.Result(
        request.url, errors=[page.problem] if page.problem else [], files=[] if page.problem else [Path(__file__)]))
    page.show()
    return page


def run(qtbot, tab):
    tab.urls.setPlainText('https://site/a')
    tab.start()
    qtbot.waitUntil(lambda: not tab.running and not tab.ctx.jobs.active(), timeout=5000)


@pytest.mark.gui
def test_an_old_ytdlp_is_mentioned_and_updated_from_there(qtbot, tab):
    run(qtbot, tab)
    qtbot.waitUntil(lambda: not tab.old_ytdlp.isHidden(), timeout=5000)     # its version is read in the background
    assert '7 months old' in tab.old_ytdlp.text.text()
    assert programs.seen_version('yt-dlp') == released(200)
    run(qtbot, tab)
    assert tab.asked == ['yt-dlp']                              # its noted version is used from then on
    tab.running = True
    tab.old_ytdlp.do_button.click()                             # never while downloads run
    assert not tab.updated and tab.summary.text() == texts.WAIT_FOR_DOWNLOADS
    tab.running = False
    tab.old_ytdlp.do_button.click()
    qtbot.waitUntil(lambda: tab.old_ytdlp.isHidden(), timeout=5000)
    assert tab.updated == [1]
    run(qtbot, tab)
    assert tab.old_ytdlp.isHidden()                             # said once, not after every failure


@pytest.mark.gui
@pytest.mark.parametrize('age, problem', [(10, 'format'), (200, 'private'), (200, '')])
def test_nothing_is_said_when_an_update_would_not_help(qtbot, tab, age, problem):
    tab.age, tab.problem = age, message(problem) if problem else ''
    run(qtbot, tab)
    assert tab.old_ytdlp.isHidden() and len(tab.asked) == (problem == 'format')


@pytest.mark.gui
def test_update_goes_through_the_apps_own_installer(qtbot, tab):
    """What Settings → Programs → Update does: a checked copy, swapped in one step."""
    asked = []
    tab.ctx.update_program = lambda program, ended: asked.append((program, ended)) or True
    tab.update_ytdlp()
    (program, ended), = asked
    assert program == 'yt-dlp' and tab.updated == [] and not tab.old_ytdlp.do_button.isEnabled()
    ended('No connection', True)
    assert tab.summary.text() == 'No connection' and tab.summary.property('role') == 'error'
    assert tab.old_ytdlp.do_button.isEnabled()
    ended('It is new now', False)
    assert tab.summary.text() == 'It is new now' and tab.summary.property('role') == 'dim'
    tab.ctx.update_program = lambda program, ended: False       # the owner's own copy: it updates itself
    tab.update_ytdlp()
    qtbot.waitUntil(lambda: tab.updated == [1] and not tab.ctx.jobs.active(), timeout=5000)


# ---------- a copy of the owner's own (a path set in Settings) ----------

@pytest.fixture
def chosen(isolated_settings, tmp_path, monkeypatch):
    """The owner's yt-dlp; ``-U`` writes the new one in two pieces and calls ``between`` after the first."""
    program = tmp_path / 'bin' / 'yt-dlp.exe'
    program.parent.mkdir()
    program.write_bytes(b'old')
    isolated_settings.set('tool_paths', {'yt-dlp': str(program)})
    program_state = {'between': lambda: None, 'starts': True}

    def stream(args, on_stdout=None, on_stderr=None, cancel=None, cwd=None):
        Path(args[0]).write_bytes(b'ne')
        program_state['between']()
        Path(args[0]).write_bytes(b'new')
        on_stdout('Updated yt-dlp')
        return 0

    def run(args, **kw):
        assert Path(args[0]).read_bytes() == b'new' and program.read_bytes() == b'old'
        if not program_state['starts']:
            raise ProcessFailed('it does not start')
    monkeypatch.setattr(proc, 'stream', stream)
    monkeypatch.setattr(proc, 'run', run)
    return program, program_state


def test_a_chosen_copy_is_replaced_in_one_step(chosen):
    program, state = chosen
    state['between'] = lambda: program.read_bytes() == b'old' or pytest.fail('the copy in use was touched')
    assert logic.update_ytdlp() == 'Updated yt-dlp'
    assert program.read_bytes() == b'new' and [p.name for p in program.parent.iterdir()] == ['yt-dlp.exe']


@pytest.mark.parametrize('trouble', ['cancel', 'does not start'])
def test_a_chosen_copy_stays_whole_when_its_update_ends_halfway(chosen, trouble):
    program, state = chosen

    def cancelled():
        raise Cancelled()
    if trouble == 'cancel':
        state['between'] = cancelled
    else:
        state['starts'] = False
    with pytest.raises(Cancelled if trouble == 'cancel' else ProcessFailed):
        logic.update_ytdlp()
    assert program.read_bytes() == b'old' and [p.name for p in program.parent.iterdir()] == ['yt-dlp.exe']
