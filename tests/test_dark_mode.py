"""Dark mode (v.8.6.0): both palettes have the same roles, a switch restyles the whole app at once (style sheet,
painted parts, icons), 'System' follows the computer's colour scheme, old settings files still load, and the key
text/control colour pairs keep their contrast in both looks.

Hidden or off-screen windows only.
"""
import json

import pytest
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QFileDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from app.window import MainWindow
from core import fonts, settings, theme

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def back_to_light():
    yield
    theme.apply('light')
    theme.plain()               # the other tests run without the app's style sheet, palette and font


def luminance(hex_colour: str) -> float:
    c = QColor(hex_colour)
    parts = [v / 255 for v in (c.red(), c.green(), c.blue())]
    parts = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def ratio(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_both_palettes_have_the_same_roles():
    assert set(theme.LIGHT) == set(theme.DARK)
    for name, palette in theme.PALETTES.items():
        for role, colour in palette.items():
            assert QColor(colour).isValid(), (name, role)


def test_apply_refills_the_one_palette_in_place(qapp):
    same = theme.PALETTE
    theme.apply('dark')
    assert theme.PALETTE is same and theme.PALETTE['background'] == theme.DARK['background']
    assert theme.TEXT == theme.DARK['text'] and theme.current() == 'dark' and theme.is_dark()
    theme.apply('light')
    assert theme.PALETTE['background'] == theme.LIGHT['background'] and theme.DIM == theme.LIGHT['muted']


def test_a_switch_changes_the_style_sheet_and_the_native_palette(qapp):
    theme.apply('light')
    light_sheet = qapp.styleSheet()
    theme.apply('dark')
    assert qapp.styleSheet() != light_sheet and theme.DARK['background'] in qapp.styleSheet()
    assert qapp.palette().color(qapp.palette().ColorRole.Window).name() == theme.DARK['background']


CONTRAST = [('text', 'background', 4.5), ('text', 'panel', 4.5), ('text', 'field', 4.5), ('text', 'surface', 4.5),
            ('muted', 'background', 4.5), ('muted', 'panel', 4.5), ('muted', 'surface', 4.5),
            ('faint', 'background', 4.5), ('faint', 'panel', 4.5), ('on_primary', 'primary', 4.5),
            ('on_primary', 'primary_hover', 4.5), ('text', 'selection', 4.5), ('text', 'changed', 4.5),
            ('text', 'changed_selected', 4.5), ('teal', 'background', 4.5), ('teal', 'panel', 4.5),
            ('danger', 'background', 4.5), ('danger', 'danger_tint', 4.5), ('warning', 'background', 4.5),
            ('warning', 'panel', 4.5), ('control_border', 'field', 3.0), ('control_border', 'background', 3.0),
            ('vfd_text', 'vfd_glass', 4.5), ('vfd_dim', 'vfd_glass', 4.5), ('vfd_alert', 'vfd_glass', 4.5),
            ('text', 'hover', 4.5), ('muted', 'hover', 4.5), ('text', 'pressed', 4.5), ('text', 'panel_hover', 4.5)]


@pytest.mark.parametrize('mode', ['light', 'dark'])
@pytest.mark.parametrize('front,back,least', CONTRAST)
def test_text_and_control_contrast(mode, front, back, least):
    palette = theme.PALETTES[mode]
    assert ratio(palette[front], palette[back]) >= least, (mode, front, back, ratio(palette[front], palette[back]))


def test_old_settings_load_with_the_system_default(tmp_path):
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'animations': False, 'language': 'en'}), encoding='utf-8')
    loaded = settings.Settings(path)
    loaded.load()
    assert loaded.get('appearance') == 'system' and loaded.get('animations') is False
    loaded.set('appearance', 'dark')
    again = settings.Settings(path)
    again.load()
    assert again.get('appearance') == 'dark'


def test_an_unknown_saved_choice_falls_back_to_a_real_palette(qapp):
    assert theme.apply('banana') in theme.PALETTES


def test_system_follows_the_computers_colour_scheme(qapp, monkeypatch):
    scheme = {'now': Qt.ColorScheme.Light}
    monkeypatch.setattr(theme, '_system_scheme', lambda: scheme['now'])      # a fake computer
    choice = {'mode': 'system'}
    theme.follow_system(lambda: choice['mode'])
    theme.apply('system')
    assert theme.current() == 'light'
    scheme['now'] = Qt.ColorScheme.Dark
    qapp.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Dark)           # what Qt sends when the OS switches
    assert theme.current() == 'dark' and qapp.styleSheet() == theme.current_qss()
    scheme['now'] = Qt.ColorScheme.Light
    qapp.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Light)
    assert theme.current() == 'light'
    choice['mode'] = 'dark'                          # an explicit choice ignores the computer
    theme.apply('dark')
    scheme['now'] = Qt.ColorScheme.Light
    qapp.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Light)
    assert theme.current() == 'dark'


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(1200, 800)
    win.show()
    qtbot.waitExposed(win)
    return win


def pixel(widget, x, y) -> str:
    return widget.grab().toImage().pixelColor(x, y).name()


def test_the_open_window_restyles_live_including_painted_parts_and_icons(window, qapp):
    theme.apply('light')
    qapp.processEvents()
    nav = next(b for b in window.findChildren(QPushButton) if b.property('nav') and not b.icon().isNull())
    light_window = pixel(window, 600, 300)
    light_icon = nav.icon().pixmap(18, 18).toImage()
    theme.apply('dark')
    qapp.processEvents()
    assert pixel(window, 600, 300) != light_window
    assert QColor(pixel(window, 600, 300)).lightness() < 90
    assert nav.icon().pixmap(18, 18).toImage() != light_icon      # the sidebar icons were made again
    theme.apply('light')
    qapp.processEvents()
    assert pixel(window, 600, 300) == light_window


def test_the_body_font_is_the_applications_font_not_a_style_sheet_rule(qapp):
    """v.8.6.1: a font in the sheet's ``*`` rule made Qt set and announce every widget's font again at each restyle."""
    everything = theme.current_qss().split('* {')[1].split('}')[0]
    assert 'font' not in everything and 'color' in everything
    theme.apply('light')
    assert qapp.font().family() == fonts.UI
    assert qapp.font().pointSizeF() == pytest.approx(float(theme.scale_points(theme.BODY_SIZE)[:-2]))


def test_plain_gives_back_qts_own_font_sheet_and_palette(qapp):
    """Tests that put the look on end with theme.plain(): apply also sets the application's font (v.8.6.1), and a later
    test that measures sizes must not get it without the sheet (macOS: the Player page came out 1 px too tall)."""
    font = qapp.font()
    theme.apply('dark')
    assert qapp.font() != font
    theme.plain()
    assert qapp.font() == font and not qapp.styleSheet()
    assert qapp.palette().color(QPalette.ColorRole.Window).name() != theme.DARK['background']


class _StyleChanges(QObject):
    def __init__(self):
        super().__init__()
        self.count = 0

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.StyleChange:
            self.count += 1
        return False


def test_a_switch_restyles_each_widget_once_and_ends_as_it_started(qtbot, qapp, monkeypatch):
    """v.8.6.1: a switch took 2.2 s on Windows because Qt restyled each widget about ten times; then twice (5
    style-change events per widget), since v.8.13.4 once (about 1.2), with the same fonts and colours as before."""
    theme.apply('light')                # as app.main does: the look first, then the window
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(1200, 800)
    window.show()
    qtbot.waitExposed(window)

    strip = window.findChild(QWidget, 'BottomBar')      # the status strip: its words and their kind change by themselves
    steady = [widget for widget in [window, *window.findChildren(QWidget)]
              if widget is not strip and not (strip is not None and strip.isAncestorOf(widget))]

    def looks():
        return {id(widget): (widget.font().toString(), widget.palette().color(QPalette.ColorRole.WindowText).name(),
                             widget.palette().color(QPalette.ColorRole.Window).name())
                for widget in steady if widget.isVisible()}
    before = looks()
    changes = _StyleChanges()
    qapp.installEventFilter(changes)
    try:
        theme.apply('dark')
    finally:
        qapp.removeEventFilter(changes)
    assert changes.count <= 2 * len(qapp.allWidgets())
    assert window.isVisible() and window.updatesEnabled()       # drawing is on again
    qapp.processEvents()
    assert looks() != before
    theme.apply('light')
    qapp.processEvents()
    after = looks()
    both = before.keys() & after.keys()
    assert len(both) > 30 and {key: after[key] for key in both} == {key: before[key] for key in both}


def test_a_widget_with_its_own_sheet_is_restyled_once_however_deep_its_boxes_are(qtbot, qapp):
    """v.8.13.4: Qt restyled everything inside such a widget (the Player's page) again for each level of boxes, when the
    app's sheet came off and when the new one was set: more than half of a switch."""
    theme.apply('light')
    page = QWidget()
    qtbot.addWidget(page)
    inner = page
    for _ in range(6):
        box = QWidget()
        QVBoxLayout(inner).addWidget(box)
        inner = box
    own, usual = QLabel('own'), QLabel('usual')
    own.setProperty('own', True)
    usual.setProperty('role', 'dim')
    column = QVBoxLayout(inner)
    column.addWidget(own)
    column.addWidget(usual)
    sheet = 'QLabel[own="true"] { color: #123456; }'       # no retheme(): the switch itself must see to it
    page.setStyleSheet(sheet)
    page.show()
    qtbot.waitExposed(page)
    marks = [(widget, mark, widget.testAttribute(mark)) for widget in qapp.allWidgets()
             for mark in (Qt.WidgetAttribute.WA_WState_Polished, Qt.WidgetAttribute.WA_SetStyle)]
    changes = _StyleChanges()
    usual.installEventFilter(changes)
    theme.apply('dark')
    assert 1 <= changes.count <= 4          # it was 20, more with each further box
    assert page.styleSheet() == sheet
    assert own.palette().color(QPalette.ColorRole.WindowText).name() == '#123456'
    assert usual.palette().color(QPalette.ColorRole.WindowText).name() == theme.DARK['muted']
    assert [(widget, mark, widget.testAttribute(mark)) for widget, mark, _ in marks] == marks       # Qt's marks are back


def test_the_settings_choice_switches_the_app_and_is_saved(window, qapp):
    page = window.settings_page
    page.appearance.setCurrentIndex(page.appearance.findData('dark'))
    assert theme.current() == 'dark' and settings.current().get('appearance') == 'dark'
    page.appearance.setCurrentIndex(page.appearance.findData('light'))
    assert theme.current() == 'light'
