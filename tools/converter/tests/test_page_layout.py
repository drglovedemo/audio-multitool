"""The Convert page's layout (redesign step 6): the shared toolbar with Capabilities quiet on the right, one labelled
"Convert to" strip instead of a box in a box, the main button naming the count, and a bar in each row (v.8.5.0: no box
around the strip, a line above it; the bar spans the status cell with its words readable inside)."""
import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QGroupBox, QMessageBox

from core import theme
from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from core.widgets import PROGRESS_ROLE, STATUS_ROLE, StatusDelegate
from tools.converter import texts, ui

pytestmark = pytest.mark.gui


@pytest.fixture
def tab(in_language, qtbot, isolated_settings, monkeypatch):      # every test runs in English and in Spanish
    monkeypatch.setattr(QMessageBox, 'information', lambda *a, **k: None)
    widget = ui.ConverterTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(widget)
    widget.resize(1100, 700)
    widget.show()
    qtbot.waitUntil(lambda: widget.engine is not None and not widget.busy(), timeout=20000)
    return widget


@pytest.fixture
def loaded(qtbot, tab, sources):
    tab.load([sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.wav'])
    qtbot.waitUntil(lambda: not tab.busy() and len(tab.items) == 3, timeout=20000)
    return tab


def place(widget, tab) -> QRect:
    return QRect(widget.mapTo(tab, QPoint()), widget.size())


def test_capabilities_is_quiet_on_the_right_of_the_toolbar(tab):
    [capabilities] = [b for b in tab.findChildren(ui.QWidget) if getattr(b, 'text', lambda: '')() == texts.CAPABILITIES]
    assert capabilities.property('role') == 'ghost'
    assert tab.width() - place(capabilities, tab).right() < 60
    assert place(capabilities, tab).left() - place(tab.clear_button, tab).right() > 100


def test_the_output_choices_are_one_labelled_strip(tab):
    assert isinstance(tab.form, QFrame) and tab.form.property('role') is None     # no box around it (style tile)
    assert not tab.findChildren(QGroupBox)                      # no titled box around a box
    _holder, name, control = tab.fields['preset']
    assert name.text() == texts.FIELD_PRESET and name.property('role') == 'strong' and name.buddy() is control
    assert tab.fields['rate'][1].property('role') == 'dim' and tab.fields['channels'][1].property('role') == 'dim'
    first = place(name, tab)
    for key in ('rate', 'channels'):
        assert abs(place(tab.fields[key][1], tab).center().y() - first.center().y()) <= 2   # one line
    assert tab.form.accessibleName() == texts.FORMAT_NAME


def test_the_main_button_names_how_many_files_it_converts(loaded):
    tab = loaded
    assert tab.start_button.text() == texts.CONVERT_COUNT.format(count=3)
    tab.table.songs()[1].setSelected(True)
    assert tab.start_button.text() == texts.CONVERT_SELECTED.format(count=1)
    tab.table.clearSelection()
    item = tab.items[0]                                          # already made with these settings: not counted
    item.output = tab.items[0].path
    item.made_with = ui.logic.build_settings(tab.choice())
    tab._update_start_text()
    assert tab.start_button.text() == texts.CONVERT_COUNT.format(count=2)
    tab.clear_list()
    assert tab.start_button.text() == texts.CONVERT


def test_each_row_shows_its_own_progress_bar(qtbot, loaded):
    tab = loaded
    assert isinstance(tab.table.itemDelegateForColumn(ui.STATUS), StatusDelegate)
    tab._row_status(0, texts.STATUS_WAITING)
    tab._row_status(1, texts.STATUS_CONVERTING_PERCENT.format(percent=40))
    tab._row_status(2, texts.STATUS_CONVERTING_PERCENT.format(percent=70))
    tab._row_status(2, texts.STATUS_CONVERTING_UNKNOWN)                           # ffmpeg can't say: keeps the last value
    songs = tab.table.songs()
    assert [s.data(ui.STATUS, PROGRESS_ROLE) for s in songs] == [0, 40.0, 70.0]
    qtbot.wait(20)
    image = tab.table.viewport().grab().toImage()
    ratio = image.width() / tab.table.viewport().width()
    cell = tab.table.visualItemRect(songs[1])
    cell.setLeft(tab.table.columnViewportPosition(ui.STATUS))
    cell.setWidth(tab.table.columnWidth(ui.STATUS))
    colours = {QColor(image.pixel(round(x * ratio), round(y * ratio))).name()
               for x in range(cell.left(), cell.right()) for y in range(cell.top(), cell.bottom())}
    assert QColor(theme.PALETTE['bar_fill']).name() in colours   # the filled part, the words on top of it
    tab._row_status(1, texts.STATUS_DONE_AS.format(name='tone.flac'))
    tab._row_status(0, texts.STATUS_FAILED_WITH.format(error='no audio'))
    assert songs[1].data(ui.STATUS, PROGRESS_ROLE) is None and songs[0].data(ui.STATUS, PROGRESS_ROLE) is None
    assert songs[1].data(ui.STATUS, STATUS_ROLE) == 'done' and songs[0].data(ui.STATUS, STATUS_ROLE) == 'failed'


def test_added_files_fade_in(qtbot, tab, sources, monkeypatch):
    """v.8.2.0: the rows of added files fade in (core.widgets.RowFadeIn), with the progress-bar cells kept."""
    from PySide6.QtCore import QObject
    from core import motion, widgets
    monkeypatch.setenv(motion.ENV, 'on')
    monkeypatch.setattr(widgets, 'ROW_FADE_QUIET', 0.0)
    [fade] = tab.table.findChildren(QObject, 'RowFadeIn')
    began = []
    tab.table.model().rowsInserted.connect(lambda *_: began.append(motion.running(fade, 'rows') is not None))
    tab.load([sources / 'tone.mp3', sources / 'tone.flac'])
    qtbot.waitUntil(lambda: not tab.busy() and len(tab.items) == 2, timeout=20000)
    assert len(began) == 2 and all(began)
    qtbot.waitUntil(lambda: fade._veil is None)
