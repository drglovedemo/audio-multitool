"""The v.8.6.1 speed round (start-up and page switching on Windows): each speed-up keeps the old behaviour."""
import json

import pytest
from PySide6.QtCore import QEvent, QPointF, QRect, Qt
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from app import registry, single
from app.window import MainWindow, ToolError
from core import settings, system, theme, widgets
from core.flow import FlowRow


# ---------- the key guard watches only the windows and the focused control ----------

class CountingGuard(widgets._KeyGuard):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.seen = []

    def eventFilter(self, obj, event):          # noqa: N802 (Qt's name)
        self.seen.append(obj)
        return super().eventFilter(obj, event)


@pytest.fixture
def guard(qapp):
    made = CountingGuard()
    made.watch(qapp)
    yield made
    made.deleteLater()                  # Qt drops its connections and filters with it


def test_the_key_guard_sees_no_events_of_controls_without_the_focus(qtbot, guard):
    holder = QWidget()
    layout = QVBoxLayout(holder)
    quiet, focused = QPushButton('quiet'), QPushButton('focused')
    layout.addWidget(quiet)
    layout.addWidget(focused)
    qtbot.addWidget(holder)
    holder.show()
    holder.activateWindow()
    qtbot.waitExposed(holder)
    focused.setFocus(Qt.FocusReason.TabFocusReason)
    guard.seen.clear()
    quiet.setText('quiet, repainted')
    quiet.repaint()
    focused.repaint()
    qtbot.wait(20)
    assert not any(obj is quiet for obj in guard.seen)          # before v.8.6.1 every event went through Python
    assert any(obj is focused for obj in guard.seen)
    quiet.setFocus(Qt.FocusReason.TabFocusReason)              # the guard moves with the focus
    guard.seen.clear()
    focused.repaint()
    quiet.repaint()
    assert not any(obj is focused for obj in guard.seen) and any(obj is quiet for obj in guard.seen)


def test_a_press_on_the_window_ends_keyboard_mode(qtbot, guard):
    holder = QWidget()
    qtbot.addWidget(holder)
    holder.resize(200, 100)
    holder.show()
    holder.activateWindow()
    qtbot.waitExposed(holder)
    handle = holder.windowHandle()
    qtbot.waitUntil(lambda: bool(handle.property('_key_guard')), timeout=2000)     # the window that got the focus
    holder.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, True)
    at = QPointF(20, 20)
    left = Qt.MouseButton.LeftButton
    QGuiApplication.sendEvent(handle, QMouseEvent(QEvent.Type.MouseButtonPress, at, at, at, left, left,
                                                  Qt.KeyboardModifier.NoModifier))
    QGuiApplication.sendEvent(handle, QMouseEvent(QEvent.Type.MouseButtonRelease, at, at, at, left,
                                                  Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    assert not holder.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)


def test_space_on_a_child_of_a_keyboard_focused_button_stays_with_the_button(qtbot, qapp):
    """Qt asks the focused control and then its parents; the guard answers for the first one that keeps the key."""
    holder = QWidget()
    qtbot.addWidget(holder)
    outer = QPushButton('outer', holder)
    inner = QWidget(outer)
    holder.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, True)
    from PySide6.QtGui import QKeyEvent
    event = QKeyEvent(QEvent.Type.ShortcutOverride, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier)
    event.ignore()
    assert widgets._KeyGuard().eventFilter(inner, event) is True and event.isAccepted()
    holder.setAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange, False)      # the mouse: Space plays again
    event.ignore()
    assert widgets._KeyGuard().eventFilter(inner, event) is False


# ---------- the Mac's open-file events: only a Mac gets the application-wide filter ----------

def test_the_open_file_filter_is_installed_only_on_a_mac(monkeypatch):
    installed = []

    class FakeApp:
        def installEventFilter(self, item):                     # noqa: N802 (Qt's name)
            installed.append(item)
    incoming = object()
    monkeypatch.setattr(system, 'IS_MAC', False)
    assert single.watch_file_open(FakeApp(), incoming) is False and installed == []
    monkeypatch.setattr(system, 'IS_MAC', True)
    assert single.watch_file_open(FakeApp(), incoming) is True and installed == [incoming]


# ---------- a row of buttons remembers its height per width ----------

def test_a_flow_row_measures_once_per_width_and_again_after_a_change(qtbot, monkeypatch):
    holder = QWidget()
    qtbot.addWidget(holder)
    row = FlowRow(holder)
    buttons = [QPushButton(f'Button number {n}') for n in range(5)]
    for button in buttons:
        row.addWidget(button)
    holder.resize(900, 200)
    holder.show()
    qtbot.waitExposed(holder)
    calls = []
    real = FlowRow._place
    monkeypatch.setattr(FlowRow, '_place', lambda self, rect, move: calls.append(move) or real(self, rect, move))
    narrow = row.heightForWidth(300)
    assert row.heightForWidth(300) == narrow and calls == [False]          # the second answer is remembered

    def fresh(width):
        return real(row, QRect(0, 0, width, 0), False)
    for change in (lambda: [b.setText('Wider and wider button text') for b in buttons],      # every line changes
                   lambda: [b.hide() for b in buttons[1:]],                                    # one button left
                   lambda: buttons[0].setText('Short')):
        change()
        calls.clear()
        assert row.heightForWidth(300) == fresh(300) and calls == [False]   # measured again, and right
    assert row.heightForWidth(300) < narrow                                # one short button: one line


# ---------- the status text is restyled only when its look changes ----------

def test_the_status_text_is_restyled_only_when_its_look_changes(qtbot, monkeypatch):
    from app import activity
    from core.jobs import JobManager
    manager = JobManager()
    bar = activity.BottomBar(manager)
    qtbot.addWidget(bar)
    restyled = []
    monkeypatch.setattr(activity, 'set_role', lambda widget, role: restyled.append(role) or widgets.set_role(widget,
                                                                                                           role))
    bar.text.setProperty('role', 'dim')
    for _ in range(3):
        bar._text_role('dim')
    assert restyled == []
    bar._text_role('error')
    bar._text_role('error')
    assert restyled == ['error'] and bar.text.property('role') == 'error'


# ---------- set_icon replaces its own theme hook ----------

def test_set_icon_again_replaces_the_icon_and_its_theme_hook(qtbot, monkeypatch):
    from core import icons
    button = QPushButton('Update')
    qtbot.addWidget(button)
    drawn = []
    real = icons.icon
    monkeypatch.setattr(icons, 'icon', lambda key, *a, **k: drawn.append(key) or real(key, *a, **k))
    for key in ('download', 'refresh', 'check', 'download', 'refresh'):
        widgets.set_icon(button, key)
    drawn.clear()
    button.retheme()                       # what a theme switch calls
    assert drawn == ['refresh']            # only the icon it shows now (before: all five, one hook per call)
    other = []
    theme.bind(button, lambda: other.append(True))       # another hook bound later is kept
    widgets.set_icon(button, 'check')
    drawn.clear()
    button.retheme()
    assert drawn == ['check'] and len(other) == 2


# ---------- settings.json is not written when nothing changed ----------

def test_update_section_writes_only_when_a_value_changes(isolated_settings, monkeypatch):
    saved = []
    real = isolated_settings.save
    monkeypatch.setattr(isolated_settings, 'save', lambda: saved.append(True) or real())
    heard = []
    isolated_settings.on_change(heard.append)
    isolated_settings.update_section('converter', preset='mp3', bitrate=192)
    assert len(saved) == 1 and heard == ['converter']
    isolated_settings.update_section('converter', preset='mp3', bitrate=192)
    isolated_settings.update_section('converter', bitrate=192)
    assert len(saved) == 1 and heard == ['converter']                       # the same values: nothing written
    isolated_settings.update_section('converter', bitrate=True)            # True is not 192, nor 1
    isolated_settings.update_section('converter', bitrate=1)
    isolated_settings.update_section('converter', bitrate=1.0)
    assert len(saved) == 4
    stored = json.loads(isolated_settings.path.read_bytes())
    assert stored['converter'] == {'preset': 'mp3', 'bitrate': 1.0}


def test_update_section_still_never_writes_over_an_unreadable_file(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    path.write_bytes(b'{}')
    real = settings.Path.read_bytes

    def locked(self):
        if self == path:
            raise PermissionError('in use')
        return real(self)
    monkeypatch.setattr(settings.Path, 'read_bytes', locked)
    store = settings.Settings(path)
    monkeypatch.setattr(settings.Path, 'read_bytes', real)
    store.update_section('converter', preset='flac')
    assert path.read_bytes() == b'{}' and store.section('converter')['preset'] == 'flac'


# ---------- pages are built inside the page stack ----------

def test_pages_that_take_a_parent_are_built_inside_the_page_stack(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    for tool in ('analyzer', 'converter', 'library'):
        assert window.tool_widgets[tool].parentWidget() is window.stack
    assert window.settings_page.parentWidget() is window.stack


def test_a_page_that_fails_halfway_inside_the_stack_leaves_only_the_error_page(qtbot, monkeypatch):
    original = registry.widget_class

    class Broken(QWidget):
        def __init__(self, ctx, parent=None):
            super().__init__(parent)
            QPushButton('half built', self)
            raise RuntimeError('boom')

    monkeypatch.setattr(registry, 'widget_class', lambda spec: Broken if spec.id == 'analyzer' else original(spec))
    window = MainWindow()
    qtbot.addWidget(window)
    assert isinstance(window.tool_widgets['analyzer'], ToolError)
    window.show()
    qtbot.waitExposed(window)
    qtbot.wait(10)
    children = window.stack.findChildren(QWidget, '', Qt.FindChildOption.FindDirectChildrenOnly)
    assert all(window.stack.indexOf(child) >= 0 for child in children)          # the half-built page is gone


# ---------- a settings row whose place changes later still gets its thin line's width ----------

@pytest.fixture
def styled(qapp):
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), 1.0))
    yield qapp
    qapp.setStyleSheet(old)


def test_a_row_lined_up_after_it_was_styled_takes_its_line_into_its_size(qtbot, styled):
    """Before v.8.6.1 this only came right by chance, when the page was styled a second time as it was moved into the
    window; the last rows of Settings → App sat 1 px off."""
    group = widgets.SettingGroup('Group')
    qtbot.addWidget(group)
    rows = [group.add(widgets.SettingRow(f'Row {n}', 'A note')) for n in range(3)]
    group.resize(500, 300)
    group.show()
    qtbot.waitExposed(group)                        # styled before they have a place (no line above)
    group.line_up()
    assert [row.property('place') for row in rows] == ['first', 'mid', 'last']
    assert [row.contentsMargins().top() for row in rows] == [0, 1, 1]       # the 1 px line above mid and last
    rows[2].hide()
    group.line_up()
    assert rows[1].property('place') == 'last' and rows[1].contentsMargins().top() == 1


# ---------- the start-up program check runs on a thread (v.8.6.1) ----------

@pytest.fixture
def checked_window(qtbot, monkeypatch):
    """A window whose program search is a stand-in that notes the thread it ran on."""
    import threading
    from core import programs
    state = {'missing': ['yt-dlp'], 'threads': []}

    def missing(*_args):
        state['threads'].append(threading.current_thread())
        return list(state['missing'])
    monkeypatch.setattr(programs, 'missing', missing)
    window = MainWindow()
    qtbot.addWidget(window)
    opened = []
    monkeypatch.setattr(window.settings_page, 'open_setup', lambda language_step: opened.append(language_step) or 'setup')
    window.opened = opened
    window.state = state
    qtbot.waitUntil(lambda: window._programs_missing is not None, timeout=5000)
    qtbot.waitUntil(lambda: not any(job.active for job in window.jobs.jobs), timeout=5000)   # a running job's words win
    return window


def test_the_start_up_program_check_runs_off_the_windows_thread(qtbot, checked_window):
    import threading
    assert checked_window.state['threads'] and threading.main_thread() not in checked_window.state['threads']
    assert checked_window._programs_missing == ['yt-dlp']
    checked_window.bottom_bar.show_message('other')
    checked_window.check_programs_in_background()
    qtbot.waitUntil(lambda: 'yt-dlp' in checked_window.bottom_bar.text.text(), timeout=5000)


def test_the_settings_note_follows_the_program_check(qtbot, monkeypatch):
    from core import programs
    monkeypatch.setattr(programs, 'missing', lambda *_a: [])
    window = MainWindow()
    qtbot.addWidget(window)
    window.settings.problem = ('unreadable', None, 'x')
    qtbot.waitUntil(lambda: window._programs_missing is not None, timeout=5000)
    qtbot.waitUntil(lambda: not any(job.active for job in window.jobs.jobs), timeout=5000)
    assert 'could not be read right now' in window.bottom_bar.text.text()    # after "Ready", not overwritten by it
    assert window.settings.problem is None


def test_the_setup_window_waits_for_the_program_checks_answer(qtbot, checked_window):
    window = checked_window
    window._programs_missing = None                      # as if the answer had not come yet
    threads_before = len(window.state['threads'])
    window.offer_setup_when_checked()
    assert window.opened == [] and len(window.state['threads']) == threads_before     # no search on this thread
    window.check_programs_in_background()
    qtbot.waitUntil(lambda: window.opened == [False], timeout=5000)                    # the programs step
    searches = len(window.state['threads'])
    window.offer_setup_when_checked()                    # answer known: decided at once from it, no new search
    assert window.opened == [False, False] and len(window.state['threads']) == searches


def test_the_language_step_opens_without_waiting(qtbot, checked_window):
    from core import language
    checked_window.settings.set(language.SETTING, None)
    checked_window._programs_missing = None
    checked_window.offer_setup_when_checked()
    assert checked_window.opened == [True]
