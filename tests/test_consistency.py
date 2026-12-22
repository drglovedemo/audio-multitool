"""Small mismatches between the pages, put right in v.8.10.0 (findings VIS-7, 9, 19, 20, 21, CROSS-2, 9, 11, 17)."""
import importlib
import inspect
import sys
import re

import pytest
from PySide6.QtWidgets import QMessageBox, QPushButton, QWidget

from app import autostart, texts
from app.window import MainWindow
from core import intake, jobs
from core import texts as core_texts
from core.widgets import MenuButton, SettingRow, Switch
from tools.converter import texts as convert_texts
from tools.library import texts as library_texts

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1280, 800)
    win.show()
    qtbot.waitUntil(lambda: not win.jobs.active(), timeout=20000)
    return win


def test_an_and_sign_in_a_menu_is_no_shortcut_mark(qtbot):
    arrow = MenuButton('Genre')
    qtbot.addWidget(arrow)
    assert arrow.add_action('R&B/Soul', lambda: None).text() == 'R&&B/Soul'       # Qt shows "&&" as "&"


def test_the_bottom_bar_shows_the_running_job_and_counts_waiting_ones_apart(window):
    bar, manager = window.bottom_bar, window.jobs
    running, waiting = (jobs.Job(title, 'Convert', None, manager) for title in ('Converting', 'Waiting its turn'))
    running.state, running.progress = jobs.RUNNING, 64
    manager.jobs += [running, waiting]                              # the one that waits was added last
    bar.refresh()
    assert bar.text.text() == 'Converting' and bar.percent.text() == '64%'
    assert bar.button.text() == texts.ACTIVITY_BOTH.format(running=1, count=2) == 'Activity · 1 of 2 running'
    running.state = jobs.DONE
    bar.refresh()
    assert bar.text.text() == 'Waiting its turn' and bar.button.text() == texts.ACTIVITY_WAITING.format(count=1)
    waiting.state = jobs.RUNNING
    bar.refresh()
    assert bar.button.text() == texts.ACTIVITY_RUNNING.format(count=1)
    del manager.jobs[-2:]
    bar.refresh()


def test_a_switch_ends_where_other_controls_end(qtbot):
    holder = QWidget()
    qtbot.addWidget(holder)
    ends = []
    for control in (QPushButton('Choose'), Switch()):
        row = SettingRow('A setting', '', control)
        row.setParent(holder)
        row.resize(600, 60)
        row.layout().activate()
        room = Switch.MARGIN if isinstance(control, Switch) else 0          # its track is drawn inside this
        ends.append(control.geometry().right() - room)
    assert ends[0] == ends[1]


def test_a_start_set_up_for_another_copy_is_a_warning(qtbot, fake_run_registry, monkeypatch):
    monkeypatch.setattr('core.system.IS_WINDOWS', True)
    fake_run_registry.values[(autostart.RUN_KEY, autostart.NAME)] = r'"C:\old\pythonw.exe" "C:\old\run.pyw" --background'
    win = MainWindow()
    qtbot.addWidget(win)
    note = win.settings_page.start_note
    assert note.text() == texts.START_MOVED and note.property('role') == 'warning'


def test_every_page_is_built_inside_the_window(window):
    """A page moved in after it was built has its whole look worked out twice (20-60 ms a page)."""
    for page in window.tool_widgets.values():
        assert 'parent' in inspect.signature(type(page).__init__).parameters, type(page).__name__


def test_library_says_why_nothing_was_added_like_the_other_pages(qtbot, window, sources, tmp_path, monkeypatch):
    library = window.tool_widgets['library']
    broken = tmp_path / 'broken.mp3'
    broken.write_bytes(b'')
    library.load([sources / 'tone.flac', broken])
    qtbot.waitUntil(lambda: not library.busy(), timeout=20000)
    [box] = [b for b in library.findChildren(QMessageBox) if b.isVisible()]         # it does not wait for an answer
    assert 'broken.mp3' in box.text()
    assert box.windowTitle() == ('' if sys.platform == 'darwin' else core_texts.INTAKE_SKIPPED_TITLE)   # none on a Mac
    box.close()
    library.job.state = jobs.CANCELLED
    library._loaded(None)
    assert library.status.text() == core_texts.INTAKE_CANCELLED == intake.not_added(library.job)


def test_the_promise_about_originals_names_the_buttons_that_change_them(in_language):
    for button in (library_texts.SAVE_ORIGINAL, convert_texts.CONVERT_BESIDE):
        assert button in texts.OUTPUT_FOLDER_NOTE
    for button in (library_texts.SAVE_SELECTED, library_texts.SAVE_ALL, library_texts.SAVE_ORIGINAL):
        assert button in library_texts.CLEAR_META_CONFIRM.format(count=1)


# ---------- one word per thing, and right for one ----------

def _strings(value):
    """Every text inside a constant of a texts module: plain, Plural, tuple or dictionary."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (tuple, list)):
        for item in value:
            yield from _strings(item)
    elif hasattr(value, 'one'):
        yield value.one
        yield value.other


def _texts(name):
    module = importlib.import_module(name)
    return {key: list(_strings(value)) for key, value in vars(module).items() if key.isupper()}


@pytest.mark.parametrize('name', ['tools.library.texts', 'tools.downloader.texts'])
def test_a_thing_in_a_list_is_a_song(name):
    """"Track" is only the track number (VIS-20); no text calls the rows of a list tracks."""
    rows = re.compile(r'\btracks\b|\b(?:selected|ticked|one|each|every|\{count\}|No) track\b(?! numbers?)', re.IGNORECASE)
    wrong = {key: text for key, texts in _texts(name).items() for text in texts
             if rows.search(text) and text != 'Number tracks'}
    assert wrong == {}


@pytest.mark.parametrize('name', ['app', 'core', 'tools.analyzer', 'tools.converter', 'tools.downloader', 'tools.library',
                                  'tools.player'])
def test_the_spanish_texts_use_one_word_per_thing(name):
    """The app is "la app", an unsaved edit is a "cambio", quotes are “ ” everywhere."""
    wrong = {key: text for key, texts in _texts(name + '.texts_es_mx').items() for text in texts
             if re.search(r'\bla aplicación\b|\besta aplicación\b|\bedici(?:ón|ones) sin guardar\b|[«»]', text)}
    assert wrong == {}


def test_the_counts_read_right_for_one_song():
    from tools.library import texts as en, texts_es_mx as es
    assert es.BOX_FAILED.format(count=1) == 'Con error (1):'
    assert es.SAVE_ORIGINAL_RESULT.format(count=1, done=1, failed=0) == 'Originales guardados: 1 de 1. Con error: 0.'
    assert en.REMOVE_CONFIRM.format(count=1).startswith('1 song you are removing has unsaved changes.')


def test_a_finished_job_on_top_does_not_cut_the_cancel_button_of_a_running_one(window, qtbot):
    """Every row of the job list is as high as the first one; a finished job's hidden Cancel keeps its place."""
    window.toggle_drawer()
    panel = window.drawer.panel
    running, short = (jobs.Job(title, 'Convert', None, window.jobs) for title in ('Converting', 'Read'))
    for job in (running, short):                                    # the newest job is shown on top
        job.state = jobs.RUNNING
        panel.add(job)
        panel.cancel_button(job).setMinimumHeight(32)               # higher than a line of text, as with the app's look
    button = panel.cancel_button(running)
    qtbot.waitUntil(button.isVisible, timeout=5000)
    short.state = jobs.DONE
    panel.update_job(short)
    panel.tree.doItemsLayout()                                      # as when a job is added or the window resized
    qtbot.wait(50)
    row = panel.tree.visualItemRect(panel.items[running])
    assert not panel.cancel_button(short).isVisible() and button.isVisible()
    assert row.height() >= 32
